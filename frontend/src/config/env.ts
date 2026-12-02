/** Runtime configuration from Vite env vars (see .env.example). */

/** mock = demo with the already generated images; live = real backend. Switchable in the app. */
export type ApiMode = 'mock' | 'live';

const rawMode = (import.meta.env.VITE_API_MODE ?? 'mock').trim().toLowerCase();
if (rawMode !== 'mock' && rawMode !== 'live') {
  console.warn(`Unknown VITE_API_MODE "${rawMode}", falling back to "mock".`);
}

/** The mode the app starts in. */
export const API_MODE: ApiMode = rawMode === 'live' ? 'live' : 'mock';

/** Backend base URL without a trailing slash. */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000')
  .trim()
  .replace(/\/+$/, '');

const params = new URLSearchParams(window.location.search);

/**
 * Demo mode: make requests fail on purpose to check error states,
 * e.g. ?mockFail=generate or ?mockFail=generate,decompose
 */
export const MOCK_FAIL = new Set(
  (params.get('mockFail') ?? '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean),
);
