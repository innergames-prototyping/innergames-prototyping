import { describeError, type ErrorWords } from '../../api/errorWords';
import { ApiError } from '../../api/request';
import { getFileText, RUN_FILES } from '../../api/runs';
import { useLoad } from '../../api/useLoad';
import { Card } from '../../components/Card';
import { ErrorState } from '../../components/ErrorState';
import { Markdown } from '../../components/Markdown';

/** D09 without its own title: the card has one. */
async function loadLimitations(runId: string, signal: AbortSignal): Promise<string> {
  const text = await getFileText(runId, RUN_FILES.limitations, signal);
  return text.replace(/^\s*# [^\n]*\n/, '');
}

/** What the analysis says its estimate leaves out: `D09_limitations.md`. */
export function Limitations({ runId }: { runId: string }) {
  const limitations = useLoad(loadLimitations, runId);
  return (
    <Card title="Limitations">
      {limitations.status === 'loading' && (
        <div className="skeleton" role="status" aria-label="Loading the limitations" />
      )}
      {limitations.status === 'failed' && isMissing(limitations.error) && (
        <p className="muted">The limitations of this run are not available.</p>
      )}
      {limitations.status === 'failed' && !isMissing(limitations.error) && (
        <ErrorState words={failedWords(limitations.error)} onRetry={limitations.reload} />
      )}
      {limitations.status === 'ready' && <Markdown text={limitations.data} />}
    </Card>
  );
}

function isMissing(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

/** A backend that does not answer keeps its usual words; anything else is about this file. */
function failedWords(error: unknown): ErrorWords {
  const words = describeError(error, { call: 'result' });
  if (error instanceof ApiError && error.status === null) return words;
  return {
    title: 'The limitations could not be loaded',
    text: 'Try again. If it stays like this, send the technical detail to the team.',
    detail: words.detail,
  };
}
