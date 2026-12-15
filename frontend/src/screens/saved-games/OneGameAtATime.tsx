import { CaveatBox } from '../../components/CaveatBox';
import { newestRun, type Game } from './games';

/** While a game runs, no other run can start. A game that waits for the designer blocks nothing. */
export function OneGameAtATime({ games }: { games: Game[] }) {
  const running = games.find((game) => game.runs.some((run) => run.state === 'running'));
  if (running === undefined) return null;
  const waiting = games.filter((game) => newestRun(game).state === 'waiting');
  return (
    <CaveatBox title="One game at a time">
      <p>
        You can start a new run when {running.name} is done.
        {waiting.length === 0 ? null : ` ${waitingWords(waiting)}`}
      </p>
    </CaveatBox>
  );
}

function waitingWords(waiting: Game[]): string {
  const names = waiting.map((game) => game.name);
  const last = names.pop();
  const who = names.length === 0 ? last : `${names.join(', ')} and ${String(last)}`;
  const verb = names.length === 0 ? 'waits' : 'wait';
  return `${String(who)} ${verb} for you, which does not block anything.`;
}
