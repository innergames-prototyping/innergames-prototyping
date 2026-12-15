import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';
import { useRunContext } from '../../run/RunContext';

/** The replay of a finished run. Issue #138. */
export function ReplayScreen() {
  const { title } = useRunContext();
  return (
    <>
      <PageHeader title={title} subtitle="Replay of the run." />
      <Placeholder title="Replay" issue="#138" />
    </>
  );
}
