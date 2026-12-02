/**
 * Demo backend: no requests, it answers with the already generated images in
 * ../backend/assets/demo (step_1.png … step_9.png, from a real run). step_9.png, the finished
 * portrait, stands in for the generated proposal, also for an uploaded photo. Like the real backend, the steps
 * become ready one by one (one every STEP_DELAY_MS), and a retry continues after the ready ones.
 */
import { MOCK_FAIL } from '../config/env';
import type { DecomposeResponse, Step, TutorApi } from './types';

const GENERATE_DELAY_MS = 1200;
const STEP_DELAY_MS = 1500;
/** With ?mockFail=decompose, the first attempt stops with an error after this many steps. */
const FAIL_AFTER_STEPS = 3;

/** Same titles as backend/services/prompts.py INSTRUCTION_STEPS. */
const STEP_NAMES = [
  'Construct the Head and Establish Proportions',
  'Draw the eyes',
  'Draw the Eyebrows',
  'Draw the nose',
  'Draw the mouth',
  'Draw the ears',
  'Draw the hair',
  'Draw the Neck and Shoulders',
  'Remove Construction Lines and Finish',
];

// Bundled by Vite; vite.config.ts allows the dev server to read this folder.
const STEP_URLS = import.meta.glob<string>('../../../backend/assets/demo/step_*.png', {
  eager: true,
  query: '?url',
  import: 'default',
});

const STEPS: Step[] = STEP_NAMES.map((name, i) => ({
  index: i + 1,
  name,
  imagePath: STEP_URLS[`../../../backend/assets/demo/step_${i + 1}.png`],
  ready: true,
}));

const delay = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export function createMockApi(): TutorApi {
  let count = 0;
  const nextId = () => `gen_${String(++count).padStart(3, '0')}`;
  /** generation id -> when its step 1 would have started (performance.now()); a retry moves it to continue */
  const started = new Map<string, number>();
  /** generations whose first attempt already failed (?mockFail=decompose fails only once) */
  const failedOnce = new Set<string>();

  function status(generationId: string): DecomposeResponse {
    const startedAt = started.get(generationId);
    if (startedAt === undefined) throw new Error(`no steps for ${generationId}, accept it first`);
    const fails = MOCK_FAIL.has('decompose') && !failedOnce.has(generationId);
    const max = fails ? FAIL_AFTER_STEPS : STEPS.length;
    const readyCount = Math.min(Math.floor((performance.now() - startedAt) / STEP_DELAY_MS), max);
    const finished = readyCount === max;
    return {
      generationId,
      status: !finished ? 'running' : fails ? 'failed' : 'done',
      message: finished && fails ? 'demo failure (?mockFail=decompose)' : '',
      steps: STEPS.map((s, i) => ({ ...s, ready: i < readyCount })),
    };
  }

  return {
    async generate({ sketchPng, attributes, previousGenerationId }) {
      console.info('[demo] generate', { sketchBytes: sketchPng?.size, attributes, previousGenerationId });
      await delay(GENERATE_DELAY_MS);
      if (MOCK_FAIL.has('generate')) throw new Error('demo failure (?mockFail=generate)');
      return { generationId: nextId(), imagePath: STEPS[STEPS.length - 1].imagePath };
    },

    async upload({ portrait }) {
      console.info('[demo] upload', { portraitBytes: portrait.size });
      await delay(GENERATE_DELAY_MS);
      if (MOCK_FAIL.has('upload')) throw new Error('demo failure (?mockFail=upload)');
      return { generationId: nextId(), imagePath: STEPS[STEPS.length - 1].imagePath };
    },

    async decompose({ generationId }) {
      console.info('[demo] decompose', { generationId });
      // Like the backend: a running or finished job is kept, a failed one continues after its ready steps.
      if (!started.has(generationId)) {
        started.set(generationId, performance.now());
      } else if (status(generationId).status === 'failed') {
        failedOnce.add(generationId);
        started.set(generationId, performance.now() - FAIL_AFTER_STEPS * STEP_DELAY_MS);
      }
      return status(generationId);
    },

    async decomposeStatus({ generationId }) {
      return status(generationId);
    },
  };
}
