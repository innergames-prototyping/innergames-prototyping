import { Card } from '../../components/Card';
import { Table, type Column } from '../../components/Table';
import type { RuleReading } from './assumptionFacts';
import { SourceChip } from './SourceChip';

const COLUMNS: Column[] = [
  { label: 'Rules question' },
  { label: 'Reading used' },
  { label: 'Source' },
];

/** How the analysis read the rules where the text left a choice. */
export function RuleReadings({ readings }: { readings: RuleReading[] }) {
  return (
    <Card title="How the rules were read">
      {readings.length === 0 ? (
        <p className="muted">The analysis did not need to choose a reading of any rule.</p>
      ) : (
        <Table columns={COLUMNS} caption="The readings of the rules the simulation used">
          {readings.map((reading) => (
            <tr key={reading.id}>
              <td>{reading.topic}</td>
              <td>{reading.reading}</td>
              <td>
                <SourceChip source={reading.source} />
              </td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}
