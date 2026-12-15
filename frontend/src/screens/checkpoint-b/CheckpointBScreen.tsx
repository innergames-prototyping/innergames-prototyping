import { useParams } from 'react-router';
import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';
import { useRunContext } from '../../run/RunContext';

/** Checkpoint B: the durations and the rules dossier before the simulation. Issue #11. */
export function CheckpointBScreen() {
  const { title } = useRunContext();
  const { view = 'durations' } = useParams();
  return (
    <>
      <PageHeader title={title} subtitle="Check durations and questions." />
      <Placeholder title={`Checkpoint B: ${view}`} issue="#11" />
    </>
  );
}
