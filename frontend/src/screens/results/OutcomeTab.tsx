import { useId } from 'react';
import { FactList, type Fact } from './FactList';
import { outcomeFigures, type OutcomeFigure } from './outcomeFigures';
import { formatPlayers } from './playTimeWords';
import type { ResultsProps } from './resultsProps';

/** The Outcome tab: how games end, ties, wins per seat and role. Issue #66. */
export function OutcomeTab({ headline, playerCount }: ResultsProps) {
  const titleId = useId();
  const outcome = outcomeFigures(headline, playerCount);
  if (outcome === null) {
    return (
      <section className="card" aria-labelledby={titleId}>
        <h2 className="card-title" id={titleId}>
          How the game ends
        </h2>
        <p className="muted mt-2">The result has no outcome for {formatPlayers(playerCount)}.</p>
      </section>
    );
  }
  return (
    <>
      <section className="card" aria-labelledby={titleId}>
        <div className="card-head">
          <h2 className="card-title" id={titleId}>
            How the game ends
          </h2>
          <span className="small muted">{outcome.mode}</span>
        </div>
        <div className="result-cards mt-3">
          {outcome.figures.map((figure) => (
            <FigureCard key={figure.label} {...figure} />
          ))}
        </div>
        <WinLines lines={outcome.winLines} hasInterval={outcome.hasInterval} />
      </section>
      <PerGame facts={outcome.perGame} />
    </>
  );
}

/** The seat and the role that win most and least, with what the brackets mean. */
function WinLines({ lines, hasInterval }: { lines: string[]; hasInterval: boolean }) {
  return (
    <>
      {lines.length > 0 && (
        <ul className="mark-list mt-4">
          {lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      <p className="small muted mt-3">
        {lines.length > 0 && 'The seat and the role that win most and least. '}
        {hasInterval && 'In brackets: the share is in this range, 95% sure.'}
      </p>
    </>
  );
}

function FigureCard({ label, value, sub }: OutcomeFigure) {
  return (
    <div className="figure-card">
      <p className="small muted">{label}</p>
      {value === null ? (
        <p className="figure-value muted">
          <span aria-hidden="true">–</span>
          <span className="visually-hidden">not known</span>
        </p>
      ) : (
        <p className="figure-value">{value}</p>
      )}
      <p className="small muted">{sub}</p>
    </div>
  );
}

function PerGame({ facts }: { facts: Fact[] }) {
  const titleId = useId();
  return (
    <section className="card" aria-labelledby={titleId}>
      <h2 className="card-title" id={titleId}>
        Per game
      </h2>
      <FactList facts={facts} />
    </section>
  );
}
