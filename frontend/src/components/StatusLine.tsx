import { useTutor } from '../state/TutorContext';

export function StatusLine() {
  const { state, actions } = useTutor();
  return (
    <>
      <div className={`status${state.statusIsError ? ' error' : ''}`} role="status" aria-live="polite">
        {state.status}
      </div>
      <div className="row center">
        <button
          type="button"
          className="linkbtn"
          disabled={state.busy !== null || state.phase === 'sketch'}
          onClick={actions.startOver}
        >
          Start over with a new sketch
        </button>
      </div>
    </>
  );
}
