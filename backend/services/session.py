"""One drawing session per browser page load (the frontend sends its own session_id).

A session holds:
  generations -> proposal portraits, from /generate (sketch + description) or /upload
  jobs        -> per accepted generation, its 9 instruction images (Section II, one request per step,
                 each step editing the previous one). They are made in a background thread and stored
                 one by one, so the user can start drawing step 1 while the others are still being made.

Steps are made once per generation: accepting again returns the same job and
sends no new model request. If a step fails, the steps before it are kept and
accepting again continues from the failed step.

Every image is also saved, and every event appended to log.jsonl, in the session folder:
  <output_dir>/<YYYYmmdd-HHMMSS>_<session_id>/
    log.jsonl
    gen_001/sketch.png, gen_001/proposal.png        (from /generate)
    gen_002/photo.jpeg, gen_002/proposal.png        (from /upload; the photo in its uploaded format)
    gen_001/steps/step_1.png ... step_9.png
"""
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from services import send_request
from services.errors import InvalidInputError, NotFoundError, PipelineError, checkpoint, fail

logger = logging.getLogger("hai")

RUNNING, DONE, FAILED = "running", "done", "failed"
WRITE_ATTEMPTS = 3  # the output folder may be on a network drive that briefly refuses access
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")  # it names a folder, so nothing like "../"


def _write(path: Path, data: bytes | str, mode: str) -> bool:
    """Write (mode "wb") or append (mode "a") to a file, retrying briefly.

    Saving is only a record of the session, so it never breaks a request: if the disk
    keeps refusing, the error is logged and False is returned.
    """
    for attempt in range(1, WRITE_ATTEMPTS + 1):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open(mode, encoding=None if "b" in mode else "utf-8") as f:
                f.write(data)
            return True
        except OSError as exc:
            if attempt == WRITE_ATTEMPTS:
                logger.error("could not save %s: %s", path, exc)
                return False
            time.sleep(0.5)
    return False


@dataclass
class StepsJob:
    status: str = RUNNING
    message: str = ""  # why it failed
    images: dict[int, bytes] = field(default_factory=dict)  # step number -> image, filled 1, 2, ... in order


@dataclass
class DrawingSession:
    id: str
    folder: Path  # where this session's images and log.jsonl are saved
    generations: dict[str, bytes] = field(default_factory=dict)
    jobs: dict[str, StepsJob] = field(default_factory=dict)
    from_photo: set[str] = field(default_factory=set)  # generations made from an uploaded photo, or changed from one
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def _save(self, name: str, image: bytes) -> str | None:
        """Save an image as <folder>/<name>.<format>; returns that path relative to the folder, or None if it failed."""
        relative = f"{name}.{send_request.validate_image(image, 'save').lower()}"
        path = self.folder / relative
        if not _write(path, image, "wb"):
            return None
        logger.info("saved %s", path)
        return relative

    def _log(self, event: str, **info) -> None:
        """Append one event to <folder>/log.jsonl."""
        record = {"time": datetime.now().isoformat(timespec="seconds"), "session": self.id, "event": event, **info}
        with self._lock:
            _write(self.folder / "log.jsonl", json.dumps(record, ensure_ascii=False) + "\n", "a")

    def add_generation(self, image: bytes, event: str, inputs: dict[str, bytes], from_photo: bool = False, **info) -> str:
        """Store a proposal portrait and return its id, e.g. "gen_001".

        The proposal and its `inputs` (e.g. the sketch) are saved, and `event` is logged with `info`.
        """
        with self._lock:
            generation_id = f"gen_{len(self.generations) + 1:03d}"
            self.generations[generation_id] = image
            if from_photo:
                self.from_photo.add(generation_id)
        checkpoint("generation", session=self.id, generation=generation_id)
        saved = [self._save(f"{generation_id}/{name}", data) for name, data in {**inputs, "proposal": image}.items()]
        files = [f for f in saved if f]
        self._log(event, generation=generation_id, files=files, from_photo=from_photo, **info)
        return generation_id

    def generation(self, generation_id: str) -> bytes:
        image = self.generations.get(generation_id)
        if image is None:
            raise fail(NotFoundError("generation", f"generation {generation_id} not found"))
        return image

    def job(self, generation_id: str) -> StepsJob:
        job = self.jobs.get(generation_id)
        if job is None:
            raise fail(NotFoundError("steps", f"no steps for {generation_id}, accept it first"))
        return job

    def step(self, generation_id: str, number: int) -> bytes:
        job = self.jobs.get(generation_id)
        image = job.images.get(number) if job else None
        if image is None:
            raise fail(NotFoundError("step", f"step {number} of {generation_id} not found"))
        return image

    def decompose(self, generation_id: str, client=None) -> StepsJob:
        """User accepted a generation: start making its 9 instruction images in the background.

        A running or finished job is returned as it is (double clicks send no new
        request); a failed one continues from the step that failed.
        """
        image = self.generation(generation_id)
        with self._lock:
            job = self.jobs.get(generation_id)
            if job and job.status != FAILED:
                return job
            if job is None:
                job = self.jobs[generation_id] = StepsJob()
            job.status, job.message = RUNNING, ""
            done = [job.images[n] for n in sorted(job.images)]
        checkpoint("decompose", session=self.id, generation=generation_id, from_step=len(done) + 1)
        self._log("steps_started", generation=generation_id, from_step=len(done) + 1)
        threading.Thread(target=self._make_steps, args=(generation_id, job, image, done, client), daemon=True).start()
        return job

    def _make_steps(self, generation_id: str, job: StepsJob, image: bytes, done: list[bytes], client) -> None:
        try:
            for number, step_image, image_prompt in send_request.generate_instruction_images(image, client, done):
                with self._lock:
                    job.images[number] = step_image
                file = self._save(f"{generation_id}/steps/step_{number}", step_image)
                self._log("step", generation=generation_id, step=number, file=file, image_prompt=image_prompt)
            status, message = DONE, ""
        except PipelineError as exc:  # already logged by fail()
            status, message = FAILED, exc.message
        except Exception as exc:  # a bug; without this the job would stay "running" forever
            logger.exception("making the steps crashed")
            status, message = FAILED, f"unexpected error: {exc}"
        with self._lock:
            job.status, job.message = status, message
        self._log(f"steps_{status}", generation=generation_id, steps=sorted(job.images), message=message)


class SessionStore:
    """In-memory store (fine for one backend process); images and logs are also saved under `output_dir`."""

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self._sessions: dict[str, DrawingSession] = {}
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str) -> DrawingSession:
        if not SESSION_ID.match(session_id):
            raise fail(InvalidInputError("session", "session_id may only use letters, digits, - and _ (at most 64)"))
        with self._lock:
            if session_id not in self._sessions:
                folder = self.output_dir / f"{time.strftime('%Y%m%d-%H%M%S')}_{session_id}"
                self._sessions[session_id] = DrawingSession(id=session_id, folder=folder)
            return self._sessions[session_id]

    def get(self, session_id: str) -> DrawingSession:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise fail(NotFoundError("session", f"session {session_id} not found"))
        return session
