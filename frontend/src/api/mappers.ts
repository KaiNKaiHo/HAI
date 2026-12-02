/**
 * snake_case wire format <-> camelCase app types (SPEC §7.1).
 * This is the only place that knows the backend's field names.
 */
import type { DecomposeResponse, Generation, Step, StepsStatus } from './types';

type Json = Record<string, unknown>;

const isObject = (v: unknown): v is Json => typeof v === 'object' && v !== null && !Array.isArray(v);
const nonEmptyString = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';

/** `{ "generation_id": "gen_001", "image_path": "sessions/<sid>/generations/gen_001.png" }` */
export function parseGenerateResponse(json: unknown): Generation {
  if (!isObject(json) || !nonEmptyString(json.generation_id) || !nonEmptyString(json.image_path)) {
    throw new Error('Unexpected /generate response (needs generation_id and image_path).');
  }
  return { generationId: json.generation_id, imagePath: json.image_path };
}

const STEPS_STATUSES: readonly StepsStatus[] = ['running', 'done', 'failed'];

/**
 * `{ "generation_id": "gen_001", "status": "running", "message": "",
 *    "steps": [{ "index": 1, "name": "...", "image_path": "...", "ready": true, "shadow_path"?: "..." }] }`
 * Any number of steps (at least one). Steps are ordered by `index`.
 * Without `status` the steps are taken as done; without `ready` a step is taken as ready.
 */
export function parseDecomposeResponse(json: unknown): DecomposeResponse {
  if (!isObject(json) || !Array.isArray(json.steps)) {
    throw new Error('Unexpected /decompose response (missing "steps").');
  }
  const steps: Step[] = json.steps.map((raw: unknown, i: number) => {
    if (!isObject(raw) || !nonEmptyString(raw.image_path)) {
      throw new Error(`Step ${i + 1} in the /decompose response has no image_path.`);
    }
    const index = typeof raw.index === 'number' && Number.isFinite(raw.index) ? raw.index : i + 1;
    const step: Step = {
      index,
      name: nonEmptyString(raw.name) ? raw.name.trim() : `Step ${index}`,
      imagePath: raw.image_path,
      ready: raw.ready !== false,
    };
    if (nonEmptyString(raw.shadow_path)) step.shadowPath = raw.shadow_path;
    return step;
  });
  if (steps.length === 0) throw new Error('The backend returned no steps.');
  steps.sort((a, b) => a.index - b.index); // stable sort

  return {
    generationId: nonEmptyString(json.generation_id) ? json.generation_id : '',
    status: STEPS_STATUSES.find((s) => s === json.status) ?? 'done',
    message: typeof json.message === 'string' ? json.message : '',
    steps,
  };
}
