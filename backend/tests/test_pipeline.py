"""Test cases for the drawing-assistant flow.

The OpenAI client is replaced by a fake, so tests are free and offline.
The fake records every request so we can check what the backend sends.
"""
import base64
import io
import json
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from openai import OpenAIError
from fastapi.testclient import TestClient
from PIL import Image

import main
from services.prompts import (
    FIRST_PROPOSAL_PROMPT,
    NO_DESCRIPTION,
    PHOTO_PROMPT,
    PHOTO_REFINE_PROMPT,
    REFINE_PROMPT,
)
from services import session
from services.session import SessionStore

SKETCH = Path(__file__).resolve().parent.parent / "assets" / "reference" / "section1_example.png"
SESSION_ID = "test-session"
ATTRIBUTES = {"face_shape": "oval, soft jaw", "eyes": "large, almond", "hair": "", "other": "young woman, calm expression"}
DESCRIPTION = "Face shape: oval, soft jaw\nEyes: large, almond\nOther: young woman, calm expression"
STEP_PROMPT = re.compile(r"^Step (\d+) of 9:")


def make_png(value: int) -> bytes:
    """A tiny PNG whose pixel colour encodes `value`, so we can tell images apart."""
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (value, value, value)).save(buf, format="PNG")
    return buf.getvalue()


def image_call(value: int):
    return SimpleNamespace(
        type="image_generation_call",
        status="completed",
        error=None,
        result=base64.b64encode(make_png(value)).decode(),
        revised_prompt=f"image {value}",
    )


class FakeOpenAI:
    """Mimics `client.responses.create` with the image_generation tool.

    - Target requests (Section I) return image 100, 101, ... (one per request).
    - Step requests (Section II, prompt "Step N of 9: ...") return image N, whose pixel value is N.
      With `no_image_at=N` step N returns no image; with `error_at=N` the model reports a failure.
    - With `reject_input_fidelity` the API refuses the input_fidelity tool option, like some image models.
    """

    def __init__(self, target_count=1, no_image_at=None, error_at=None, reject_input_fidelity=False):
        self.target_count = target_count
        self.no_image_at = no_image_at
        self.error_at = error_at
        self.reject_input_fidelity = reject_input_fidelity
        self.calls = []
        self._lock = threading.Lock()
        self.responses = SimpleNamespace(create=self.create)

    def create(self, *, model, input, tools, tool_choice, max_tool_calls, timeout):
        parts = input[0]["content"]
        prompt = parts[0]["text"]
        images = [base64.b64decode(p["image_url"].split(",", 1)[1]) for p in parts[1:]]
        match = STEP_PROMPT.match(prompt)
        step = int(match.group(1)) if match else None
        if self.reject_input_fidelity and "input_fidelity" in tools[0]:
            raise OpenAIError("Invalid parameter: 'input_fidelity' is not supported for this model.")
        with self._lock:
            self.calls.append(
                {"kind": "step" if step else "target", "step": step, "model": model, "tools": tools,
                 "images": images, "prompt": prompt, "max_tool_calls": max_tool_calls}
            )
            n_target = sum(c["kind"] == "target" for c in self.calls)
        # A real reply also has a text "message" item; it must be ignored.
        output = [SimpleNamespace(type="message", status="completed")]
        if step is None:
            output += [image_call(99 + n_target)] * self.target_count
        elif step == self.error_at:
            output.append(SimpleNamespace(type="image_generation_call", status="failed", error=SimpleNamespace(message="server error"), result=None))
        elif step != self.no_image_at:
            output.append(image_call(step))
        return SimpleNamespace(output=output)

    def count(self, kind):
        return sum(c["kind"] == kind for c in self.calls)

    def steps(self):
        return [c for c in self.calls if c["kind"] == "step"]


@pytest.fixture
def api(tmp_path):
    def build(fake):
        main.app.state.store = SessionStore(tmp_path / "sessions")
        main.app.state.openai_client = fake
        return TestClient(main.app)

    yield build
    main.app.state.openai_client = None


def saved(client, session_id=SESSION_ID):
    """The session folder, its saved files (relative paths) and its log.jsonl events."""
    folder = client.app.state.store.get(session_id).folder
    files = sorted(str(f.relative_to(folder)) for f in folder.rglob("*.png"))
    events = [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines()]
    return folder, files, events


def pixel(data: bytes) -> int:
    return Image.open(io.BytesIO(data)).getpixel((0, 0))[0]


def generate(client, attributes=ATTRIBUTES, session_id=SESSION_ID, sketch=None, previous=None):
    data = {"session_id": session_id, "attributes": json.dumps(attributes)}
    if previous:
        data["previous_generation_id"] = previous
    return client.post("/generate", files={"sketch": ("sketch.png", sketch or SKETCH.read_bytes(), "image/png")}, data=data)


