"""Requests to OpenAI (gpt-5.5 via the Responses API + the image_generation tool).

Only 4 kinds of model request exist:
- `generate_target_image`       -> Section I : sketch + description -> exactly 1 image (image A)
- `generate_photo_proposal`     -> Section I : a photo of a real person -> exactly 1 image (image A)
- `refine_photo_proposal`       -> Section I : a proposal made from a photo + text -> exactly 1 image (image A)
- `generate_instruction_images` -> Section II: one request per step, each exactly 1 image. Step 1 gets
                                   image A; step N gets step N-1's image (first, the one to edit) + image A,
                                   so the steps line up. Each image is yielded as soon as it is made.
"""
import base64
import io
import os
from collections.abc import Iterator, Sequence

from openai import OpenAI, OpenAIError
from PIL import Image, UnidentifiedImageError

from services.errors import (
    ConfigError,
    InvalidInputError,
    ModelRequestError,
    UnexpectedImageCountError,
    checkpoint,
    fail,
)
from services.prompts import (
    INSTRUCTION_STEPS,
    build_photo_prompt,
    build_photo_refine_prompt,
    build_step_prompt,
    build_target_prompt,
)

DEFAULT_MODEL = "gpt-5.5"  # override with OPENAI_IMAGE_MODEL in .env
# Image-tool options for the steps: keep the input image's details when editing it, and give every
# step the same portrait canvas, so the steps overlay each other.
STEP_TOOL_OPTIONS = {"input_fidelity": "high", "size": "1024x1536"}


def get_client() -> OpenAI:
    """Build an OpenAI client from OPENAI_API_KEY (loaded from .env by main.py)."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise fail(ConfigError("config", "OPENAI_API_KEY is not set (check .env)"))
    return OpenAI(api_key=api_key)


def validate_image(data: bytes, stage: str) -> str:
    """Check the bytes are a real image. Returns its format, e.g. 'PNG'."""
    if not data:
        raise fail(InvalidInputError(stage, "image is empty"))
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
            return img.format or "PNG"
    except (UnidentifiedImageError, OSError) as exc:
        raise fail(InvalidInputError(stage, f"not a valid image: {exc}")) from exc


def _is_image(item, stage: str) -> bool:
    """True for a finished `image_generation_call` item; raises if the model reports it failed."""
    if getattr(item, "type", None) != "image_generation_call":
        return False
    if getattr(item, "status", None) == "failed" or getattr(item, "error", None):
        error = getattr(item, "error", None)
        reason = getattr(error, "message", None) or "image generation failed"
        raise fail(ModelRequestError(stage, reason))
    return bool(getattr(item, "result", None))


def _request(client: OpenAI, images: Sequence[bytes], prompt: str, stage: str, max_images: int, **tool_options) -> list:
    """ONE request to the model: prompt + images (in this order), allowing up to `max_images` image tool calls.

    `tool_options` are extra settings of the image_generation tool, e.g. input_fidelity.

    Returns the `image_generation_call` items of the reply, in the order the model made them.
    """
    model = os.getenv("OPENAI_IMAGE_MODEL", DEFAULT_MODEL)
    image_parts = [
        {"type": "input_image", "image_url": f"data:image/{validate_image(image, stage).lower()};base64,{base64.b64encode(image).decode()}"}
        for image in images
    ]

    tool = {"type": "image_generation", "action": "edit", **tool_options}
    # Optional: pin the image model the tool uses, e.g. gpt-image-2.5-sunburst.
    if os.getenv("OPENAI_IMAGE_TOOL_MODEL"):
        tool["model"] = os.environ["OPENAI_IMAGE_TOOL_MODEL"]

    checkpoint(stage, action="request", model=model, max_images=max_images)
    try:
        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": prompt}, *image_parts],
                }
            ],
            tools=[tool],
            tool_choice={"type": "image_generation"},  # force images, not a text answer
            max_tool_calls=max_images,
            timeout=float(os.getenv("HAI_REQUEST_TIMEOUT", "900")),
        )
    except OpenAIError as exc:
        raise fail(ModelRequestError(stage, f"{type(exc).__name__}: {exc}")) from exc
    calls = [item for item in getattr(response, "output", None) or [] if _is_image(item, stage)]
    checkpoint(stage, action="response", images=len(calls))
    return calls


def _one_image(client: OpenAI | None, images: Sequence[bytes], prompt: str, stage: str) -> bytes:
    """1 request that must return exactly 1 image."""
    validate_image(images[0], stage)
    client = client or get_client()
    calls = _request(client, images, prompt, stage, max_images=1)
    if len(calls) != 1:
        raise fail(UnexpectedImageCountError(stage, expected=1, got=len(calls)))
    return base64.b64decode(calls[0].result)


def generate_target_image(
    sketch: bytes, description: str, client: OpenAI | None = None, previous: bytes | None = None
) -> bytes:
    """Section I (1 request). The description may be empty. Returns image A; raises if the model doesn't return exactly 1 image.

    `previous` is the proposal the user wants changed (Generate again); it is sent after the sketch.
    """
    images = [sketch] if previous is None else [sketch, previous]
    return _one_image(client, images, build_target_prompt(description, refine=previous is not None), "target_image")


def generate_photo_proposal(photo: bytes, client: OpenAI | None = None) -> bytes:
    """Upload (1 request): a photo of a real person -> a line-art proposal (image A)."""
    return _one_image(client, [photo], build_photo_prompt(), "photo_proposal")


def refine_photo_proposal(previous: bytes, description: str, client: OpenAI | None = None) -> bytes:
    """Generate again for a proposal made from a photo (1 request): text only, no sketch."""
    return _one_image(client, [previous], build_photo_refine_prompt(description), "target_image")


def generate_instruction_images(
    image_a: bytes, client: OpenAI | None = None, done: Sequence[bytes] = ()
) -> Iterator[tuple[int, bytes, str]]:
    """Section II, one request per step. Yields (step number, image, the model's prompt to the
    image tool) as soon as each step is made.

    Step 1 is drawn from image A. Every later step gets the previous step's image first,
    the one it edits, and image A second, so all steps line up. `done` are the images of
    steps already made (1, 2, ... in order); generation continues after them, e.g. on a retry.
    Raises, with the failing step as the stage, if a request does not return exactly 1 image.
    """
    validate_image(image_a, "instruction_images")
    client = client or get_client()
    previous = done[-1] if done else None
    options = dict(STEP_TOOL_OPTIONS)
    for step in INSTRUCTION_STEPS[len(done):]:
        stage = f"step_{step.number}"
        images = [image_a] if previous is None else [previous, image_a]
        try:
            calls = _request(client, images, build_step_prompt(step), stage, max_images=1, **options)
        except ModelRequestError as exc:
            # Not every image model accepts input_fidelity: then go on without it.
            if "input_fidelity" not in options or "input_fidelity" not in exc.message:
                raise
            options.pop("input_fidelity")
            checkpoint(stage, action="retry without input_fidelity")
            calls = _request(client, images, build_step_prompt(step), stage, max_images=1, **options)
        if len(calls) != 1:
            raise fail(UnexpectedImageCountError(stage, expected=1, got=len(calls)))
        previous = base64.b64decode(calls[0].result)
        yield step.number, previous, getattr(calls[0], "revised_prompt", None) or ""
