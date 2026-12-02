import { useState } from 'react';
import { resolveFileUrl } from '../api';
import { DrawingCanvas } from '../canvas/DrawingCanvas';
import { SHADOW_OPACITY } from '../config/tools';
import { currentReference, hasInk } from '../state/reducer';
import { useTutor } from '../state/TutorContext';
import { Sheet } from './Sheet';

/**
 * Left sheet, bottom to top: white paper (CSS) → shadow overlay → stroke canvas.
 * The overlay is a plain <img>, so it is never erased, undone or exported.
 */
export function LeftSheet() {
  const { state } = useTutor();
  const ref = currentReference(state);
  const shadowUrl = ref ? resolveFileUrl(ref.shadowPath) : null;
  const [brokenUrl, setBrokenUrl] = useState<string | null>(null);
  const showShadow = state.shadowOn && !!shadowUrl && brokenUrl !== shadowUrl;

  const chip =
    state.phase === 'sketch' ? (
      <>
        <b>Sketch</b> · draw your portrait idea
      </>
    ) : state.steps.length ? (
      <>
        <b>Drawing</b> · following step {state.stepIndex + 1}
      </>
    ) : (
      <b>Drawing</b>
    );

  return (
    <Sheet label="Drawing sheet" chip={chip}>
      {shadowUrl && (
        <img
          className="shadow-img"
          src={shadowUrl}
          alt=""
          draggable={false}
          style={{ opacity: showShadow ? SHADOW_OPACITY : 0 }}
          onError={() => setBrokenUrl(shadowUrl)}
          onLoad={() => setBrokenUrl((b) => (b === shadowUrl ? null : b))}
        />
      )}
      <DrawingCanvas />
      {state.phase === 'sketch' && !hasInk(state) && (
        <div className="hint">Sketch the face you imagine, then press Generate</div>
      )}
    </Sheet>
  );
}
