import { describeError } from '../../api/errorWords';
import { ApiError } from '../../api/request';
import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorState } from '../../components/ErrorState';
import type { StartFailure } from './useStartRun';

/** Why the run did not start. A busy game is named, with a link to follow it. */
export function StartFailed({ failure }: { failure: StartFailure }) {
  const { error, fileNames, busy, busyError } = failure;
  const words = describeError(error, {
    call: 'startRun',
    fileNames,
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
