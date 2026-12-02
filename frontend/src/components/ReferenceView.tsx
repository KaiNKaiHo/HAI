import { useState } from 'react';
import { resolveFileUrl } from '../api';
import { currentReference } from '../state/reducer';
import { useTutor } from '../state/TutorContext';
import { Sheet } from './Sheet';

const LOADING_TEXT = {
  generate: 'Generating portrait…',
  upload: 'Turning your photo into a drawing…',
  decompose: 'Starting to generate the steps…',
} as const;

/** Right sheet: the generated portrait, or the current step's image, shown as received (SPEC §6.5).
 *  While an upload runs, the chosen photo is shown under the loading message. */
export function ReferenceView() {
  const { state } = useTutor();
  const ref = currentReference(state);
  const url = state.uploadPreview ?? (ref ? resolveFileUrl(ref.imagePath) : null);
  const [brokenUrl, setBrokenUrl] = useState<string | null>(null);
  const step = state.steps[state.stepIndex];
  // The step is chosen but its image has not arrived yet (the proposal is shown meanwhile).
  const waitingText =
    step && !step.ready && state.stepsStatus === 'running' ? `Generating step ${state.stepIndex + 1}…` : null;

  const chip = state.uploadPreview ? (
    <>
      <b>Your photo</b> · turning it into a drawing
    </>
  ) : step ? (
    <>
      <b>
        Step {state.stepIndex + 1} / {state.steps.length}
      </b>{' '}
      · {step.name}
      {!step.ready && ' (not ready)'}
    </>
  ) : state.generation ? (
    <>
      <b>Reference</b> · generated portrait
    </>
  ) : (
    <b>Reference</b>
  );

  return (
    <Sheet label="Reference sheet" chip={chip}>
      {url ? (
        <>
          <img
            className="ref-img"
            src={url}
            alt={state.uploadPreview ? 'Your photo' : (ref?.name ?? '')}
            draggable={false}
            onError={() => setBrokenUrl(url)}
            onLoad={() => setBrokenUrl((b) => (b === url ? null : b))}
          />
          {brokenUrl === url && (
            <div className="empty error">
              <div>
                Could not load this image.
                <code>{url}</code>
              </div>
            </div>
          )}
        </>
      ) : (
        <div className="empty">The generated portrait and the reference for each step will appear here.</div>
      )}
      {(state.busy || waitingText) && (
        <div className={`loading${state.uploadPreview ? ' over-photo' : ''}`} role="status">
          <div>
            <div className="spinner" />
            <span>{state.busy ? LOADING_TEXT[state.busy] : waitingText}</span>
          </div>
        </div>
      )}
    </Sheet>
  );
}
