"""HAI backend: drawing assistant API.

Flow (see TODO.md):
  POST /submit                      image + text      -> image A          (Section I)
  POST /sessions/{id}/regenerate                      -> new image A
  POST /sessions/{id}/accept                          -> ONE request -> 9 images queued (Section II), returns step 1
  POST /sessions/{id}/next          {"event":"Click"} -> next step image

After "Accept" the session is locked: only "Next" works, nothing can be re-generated.

Run:  conda activate hai && uvicorn main:app --reload
"""
import base64
import logging

from dotenv import load_dotenv
from fastapi import Body, FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from services.errors import InvalidInputError, PipelineError, checkpoint, fail
from services.prompts import NUM_INSTRUCTION_STEPS
from services.session import SessionStore

load_dotenv()  # loads OPENAI_API_KEY from .env
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="HAI drawing assistant")
app.state.store = SessionStore()
app.state.openai_client = None  # None = real client from .env; tests put a fake here


@app.exception_handler(PipelineError)
async def pipeline_error_handler(_: Request, exc: PipelineError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": type(exc).__name__, "stage": exc.stage, "message": exc.message},
    )


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _step_payload(session, step, image) -> dict:
    return {
        "session_id": session.id,
        "phase": session.phase,
        "step": step.number,
        "title": step.title,
        "total_steps": NUM_INSTRUCTION_STEPS,
        "remaining": session.remaining,
        "image": _b64(image),
    }


@app.post("/submit")
async def submit(image: UploadFile = File(...), text: str = Form(...)):
    """User pressed "submit": create a session and generate image A."""
    sketch = await image.read()
    checkpoint("submit", filename=image.filename, bytes=len(sketch))
    session = app.state.store.create(sketch, text)
    # The OpenAI call is blocking, so run it off the event loop.
    image_a = await run_in_threadpool(session.generate_target, app.state.openai_client)
    return {"session_id": session.id, "image_a": _b64(image_a)}


@app.post("/sessions/{session_id}/regenerate")
def regenerate(session_id: str):
    """User pressed "re-generate": same sketch + text, new image A."""
    session = app.state.store.get(session_id)
    image_a = session.generate_target(app.state.openai_client)
    return {"session_id": session.id, "image_a": _b64(image_a)}


@app.post("/sessions/{session_id}/accept")
def accept(session_id: str):
    """User pressed "Accept": generate the 9 instruction images and show step 1."""
    session = app.state.store.get(session_id)
    session.accept(app.state.openai_client)
    step, image = session.next()
    return _step_payload(session, step, image)


@app.post("/sessions/{session_id}/next")
def next_image(session_id: str, event: str = Body("Click", embed=True)):
    """User clicked "Next": move to the next image in the queue."""
    if event != "Click":
        raise fail(InvalidInputError("next", f'unknown event "{event}", expected "Click"'))
    session = app.state.store.get(session_id)
    step, image = session.next()
    return _step_payload(session, step, image)