def decompose(client, generation_id, session_id=SESSION_ID):
    return client.post("/decompose", json={"session_id": session_id, "generation_id": generation_id})


def wait_for_steps(client, generation_id, session_id=SESSION_ID):
    """Poll the status, as the frontend does, until the background job stops running."""
    for _ in range(500):
        r = client.get(f"/decompose/{session_id}/{generation_id}")
        assert r.status_code == 200, r.text
        if r.json()["status"] != "running":
            return r.json()
        time.sleep(0.01)
    raise AssertionError("the steps never finished")


def ready(status) -> list[int]:
    return [s["index"] for s in status["steps"] if s["ready"]]


def file(client, path):
    r = client.get(f"/files/{path}")
    assert r.status_code == 200, r.text
    return r.content


def test_case_1_full_flow(api):
    """generate -> generate again with more detail -> accept -> 9 step requests, each editing the previous step."""
    fake = FakeOpenAI()
    client = api(fake)

    # Section I: generate -> proposal (1 request: sketch + description built from the attributes).
    r = generate(client)
    assert r.status_code == 200, r.text
    assert r.json() == {"generation_id": "gen_001", "image_path": f"sessions/{SESSION_ID}/generations/gen_001"}
    assert pixel(file(client, r.json()["image_path"])) == 100
    first = fake.calls[0]
    assert first["prompt"].startswith(FIRST_PROPOSAL_PROMPT) and DESCRIPTION in first["prompt"]
    assert first["images"] == [SKETCH.read_bytes()]
    assert first["model"] == "gpt-5.5"
    assert first["max_tool_calls"] == 1

    # Not happy: draw changes on the sketch, add more detail, and generate again. The model gets the
    # updated sketch, the previous proposal to change, and the refine instruction + new description.
    first_proposal = file(client, r.json()["image_path"])
    new_sketch = make_png(7)
    r = generate(client, {**ATTRIBUTES, "hair": "short bob, side part"}, sketch=new_sketch, previous="gen_001")
    assert r.status_code == 200, r.text
    assert r.json()["generation_id"] == "gen_002"
    assert fake.calls[1]["images"] == [new_sketch, first_proposal]
    assert fake.calls[1]["prompt"].startswith(REFINE_PROMPT)
    assert "Hair: short bob, side part" in fake.calls[1]["prompt"]
    proposal = file(client, r.json()["image_path"])
    assert pixel(proposal) == 101

    # Accept -> returns at once; the steps are made in the background, one request each.
    r = decompose(client, "gen_002")
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("running", "done")
    status = wait_for_steps(client, "gen_002")
    assert status["status"] == "done" and status["message"] == ""

    # Step 1 is drawn from the proposal; step N edits step N-1's image (sent first), with the proposal second.
    steps = fake.steps()
    assert [c["step"] for c in steps] == list(range(1, 10))
    assert steps[0]["images"] == [proposal]
    for c in steps[1:]:
        assert len(c["images"]) == 2 and pixel(c["images"][0]) == c["step"] - 1 and c["images"][1] == proposal
        assert f"Image 1 is the drawing after Step {c['step'] - 1}. This is the image you edit." in c["prompt"]
    assert all(c["max_tool_calls"] == 1 for c in steps)
    assert all(c["tools"][0]["input_fidelity"] == "high" and c["tools"][0]["size"] == "1024x1536" for c in steps)

    # Each step is served under its own number.
    assert [s["index"] for s in status["steps"]] == list(range(1, 10))
    assert ready(status) == list(range(1, 10))
    assert status["steps"][0]["name"] == "Construct the Head and Establish Proportions"
    assert status["steps"][0]["image_path"] == f"sessions/{SESSION_ID}/steps/gen_002/1"
    assert [pixel(file(client, s["image_path"])) for s in status["steps"]] == list(range(1, 10))

    # Accepting again returns the same steps without a new model request.
    calls_before = len(fake.calls)
    assert decompose(client, "gen_002").json() == status
    assert len(fake.calls) == calls_before

    # Every input and generated image is saved, and every event is logged.
    folder, files, events = saved(client)
    assert folder.name.endswith(f"_{SESSION_ID}")
    assert files == sorted(
        ["gen_001/sketch.png", "gen_001/proposal.png", "gen_002/sketch.png", "gen_002/proposal.png"]
        + [f"gen_002/steps/step_{n}.png" for n in range(1, 10)]
    )
    assert (folder / "gen_002" / "proposal.png").read_bytes() == proposal
    assert pixel((folder / "gen_002/steps/step_4.png").read_bytes()) == 4
    assert [e["event"] for e in events] == ["generate", "generate", "steps_started"] + ["step"] * 9 + ["steps_done"]
    assert events[1]["description"] in fake.calls[1]["prompt"]
    assert events[1]["attributes"]["hair"] == "short bob, side part"
    assert events[0]["previous_generation"] is None and events[1]["previous_generation"] == "gen_001"
    assert [e["step"] for e in events if e["event"] == "step"] == list(range(1, 10))
    assert [e["image_prompt"] for e in events if e["event"] == "step"] == [f"image {n}" for n in range(1, 10)]


