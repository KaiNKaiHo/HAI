"""Requests to OpenAI (gpt-5.5 via the Responses API + the image_generation tool).

Only 2 kinds of model request exist:
- `generate_target_image`       -> Section I : sketch + description -> exactly 1 image (image A)
- `generate_instruction_images` -> Section II: image A + all 9 step prompts in ONE request
                                   -> exactly 9 images, returned in step order
"""
import base64
import io
import logging
import os
import re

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
from services.prompts import NUM_INSTRUCTION_STEPS, build_instruction_prompt, build_target_prompt

logger = logging.getLogger("hai")

DEFAULT_MODEL = "gpt-5.5"  # override with OPENAI_IMAGE_MODEL in .env
STEP_LABEL = re.compile(r"^\W*step\s*(\d+)", re.IGNORECASE)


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


def _image_calls(response, stage: str) -> list:
    """The `image_generation_call` items of a reply, in the order the model made them."""
    calls = []
    for item in getattr(response, "output", None) or []:
        if getattr(item, "type", None) != "image_generation_call":
            continue
        if getattr(item, "status", None) == "failed" or getattr(item, "error", None):
            error = getattr(item, "error", None)
            reason = getattr(error, "message", None) or "image generation failed"
            raise fail(ModelRequestError(stage, reason))
        if getattr(item, "result", None):
            calls.append(item)
    return calls


def _request(client: OpenAI, image: bytes, prompt: str, stage: str, max_images: int) -> list:
    """ONE request to the model: image + prompt, allowing up to `max_images` image tool calls."""
    model = os.getenv("OPENAI_IMAGE_MODEL", DEFAULT_MODEL)
    fmt = validate_image(image, stage).lower()
    data_url = f"data:image/{fmt};base64,{base64.b64encode(image).decode()}"

    tool = {"type": "image_generation", "action": "edit"}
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
                    "content": [
                        {"type": "input_text", "text": prompt},
                        {"type": "input_image", "image_url": data_url},
                    ],
                }
            ],
            tools=[tool],
            tool_choice={"type": "image_generation"},  # force images, not a text answer
            max_tool_calls=max_images,
            timeout=float(os.getenv("HAI_REQUEST_TIMEOUT", "900")),
        )
    except OpenAIError as exc:
        raise fail(ModelRequestError(stage, f"{type(exc).__name__}: {exc}")) from exc
    calls = _image_calls(response, stage)
    checkpoint(stage, action="response", images=len(calls))
    return calls


def _in_step_order(calls: list, stage: str) -> list:
    """Put the 9 image calls in step order.

    The model is asked to start each call's prompt with "Step N:". If every
    image carries such a label, sort by it (and fail if a step is missing or
    repeated). If labels are missing, keep the order the model produced them in.
    """
    labels = []
    for call in calls:
        match = STEP_LABEL.match(getattr(call, "revised_prompt", None) or "")
        labels.append(int(match.group(1)) if match else None)

    if None in labels:
        logger.warning("%s: some images have no 'Step N' label, keeping the model's order", stage)
        return calls
    if sorted(labels) != list(range(1, NUM_INSTRUCTION_STEPS + 1)):
        raise fail(ModelRequestError(stage, f"wrong steps returned: {labels}, expected 1..{NUM_INSTRUCTION_STEPS}"))
    return [call for _, call in sorted(zip(labels, calls), key=lambda pair: pair[0])]


def generate_target_image(sketch: bytes, description: str, client: OpenAI | None = None) -> bytes:
    """Section I (1 request). Returns image A; raises if the model doesn't return exactly 1 image."""
    stage = "target_image"
    if not description or not description.strip():
        raise fail(InvalidInputError(stage, "description is empty"))
    validate_image(sketch, stage)
    client = client or get_client()

    calls = _request(client, sketch, build_target_prompt(description), stage, max_images=1)
    if len(calls) != 1:
        raise fail(UnexpectedImageCountError(stage, expected=1, got=len(calls)))
    return base64.b64decode(calls[0].result)


def generate_instruction_images(image_a: bytes, client: OpenAI | None = None) -> list[bytes]:
    """Section II (1 request). Image A + all 9 step prompts -> 9 images in step order.

    Raises if the model does not return exactly 9 images.
    """
    stage = "instruction_images"
    validate_image(image_a, stage)
    client = client or get_client()

    calls = _request(client, image_a, build_instruction_prompt(), stage, max_images=NUM_INSTRUCTION_STEPS)
    if len(calls) != NUM_INSTRUCTION_STEPS:
        raise fail(UnexpectedImageCountError(stage, expected=NUM_INSTRUCTION_STEPS, got=len(calls)))
    images = [base64.b64decode(call.result) for call in _in_step_order(calls, stage)]
    checkpoint(stage, action="done", images=len(images))
    return images
