import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, type ReactNode } from 'react';
import { SESSION_ID, apis, resolveFileUrl, type DecomposeResponse } from '../api';
import { exportStrokesPng } from '../canvas/strokes';
import { normalizeAttributes } from '../config/attributes';
import { API_MODE, type ApiMode } from '../config/env';
import { canGenerate, createInitialState, reducer, type Action, type AppState } from './reducer';

interface TutorActions {
  /** Send the sheet as the sketch with the attributes; on Generate again also the current proposal, to be changed.
   *  A proposal made from a photo is changed by the attributes only, without the sheet. */
  generate(): Promise<void>;
  /** Turn a photo of a real person into the proposal instead of sketching one. */
  upload(portrait: File): Promise<void>;
  /** Accept (or retry): start the steps, then poll until they are all ready or generation fails. */
  decompose(): Promise<void>;
  startOver(): void;
  /** Switch between demo and real test; this starts over. */
  setMode(mode: ApiMode): void;
}

interface TutorContextValue {
  state: AppState;
  dispatch: React.Dispatch<Action>;
  actions: TutorActions;
  /** Latest state, for event handlers that must not re-subscribe on every change. */
  getState(): AppState;
}

const TutorContext = createContext<TutorContextValue | null>(null);

const errorMessage = (err: unknown) => (err instanceof Error ? err.message : String(err));

/** How often to ask which steps are ready while they are generated. */
const STEPS_POLL_MS = 2000;

const delay = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Warm the browser cache so switching steps feels instant. */
function preload(paths: string[]) {
  for (const p of paths) {
    const img = new Image();
    img.src = resolveFileUrl(p);
  }
}

export function TutorProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, API_MODE, createInitialState);
  const stateRef = useRef(state);
  stateRef.current = state;
  // Guards against double clicks before the 'busy' re-render lands.
  const inFlight = useRef(false);
  // Bumped by every Accept, Start over and mode switch; a polling loop stops once it is not the latest.
  const pollRun = useRef(0);
  useEffect(() => () => void pollRun.current++, []);

  const getState = useCallback(() => stateRef.current, []);

  const actions = useMemo<TutorActions>(
    () => ({
      async generate() {
        const s = stateRef.current;
        if (inFlight.current || s.busy) return;
        inFlight.current = true;
        try {
          if (!canGenerate(s)) return;

          // Show the loading state at once: PNG encoding of the full sheet takes a moment.
          dispatch({ type: 'generateStarted' });
          try {
            // The sheet is the sketch: on Generate again it includes the parts drawn since the last proposal.
            let sketch: Blob | undefined;
            if (!s.fromPhoto) {
              sketch = await exportStrokesPng(s.strokes);
              dispatch({ type: 'sketchSaved', sketchPng: sketch });
            }
            const generation = await apis[s.mode].generate({
              sessionId: SESSION_ID,
              sketchPng: sketch,
              attributes: normalizeAttributes(s.attributes),
              previousGenerationId: s.generation?.generationId,
            });
            preload([generation.imagePath]);
            dispatch({ type: 'generateSucceeded', generation });
          } catch (err) {
            dispatch({ type: 'requestFailed', message: `Generation failed: ${errorMessage(err)}` });
          }
        } finally {
          inFlight.current = false;
        }
      },

      async upload(portrait) {
        const s = stateRef.current;
        if (inFlight.current || s.busy || s.steps.length > 0) return;
        inFlight.current = true;
        const previewUrl = URL.createObjectURL(portrait);
        dispatch({ type: 'uploadStarted', previewUrl });
        try {
          const generation = await apis[s.mode].upload({ sessionId: SESSION_ID, portrait });
          preload([generation.imagePath]);
          dispatch({ type: 'uploadSucceeded', generation });
        } catch (err) {
          dispatch({ type: 'requestFailed', message: `Upload failed: ${errorMessage(err)}` });
        } finally {
          inFlight.current = false;
          URL.revokeObjectURL(previewUrl);
        }
      },

      async decompose() {
        const s = stateRef.current;
        if (inFlight.current || s.busy || !s.generation) return;
        if (s.steps.length > 0 && s.stepsStatus !== 'failed') return;
        inFlight.current = true;
        const run = ++pollRun.current;
        const api = apis[s.mode];
        const req = { sessionId: SESSION_ID, generationId: s.generation.generationId };
        const preloaded = new Set<string>();
        const show = (res: DecomposeResponse) => {
          const paths = res.steps.filter((st) => st.ready).flatMap((st) => (st.shadowPath ? [st.imagePath, st.shadowPath] : [st.imagePath]));
          preload(paths.filter((p) => !preloaded.has(p)));
          paths.forEach((p) => preloaded.add(p));
          dispatch({ type: 'stepsUpdated', status: res.status, message: res.message, steps: res.steps });
        };

        dispatch({ type: 'decomposeStarted' });
        let res: DecomposeResponse;
        try {
          res = await api.decompose(req);
        } catch (err) {
          dispatch({ type: 'requestFailed', message: `Could not start the steps: ${errorMessage(err)}` });
          return;
        } finally {
          inFlight.current = false;
        }
        show(res);
        while (res.status === 'running') {
          await delay(STEPS_POLL_MS);
          if (run !== pollRun.current) return;
          try {
            res = await api.decomposeStatus(req);
          } catch (err) {
            // Keep the steps that arrived; Retry steps picks the job up again on the backend.
            res = { ...res, status: 'failed', message: `lost contact with the backend (${errorMessage(err)})` };
          }
          if (run !== pollRun.current) return;
          show(res);
        }
      },

      startOver() {
        if (stateRef.current.busy) return;
        const ok = window.confirm('Discard the sketch, the generated portrait, the steps and your drawing, and start a new sketch?');
        if (!ok) return;
        pollRun.current++;
        dispatch({ type: 'startOver' });
      },

      setMode(mode) {
        const s = stateRef.current;
        if (s.busy || s.mode === mode) return;
        const hasWork = s.strokes.length > 0 || s.generation !== null;
        if (hasWork && !window.confirm('Switching mode starts over: the sketch, the portrait, the steps and your drawing are discarded. Continue?')) return;
        pollRun.current++;
        dispatch({ type: 'setMode', mode });
      },
    }),
    [],
  );

  const value = useMemo(() => ({ state, dispatch, actions, getState }), [state, actions, getState]);
  return <TutorContext.Provider value={value}>{children}</TutorContext.Provider>;
}

export function useTutor(): TutorContextValue {
  const ctx = useContext(TutorContext);
  if (!ctx) throw new Error('useTutor must be used inside <TutorProvider>');
  return ctx;
}
