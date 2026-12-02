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

## Run both

Terminal 1, the backend at http://localhost:8000:

```bash
cd backend
cp .env.example .env          # then fill in OPENAI_API_KEY
pip install -r requirements.txt
uvicorn main:app --reload
```

Terminal 2, the frontend at http://localhost:5173:

```bash
cd frontend
cp .env.example .env.local    # VITE_API_MODE=live, VITE_API_BASE_URL=http://localhost:8000
npm install
npm run dev
```

Without `.env.local` the frontend starts in Demo, which needs no backend.
The Demo / Real test switch at the top of the right panel changes the mode.

Every Generate costs 1 image request, and every Accept costs 9 requests, one per step.
Each step edits the image of the step before it, so the steps line up, and is shown as soon as it is ready.

## Saved images and logs

In Real test, the backend saves everything under `backend/outputs/sessions/<YYYYmmdd-HHMMSS>_<session_id>/` (git-ignored):

Set `HAI_OUTPUT_DIR` in `backend/.env` to save somewhere else, e.g. a local disk when the project is on a network drive.

```
log.jsonl                         one JSON line per event: generate, upload, steps_started, step, steps_done / steps_failed
gen_001/sketch.png                the sketch sent with Generate
gen_001/photo.<ext>               the photo sent with Upload
gen_001/proposal.png              the generated proposal
gen_001/steps/step_N.png          each step image, as soon as it is made
```
