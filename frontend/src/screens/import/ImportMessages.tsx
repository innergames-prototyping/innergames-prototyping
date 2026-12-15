import { describeError } from '../../api/errorWords';
import { ApiError } from '../../api/request';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { ErrorState } from '../../components/ErrorState';
import { REFUSED_TEXT } from './acceptedFiles';
import type { AddedFile } from './useAddedFiles';
import type { StartFailure } from './useStartRun';

/** How many added files can't be used. Each row says why. */
export function RefusedFiles({ files }: { files: AddedFile[] }) {
  const count = files.filter((added) => added.problem !== undefined).length;
  if (count === 0) return null;
  const hasRefusedType = files.some((added) => added.isRefusedType);
  return (
    <CaveatBox title={`${String(count)} ${count === 1 ? 'file' : 'files'} can't be used`} isAlert>
      <p>
        {hasRefusedType
          ? REFUSED_TEXT
          : 'Two files have the same name. Rename one of them and add it again.'}
      </p>
    </CaveatBox>
  );
}

/** Why the run did not start. A busy game is named, with a link to follow it. */
export function StartFailed({ failure: { error, busy, busyError } }: { failure: StartFailure }) {
  const words = describeError(error, {
    call: 'startRun',
    busyGame: busy?.name,
    busyStarted: busy?.started,
  });
  if (!(error instanceof ApiError && error.status === 409)) return <ErrorState words={words} />;
  if (busyError !== undefined) {
    const lookup = describeError(busyError);
    const text = `${words.text} InnerGames could not say which game is running.`;
    return <ErrorState words={{ ...words, text, detail: lookup.detail ?? lookup.title }} />;
  }
  // The game is named and linked: the backend's line adds nothing for the designer.
  return (
    <ErrorState
      words={{ ...words, detail: undefined }}
      actions={
        busy === undefined ? undefined : (
          <ButtonLink to={paths.run(busy.id)}>Follow {busy.name}</ButtonLink>
        )
      }
    />
  );
}
