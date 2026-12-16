import type { RunEvent, RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { formatCost, formatTime, minutesBetween } from '../../format/format';
import { reachedAt, runCost } from '../../run/runFacts';

/** The run waits at a checkpoint: the way to it. */
export function YourTurn({ run, events }: { run: RunStatus; events: RunEvent[] }) {
  const isA = run.checkpoint === 'A';
  const since = reachedAt(events, isA ? 'A' : 'B') ?? run.started;
  const cost = runCost(run);
  const facts = [
    `Waiting since ${formatTime(since)}`,
    `ran ${String(minutesBetween(run.started, since))} min`,
    ...(cost === null ? [] : [formatCost(cost)]),
  ];
  return (
    <section className="card chapter is-current">
      <p className="eyebrow">Your turn</p>
      <h2 className="card-title mt-2">
        {isA ? 'Check the pieces and rules text' : 'Check durations and rules questions'}
      </h2>
      <p className="mt-2">
        {isA
          ? 'The files are read. The run waits for you: nothing runs in the meantime, and you can close this page.'
          : 'The game is built from the rules. Before thousands of games are simulated, check how long each action takes and answer what the rules leave open.'}
      </p>
      <div className="row mt-4">
        <ButtonLink
          variant="primary"
          to={isA ? paths.checkpointA(run.id) : paths.checkpointB(run.id)}
        >
          {isA ? 'Check the pieces' : 'Check durations and questions'}
        </ButtonLink>
        <span className="small muted num">{facts.join(' · ')}</span>
      </div>
    </section>
  );
}
