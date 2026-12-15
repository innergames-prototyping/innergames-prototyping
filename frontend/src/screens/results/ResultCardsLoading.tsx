const CARD_COUNT = 3;

/** The three result cards as grey bars while the headline loads, as on "Results, loading". */
export function ResultCardsLoading() {
  return (
    <div className="result-cards" aria-hidden="true">
      {Array.from({ length: CARD_COUNT }, (_, index) => (
        <div className="result-card" key={index}>
          <div className="skeleton" style={{ width: '60%' }} />
          <div className="skeleton skeleton-value" style={{ width: '45%' }} />
          <div className="skeleton mt-3" style={{ width: '80%' }} />
        </div>
      ))}
    </div>
  );
}
