/**
 * Portrait attribute fields (SPEC §6.3).
 * Add, remove or reorder fields here only; the form and the request payload follow this list.
 */
export interface AttributeField {
  key: string;
  label: string;
  placeholder: string;
  multiline?: boolean;
}

export const ATTRIBUTE_FIELDS: readonly AttributeField[] = [
  { key: 'face_shape', label: 'Face shape', placeholder: 'oval, soft jaw' },
  { key: 'eyes', label: 'Eyes', placeholder: 'large, almond' },
  { key: 'eyebrows', label: 'Eyebrows', placeholder: 'thick, straight' },
  { key: 'nose', label: 'Nose', placeholder: 'small, rounded tip' },
  { key: 'mouth', label: 'Mouth', placeholder: 'slight smile' },
  { key: 'ears', label: 'Ears', placeholder: 'half hidden by hair' },
  { key: 'hair', label: 'Hair', placeholder: 'short bob, side part' },
  { key: 'cheekbones', label: 'Cheekbones', placeholder: 'high, soft' },
  {
    key: 'other',
    label: 'Other',
    placeholder: 'age, gender, expression, glasses…',
    multiline: true,
  },
];

export function emptyAttributes(): Record<string, string> {
  return Object.fromEntries(ATTRIBUTE_FIELDS.map((f) => [f.key, '']));
}

/** Every configured key is present; values are trimmed; empty fields are sent as "". */
export function normalizeAttributes(values: Record<string, string>): Record<string, string> {
  return Object.fromEntries(ATTRIBUTE_FIELDS.map((f) => [f.key, (values[f.key] ?? '').trim()]));
}
