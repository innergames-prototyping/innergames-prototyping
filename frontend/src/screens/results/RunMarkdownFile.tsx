import { describeError } from '../../api/errorWords';
import { useLoad, type Load } from '../../api/useLoad';
import { ErrorState } from '../../components/ErrorState';
import { Markdown } from '../../components/Markdown';
import { isNotFound } from './isNotFound';

type RunMarkdownFileProps = {
  title: string;
  runId: string;
  /** Loads the text of the file. Defined outside the component, as `useLoad` needs. */
  load: Load<string>;
};

/** One Markdown file of a run under its own heading. A missing file is not available. */
export function RunMarkdownFile({ title, runId, load }: RunMarkdownFileProps) {
  const file = useLoad(load, runId);
  return (
    <section className="mt-4">
      <h3 className="strong">{title}</h3>
      {file.status === 'loading' && (
        <div className="skeleton mt-2" role="status" aria-label={`Loading ${title}`} />
      )}
      {file.status === 'failed' && isNotFound(file.error) && (
        <p className="muted mt-2">Not available for this run.</p>
      )}
      {file.status === 'failed' && !isNotFound(file.error) && (
        <div className="mt-2">
          <ErrorState words={describeError(file.error, { call: 'result' })} onRetry={file.reload} />
        </div>
      )}
      {file.status === 'ready' && (
        // The files hold wide tables and code: they scroll, so the side column keeps its width.
        <div className="mt-2" style={{ overflowX: 'auto', contain: 'inline-size' }}>
          <Markdown text={withoutTitle(file.data)} />
        </div>
      )}
    </section>
  );
}

/** The file's own first heading repeats the heading above it. */
function withoutTitle(text: string): string {
  return text.replace(/^\s*# [^\n]*\n/, '');
}
