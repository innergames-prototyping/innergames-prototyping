import { Chip } from '../../components/Chip';
import type { Source } from './assumptionFacts';

/** Where a value came from. An assumed value gets the cream chip, so it stands out. */
export function SourceChip({ source }: { source: Source }) {
  if (source === null) return <Chip variant="plain">Not known</Chip>;
  return source === 'Assumed' ? <Chip>Assumed</Chip> : <Chip variant="plain">{source}</Chip>;
}
