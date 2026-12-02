import { API_BASE_URL, type ApiMode } from '../config/env';
import { createLiveApi } from './liveApi';
import { createMockApi } from './mockApi';
import type { TutorApi } from './types';

/** One client per mode (SPEC §7); the app picks by AppState.mode. */
export const apis: Record<ApiMode, TutorApi> = { mock: createMockApi(), live: createLiveApi(API_BASE_URL) };

export const API_DESCRIPTION: Record<ApiMode, string> = {
  mock: 'Demo · already generated images, no backend needed',
  live: `Real test · ${API_BASE_URL}`,
};

export { SESSION_ID } from './session';
export { resolveFileUrl } from './urls';
export type * from './types';
