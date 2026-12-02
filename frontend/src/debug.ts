/**
 * Hidden helpers for later (SPEC §11: "optionally add a hidden export PNG helper").
 * In the browser console:
 *   tutor.exportDrawing()  → downloads the learner's current drawing as PNG (white background)
 *   tutor.exportSketch()   → downloads the saved sketch that was sent to /generate
 *   tutor.sessionId        → the session id sent with every request
 */
import { SESSION_ID } from './api';
import { exportStrokesPng } from './canvas/strokes';
import type { AppState } from './state/reducer';

function download(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function installDebugHelpers(getState: () => AppState): () => void {
  const helpers = {
    sessionId: SESSION_ID,
    state: getState,
    async exportDrawing() {
      download(await exportStrokesPng(getState().strokes), 'drawing.png');
    },
    exportSketch() {
      const sketch = getState().sketchPng;
      if (sketch) download(sketch, 'sketch.png');
      else console.info('No sketch saved yet.');
    },
  };
  (window as unknown as { tutor?: typeof helpers }).tutor = helpers;
  return () => {
    delete (window as unknown as { tutor?: typeof helpers }).tutor;
  };
}
