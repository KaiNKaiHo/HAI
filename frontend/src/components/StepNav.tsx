import { resolveFileUrl } from '../api';
import { useTutor } from '../state/TutorContext';

/**
 * Rightmost column: one thumbnail per step. Click any ready step to open it on the reference
 * sheet and as the shadow on the drawing sheet; the drawing is untouched.
 * While the steps are generated, the steps that are not ready yet are shown as placeholders.
 */
export function StepNav() {
  const { state, dispatch } = useTutor();
  const { steps, stepIndex, busy } = state;
  const n = steps.length;
  const readyCount = steps.filter((s) => s.ready).length;

  return (
    <nav className="steps" aria-label="Steps">
      <div className="steps-head">
        <b>Steps</b>
        <span aria-live="polite">{n ? `${readyCount} / ${n} ready` : ''}</span>
      </div>
      {n === 0 && <div className="steps-empty">Accept a proposal to get the steps.</div>}
      <ol className="steps-list">
        {steps.map((s, i) => (
          <li key={s.index}>
            <button
              type="button"
              className={`step-thumb${s.ready ? '' : state.stepsStatus === 'running' ? ' pending' : ''}`}
              aria-current={i === stepIndex ? 'step' : undefined}
              title={`Step ${i + 1}: ${s.name}${s.ready ? '' : ' (not ready)'}`}
              disabled={busy !== null || !s.ready}
              onClick={() => dispatch({ type: 'goToStep', index: i })}
            >
              {s.ready && <img src={resolveFileUrl(s.imagePath)} alt="" draggable={false} />}
              <span className="step-num">{i + 1}</span>
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
