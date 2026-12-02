import { useRef } from 'react';
import { canGenerate, currentReference } from '../state/reducer';
import { useTutor } from '../state/TutorContext';

export function ActionsCard() {
  const { state, dispatch, actions } = useTutor();
  const busy = state.busy !== null;
  const hasRef = currentReference(state) !== null;
  const accepted = state.steps.length > 0;
  const retry = state.stepsStatus === 'failed';
  const fileInput = useRef<HTMLInputElement>(null);

  return (
    <div className="card actions">
      <button type="button" className="primary full" disabled={!canGenerate(state)} onClick={() => void actions.generate()}>
        {state.generation ? 'Generate again' : 'Generate'}
      </button>
      <button type="button" className="full" disabled={busy || accepted} onClick={() => fileInput.current?.click()}>
        Upload a photo instead
      </button>
      <input
        ref={fileInput}
        type="file"
        accept="image/*"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = ''; // so picking the same file again still fires onChange
          if (file) void actions.upload(file);
        }}
      />
      <button
        type="button"
        className="full"
        disabled={busy || !state.generation || (accepted && !retry)}
        onClick={() => void actions.decompose()}
      >
        {retry ? 'Retry steps' : 'Accept proposal'}
      </button>
      <button
        type="button"
        className="toggle full"
        aria-pressed={state.shadowOn && hasRef}
        disabled={busy || !hasRef}
        onClick={() => dispatch({ type: 'toggleShadow' })}
      >
        Show Shadow
      </button>
    </div>
  );
}
