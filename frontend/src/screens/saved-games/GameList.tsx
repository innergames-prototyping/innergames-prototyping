import { useState } from 'react';
import { useLoad } from '../../api/useLoad';
import { GameRow } from './GameRow';
import { GameRuns } from './GameRuns';
import { useGameTitles } from './gameTitles';
import type { Game } from './games';
import { LastReview } from './LastReview';
import { OneGameAtATime } from './OneGameAtATime';
import { loadReviews, type Review } from './reviews';

/** The games, the chosen one with its runs, and at the right its last review. */
export function GameList({ runsPerGame }: { runsPerGame: Game[] }) {
  const games = useGameTitles(runsPerGame);
  const [chosenKey, setChosenKey] = useState<string>();
  const chosen = games.find((game) => game.key === chosenKey) ?? games[0];
  const reviewOf = useReviews(games, chosen);
  const chosenDone = chosen?.runs.find((run) => run.state === 'done');

  return (
    <div className="cols">
      <div className="stack">
        {games.map((game) => (
          <GameEntry
            key={game.key}
            game={game}
            isSelected={game === chosen}
            onSelect={() => {
              setChosenKey(game.key);
            }}
            reviewOf={reviewOf}
          />
        ))}
      </div>
      <div className="stack">
        <LastReview review={chosenDone && reviewOf(chosenDone.id)} />
        <OneGameAtATime games={games} />
      </div>
    </div>
  );
}

type GameEntryProps = {
  game: Game;
  isSelected: boolean;
  onSelect: () => void;
  reviewOf: (runId: string) => Review;
};

function GameEntry({ game, isSelected, onSelect, reviewOf }: GameEntryProps) {
  const lastDone = game.runs.find((run) => run.state === 'done');
  return (
    <>
      <GameRow
        game={game}
        isSelected={isSelected}
        onSelect={onSelect}
        lastReview={lastDone && reviewOf(lastDone.id)}
      />
      {isSelected && <GameRuns game={game} reviewOf={reviewOf} />}
    </>
  );
}

/**
 * The reviews the screen shows: of the newest done run of each game, for its row, and of the
 * other done runs of the chosen game, for its run table. Each set loads together, each run on its
 * own, so choosing another game does not load the newest ones again.
 */
function useReviews(games: Game[], chosen: Game | undefined): (runId: string) => Review {
  const newestIds = games.flatMap((game) => doneRunIds(game).slice(0, 1));
  const chosenIds = chosen ? doneRunIds(chosen).slice(1) : [];
  const newest = useLoad(loadReviews, newestIds.length === 0 ? null : newestIds.join(','));
  const others = useLoad(loadReviews, chosenIds.length === 0 ? null : chosenIds.join(','));
  return (runId) => {
    const reviews = newestIds.includes(runId) ? newest : others;
    if (reviews.status === 'loading') return 'loading';
    if (reviews.status === 'failed') return null;
    return reviews.data.get(runId) ?? null;
  };
}

/** The ids of the done runs of a game, newest first. */
function doneRunIds(game: Game): string[] {
  return game.runs.filter((run) => run.state === 'done').map((run) => run.id);
}
