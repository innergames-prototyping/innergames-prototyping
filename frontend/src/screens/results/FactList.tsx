/** A label and its value. A null value is unknown. */
export type Fact = { label: string; value: string | null };

type FactListProps = { facts: Fact[] };

/** Labels with their value at the right, as in "Per game". A null value shows as a dash. */
export function FactList({ facts }: FactListProps) {
  return (
    <dl className="kv">
      {facts.map(({ label, value }) => (
        <FactRow key={label} label={label} value={value} />
      ))}
    </dl>
  );
}

function FactRow({ label, value }: Fact) {
  return (
    <>
      <dt>{label}</dt>
      {value === null ? (
        <dd className="muted">
          <span aria-hidden="true">–</span>
          <span className="visually-hidden">not known</span>
        </dd>
      ) : (
        <dd className={/^[$\d]/.test(value) ? 'num' : undefined}>{value}</dd>
      )}
    </>
  );
}
