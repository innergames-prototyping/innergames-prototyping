import { CaveatBox } from '../../components/CaveatBox';
import { REFUSED_TEXT } from './acceptedFiles';
import type { AddedFile } from './useAddedFiles';
import { formatCountOf } from '../../format/format';

/** How many added files can't be used. Each row says why. */
export function RefusedFiles({ files }: { files: AddedFile[] }) {
  const count = files.filter((added) => added.problem !== undefined).length;
  if (count === 0) return null;
  const hasRefusedType = files.some((added) => added.isRefusedType);
  return (
    <CaveatBox title={`${formatCountOf(count, 'file')} can't be used`} isAlert>
      <p>
        {hasRefusedType
          ? REFUSED_TEXT
          : 'Two files have the same name. Rename one of them and add it again.'}
      </p>
    </CaveatBox>
  );
}
