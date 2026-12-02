/** App-side (camelCase) types. Wire (snake_case) types live in mappers.ts only. */

export interface Step {
  index: number;
  name: string;
  imagePath: string;
  shadowPath?: string;
  /** False while the backend is still generating this step's image. */
  ready: boolean;
}

export interface Generation {
  generationId: string;
  imagePath: string;
}

export interface GenerateRequest {
  sessionId: string;
  /** Left out when changing a proposal made from a photo (text only). */
  sketchPng?: Blob;
  attributes: Record<string, string>;
  /** Generate again: the proposal the user wants changed, sent along with the updated sketch and text. */
  previousGenerationId?: string;
}

export interface UploadRequest {
  sessionId: string;
  portrait: Blob;
}

export interface DecomposeRequest {
  sessionId: string;
  generationId: string;
}

/** running = steps still arriving; failed = stopped early, `message` says why (ready steps are kept). */
export type StepsStatus = 'running' | 'done' | 'failed';

export interface DecomposeResponse {
  generationId: string;
  status: StepsStatus;
  message: string;
  steps: Step[];
}

export interface TutorApi {
  generate(req: GenerateRequest): Promise<Generation>;
  /** Turn a photo of a real person into a proposal (no sketch or attributes needed); change it with generate(), text only. */
  upload(req: UploadRequest): Promise<Generation>;
  /** Start generating the steps (or retry after a failure); returns at once with their status. */
  decompose(req: DecomposeRequest): Promise<DecomposeResponse>;
  /** Which steps are ready so far; polled while the status is 'running'. */
  decomposeStatus(req: DecomposeRequest): Promise<DecomposeResponse>;
}
