import { Table, type Column } from '../../components/Table';
import { formatMinutes, formatPercent } from '../../format/format';
import { playTimeFigures } from './playTimeRows';
import { formatPlayers } from './playTimeWords';
import type { ResultsProps } from './resultsProps';

const COLUMNS: Column[] = [
  { label: 'Players' },
  { label: 'Short end', isNumber: true },
  { label: 'Middle', isNumber: true },
  { label: 'Long end', isNumber: true },
  { label: 'Target', isNumber: true },
  { label: 'Ends in time', isNumber: true },
];

/** The Playtime tab: the play time and the target per player count. Issue #67. */
export function PlaytimeTab({ headline, playerCount }: ResultsProps) {
  const { rows } = playTimeFigures(headline);
  const setupMinutes = rows.find((row) => row.playerCount === playerCount)?.setupMinutes ?? null;
  return (
    <>
      <section className="card">
        <Table columns={COLUMNS} caption="Play time per player count">
          {rows.map((row) => (
            <tr key={row.playerCount}>
              <td className="strong">{formatPlayers(row.playerCount)}</td>
              <td className="num">{formatMinutes(row.shortEnd)}</td>
              <td className="num">{formatMinutes(row.middle)}</td>
              <td className="num">{formatMinutes(row.longEnd)}</td>
              <td className="num">{formatMinutes(row.target)}</td>
              <td className="num">{formatPercent(row.endsInTime)}</td>
            </tr>
          ))}
        </Table>
      </section>
      <p className="small muted">
        Short end and long end: 1 in 10 games is shorter, 1 in 10 is longer.
        {setupMinutes !== null &&
          ` Play time only: setting up takes about ${String(Math.round(setupMinutes))} minutes more.`}
      </p>
    </>
  );
}
