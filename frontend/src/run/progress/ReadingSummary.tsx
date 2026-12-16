import type { ActivityFeed, Kind, RunStatus } from '../../api/types';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { formatCost, formatDate, formatTime, minutesBetween } from '../../format/format';
import { sumKnown } from '../runFacts';
import { Chapter } from './Chapter';
import { hasOnlyTheList, ListedKinds, piecesWords } from './ListedKinds';
import { Piece } from './Piece';
import { RoundChapters } from './RoundChapters';

type ReadingSummaryProps = { run: RunStatus; activity: ActivityFeed };

/** The reading once it is over: what it delivered, with its rounds folded away. */
export function ReadingSummary({ run, activity }: ReadingSummaryProps) {
  const { kinds } = activity;
  if (run.source_run) {
    return (
      <Chapter badge="✓" isDone title="Read the files" time={formatTime(run.started)}>
        <p className="mt-3">
          Uses the reading of the run of {formatDate(activity.moment.started)}: the same files were
          read then.
        </p>
        {kinds.length > 0 && <KindGrid kinds={kinds} />}
        {hasOnlyTheList(activity) && <ListedKinds runId={run.source_run} shouldShowWords={false} />}
        <div className="row mt-3">
          <ButtonLink to={paths.run(run.source_run)} isSmall>
            Open that run
          </ButtonLink>
        </div>
      </Chapter>
    );
  }
  return (
    <Chapter badge="✓" isDone title="Read the files" time={readingTime(activity)}>
      {hasOnlyTheList(activity) ? (
        <ListedKinds runId={run.id} shouldShowWords />
      ) : (
        <p className="mt-3">{deliveredWords(kinds)}</p>
      )}
      {kinds.length > 0 && <KindGrid kinds={kinds} />}
      {activity.rounds.some((round) => round.started !== null) && (
        <details className="log-more">
          <summary>Show the {activity.rounds.length} rounds</summary>
          <div className="stack mt-3">
            <RoundChapters activity={activity} isLive={false} />
          </div>
        </details>
      )}
    </Chapter>
  );
}

function KindGrid({ kinds }: { kinds: Kind[] }) {
  return (
    <div className="pieces mt-3">
      {kinds.map((kind) => (
        <Piece
          key={kind.id}
          image={kind.image}
          caption={kind.name}
          count={kind.copies || kind.in_rules}
        />
      ))}
    </div>
  );
}

/** `218 pieces in 8 kinds, and the rules text`. A kind no file prints counts as the rules say. */
function deliveredWords(kinds: Kind[]): string {
  const pieces = kinds.reduce((sum, kind) => sum + (kind.copies || kind.in_rules || 0), 0);
  return piecesWords(pieces, kinds.length);
}

/** `14:01 – 14:19 · 18 min · $2.31` */
function readingTime(activity: ActivityFeed): string {
  const begun = activity.rounds.filter((round) => round.started !== null);
  const from = begun[0]?.started ?? activity.moment.started;
  const to = begun.findLast((round) => round.ended !== null)?.ended ?? activity.moment.shown;
  const cost = sumKnown(activity.cost.readers_usd, activity.cost.session_usd);
  const parts = [
    `${formatTime(from)} – ${formatTime(to)}`,
    `${String(minutesBetween(from, to))} min`,
    ...(cost === null ? [] : [formatCost(cost)]),
  ];
  return parts.join(' · ');
}
