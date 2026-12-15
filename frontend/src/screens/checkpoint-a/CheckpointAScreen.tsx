import type { ReactNode } from 'react';
import { useParams } from 'react-router';
import { describeError } from '../../api/errorWords';
import { paths, type CheckpointAView } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { PageHeader } from '../../components/PageHeader';
import { useRunContext } from '../../run/RunContext';
import './checkpoint-a.css';
import { CheckpointAReview } from './CheckpointAReview';
import { useCheckpointFiles } from './useCheckpointFiles';

/** Checkpoint A: the pieces and the rules text the reading made, to correct before the analysis. */
export function CheckpointAScreen() {
  const { run, title } = useRunContext();
  const { view } = useParams();
  const isWaiting = run.state === 'waiting' && run.checkpoint === 'A';
  const files = useCheckpointFiles(isWaiting ? run.id : null);
  let body: ReactNode;
  if (!isWaiting) {
    body = <NotWaiting runId={run.id} />;
  } else if (files.status === 'failed') {
    const words = describeError(files.error, { call: 'result', run });
    body = <ErrorState words={words} onRetry={files.retry} />;
  } else if (files.status === 'loading') {
    body = <LoadingState label="Loading the pieces and rules text" />;
  } else {
    const { file, rules, feed } = files;
    body = (
      <CheckpointAReview
        key={run.id}
        view={toView(view)}
        {...{ file, feed }}
        originalRules={rules}
      />
    );
  }
  return (
    <>
      <PageHeader
        title="Check the pieces and rules text"
        subtitle={`${title}. Correct what is wrong, then continue. Nothing runs until you do.`}
      />
      {body}
    </>
  );
}

function toView(view: string | undefined): CheckpointAView {
  return view === 'rules' ? 'rules' : 'pieces';
}

/** A run that does not wait at checkpoint A any more, such as after "Continue" in another tab. */
function NotWaiting({ runId }: { runId: string }) {
  return (
    <CaveatBox
      title="This run does not wait for you here"
      actions={<ButtonLink to={paths.run(runId)}>Open the run</ButtonLink>}
    >
      <p>The pieces and rules text can be corrected only while the run waits at this check.</p>
    </CaveatBox>
  );
}
