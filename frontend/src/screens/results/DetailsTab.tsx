import { useId } from 'react';
import { asSentence, behindThisResult, whatWasTested, type Untested } from './detailsFacts';
import { FactList } from './FactList';
import type { ResultsProps } from './resultsProps';

/** The Details tab: how the result was made, and what was tested and what was not. Issue #66. */
export function DetailsTab({ run, headline, playerCount }: ResultsProps) {
  const behindId = useId();
  const testedId = useId();
  return (
    <>
      <section className="card" aria-labelledby={behindId}>
        <h2 className="card-title" id={behindId}>
          Behind this result
        </h2>
        <FactList facts={behindThisResult(headline, run, playerCount)} />
      </section>
      <section className="card" aria-labelledby={testedId}>
        <h2 className="card-title" id={testedId}>
          What was tested
        </h2>
        <FactList facts={whatWasTested(headline)} />
        <h3 className="strong mt-4">Not tested</h3>
        <UntestedList items={headline.untested} />
      </section>
    </>
  );
}

function UntestedList({ items }: { items: Untested[] }) {
  if (items.length === 0) {
    return <p className="muted mt-2">The analysis lists nothing it left untested.</p>;
  }
  return (
    <ul className="mark-list mt-2">
      {items.map(({ item, reason }) => (
        <li key={item}>
          {item}
          <br />
          <span className="small muted">{asSentence(reason)}</span>
        </li>
      ))}
    </ul>
  );
}
