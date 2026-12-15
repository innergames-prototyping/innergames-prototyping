import type { ActivityFeed, Round } from '../../api/types';
import { Card } from '../../components/Card';
import { Chip } from '../../components/Chip';
import { formatCost, formatMinutes, formatTime } from '../../format/format';
import { currentRound, roundHeading } from '../../run/progress/logbook';
import { ProgressBar } from './ProgressBar';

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
      {activity ? <TimeLeft activity={activity} /> : <ProgressBar label="Reading your files" />}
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
        <ProgressBar label="Reading your files" />
      ) : (
        <ProgressBar label="Reading your files" percent={Math.round(share * 100)} />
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
    `${formatMinutes(Math.max(1, moment.elapsed_s / 60))} so far`,
    cost.readers_usd === null ? '' : `${formatCost(cost.readers_usd)} for the readers so far`,
    read.length > 0 ? `${read.join(' and ')} read` : '',
  ]
    .filter(Boolean)
    .join(' · ');
}
