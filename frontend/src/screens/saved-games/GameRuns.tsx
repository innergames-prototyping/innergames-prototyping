import type { RunStatus } from '../../api/types';
import { pathForRun } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { Table } from '../../components/Table';
import { formatDateTime } from '../../format/format';
import type { Game } from './games';
import { reviewLine, type Review } from './reviews';
import { runCostWords, runResult } from './runWords';
import { RunStateChip } from './RunStateChip';

const COLUMNS = [
  { label: 'Run' },
  { label: 'State' },
  { label: 'Result' },
  { label: 'Cost', isNumber: true },
  { label: <span className="visually-hidden">Open</span> },
];

type GameRunsProps = { game: Game; reviewOf: (runId: string) => Review };

/** The runs of the chosen game, newest first, each with a link to where it stands. */
export function GameRuns({ game, reviewOf }: GameRunsProps) {
  return (
    <section className="card pull-up" aria-label={`Runs of ${game.name}`}>
      <Table columns={COLUMNS} caption={`Runs of ${game.name}`}>
        {game.runs.map((run) => (
          <tr key={run.id}>
            <td>{formatDateTime(run.started)}</td>
            <td>
              <RunStateChip run={run} />
            </td>
            <td>
              <Result run={run} review={run.state === 'done' ? reviewOf(run.id) : null} />
            </td>
            <td className="num">{runCostWords(run)}</td>
            <td className="num">
              <ButtonLink isSmall to={pathForRun(run)}>
                {run.state === 'running' ? 'Follow' : 'Open'}
              </ButtonLink>
            </td>
          </tr>
        ))}
      </Table>
    </section>
  );
}

/** A done run shows its review; a run without figures says so, never 0. */
function Result({ run, review }: { run: RunStatus; review: Review }) {
  if (run.state !== 'done') return runResult(run);
  if (review === 'loading') return <span className="muted">Loading the review</span>;
  return reviewLine(review) ?? <span className="muted">No figures to show</span>;
}
