import { Card } from '../../components/Card';
import { Table, type Column } from '../../components/Table';
import { formatMinutes } from '../../format/format';
import type { TimedGame } from './assumptionFacts';
import { formatPlayers } from './playTimeWords';

const COLUMNS: Column[] = [
  { label: 'Players' },
  { label: 'You timed', isNumber: true },
  { label: 'Simulated middle', isNumber: true },
];

/** The games the designer timed, next to the middle game of the simulation. */
export function TimedGames({ games }: { games: TimedGame[] }) {
  return (
    <Card title="Games you timed">
      <Table columns={COLUMNS} caption="Play time of the games you timed and of the simulation">
        {games.map((game, index) => (
          <tr key={index}>
            <td className="strong">
              {game.playerCount === null ? formatMinutes(null) : formatPlayers(game.playerCount)}
            </td>
            <td className="num">{formatMinutes(game.timedMinutes)}</td>
            <td className="num">{formatMinutes(game.simulatedMinutes)}</td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}
