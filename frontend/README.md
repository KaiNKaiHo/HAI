# Style-Guided Drawing Tutor - frontend

React 18 + Vite + TypeScript. Plain Canvas 2D drawing with Pointer Events. No UI or state libraries.
(The spec, `SPEC.md`, is kept outside this repo; section references below such as "SPEC §7" point to it.)

## Install

Prerequisites: [Node.js](https://nodejs.org/) 18 or newer (npm comes with it).

```bash
cd frontend
npm install
```

## Run

```bash
npm run dev          # dev server at http://localhost:5173
```

Open http://localhost:5173 in a browser.
The **Demo / Real test** switch at the top of the right panel picks the mode; switching starts over.

- **Demo** needs no backend.
It answers with the images from a real run in `../backend/assets/demo`: `step_9.png` (the finished portrait) is the proposal, and `step_1.png` … `step_9.png` are the 9 steps.
- **Real test** runs the whole app from scratch against the backend (`../backend`, see its README).

Without `.env.local` the app starts in Demo.
To start in Real test, create `.env.local` (see [Configuration](#configuration)), then restart the dev server:

```bash
cp .env.example .env.local      # Windows PowerShell: Copy-Item .env.example .env.local
# .env.example already has VITE_API_MODE=live and VITE_API_BASE_URL=http://localhost:8000
```

Other commands:

```bash
npm run build        # type-check + static build to dist/
npm run preview      # serve dist/ locally
npm run typecheck    # type-check only
```

To open the dev server from another device (e.g. the Surface, while the laptop runs it), use
`npm run dev -- --host` and open the printed network URL.

## Configuration

Copy `.env.example` to `.env.local` and restart the dev server.

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_MODE` | `mock` | Mode at start: `mock` = Demo, `live` = Real test |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL (live mode) |

Demo URL switch (no restart needed):

- `?mockFail=generate`, `?mockFail=upload` or `?mockFail=decompose`: make a request fail, to see the error state.

## Backend contract (SPEC §7)

All backend access is in `src/api/`. snake_case ↔ camelCase conversion happens only in `src/api/mappers.ts`.
`../backend/main.py` implements this contract.

**`POST {BASE}/generate`** (`multipart/form-data`)

| field | value |
|---|---|
| `session_id` | UUID, one per page load |
| `sketch` | PNG file (`sketch.png`), 1240 × 1754, strokes on white; not sent when changing a proposal made from a photo |
| `attributes` | JSON string, all keys from `src/config/attributes.ts`, empty fields as `""` |
| `previous_generation_id` | Generate again only: the proposal the user wants changed; the backend sends it to the model with the updated sketch and attributes |

Response: `{ "generation_id": "gen_001", "image_path": "sessions/<sid>/generations/gen_001" }`

The attributes are optional: with none filled in, the backend turns the sketch alone into a portrait.

**`POST {BASE}/upload`** (`multipart/form-data`): `session_id`, `portrait` (a photo of a real person).
The backend turns the photo into a line-art proposal, like the one `/generate` makes.
To change it, call `/generate` with its id as `previous_generation_id`, the attributes, and no `sketch`: it is changed by text only, so at least one attribute must be filled in.
Response: same as `/generate`.

**`POST {BASE}/decompose`** (`application/json`): `{ "session_id": "...", "generation_id": "gen_001" }`

Starts generating the steps in the background and answers at once with their status.
The frontend then polls **`GET {BASE}/decompose/{session_id}/{generation_id}`** every 2 s, which returns the same shape:
```json
{ "generation_id": "gen_001",
  "status": "running",
  "message": "",
  "steps": [
    { "index": 1, "name": "Construct the Head and Establish Proportions", "image_path": "sessions/<sid>/steps/gen_001/1", "ready": true },
    { "index": 2, "name": "Draw the eyes", "image_path": "sessions/<sid>/steps/gen_001/2", "ready": false }
  ] }
```
- `status` is `running` while steps are arriving, then `done`, or `failed` with the reason in `message` (the ready steps are kept).
- `ready` says whether that step's image exists yet; only ready steps are shown.
- `steps` can have any length (1 or more). They are shown in `index` order.
- `shadow_path` is optional. Without it, `image_path` is used for the Show Shadow overlay.
- The backend makes the steps once per generation; calling `/decompose` again returns the same job.
After a failure, calling it again continues from the step that failed; the ready steps are not redone.

**Images.** Relative paths are loaded from `{BASE}/files/{image_path}`. Absolute `http(s)://`, `data:` and `blob:` URLs are used as they are.
If the backend serves files another way, change only `resolveFileUrl()` in `src/api/urls.ts`.

**Errors.** Non-2xx responses show `HTTP <status> · <message>` in the status line.
The backend's `{"message": ...}` is read, then FastAPI's `{"detail": ...}`.

**CORS.** The frontend runs on another origin (`localhost:5173`), so the backend enables `CORSMiddleware` for all origins.

## Demo images

`src/api/mockApi.ts` imports `../backend/assets/demo/step_*.png`, so Vite bundles them into `dist/`.
`vite.config.ts` lets the dev server read that one folder (`server.fs.allow`).
The step names copy `INSTRUCTION_STEPS` in `backend/services/prompts.py`; keep them in sync.

## Code map

```
src/
  main.tsx, App.tsx, styles.css     layout: sheet | sheet | panel | steps
  config/
    attributes.ts                   the portrait form fields (edit here to add or remove fields)
    tools.ts                        slider ranges, shadow opacity, palm-rejection timing
    env.ts                          VITE_* variables and the ?mockFail switch
  api/
    types.ts                        TutorApi, Step, Generation
    mockApi.ts, liveApi.ts          Demo and Real test implementations
    mappers.ts                      wire format → app types
    urls.ts                         resolveFileUrl()
    session.ts                      session id
    index.ts                        one client per mode
  state/
    reducer.ts                      AppState, actions, selectors (SPEC §8)
    TutorContext.tsx                provider + async actions (generate, upload, decompose, start over)
    useKeyboardShortcuts.ts         Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z, ← / →
  canvas/
    strokes.ts                      stroke model, smoothing, PNG export
    DrawingCanvas.tsx               pointer input, committed bitmap, live stroke
  components/                       ModeSwitch, LeftSheet, ReferenceView, Sheet, ToolsCard, AttributesCard,
                                    ActionsCard, StepNav, StatusLine
  debug.ts                          hidden console helpers (below)
```

### Drawing details

- Internal canvas resolution: 1240 × 1754 (A4 at 150 dpi), scaled by CSS. Pointer positions are mapped with
  `getBoundingClientRect()`, so drawing stays correct at any window size.
- Strokes are `{ tool, size, alpha, points[] }` in app state. Undo/redo work on this list. The canvas keeps a committed
  offscreen bitmap and draws `committed + current stroke` on each animation frame.
- Slider sizes are about screen px on a ~620 px wide sheet (1 unit = 2 canvas px).
- The eraser uses `destination-out` on the stroke canvas only. The shadow is a separate `<img>` under it, so it is
  never erased, undone or exported.
- Pen = mouse, no pressure. Palm rejection: touch input is ignored while the pen is near or on the screen
  (`PEN_TOUCH_GUARD_MS`), and a pen landing during a touch stroke cancels that stroke.

### Hidden helpers (browser console)

```js
tutor.exportDrawing()   // download the current drawing as PNG
tutor.exportSketch()    // download the last sketch that was sent to /generate
tutor.sessionId
tutor.state()           // current app state
```

## Behaviour notes beyond the spec

- The first **Generate** saves and sends the sketch but does **not** clear the left sheet (changed from SPEC §6.4 at
  the owner's request). The learner keeps drawing on top of it, and can erase, undo, or use **Start over** to clear.

- **Accept proposal** calls `/decompose`.
The steps column on the far right shows one thumbnail per step; the ones not ready yet pulse, and the learner can draw step 1 while the others are generated.
Clicking a ready thumbnail opens that step on the reference sheet and turns on its shadow on the drawing sheet.
← / → move to the previous or next ready step.
If a step fails, the ready steps stay and the button becomes **Retry steps**, which continues from the failed step.
After that, **Generate again** and **Upload a photo instead** are disabled; **Start over** begins a new proposal.
- **Upload a photo instead** skips the sketch: the backend turns the photo into a proposal drawing.
While it waits, the reference sheet shows the photo.
The learner changes it by text only: they describe the person in the attributes and press **Generate again**, which needs at least one filled-in attribute and does not send the drawing sheet.
When they are happy, **Accept proposal** makes the steps from that final proposal.
- If **Generate again**, **Upload** or **Accept proposal** fails, the previous portrait is kept.
- Every **Generate** sends the sheet as it is now, so **Generate again** includes the parts drawn since the last proposal.
It also sends the current proposal, which the backend asks the model to change only where the new sketch or text differs.
- Drawing is paused while a request runs, as in the prototype, but not while the steps are generated in the background.
- On screens shorter than 900 px, the panel uses a compact spacing so everything still fits without scrolling.
