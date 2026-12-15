import { Card } from '../../components/Card';
import type { Doubt } from './readingLinks';
import { Thumb } from './Thumb';

/** Doubts shown before "and N more". */
const DOUBTS_SHOWN = 6;

/** What the readers were unsure of, so the designer checks that first. */
export function LookFirstCard({ doubts }: { doubts: Doubt[] }) {
  const hidden = doubts.length - DOUBTS_SHOWN;
  return (
    <Card title="Look at these first">
      <ul className="list">
        {doubts.slice(0, DOUBTS_SHOWN).map((doubt) => (
          <li key={doubt.key} className="row nowrap">
            <Thumb image={doubt.image} />
            <span className="grow">
              <span className="strong">{doubt.name}</span>
              <br />
              <span className="small muted">{doubt.line}</span>
            </span>
          </li>
        ))}
      </ul>
      {hidden > 0 && <p className="small muted mt-2">and {hidden} more</p>}
    </Card>
  );
}
