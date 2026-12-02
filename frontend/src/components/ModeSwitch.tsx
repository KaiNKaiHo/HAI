import type { ApiMode } from '../config/env';
import { useTutor } from '../state/TutorContext';

const MODES: { id: ApiMode; label: string; title: string }[] = [
  { id: 'mock', label: 'Demo', title: 'Already generated example images, no backend needed' },
  { id: 'live', label: 'Real test', title: 'The whole app from scratch, with the backend' },
];

/** Small Demo / Real test switch at the top of the panel. */
export function ModeSwitch() {
  const { state, actions } = useTutor();
  return (
    <div className="row segmented mode-switch" role="group" aria-label="Mode">
      {MODES.map((m) => (
        <button
          key={m.id}
          type="button"
          className="toggle grow"
          title={m.title}
          aria-pressed={state.mode === m.id}
          disabled={state.busy !== null}
          onClick={() => actions.setMode(m.id)}
        >
          {m.label}
        </button>
      ))}
    </div>
  );
}
