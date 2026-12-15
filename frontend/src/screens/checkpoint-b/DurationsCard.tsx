import type { MissingNumbersResult } from '../../api/types';
import { Card } from '../../components/Card';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { Chip } from '../../components/Chip';
import { Table } from '../../components/Table';
import { DraftInput } from './DraftInput';
import type { DurationGroup } from './durations';
import type { Reloadable } from './DurationsView';
import { describeLoadError } from './loadWords';
import { FieldErrorWords } from './FieldErrorWords';
import { errorElementId, fieldKey, type FieldErrors, type TimesDraft } from './steering';

type DurationsCardProps = {
  durations: Reloadable<MissingNumbersResult>;
  /** The rows of `durations`, by category. */
  groups: DurationGroup[];
  times: Record<string, TimesDraft>;
  errors: FieldErrors;
  onChange: (category: string, times: TimesDraft) => void;
};

const COLUMNS = [
  { label: 'Action' },
  { label: 'Fast', isNumber: true },
  { label: 'Typical', isNumber: true },
  { label: 'Slow', isNumber: true },
  { label: 'Source' },
  { label: 'Your fast and slow time' },
];

/** The durations the analysis assumed or inferred, with a fast and a slow time for each. */
export function DurationsCard({ durations, groups, times, errors, onChange }: DurationsCardProps) {
  if (durations.status === 'loading') return <LoadingState label="Loading the durations" />;
  if (durations.status === 'failed') {
    return (
      <ErrorState
        words={describeLoadError(durations.error, 'The durations')}
        onRetry={durations.reload}
      />
    );
  }
  return (
    <Card title="How long each action takes">
      <p className="small muted">
        Assumed by the analysis. Give the fastest and slowest time you see at the table, in minutes
        and seconds.
      </p>
      {groups.length === 0 ? (
        <p className="mt-4">Every duration comes from your own times: nothing was assumed.</p>
      ) : (
        <div className="mt-4">
          <Table columns={COLUMNS}>
            {groups.map((group) => (
              <DurationRow
                key={group.category}
                group={group}
                times={times[group.category] ?? { fast: '', slow: '' }}
                errors={errors}
                onChange={(changed) => onChange(group.category, changed)}
              />
            ))}
          </Table>
        </div>
      )}
    </Card>
  );
}

type DurationRowProps = {
  group: DurationGroup;
  times: TimesDraft;
  errors: FieldErrors;
  onChange: (times: TimesDraft) => void;
};

function DurationRow({ group, times, errors, onChange }: DurationRowProps) {
  const fastKey = fieldKey('fast', group.category);
  const slowKey = fieldKey('slow', group.category);
  return (
    <tr>
      <td>
        <span className="strong">{group.label}</span>
        <br />
        <span className="small muted">{group.rows}</span>
      </td>
      <td className="num">{group.fast}</td>
      <td className="num">{group.typical}</td>
      <td className="num">{group.slow}</td>
      <td>
        <Chip>{group.source === 'inferred' ? 'Inferred' : 'Assumed'}</Chip>
      </td>
      <td>
        {group.canTime ? (
          <TimeFields
            label={group.label}
            times={times}
            fastKey={fastKey}
            slowKey={slowKey}
            errors={errors}
            onChange={onChange}
          />
        ) : (
          <span className="small muted">Not a category the simulation takes times for</span>
        )}
      </td>
    </tr>
  );
}

type TimeFieldsProps = {
  label: string;
  times: TimesDraft;
  fastKey: string;
  slowKey: string;
  errors: FieldErrors;
  onChange: (times: TimesDraft) => void;
};

function TimeFields({ label, times, fastKey, slowKey, errors, onChange }: TimeFieldsProps) {
  const idOf = (key: string) => (errors[key] === undefined ? undefined : errorElementId(key));
  return (
    <>
      <div className="row nowrap">
        <DraftInput
          label={`${label}, your fast time`}
          placeholder="m:ss"
          value={times.fast}
          errorId={idOf(fastKey)}
          onChange={(fast) => onChange({ ...times, fast })}
        />
        <span className="muted">to</span>
        <DraftInput
          label={`${label}, your slow time`}
          placeholder="m:ss"
          value={times.slow}
          errorId={idOf(slowKey)}
          onChange={(slow) => onChange({ ...times, slow })}
        />
      </div>
      <FieldErrorWords errors={errors} keys={[fastKey, slowKey]} />
    </>
  );
}
