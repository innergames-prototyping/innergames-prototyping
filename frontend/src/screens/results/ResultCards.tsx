import { headlineCards } from '../../run/headlineCards';
import { ResultCard } from './ResultCard';
import type { ResultsProps } from './resultsProps';

/** The three result cards for the chosen player count. Issue #65. */
export function ResultCards({ headline, playerCount }: ResultsProps) {
  return (
    <div className="result-cards">
      {headlineCards(headline, playerCount).map((card) => (
        <ResultCard key={card.label} {...card} />
      ))}
    </div>
  );
}
