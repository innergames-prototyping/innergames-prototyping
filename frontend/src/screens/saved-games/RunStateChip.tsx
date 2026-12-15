import type { RunStatus } from '../../api/types';
import { Chip } from '../../components/Chip';
import { STATE_CHIPS } from './runWords';

/** The state of a run as a chip: Running, Waiting for you, Done, Failed, Cancelled, Stopped. */
export function RunStateChip({ run }: { run: RunStatus }) {
  const { label, variant } = STATE_CHIPS[run.state];
  return <Chip variant={variant}>{label}</Chip>;
}
