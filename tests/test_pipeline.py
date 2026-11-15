"""Two test cases for the drawing-assistant flow.

The OpenAI client is replaced by a fake, so tests are free and offline.
The fake records every request so we can check what the backend sends.
"""
import base64
import io
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import main
from services.prompts import build_instruction_prompt
from services.session import SessionStore

SKETCH = Path(__file__).resolve().parent.parent / "assets" / "reference" / "section1_example.png"
DESCRIPTION = "A young woman, front view, short hair, calm expression."
INSTRUCTION_PROMPT = build_instruction_prompt()


def make_png(value: int) -> bytes:
    """A tiny PNG whose pixel colour encodes `value`, so we can tell images apart."""
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (value, value, value)).save(buf, format="PNG")
    return buf.getvalue()


def image_call(value: int, revised_prompt: str = ""):
    return SimpleNamespace(
        type="image_generation_call",
        status="completed",
        error=None,
        result=base64.b64encode(make_png(value)).decode(),
        revised_prompt=revised_prompt,
    )


class FakeOpenAI:
    """Mimics `client.responses.create` with the image_generation tool.

    - Target requests (Section I) return image 100, 101, ... (one per request).
    - The instruction request (Section II) returns images labelled "Step N:",
      where image N has pixel value N. `step_order` is the order the fake
      returns them in (shuffled by default, to check the backend re-orders).
    """

    def __init__(self, target_count=1, step_order=(3, 1, 2, 9, 4, 5, 8, 6, 7)):
        self.target_count = target_count
        self.step_order = list(step_order)
        self.calls = []
        self._lock = threading.Lock()
        self.responses = SimpleNamespace(create=self.create)

    def create(self, *, model, input, tools, tool_choice, max_tool_calls, timeout):
        content = {part["type"]: part for part in input[0]["content"]}
        prompt = content["input_text"]["text"]
        image = base64.b64decode(content["input_image"]["image_url"].split(",", 1)[1])
        kind = "instructions" if prompt == INSTRUCTION_PROMPT else "target"
        with self._lock:
            self.calls.append(
                {"kind": kind, "model": model, "tools": tools, "image": image, "prompt": prompt,
                 "max_tool_calls": max_tool_calls}
            )
            n_target = sum(c["kind"] == "target" for c in self.calls)
        if kind == "target":
            items = [image_call(99 + n_target)] * self.target_count
        else:
            items = [image_call(n, f"Step {n}: draw it") for n in self.step_order]
        # A real reply also has a text "message" item; it must be ignored.
        return SimpleNamespace(output=[SimpleNamespace(type="message", status="completed")] + items)

    def count(self, kind):
        return sum(c["kind"] == kind for c in self.calls)


@pytest.fixture
def api():
    def build(fake):
        main.app.state.store = SessionStore()
        main.app.state.openai_client = fake
        return TestClient(main.app)

    yield build
    main.app.state.openai_client = None


def pixel(b64: str) -> int:
    return Image.open(io.BytesIO(base64.b64decode(b64))).getpixel((0, 0))[0]


def submit(client):
    with SKETCH.open("rb") as f:
        return client.post("/submit", files={"image": ("1.jpg", f, "image/png")}, data={"text": DESCRIPTION})


def click_next(client, session_id):
    return client.post(f"/sessions/{session_id}/next", json={"event": "Click"})


