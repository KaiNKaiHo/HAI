# HAI drawing assistant

An app that helps people draw a portrait, step by step.

1. **Proposal.** The user sketches a face and can describe each part (face shape, eyes, nose, hair, ...); the description is optional.
The backend turns the sketch and description into a proposal portrait.
If the user does not like it, they draw changes on the sketch and/or add detail, and generate again.
The new sketch, the description and the previous proposal go to the model, which changes only what was asked.
Instead, the user can upload a photo of a real person: the backend turns it into a proposal drawing.
The user changes it by text only, describing the person and generating again, until they accept it.
2. **Steps.** When the user accepts the proposal, the backend makes 9 step-by-step images from it.
The user draws on the left sheet, following each step on the right.

## Layout

```
backend/    FastAPI + OpenAI image generation (Python), see backend/README.md
frontend/   React + Vite drawing app (TypeScript), see frontend/README.md
```

## How to run

### Requirements

- Python 3.10 or newer (e.g. a conda environment named `hai`).
- Node.js 18 or newer, with npm.
- An OpenAI API key, only for Real test.
Demo mode needs no key and no backend.

### 1. Backend (terminal 1)

The first time, create the `.env` file and install the packages:

```bash
cd backend
cp .env.example .env          # then open .env and fill in OPENAI_API_KEY
conda activate hai            # or any Python environment
pip install -r requirements.txt
```

Start it at http://localhost:8000:

```bash
cd backend
conda activate hai
uvicorn main:app --reload --port 8000
```

It is running when it prints `Uvicorn running on http://127.0.0.1:8000`.
Keep this terminal open; Ctrl+C stops it.
Restart it after changing `.env`.

### 2. Frontend (terminal 2)

The first time, install the packages and create the settings file:

```bash
cd frontend
npm install
cp .env.example .env.local    # VITE_API_MODE=live, VITE_API_BASE_URL=http://localhost:8000
```

Start it at http://localhost:5173:

```bash
cd frontend
npm run dev
```

Open http://localhost:5173 in a browser.
Without `.env.local` the app starts in Demo.

### Running on a remote server

If the backend and frontend run on a server (e.g. `smln19.jaist.ac.jp`), start both there as above.
Then, on your own computer, open an SSH tunnel and keep its window open:

```bash
ssh -L 5173:localhost:5173 -L 8000:localhost:8000 <user>@smln19.jaist.ac.jp
```

Open http://localhost:5173 in the browser on your own computer.
Off campus, connect to the JAIST VPN first, or the server name does not resolve.
`channel N: open failed: connect failed: Connection refused` in the tunnel window means the backend (port 8000) or the frontend (port 5173) is not running on the server.

### Tests

```bash
cd backend
python -m pytest -v
```

The tests use a fake OpenAI client, so they are free and need no key.

## How to use the app

The screen has four columns: the drawing sheet, the reference sheet, the control panel, and the steps column.

### Choose a mode

The **Demo / Real test** switch at the top of the control panel picks the mode; switching starts over.

- **Demo** shows images from an earlier real run (`backend/assets/demo/`), with no backend and no cost.
- **Real test** runs the whole app with the backend and the OpenAI model.

### Option A: start from a sketch

1. Draw a rough face on the left sheet with the **Pencil**.
The **Tools** card has the Pencil, the **Eraser**, **Size**, **Darkness**, **Undo** (Ctrl+Z) and **Redo** (Ctrl+Y).
2. Optionally, describe parts of the face in **Portrait attributes** (face shape, eyes, nose, hair, ...).
3. Press **Generate**.
The proposal portrait appears on the right sheet.
4. Not happy? Draw changes on the sketch and/or add or change the text, then press **Generate again**.
The model changes the previous proposal only where you asked.
Repeat until you like it.

### Option B: start from a photo

1. Press **Upload a photo instead** and choose a photo of a person.
The photo shows on the right sheet while the backend turns it into a line drawing.
2. Not happy? Describe how the person should look in **Portrait attributes**, then press **Generate again**.
This is text only: the drawing sheet is not sent, and at least one field must be filled in.
Repeat until you like it.

### Get the steps and draw

1. Press **Accept proposal**.
The backend makes the 9 steps, one after another, in the background.
Each step edits the image of the step before it, so the steps line up.
2. The **Steps** column on the far right shows one thumbnail per step and how many are ready.
Steps that are not ready yet pulse; you can start drawing step 1 while the others are made.
3. Click a ready thumbnail to open that step on the right sheet.
Its shadow also appears under your pencil on the left sheet.
**Show Shadow** turns the shadow on or off; the ← / → keys move to the previous or next ready step.
4. Draw each step on the left sheet.
If a step fails, the ready steps are kept and the button becomes **Retry steps**, which continues from the failed step.
5. **Start over with a new sketch** (under the status line) clears everything for a new portrait.

### Cost

In Real test, every Generate and every Upload costs 1 image request, and every Accept costs 9 requests, one per step.

## Saved images and logs

In Real test, the backend saves everything under `backend/outputs/sessions/<YYYYmmdd-HHMMSS>_<session_id>/`.
The sessions from our own test runs are committed as examples; new sessions are git-ignored.

Set `HAI_OUTPUT_DIR` in `backend/.env` to save somewhere else, e.g. a local disk when the project is on a network drive.

```
log.jsonl                         one JSON line per event: generate, upload, steps_started, step, steps_done / steps_failed
gen_001/sketch.png                the sketch sent with Generate
gen_001/photo.<ext>               the photo sent with Upload
gen_001/proposal.png              the generated proposal
gen_001/steps/step_N.png          each step image, as soon as it is made
```
