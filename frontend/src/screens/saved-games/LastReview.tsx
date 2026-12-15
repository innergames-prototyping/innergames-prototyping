import { useId } from 'react';
import type { ResultCardContent } from '../results/headlineCards';
import { players, type Review } from './reviews';

/** The two main figures of the chosen game's last review, as the accent blocks of the design. */
export function LastReview({ review }: { review: Review | undefined }) {
  const titleId = useId();
  return (
    <section className="card" aria-labelledby={titleId}>
      <h2 className="card-title" id={titleId}>
        Last review
      </h2>
      <LastReviewFigures review={review} />
    </section>
  );
}

function LastReviewFigures({ review }: { review: Review | undefined }) {
  if (review === undefined) return <p className="muted mt-3">No run of this game is done yet.</p>;
  if (review === 'loading') return <p className="muted mt-3">Loading the review</p>;
  if (review === null) return <p className="muted mt-3">No figures to show</p>;
  const typical = { ...review.typical, sub: `at ${players(review.playerCount)}, play time only` };
  return (
    <>
      <Figure card={typical} className="mt-5" />
      <Figure card={review.endsInTime} className="mt-6" />
    </>
  );
}

function Figure({ card, className }: { card: ResultCardContent; className: string }) {
  return (
    <div className={`accent ${className}`}>
      <p className="result-label">{card.label}</p>
      <p className="result-value">{card.value ?? '–'}</p>
      <p className="result-sub">{card.sub}</p>
    </div>
  );
}
