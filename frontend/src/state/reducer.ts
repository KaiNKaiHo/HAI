/** App state and reducer (SPEC §8). All state changes go through here. */
import { API_DESCRIPTION } from '../api';
import type { Generation, Step, StepsStatus } from '../api/types';
import { emptyAttributes } from '../config/attributes';
import type { ApiMode } from '../config/env';
import { DARKNESS_PERCENT, TOOL_SIZES } from '../config/tools';
import { hasPencilInk, type Stroke, type Tool } from '../canvas/strokes';

export type Phase = 'sketch' | 'drawing';
/** Only the short requests; while the steps are generated in the background the app is not busy. */
export type Busy = null | 'generate' | 'upload' | 'decompose';

export interface AppState {
  /** Demo (already generated images) or real test (backend). */
  mode: ApiMode;
  tool: Tool;
  size: Record<Tool, number>;
  /** 0.1–1 */
  darkness: number;
  strokes: Stroke[];
  redo: Stroke[];
  phase: Phase;
  sketchPng: Blob | null;
  attributes: Record<string, string>;
  generation: Generation | null;
  /** The proposal was made from an uploaded photo: Generate again then sends the text only, no sketch. */
  fromPhoto: boolean;
  /** While an upload runs: the chosen photo (object URL), shown until its drawing arrives. */
  uploadPreview: string | null;
  steps: Step[];
  stepIndex: number;
  /** null until Accept; then whether the steps are still arriving, all done, or stopped by an error. */
  stepsStatus: StepsStatus | null;
  shadowOn: boolean;
  busy: Busy;
  status: string;
  statusIsError: boolean;
}

export type Action =
  | { type: 'setTool'; tool: Tool }
  | { type: 'setSize'; tool: Tool; size: number }
  | { type: 'setDarkness'; darkness: number }
  | { type: 'commitStroke'; stroke: Stroke }
  | { type: 'undo' }
  | { type: 'redo' }
  | { type: 'setAttribute'; key: string; value: string }
  | { type: 'generateStarted' }
  /** Every Generate: keep the sketch that was sent and switch to the drawing phase. The sketch stays on the sheet. */
  | { type: 'sketchSaved'; sketchPng: Blob }
  | { type: 'generateSucceeded'; generation: Generation }
  | { type: 'uploadStarted'; previewUrl: string }
  /** The proposal made from the uploaded photo replaces the current one; it is then changed by text only. */
  | { type: 'uploadSucceeded'; generation: Generation }
  | { type: 'decomposeStarted' }
  /** A status from /decompose or its polling: which steps are ready so far. */
  | { type: 'stepsUpdated'; status: StepsStatus; message: string; steps: Step[] }
  | { type: 'requestFailed'; message: string }
  | { type: 'stepBy'; delta: number }
  /** A click on a step thumbnail: open that step and show it as the shadow. */
  | { type: 'goToStep'; index: number }
  | { type: 'toggleShadow' }
  | { type: 'startOver' }
  /** Start over in the other mode. */
  | { type: 'setMode'; mode: ApiMode }
  | { type: 'setStatus'; message: string; isError?: boolean };

