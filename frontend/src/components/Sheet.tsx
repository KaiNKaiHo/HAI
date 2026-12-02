import type { ReactNode } from 'react';

/** An A4 portrait "sheet of paper" with a status chip in its top-left corner. */
export function Sheet({ label, chip, children }: { label: string; chip: ReactNode; children: ReactNode }) {
  return (
    <section className="sheet" aria-label={label}>
      <div className="chip">{chip}</div>
      {children}
    </section>
  );
}