def test_case_2_upload_photo(api):
    """upload a photo -> line-art proposal -> change it with text only -> accept the final proposal."""
    fake = FakeOpenAI()
    client = api(fake)
    photo = make_png(42)

    # The photo is turned into a proposal (1 request), it is not the proposal itself.
    r = client.post("/upload", files={"portrait": ("me.png", photo, "image/png")}, data={"session_id": SESSION_ID})
    assert r.status_code == 200, r.text
    assert r.json()["generation_id"] == "gen_001"
    first_proposal = file(client, r.json()["image_path"])
    assert pixel(first_proposal) == 100
    assert fake.calls[0]["images"] == [photo]
    assert fake.calls[0]["prompt"].startswith(PHOTO_PROMPT)

    # Generate again with text only: no sketch, the model gets only the previous proposal and the text.
    def change(attributes, previous):
        data = {"session_id": SESSION_ID, "attributes": json.dumps(attributes), "previous_generation_id": previous}
        return client.post("/generate", data=data)

    r = change({"hair": "shorter, with a fringe"}, "gen_001")
    assert r.status_code == 200, r.text
    assert fake.calls[1]["images"] == [first_proposal]
    assert fake.calls[1]["prompt"].startswith(PHOTO_REFINE_PROMPT)
    assert "Hair: shorter, with a fringe" in fake.calls[1]["prompt"]
    # Changing that one again is still text only; without any text there is nothing to change.
    r = change({"hair": "   "}, "gen_002")
    assert r.status_code == 400 and r.json()["message"] == "describe what to change in the proposal"
    assert len(fake.calls) == 2
    r = change({"eyes": "rounder"}, "gen_002")
    assert r.status_code == 200, r.text
    assert fake.calls[2]["images"] == [file(client, f"sessions/{SESSION_ID}/generations/gen_002")]
    assert fake.calls[2]["prompt"].startswith(PHOTO_REFINE_PROMPT)
    final = file(client, r.json()["image_path"])
    # A proposal made from a sketch still needs a sketch.
    no_sketch = client.post("/generate", data={"session_id": SESSION_ID, "attributes": json.dumps({"eyes": "rounder"})})
    assert no_sketch.status_code == 400 and no_sketch.json()["message"] == "sketch is required"

    # Accept the final proposal: the steps are made from it.
    generation_id = r.json()["generation_id"]
    assert decompose(client, generation_id).status_code == 200
    assert wait_for_steps(client, generation_id)["status"] == "done"
    assert fake.count("target") == 3 and fake.count("step") == 9
    assert fake.steps()[0]["images"] == [final]

    folder, files, events = saved(client)
    assert (folder / "gen_001" / "photo.png").read_bytes() == photo
    assert (folder / "gen_001" / "proposal.png").read_bytes() == first_proposal
    assert len(files) == 2 + 1 + 1 + 9
    assert events[0]["event"] == "upload" and events[0]["filename"] == "me.png"
    assert [e["from_photo"] for e in events[:3]] == [True, True, True]


