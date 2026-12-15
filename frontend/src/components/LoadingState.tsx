type LoadingStateProps = {
  /** What is loading, for screen readers: "Loading the review". */
  label?: string;
};

/** A card with grey bars while something loads, as on "Results, loading". */
export function LoadingState({ label = 'Loading' }: LoadingStateProps) {
  return (
    <section className="card" role="status" aria-label={label} aria-busy="true">
      <div className="skeleton" style={{ width: '30%' }} />
      <div className="progress is-unknown mt-6">
        <span />
      </div>
      <div className="skeleton mt-6" style={{ width: '70%' }} />
    </section>
  );
}
