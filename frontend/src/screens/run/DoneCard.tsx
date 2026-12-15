import type { RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { Card } from '../../components/Card';
import { formatCost, formatDuration } from '../../format/format';
import { runCost } from '../../run/runFacts';

/** The run is done: its review, and its replay. */
export function DoneCard({ run }: { run: RunStatus }) {
  const seconds = run.finished ? (Date.parse(run.finished) - Date.parse(run.started)) / 1000 : null;
  const cost = runCost(run);
  const facts = [
    `Done in ${formatDuration(seconds)}`,
    ...(cost === null ? [] : [formatCost(cost)]),
  ];
  return (
    <Card
      title="The review is ready"
      aside={<span className="muted num">{facts.join(' · ')}</span>}
    >
      <div className="row mt-4">
        <ButtonLink variant="primary" to={paths.results(run.id)}>
          Read the review
        </ButtonLink>
        <ButtonLink to={paths.replay(run.id)}>Replay the run</ButtonLink>
      </div>
    </Card>
  );
}