def test_case_3_errors_are_detected(api):
    """Wrong image counts, model failures and bad inputs are caught with their stage; a retry continues."""
    # Section I returns 2 images instead of 1.
    client = api(FakeOpenAI(target_count=2))
    r = generate(client)
    assert r.status_code == 502
    assert r.json() == {
        "error": "UnexpectedImageCountError",
        "stage": "target_image",
        "message": "expected 1 image(s), got 2",
    }

    # Step 4 returns no image: the job fails there, steps 1-3 are kept.
    fake = FakeOpenAI(no_image_at=4)
    client = api(fake)
    generation_id = generate(client).json()["generation_id"]
    proposal = file(client, f"sessions/{SESSION_ID}/generations/{generation_id}")
    assert decompose(client, generation_id).status_code == 200
    status = wait_for_steps(client, generation_id)
    assert status["status"] == "failed"
    assert status["message"] == "expected 1 image(s), got 0"
    assert ready(status) == [1, 2, 3]
    assert client.get(f"/files/sessions/{SESSION_ID}/steps/{generation_id}/4").status_code == 404
    # The user accepts again: it continues from step 4, editing the kept step 3; steps 1-3 are not redone.
    fake.no_image_at = None
    assert decompose(client, generation_id).status_code == 200
    status = wait_for_steps(client, generation_id)
    assert status["status"] == "done" and ready(status) == list(range(1, 10))
    assert [c["step"] for c in fake.steps()] == [1, 2, 3, 4, 4, 5, 6, 7, 8, 9]
    retried = fake.steps()[4]
    assert pixel(retried["images"][0]) == 3 and retried["images"][1] == proposal
    folder, files, events = saved(client)
    assert len(list((folder / generation_id / "steps").iterdir())) == 9
    assert [e.get("from_step") for e in events if e["event"] == "steps_started"] == [1, 4]
    failed = [e for e in events if e["event"] == "steps_failed"]
    assert failed == [{**failed[0], "steps": [1, 2, 3], "message": "expected 1 image(s), got 0"}]

    # The model reports a failure at step 2: the model's message is shown, step 1 is kept.
    client = api(FakeOpenAI(error_at=2))
    generation_id = generate(client).json()["generation_id"]
    decompose(client, generation_id)
    status = wait_for_steps(client, generation_id)
    assert status["status"] == "failed" and status["message"] == "server error"
    assert ready(status) == [1]

    # Invalid input: not an image / bad attributes / unknown ids.
    r = client.post(
        "/generate",
        files={"sketch": ("x.png", b"not an image", "image/png")},
        data={"session_id": SESSION_ID, "attributes": json.dumps(ATTRIBUTES)},
    )
    assert r.status_code == 400 and r.json()["stage"] == "target_image"
    # The attributes are optional: a sketch alone is sent, and the prompt says there is no description.
    r = generate(client, {"face_shape": "  ", "eyes": ""})
    assert r.status_code == 200, r.text
    assert NO_DESCRIPTION in client.app.state.openai_client.calls[-1]["prompt"]
    with SKETCH.open("rb") as f:
        r = client.post(
            "/generate",
            files={"sketch": ("sketch.png", f, "image/png")},
            data={"session_id": SESSION_ID, "attributes": "[1, 2]"},
        )
    assert r.status_code == 400 and r.json()["stage"] == "generate"
    r = client.post("/upload", files={"portrait": ("x.png", b"not an image", "image/png")}, data={"session_id": SESSION_ID})
    assert r.status_code == 400 and r.json()["stage"] == "upload"
    # A session_id that is not a plain name could write outside the output folder: refused before any model call.
    calls = client.app.state.openai_client.calls
    calls_before = len(calls)
    r = generate(client, session_id="../escape")
    assert r.status_code == 400 and r.json()["stage"] == "session"
    assert len(calls) == calls_before
    # Generate again with an unknown previous proposal: refused before any model call.
    r = generate(client, previous="gen_999")
    assert r.status_code == 404 and r.json()["stage"] == "generation"
    assert len(calls) == calls_before
    assert decompose(client, "gen_999").status_code == 404
    assert decompose(client, generation_id, session_id="does-not-exist").status_code == 404
    assert client.get(f"/decompose/{SESSION_ID}/gen_999").status_code == 404

def test_case_4_saving_never_breaks_the_app(tmp_path, monkeypatch):
    """If the output folder cannot be written (e.g. a network drive refusing access), the app still works."""
    monkeypatch.setattr(session, "WRITE_ATTEMPTS", 1)  # no retry pauses in the test
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("a file where the output folder should be, so every save fails")
    main.app.state.store = SessionStore(blocker / "sessions")
    main.app.state.openai_client = FakeOpenAI()
    try:
        client = TestClient(main.app)
        r = generate(client)
        assert r.status_code == 200, r.text
        assert pixel(file(client, r.json()["image_path"])) == 100
        generation_id = r.json()["generation_id"]
        decompose(client, generation_id)
        status = wait_for_steps(client, generation_id)
        assert status["status"] == "done" and ready(status) == list(range(1, 10))
    finally:
        main.app.state.openai_client = None


def test_case_5_model_without_input_fidelity(api):
    """If the image model refuses input_fidelity, each step is sent again without it and the steps still come."""
    fake = FakeOpenAI(reject_input_fidelity=True)
    client = api(fake)
    generation_id = generate(client).json()["generation_id"]
    decompose(client, generation_id)
    status = wait_for_steps(client, generation_id)
    assert status["status"] == "done" and ready(status) == list(range(1, 10))
    # Refused once at step 1, then every step is sent without it.
    assert [c["step"] for c in fake.steps()] == list(range(1, 10))
    assert all("input_fidelity" not in c["tools"][0] for c in fake.steps())