def test_case_1_full_flow(api):
    """submit -> re-generate -> accept (1 request, 9 images) -> Next only, in step order."""
    fake = FakeOpenAI()
    client = api(fake)

    # Section I: submit -> image A (1 request).
    r = submit(client)
    assert r.status_code == 200, r.text
    session_id = r.json()["session_id"]
    assert pixel(r.json()["image_a"]) == 100
    first = fake.calls[0]
    assert first["prompt"] == DESCRIPTION  # sketch + description
    assert first["image"] == SKETCH.read_bytes()
    assert first["model"] == "gpt-5.5"
    assert first["max_tool_calls"] == 1

    # Before Accept the user may re-generate image A.
    r = client.post(f"/sessions/{session_id}/regenerate")
    assert r.status_code == 200, r.text
    image_a = base64.b64decode(r.json()["image_a"])
    assert pixel(r.json()["image_a"]) == 101

    # Accept -> exactly ONE Section II request, carrying the latest image A + all 9 steps.
    r = client.post(f"/sessions/{session_id}/accept")
    assert r.status_code == 200, r.text
    assert fake.count("instructions") == 1
    section2 = [c for c in fake.calls if c["kind"] == "instructions"][0]
    assert section2["image"] == image_a
    assert section2["max_tool_calls"] == 9
    for n in range(1, 10):
        assert f"Step {n}:" in section2["prompt"]

    # The model returned the images shuffled; the queue is in step order 1..9.
    shown = [(r.json()["step"], pixel(r.json()["image"]))]
    for _ in range(8):
        r = click_next(client, session_id)
        assert r.status_code == 200, r.text
        shown.append((r.json()["step"], pixel(r.json()["image"])))
    assert shown == [(n, n) for n in range(1, 10)]
    assert r.json()["remaining"] == 0

    # Queue is empty: one more Next is an error.
    r = click_next(client, session_id)
    assert r.status_code == 409 and r.json()["stage"] == "next"

    # After Accept nothing can be re-generated, and no new model request is sent.
    calls_before = len(fake.calls)
    assert client.post(f"/sessions/{session_id}/regenerate").status_code == 409
    assert client.post(f"/sessions/{session_id}/accept").status_code == 409
    assert len(fake.calls) == calls_before
    # Whole flow: Section I requests (submit + 1 re-generate) + exactly 1 Section II request.
    assert fake.count("target") == 2 and fake.count("instructions") == 1


def test_case_2_errors_are_detected(api):
    """Wrong image counts, wrong steps and bad inputs are caught with their stage."""
    # Section I returns 2 images instead of 1.
    client = api(FakeOpenAI(target_count=2))
    r = submit(client)
    assert r.status_code == 502
    assert r.json() == {
        "error": "UnexpectedImageCountError",
        "stage": "target_image",
        "message": "expected 1 image(s), got 2",
    }

    # Section II returns 8 images instead of 9.
    fake = FakeOpenAI(step_order=range(1, 9))
    client = api(fake)
    session_id = submit(client).json()["session_id"]
    r = client.post(f"/sessions/{session_id}/accept")
    assert r.status_code == 502
    assert r.json()["stage"] == "instruction_images"
    assert r.json()["message"] == "expected 9 image(s), got 8"
    # Nothing was queued, so Next is refused...
    assert click_next(client, session_id).status_code == 409
    # ...but the user may press Accept again; this time the model returns all 9.
    fake.step_order = list(range(1, 10))
    r = client.post(f"/sessions/{session_id}/accept")
    assert r.status_code == 200 and r.json()["step"] == 1

    # Section II returns 9 images but one step is repeated (two "Step 3", no "Step 4").
    client = api(FakeOpenAI(step_order=[1, 2, 3, 3, 5, 6, 7, 8, 9]))
    session_id = submit(client).json()["session_id"]
    r = client.post(f"/sessions/{session_id}/accept")
    assert r.status_code == 502 and "wrong steps returned" in r.json()["message"]

    # Invalid input: not an image / empty description / unknown event / unknown session.
    r = client.post("/submit", files={"image": ("x.jpg", b"not an image", "image/jpeg")}, data={"text": DESCRIPTION})
    assert r.status_code == 400 and r.json()["stage"] == "target_image"
    with SKETCH.open("rb") as f:
        r = client.post("/submit", files={"image": ("1.jpg", f, "image/png")}, data={"text": "   "})
    assert r.status_code == 400 and r.json()["message"] == "description is empty"
    r = client.post(f"/sessions/{session_id}/next", json={"event": "DoubleClick"})
    assert r.status_code == 400
    assert client.post("/sessions/does-not-exist/accept").status_code == 404
