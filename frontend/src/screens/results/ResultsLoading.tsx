import { LoadingState } from '../../components/LoadingState';
import { ResultCardsLoading } from './ResultCardsLoading';

/** The results while the headline loads, as on "Results, loading". */
export function ResultsLoading() {
  return (
    <div className="cols">
      <div className="stack">
        <ResultCardsLoading />
        <LoadingState label="Loading the review" />
      </div>
      <div className="stack">
        <section className="card" aria-hidden="true">
          <div className="skeleton" style={{ width: '50%' }} />
          <div className="skeleton mt-3" />
          <div className="skeleton mt-2" style={{ width: '85%' }} />
        </section>
      </div>
    </div>
  );
}
