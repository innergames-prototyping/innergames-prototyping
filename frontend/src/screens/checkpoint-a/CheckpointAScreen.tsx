import { useParams } from 'react-router';
import { PageHeader } from '../../components/PageHeader';
import { Placeholder } from '../../components/Placeholder';
import { useRunContext } from '../../run/RunContext';

/** Checkpoint A: the pieces and the rules text the reading made. Issue #93. */
export function CheckpointAScreen() {
  const { title } = useRunContext();
  const { view = 'pieces' } = useParams();
  return (
    <>
      <PageHeader title={title} subtitle="Check the pieces and rules text." />
      <Placeholder title={`Checkpoint A: ${view}`} issue="#93" />
    </>
  );
}