export function createInitialState(mode: ApiMode): AppState {
  return {
    mode,
    tool: 'pencil',
    size: { pencil: TOOL_SIZES.pencil.default, eraser: TOOL_SIZES.eraser.default },
    darkness: DARKNESS_PERCENT.default / 100,
    strokes: [],
    redo: [],
    phase: 'sketch',
    sketchPng: null,
    attributes: emptyAttributes(),
    generation: null,
    fromPhoto: false,
    uploadPreview: null,
    steps: [],
    stepIndex: 0,
    stepsStatus: null,
    shadowOn: false,
    busy: null,
    status: API_DESCRIPTION[mode],
    statusIsError: false,
  };
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const info = (status: string) => ({ status, statusIsError: false });

export function reducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case 'setTool':
      return { ...state, tool: action.tool };

    case 'setSize': {
      const r = TOOL_SIZES[action.tool];
      return { ...state, size: { ...state.size, [action.tool]: clamp(action.size, r.min, r.max) } };
    }

    case 'setDarkness':
      return { ...state, darkness: clamp(action.darkness, DARKNESS_PERCENT.min / 100, 1) };

    case 'commitStroke':
      // A new stroke clears the redo stack.
      return { ...state, strokes: [...state.strokes, action.stroke], redo: [] };

    case 'undo': {
      if (state.busy || state.strokes.length === 0) return state;
      const last = state.strokes[state.strokes.length - 1];
      return { ...state, strokes: state.strokes.slice(0, -1), redo: [...state.redo, last] };
    }

    case 'redo': {
      if (state.busy || state.redo.length === 0) return state;
      const next = state.redo[state.redo.length - 1];
      return { ...state, strokes: [...state.strokes, next], redo: state.redo.slice(0, -1) };
    }

    case 'setAttribute':
      return { ...state, attributes: { ...state.attributes, [action.key]: action.value } };

    case 'generateStarted':
      return { ...state, busy: 'generate', ...info('Generating portrait…') };

    case 'sketchSaved':
      // The learner's sketch is kept on the left sheet (owner's request; overrides SPEC §6.4 step 3).
      return { ...state, sketchPng: action.sketchPng, phase: 'drawing' };

    case 'generateSucceeded':
      // Old steps belonged to the old image; the shadow is turned off.
      return {
        ...state,
        busy: null,
        generation: action.generation,
        steps: [],
        stepIndex: 0,
        shadowOn: false,
        ...info(
          state.fromPhoto
            ? `Generated ${action.generation.generationId}. Not happy? Describe what to change, then press Generate again. Or Accept proposal.`
            : `Generated ${action.generation.generationId}. Not happy? Draw changes on the sketch and/or add detail, then press Generate again. Or Accept proposal.`,
        ),
      };

    case 'uploadStarted':
      return { ...state, busy: 'upload', uploadPreview: action.previewUrl, ...info('Turning your photo into a drawing…') };

    case 'uploadSucceeded':
      return {
        ...state,
        busy: null,
        phase: 'drawing',
        generation: action.generation,
        fromPhoto: true,
        uploadPreview: null,
        shadowOn: false,
        ...info(`Your photo is now proposal ${action.generation.generationId}. Not happy? Describe what to change, then press Generate again. Or Accept proposal.`),
      };

    case 'decomposeStarted':
      return { ...state, busy: 'decompose', stepIndex: 0, ...info('Starting to generate the steps…') };

    case 'stepsUpdated': {
      const n = action.steps.length;
      const readyCount = action.steps.filter((s) => s.ready).length;
      const next = {
        ...state,
        busy: null,
        steps: action.steps,
        stepIndex: Math.min(state.stepIndex, n - 1),
        stepsStatus: action.status,
      };
      if (action.status === 'failed') {
        return {
          ...next,
          status: `Step ${readyCount + 1} failed: ${action.message}. Steps 1-${readyCount} are kept; press Retry steps to continue from step ${readyCount + 1}.`,
          statusIsError: true,
        };
      }
      if (action.status === 'done') {
        return { ...next, ...info(`All ${n} steps are ready. Follow them one by one on the left sheet.`) };
      }
      return {
        ...next,
        ...info(readyCount ? `${readyCount} of ${n} steps ready. Start drawing; the rest are generated in the background.` : `Generating step 1 of ${n}…`),
      };
    }

    case 'requestFailed':
      // Keep everything else as it was, so the previous state stays usable.
      return { ...state, busy: null, uploadPreview: null, status: action.message, statusIsError: true };

    case 'stepBy': {
      if (state.busy || state.steps.length === 0) return state;
      const i = clamp(state.stepIndex + action.delta, 0, state.steps.length - 1);
      // Only to a step whose image has arrived.
      return i === state.stepIndex || !state.steps[i].ready ? state : { ...state, stepIndex: i };
    }

    case 'goToStep':
      if (state.busy || !state.steps[action.index]?.ready) return state;
      return { ...state, stepIndex: action.index, shadowOn: true };

    case 'toggleShadow':
      if (state.busy || !currentReference(state)) return state;
      return { ...state, shadowOn: !state.shadowOn };

    case 'startOver':
      if (state.busy) return state;
      return {
        ...state,
        strokes: [],
        redo: [],
        phase: 'sketch',
        sketchPng: null,
        generation: null,
        fromPhoto: false,
        steps: [],
        stepIndex: 0,
        stepsStatus: null,
        shadowOn: false,
        ...info('Started over. Sketch a new portrait idea.'),
      };

    case 'setMode':
      if (state.busy) return state;
      return { ...reducer(state, { type: 'startOver' }), mode: action.mode, ...info(API_DESCRIPTION[action.mode]) };

    case 'setStatus':
      return { ...state, status: action.message, statusIsError: !!action.isError };
  }
}

/* ---------------- Selectors ---------------- */

export interface Reference {
  kind: 'generation' | 'step';
  name: string;
  imagePath: string;
  shadowPath: string;
}

/** The current step once its image is ready, otherwise the generated image, otherwise nothing (SPEC §8). */
export function currentReference(state: AppState): Reference | null {
  const step = state.steps[state.stepIndex];
  if (step?.ready) {
    return { kind: 'step', name: step.name, imagePath: step.imagePath, shadowPath: step.shadowPath ?? step.imagePath };
  }
  if (state.generation) {
    const p = state.generation.imagePath;
    return { kind: 'generation', name: 'Generated portrait', imagePath: p, shadowPath: p };
  }
  return null;
}

export const hasInk = (state: AppState) => hasPencilInk(state.strokes);

/**
 * A proposal from a sketch needs the sketch; a proposal from a photo is changed by text only, so it needs some text.
 * After the proposal is accepted (steps exist), only Start over leads to a new proposal.
 */
export function canGenerate(state: AppState): boolean {
  if (state.busy || state.steps.length > 0) return false;
  if (state.fromPhoto) return Object.values(state.attributes).some((v) => v.trim());
  return hasInk(state);
}
