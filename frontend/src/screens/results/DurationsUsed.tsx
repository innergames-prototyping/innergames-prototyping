import { Card } from '../../components/Card';
import { Table, type Column } from '../../components/Table';
import { formatSeconds } from '../../format/format';
import type { DurationRow } from './assumptionFacts';
import { SourceChip } from './SourceChip';

const COLUMNS: Column[] = [
  { label: 'Action' },
  { label: 'Fast', isNumber: true },
  { label: 'Typical', isNumber: true },
  { label: 'Slow', isNumber: true },
  { label: 'Source' },
];

/** The duration of each action the simulation used, and where it came from. */
export function DurationsUsed({ durations }: { durations: DurationRow[] }) {
  return (
    <Card title="Durations used">
      <Table columns={COLUMNS} caption="Durations used, in minutes and seconds">
        {durations.map((row, index) => (
          <tr key={index}>
            <td>{row.action}</td>
            <td className="num">{formatSeconds(row.fastSeconds)}</td>
            <td className="num">{formatSeconds(row.typicalSeconds)}</td>
            <td className="num">{formatSeconds(row.slowSeconds)}</td>
            <td>
              <SourceChip source={row.source} />
            </td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}
