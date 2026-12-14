import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';

/** Import a game: add files and start a run. Issues #3 and #139. */
export function ImportScreen() {
  return (
    <>
      <PageHeader title="Import a game" subtitle="Add the files of one game." />
      <Placeholder title="Import a game" issue="#3, #139" />
    </>
  );
}
