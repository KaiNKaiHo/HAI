import { parseDecomposeResponse, parseGenerateResponse } from './mappers';
import type { TutorApi } from './types';

/** Pull a readable message out of an error response (FastAPI uses {"detail": ...}, our backend {"message": ...}). */
async function errorDetail(res: Response): Promise<string> {
  let text = '';
  try {
    text = await res.text();
  } catch {
    return '';
  }
  try {
    const json = JSON.parse(text) as { detail?: unknown; message?: unknown };
    if (typeof json.message === 'string') return json.message;
    if (typeof json.detail === 'string') return json.detail;
    if (json.detail !== undefined) return JSON.stringify(json.detail).slice(0, 200);
  } catch {
    /* not JSON */
  }
  return text.slice(0, 200);
}

export function createLiveApi(baseUrl: string): TutorApi {
  /** POST unless `init.method` says otherwise. */
  async function request(path: string, init: RequestInit): Promise<unknown> {
    let res: Response;
    try {
      res = await fetch(`${baseUrl}${path}`, { method: 'POST', ...init });
    } catch {
      throw new Error(`cannot reach the backend at ${baseUrl}`);
    }
    if (!res.ok) {
      const detail = await errorDetail(res);
      throw new Error(`HTTP ${res.status}${detail ? ` · ${detail}` : ''}`);
    }
    try {
      return await res.json();
    } catch {
      throw new Error(`the backend did not return JSON for ${path}`);
    }
  }

  return {
    /** POST {BASE}/generate, multipart/form-data: session_id, sketch? (PNG), attributes (JSON string), previous_generation_id? */
    async generate({ sessionId, sketchPng, attributes, previousGenerationId }) {
      const form = new FormData();
      form.append('session_id', sessionId);
      if (sketchPng) form.append('sketch', sketchPng, 'sketch.png');
      form.append('attributes', JSON.stringify(attributes));
      if (previousGenerationId) form.append('previous_generation_id', previousGenerationId);
      return parseGenerateResponse(await request('/generate', { body: form }));
    },

    /** POST {BASE}/upload, multipart/form-data: session_id, portrait (a photo); answers with the proposal made from it. */
    async upload({ sessionId, portrait }) {
      const form = new FormData();
      form.append('session_id', sessionId);
      form.append('portrait', portrait);
      return parseGenerateResponse(await request('/upload', { body: form }));
    },

    /** POST {BASE}/decompose, JSON: { session_id, generation_id }. */
    async decompose({ sessionId, generationId }) {
      const json = await request('/decompose', {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, generation_id: generationId }),
      });
      const res = parseDecomposeResponse(json);
      return { ...res, generationId: res.generationId || generationId };
    },

    /** GET {BASE}/decompose/{session_id}/{generation_id}: same response as /decompose. */
    async decomposeStatus({ sessionId, generationId }) {
      const path = `/decompose/${encodeURIComponent(sessionId)}/${encodeURIComponent(generationId)}`;
      const res = parseDecomposeResponse(await request(path, { method: 'GET' }));
      return { ...res, generationId: res.generationId || generationId };
    },
  };
}
