/** A progress bar. Without `percent` it shows that the share done is not known. */
export function ProgressBar({ label, percent }: { label: string; percent?: number }) {
  if (percent === undefined) {
    return (
      <div className="progress is-unknown mt-4" role="progressbar" aria-label={label}>
        <span />
      </div>
    );
  }
  return (
    <div className="progress mt-4" role="progressbar" aria-label={label} aria-valuenow={percent}>
      <span style={{ width: `${String(percent)}%` }} />
    </div>
  );
}
