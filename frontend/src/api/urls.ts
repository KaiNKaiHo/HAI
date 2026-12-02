import { API_BASE_URL } from '../config/env';

/** URLs the browser can load as they are: http(s)://, data:, blob:, and the demo's bundled /… or ./… assets. */
const LOADABLE = /^(https?:|data:|blob:|\/|\.\/)/i;

/**
 * Turn an image path into a URL the browser can load (SPEC §7.1).
 * - Loadable URLs (see LOADABLE) are used as they are.
 * - Relative backend paths (sessions/…) become {BASE}/files/{path}
 * Change this one function if the backend serves files differently.
 */
export function resolveFileUrl(path: string): string {
  if (LOADABLE.test(path)) return path;
  const encoded = path.split('/').map(encodeURIComponent).join('/');
  return `${API_BASE_URL}/files/${encoded}`;
}
