"""One drawing session per user.

Phases:
  draft      -> submit / re-generate image A (Section I, 1 model request each time)
  generating -> "Accept" pressed, the 9 images are being made (Section II, 1 model request)
  steps      -> 9 images queued; the user can ONLY press "Next". Nothing can be re-generated.

If Section II fails (e.g. not exactly 9 images) no images were kept, so the
session goes back to `draft` and the user may press "Accept" again.
"""
import threading
import uuid
from collections import deque
from dataclasses import dataclass, field

from services import send_request
from services.errors import InvalidStateError, SessionNotFoundError, checkpoint, fail
from services.prompts import INSTRUCTION_STEPS

DRAFT, GENERATING, STEPS = "draft", "generating", "steps"


@dataclass
class DrawingSession:
    id: str
    sketch: bytes
    description: str
    phase: str = DRAFT
    image_a: bytes | None = None
    queue: deque = field(default_factory=deque)  # remaining (step, image) pairs
    current_step: int = 0  # 0 = nothing shown yet, 1..9 = step on screen
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def _start(self, action: str, allowed: str, next_phase: str | None = None) -> None:
        """Check the phase allows `action`; optionally move to `next_phase` atomically."""
        with self._lock:
            if self.phase != allowed:
                reason = {
                    GENERATING: "the 9 instruction images are being generated, please wait",
                    STEPS: 'image A was accepted, only "Next" is allowed now',
                    DRAFT: 'press "Accept" first',
                }[self.phase]
                raise fail(InvalidStateError(action, reason))
            if next_phase:
                self.phase = next_phase

    # --- Steps 1-4 (case 1): submit / re-generate -> image A ---
    def generate_target(self, client=None) -> bytes:
        self._start("regenerate", allowed=DRAFT)
        checkpoint("target_image", session=self.id, action="start")
        image_a = send_request.generate_target_image(self.sketch, self.description, client)
        with self._lock:
            if self.phase != DRAFT:  # Accept was pressed while this request was running
                raise fail(InvalidStateError("regenerate", 'image A was accepted, only "Next" is allowed now'))
            self.image_a = image_a
        return image_a

    # --- Steps 4 (case 2)-5: accept -> ONE request -> 9 instruction images ---
    def accept(self, client=None) -> None:
        if self.image_a is None:
            raise fail(InvalidStateError("accept", "no image A to accept, call submit first"))
        self._start("accept", allowed=DRAFT, next_phase=GENERATING)  # blocks double clicks
        checkpoint("accept", session=self.id)
        try:
            images = send_request.generate_instruction_images(self.image_a, client)
        except Exception:
            with self._lock:
                self.phase = DRAFT  # nothing was kept, the user may press Accept again
            raise
        with self._lock:
            self.queue = deque(zip(INSTRUCTION_STEPS, images))
            self.phase = STEPS

    # --- Step 6: "Next" click -> next image in the queue ---
    def next(self):
        """Returns (StepPrompt, image bytes). Raises when the queue is empty."""
        with self._lock:
            if self.phase != STEPS:
                raise fail(InvalidStateError("next", 'press "Accept" first'))
            if not self.queue:
                raise fail(InvalidStateError("next", "no more images, all 9 steps were shown"))
            step, image = self.queue.popleft()
            self.current_step = step.number
            remaining = len(self.queue)
        checkpoint("next", session=self.id, step=step.number, remaining=remaining)
        return step, image

    @property
    def remaining(self) -> int:
        return len(self.queue)


class SessionStore:
    """In-memory store. Fine for one backend process; use Redis/DB to scale out."""

    def __init__(self):
        self._sessions: dict[str, DrawingSession] = {}
        self._lock = threading.Lock()

    def create(self, sketch: bytes, description: str) -> DrawingSession:
        session = DrawingSession(id=uuid.uuid4().hex, sketch=sketch, description=description)
        with self._lock:
            self._sessions[session.id] = session
        return session

    def get(self, session_id: str) -> DrawingSession:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise fail(SessionNotFoundError("session", f"session {session_id} not found"))
        return session
