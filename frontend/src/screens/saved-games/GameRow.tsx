import { pathForRun } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { classNames } from '../../components/classNames';
import { formatDate } from '../../format/format';
import { newestRun, type Game } from './games';
import { reviewLine, type Review } from './reviews';
import { RunStateChip } from './RunStateChip';

type GameRowProps = {
  game: Game;
  isSelected: boolean;
  onSelect: () => void;
  /** The review of the game's newest done run. */
  lastReview: Review | undefined;
};

/** One game: its name, its last review, the state of its newest run, and a link to that run. */
export function GameRow({ game, isSelected, onSelect, lastReview }: GameRowProps) {
  const newest = newestRun(game);
  const summary = reviewSummary(game, lastReview);
  return (
    <div className={classNames('game-row', isSelected && 'is-selected')}>
      <span className="thumb" aria-hidden="true" />
      <div className="grow">
        <h2 className="game-name">
          <button
            type="button"
            className="game-select"
            aria-expanded={isSelected}
            onClick={onSelect}
          >
            {game.name}
          </button>
        </h2>
        <p className={classNames('small', summary.isMuted && 'muted')}>{summary.text}</p>
      </div>
      <RunStateChip run={newest} />
      <ButtonLink variant="primary" to={pathForRun(newest)} aria-label={`Open ${game.name}`}>
        Open
      </ButtonLink>
    </div>
  );
}

/** `Last review 28 min at 4 players, short · 3 runs`, or the date when there are no figures. */
function reviewSummary(game: Game, lastReview: Review | undefined) {
  const count = game.runs.length === 1 ? '1 run' : `${String(game.runs.length)} runs`;
  const lastDone = game.runs.find((run) => run.state === 'done');
  if (lastDone === undefined) return { text: `Not reviewed yet · ${count}`, isMuted: true };
  const figures = lastReview === 'loading' ? null : lastReview;
  const line = reviewLine(figures) ?? formatDate(lastDone.finished ?? lastDone.started);
  return { text: `Last review ${line} · ${count}`, isMuted: false };
}
