import { useId } from 'react';
import type { ResultCardContent } from '../../run/headlineCards';

/** One result card: a label, a big value and a line under it. A null value shows as a dash. */
export function ResultCard({ label, value, sub }: ResultCardContent) {
  const labelId = useId();
  return (
    <section className="result-card" aria-labelledby={labelId}>
      <p className="result-label" id={labelId}>
        {label}
      </p>
      {value === null ? (
        <p className="result-value muted">
          <span aria-hidden="true">–</span>
          <span className="visually-hidden">not known</span>
        </p>
      ) : (
        <p className="result-value">{value}</p>
      )}
      <p className="result-sub">{sub}</p>
    </section>
  );
}
