import type { Loaded } from '../../api/useLoad';
import { Card } from '../../components/Card';
import { ErrorState } from '../../components/ErrorState';
import { LoadingState } from '../../components/LoadingState';
import { Markdown } from '../../components/Markdown';
import { describeLoadError } from './loadWords';

/** From `useRunMarkdown`: without its first heading, which names the file (D01). */
type RulesDossierViewProps = { dossier: Loaded<string> & { reload: () => void } };

/** The rules dossier (D01): how the analysis read the rules before it simulates. */
export function RulesDossierView({ dossier }: RulesDossierViewProps) {
  if (dossier.status === 'loading') return <LoadingState label="Loading the rules dossier" />;
  if (dossier.status === 'failed') {
    return (
      <ErrorState
        words={describeLoadError(dossier.error, 'The rules dossier')}
        onRetry={dossier.reload}
      />
    );
  }
  return (
    <>
      <Card
        title="How the rules were read"
        aside={<span className="small muted">written by the analysis from your rules text</span>}
      >
        <Markdown text={dossier.data} />
      </Card>
      <p className="small muted">
        [C] read in the rules · [L] the analysis's reading · [G] a guess
      </p>
    </>
  );
}
