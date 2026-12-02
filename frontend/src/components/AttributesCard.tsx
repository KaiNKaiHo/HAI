import { ATTRIBUTE_FIELDS } from '../config/attributes';
import { useTutor } from '../state/TutorContext';

/** Fixed portrait fields, each free text (SPEC §6.3). Edit config/attributes.ts to change them. */
export function AttributesCard() {
  const { state, dispatch } = useTutor();

  return (
    <div className="card">
      <h3>Portrait attributes (optional)</h3>
      <div className="attrs">
        {ATTRIBUTE_FIELDS.map((f) => {
          const id = `attr_${f.key}`;
          const common = {
            id,
            value: state.attributes[f.key] ?? '',
            placeholder: `e.g. ${f.placeholder}`,
            spellCheck: false,
            onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
              dispatch({ type: 'setAttribute', key: f.key, value: e.target.value }),
          };
          return (
            <div key={f.key} className="attr-row">
              <label htmlFor={id}>{f.label}</label>
              {f.multiline ? <textarea rows={2} {...common} /> : <input type="text" autoComplete="off" {...common} />}
            </div>
          );
        })}
      </div>
    </div>
  );
}
