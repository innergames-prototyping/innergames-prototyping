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
  const reviewOf = useReviews(games);
  const chosen = games.find((game) => game.key === chosenKey) ?? games[0];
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

/** The reviews of every done run, loaded together, each on its own. */
function useReviews(games: Game[]): (runId: string) => Review {
  const doneIds = games.flatMap((game) =>
    game.runs.filter((run) => run.state === 'done').map((run) => run.id),
  );
  const reviews = useLoad(loadReviews, doneIds.length === 0 ? null : doneIds.join(','));
  return (runId) => {
    if (reviews.status === 'loading') return 'loading';
    if (reviews.status === 'failed') return null;
    return reviews.data.get(runId) ?? null;
  };
}
