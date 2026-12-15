import { getComponents } from '../../api/runs';
import type { ActivityFeed, ComponentsFile } from '../../api/types';
import { useLoad } from '../../api/useLoad';
import { formatCount } from '../../format/format';

const COMPONENT_LIST = 'results/components.json';

/** The reading delivered a component list, but cut no piece out of the files: a rulebook only. */
export const hasOnlyTheList = (activity: ActivityFeed) =>
  activity.kinds.length === 0 && activity.results.some((file) => file.path === COMPONENT_LIST);

type ListedKindsProps = { runId: string; withWords: boolean };

/** The kinds and counts of the component list, as text: there are no pictures to show. */
export function ListedKinds({ runId, withWords }: ListedKindsProps) {
  const components = useLoad(getComponents, runId);
  if (components.status !== 'ready') {
    return withWords ? <p className="mt-3">{piecesWords(null, 0)}</p> : null;
  }
  const kinds = kindCounts(components.data.components);
  const pieces = kinds.reduce((sum, kind) => sum + kind.count, 0);
  return (
    <>
      {withWords && <p className="mt-3">{piecesWords(pieces, kinds.length)}</p>}
      <p className="mt-2 small muted">
        {kinds.map((kind) => `${kind.name} ${formatCount(kind.count)}`).join(' · ')}
      </p>
    </>
  );
}

function kindCounts(file: ComponentsFile): { name: string; count: number }[] {
  return file.component_kinds.map((kind) => ({
    name: kind.name,
    count: file.components
      .filter((piece) => piece.kind === kind.id)
      .reduce((sum, piece) => sum + piece.count, 0),
  }));
}

/** `218 pieces in 8 kinds, and the rules text`; without a count, what the reading delivers. */
export function piecesWords(pieces: number | null, kinds: number): string {
  if (pieces === null || kinds === 0) return 'The list of pieces and the rules text';
  const kindWords = kinds === 1 ? '1 kind' : `${String(kinds)} kinds`;
  return `${formatCount(pieces)} pieces in ${kindWords}, and the rules text`;
}
