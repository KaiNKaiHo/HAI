"""HAI backend: drawing assistant API (the contract the frontend in ../frontend calls).

Flow:
  POST /generate   session_id + sketch + attributes -> proposal portrait (Section I, 1 model request)
                   Not happy? Draw changes on the sketch and/or add detail, and call /generate again
                   with previous_generation_id: the previous proposal is sent along to be changed.
  POST /upload     session_id + portrait (a photo)  -> turn the photo into a proposal (1 model request);
                   to change it, call /generate with previous_generation_id and the text only (no sketch)
  POST /decompose  session_id + generation_id       -> Accept: start making the 9 step images in the background
                                                       (Section II, one model request per step); returns their status
  GET  /decompose/{session_id}/{generation_id}      -> status: which steps are ready (the frontend polls this)
  GET  /files/...                                   -> the images, at the paths returned above

Run:  conda activate hai && uvicorn main:app --reload
"""
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Body, FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from services.errors import InvalidInputError, PipelineError, checkpoint, fail
from services.prompts import INSTRUCTION_STEPS
from services.send_request import generate_photo_proposal, generate_target_image, refine_photo_proposal, validate_image
from services.session import SessionStore

load_dotenv()  # loads OPENAI_API_KEY from .env
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="HAI drawing assistant")
# The frontend runs on another origin (Vite dev server, or another device on the LAN).
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# Every generated image and a log.jsonl per session are saved here. HAI_OUTPUT_DIR in .env can point
# it at a local disk when the project lives on a network drive that refuses new files.
app.state.store = SessionStore(Path(os.getenv("HAI_OUTPUT_DIR", Path(__file__).resolve().parent / "outputs")) / "sessions")
app.state.openai_client = None  # None = real client from .env; tests put a fake here


@app.exception_handler(PipelineError)
async def pipeline_error_handler(_: Request, exc: PipelineError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": type(exc).__name__, "stage": exc.stage, "message": exc.message},
    )


def _generation_payload(session_id: str, generation_id: str) -> dict:
    return {"generation_id": generation_id, "image_path": f"sessions/{session_id}/generations/{generation_id}"}


@app.post("/generate")
async def generate(
    session_id: str = Form(...),
    sketch: UploadFile | None = File(None),
    attributes: str = Form(...),
    previous_generation_id: str | None = Form(None),
):
    """User pressed "Generate": sketch + per-part description -> a new proposal portrait.

    On "Generate again" the frontend also sends `previous_generation_id`, the proposal the
    user wants changed; it goes to the model with the updated sketch and description.
    If that proposal was made from a photo (/upload), it is changed by the text only: no sketch is
    needed, and the text must say what to change.
    """
    image = await sketch.read() if sketch else None
    checkpoint("generate", session=session_id, bytes=len(image or b""), previous=previous_generation_id)
    session = app.state.store.get_or_create(session_id)  # checks session_id before paying for a model call
    previous = session.generation(previous_generation_id) if previous_generation_id else None
    from_photo = previous_generation_id in session.from_photo
    try:
        parts = json.loads(attributes)
    except json.JSONDecodeError as exc:
        raise fail(InvalidInputError("generate", f"attributes is not valid JSON: {exc}")) from exc
    if not isinstance(parts, dict) or not all(isinstance(v, str) for v in parts.values()):
        raise fail(InvalidInputError("generate", "attributes must be a JSON object of strings"))
    # {"face_shape": "oval", "eyes": ""} -> "Face shape: oval" (empty parts are left out)
    description = "\n".join(f"{key.replace('_', ' ').capitalize()}: {value.strip()}" for key, value in parts.items() if value.strip())
    # The OpenAI call is blocking, so run it off the event loop.
    if from_photo:
        if not description:
            raise fail(InvalidInputError("generate", "describe what to change in the proposal"))
        portrait = await run_in_threadpool(refine_photo_proposal, previous, description, app.state.openai_client)
        inputs = {}
    else:
        if image is None:
            raise fail(InvalidInputError("generate", "sketch is required"))
        portrait = await run_in_threadpool(generate_target_image, image, description, app.state.openai_client, previous)
        inputs = {"sketch": image}
    generation_id = session.add_generation(
        portrait,
        "generate",
        inputs,
        from_photo=from_photo,
        attributes=parts,
        description=description,
        previous_generation=previous_generation_id,
    )
    return _generation_payload(session_id, generation_id)


@app.post("/upload")
async def upload(session_id: str = Form(...), portrait: UploadFile = File(...)):
    """User uploaded a photo of a real person: it is turned into a line-art proposal (1 model request)."""
    image = await portrait.read()
    validate_image(image, "upload")
    session = app.state.store.get_or_create(session_id)
    proposal = await run_in_threadpool(generate_photo_proposal, image, app.state.openai_client)
    generation_id = session.add_generation(proposal, "upload", {"photo": image}, from_photo=True, filename=portrait.filename)
    return _generation_payload(session_id, generation_id)


def _steps_payload(session_id: str, generation_id: str, job) -> dict:
    return {
        "generation_id": generation_id,
        "status": job.status,  # running | done | failed
        "message": job.message,
        "steps": [
            {
                "index": s.number,
                "name": s.title,
                "image_path": f"sessions/{session_id}/steps/{generation_id}/{s.number}",
                "ready": s.number in job.images,
            }
            for s in INSTRUCTION_STEPS
        ],
    }


@app.post("/decompose")
def decompose(session_id: str = Body(...), generation_id: str = Body(...)):
    """User accepted the proposal: start generating the 9 instruction images (or continue after a failure)."""
    job = app.state.store.get(session_id).decompose(generation_id, app.state.openai_client)
    return _steps_payload(session_id, generation_id, job)


@app.get("/decompose/{session_id}/{generation_id}")
def decompose_status(session_id: str, generation_id: str):
    """Which of the 9 steps are ready so far."""
    return _steps_payload(session_id, generation_id, app.state.store.get(session_id).job(generation_id))


def _image_response(image: bytes) -> Response:
    return Response(image, media_type=f"image/{validate_image(image, 'files').lower()}")


@app.get("/files/sessions/{session_id}/generations/{generation_id}")
def generation_file(session_id: str, generation_id: str):
    return _image_response(app.state.store.get(session_id).generation(generation_id))


@app.get("/files/sessions/{session_id}/steps/{generation_id}/{number}")
def step_file(session_id: str, generation_id: str, number: int):
    return _image_response(app.state.store.get(session_id).step(generation_id, number))
