import type { ActivityFeed, Round, RunEvent, RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { Card } from '../../components/Card';
import { Chip } from '../../components/Chip';
import { formatCost, formatDuration, formatTime } from '../../format/format';
import { currentRound, roundHeading } from './logbook';
import { continuedAt, minutesBetween, reachedAt, readingCost, runCost } from './runWords';

/** Where the reading is: its round, the time left, and what it has done so far. */
export function ReadingStatus({ activity }: { activity?: ActivityFeed }) {
  const round = activity && currentRound(activity.rounds);
  const aside = round && activity && (
    <span className="muted">
      Round {round.number} of {activity.rounds.length}
    </span>
  );
  return (
    <Card title={round ? roundHeading(round) : 'Reading your files'} aside={aside}>
      {activity && <RoundChips rounds={activity.rounds} />}
      {activity ? <TimeLeft activity={activity} /> : <UnknownBar label="Reading your files" />}
    </Card>
  );
}

function RoundChips({ rounds }: { rounds: Round[] }) {
  const variant = { done: 'tint', active: 'current', waiting: 'plain' } as const;
  return (
    <div className="row gap-2 mt-3">
      {rounds.map((round) => (
        <Chip key={round.number} variant={variant[round.state]}>
          {round.state === 'done' ? '✓ ' : ''}
          {round.number}. {round.name}
        </Chip>
      ))}
    </div>
  );
}

function TimeLeft({ activity }: { activity: ActivityFeed }) {
  const left = activity.time_left;
  const minutes = activity.moment.elapsed_s / 60;
  const share =
    left && !left.is_over ? minutes / (minutes + (left.low_min + left.high_min) / 2) : null;
  return (
    <>
      {share === null ? (
        <UnknownBar label="Reading your files" />
      ) : (
        <Bar label="Reading your files" percent={Math.round(share * 100)} />
      )}
      <p className="mt-3">
        {left === null && <span className="strong">No time estimate yet</span>}
        {left?.is_over && <span className="strong">Taking longer than usual</span>}
        {left && !left.is_over && (
          <>
            <span className="strong">
              About {Math.round(left.low_min)} to {Math.round(left.high_min)} min left
            </span>{' '}
            <span className="muted">
              · ready between {formatTime(left.ready_from)} and {formatTime(left.ready_to)}
            </span>
          </>
        )}
      </p>
      <p className="small muted num">{soFarWords(activity)}</p>
    </>
  );
}

/** `15 min so far · $0.94 for the readers so far · 14 of 40 designs and 9 of 23 rules blocks read` */
function soFarWords({ moment, cost, counts }: ActivityFeed): string {
  // A count that could not be read is left out: unknown is not 0.
  const read = [
    counts.designs && counts.designs_read !== null
      ? `${String(counts.designs_read)} of ${String(counts.designs)} designs`
      : '',
    counts.regions && counts.regions_read !== null
      ? `${String(counts.regions_read)} of ${String(counts.regions)} rules blocks`
      : '',
  ].filter(Boolean);
  return [
    `${String(Math.max(1, Math.round(moment.elapsed_s / 60)))} min so far`,
    cost.readers_usd === null ? '' : `${formatCost(cost.readers_usd)} for the readers so far`,
    read.length > 0 ? `${read.join(' and ')} read` : '',
  ]
    .filter(Boolean)
    .join(' · ');
}

function Bar({ label, percent }: { label: string; percent: number }) {
  return (
    <div className="progress mt-4" role="progressbar" aria-label={label} aria-valuenow={percent}>
      <span style={{ width: `${String(percent)}%` }} />
    </div>
  );
}

function UnknownBar({ label }: { label: string }) {
  return (
    <div className="progress is-unknown mt-4" role="progressbar" aria-label={label}>
      <span />
    </div>
  );
}

type AnalysisStatusProps = { run: RunStatus; events: RunEvent[]; now: number };

/** The analysis has no rounds and no time left: only how long it runs, and the cost so far. */
export function AnalysisStatus({ run, events, now }: AnalysisStatusProps) {
  const isBuilding = run.verify.includes('B') && continuedAt(events, 'B') === undefined;
  const start =
    events.find((event) => event.kind === 'phase_started' && event.phase === 'analysis')?.at ??
    run.started;
  const reading = readingCost(run);
  const minutes = `${String(minutesBetween(start, now))} min ${isBuilding ? 'building' : 'simulating'}`;
  const cost =
    reading === null || reading === 0 ? '' : ` · ${formatCost(reading)} for reading the files;`;
  const title = isBuilding ? 'Building the game from the rules' : 'Simulating the game';
  return (
    <Card title={title} aside={<span className="muted">No time estimate for this part</span>}>
      <UnknownBar label={title} />
      <p className="small muted num mt-3">
        {minutes}
        {cost || ' ·'} the cost of the simulation shows when it ends
      </p>
    </Card>
  );
}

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
