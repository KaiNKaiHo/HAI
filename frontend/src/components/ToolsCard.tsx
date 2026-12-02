import { DARKNESS_PERCENT, TOOL_SIZES } from '../config/tools';
import type { Tool } from '../canvas/strokes';
import { useTutor } from '../state/TutorContext';

const TOOLS: { id: Tool; label: string }[] = [
  { id: 'pencil', label: 'Pencil' },
  { id: 'eraser', label: 'Eraser' },
];

export function ToolsCard() {
  const { state, dispatch } = useTutor();
  const { tool, size, darkness, busy } = state;
  const range = TOOL_SIZES[tool];
  const darknessDisabled = tool === 'eraser';
  const darkPct = Math.round(darkness * 100);

  return (
    <div className="card">
      <h3>Tools</h3>
      <div className="row segmented" role="group" aria-label="Tool">
        {TOOLS.map((t) => (
          <button
            key={t.id}
            type="button"
            className="toggle grow"
            aria-pressed={tool === t.id}
            onClick={() => dispatch({ type: 'setTool', tool: t.id })}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="row">
        <label className="slider full">
          <span>Size</span>
          <input
            type="range"
            min={range.min}
            max={range.max}
            value={size[tool]}
            onChange={(e) => dispatch({ type: 'setSize', tool, size: Number(e.target.value) })}
          />
          <output>{size[tool]}</output>
        </label>
      </div>

      <div className="row">
        <label className={`slider full${darknessDisabled ? ' disabled' : ''}`} title={darknessDisabled ? 'Darkness applies to the pencil only' : undefined}>
          <span>Darkness</span>
          <input
            type="range"
            min={DARKNESS_PERCENT.min}
            max={DARKNESS_PERCENT.max}
            value={darkPct}
            disabled={darknessDisabled}
            onChange={(e) => dispatch({ type: 'setDarkness', darkness: Number(e.target.value) / 100 })}
          />
          <output>{darkPct}%</output>
        </label>
      </div>

      <div className="row">
        <button
          type="button"
          className="grow"
          title="Undo (Ctrl+Z)"
          disabled={busy !== null || state.strokes.length === 0}
          onClick={() => dispatch({ type: 'undo' })}
        >
          ↶ Undo
        </button>
        <button
          type="button"
          className="grow"
          title="Redo (Ctrl+Y)"
          disabled={busy !== null || state.redo.length === 0}
          onClick={() => dispatch({ type: 'redo' })}
        >
          ↷ Redo
        </button>
      </div>
    </div>
  );
}
