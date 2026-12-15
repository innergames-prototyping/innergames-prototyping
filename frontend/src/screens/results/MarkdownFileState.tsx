import { describeError, type ErrorWords } from '../../api/errorWords';
import { ApiError, isNotFound } from '../../api/request';
import type { Loaded } from '../../api/useLoad';
import { classNames } from '../../components/classNames';
import { ErrorState } from '../../components/ErrorState';
import { Markdown } from '../../components/Markdown';

type MarkdownFileStateProps = {
  /** From `useRunMarkdown`. */
  file: Loaded<string> & { reload: () => void };
  /** What the file is, for "Loading …". */
  label: string;
  /** What shows when the run does not have the file. */
  missing: string;
  /** The title when the file could not be loaded; without it, the words of `describeError`. */
  failedTitle?: string;
  className?: string;
};

/** A Markdown file of a run as it loads: loading, not there, could not be loaded, or its text. */
export function MarkdownFileState(props: MarkdownFileStateProps) {
  const { file, label, missing, failedTitle, className } = props;
  if (file.status === 'loading') {
    return (
      <div
        className={classNames('skeleton', className)}
        role="status"
        aria-label={`Loading ${label}`}
      />
    );
  }
  if (file.status === 'failed' && isNotFound(file.error)) {
    return <p className={classNames('muted', className)}>{missing}</p>;
  }
  if (file.status === 'failed') {
    return (
      <div className={className}>
        <ErrorState words={failedWords(file.error, failedTitle)} onRetry={file.reload} />
      </div>
    );
  }
  // The files hold wide tables and code: they scroll, so a side column keeps its width.
  return (
    <div className={classNames('markdown-scroll', className)}>
      <Markdown text={file.data} />
    </div>
  );
}

/** A backend that does not answer keeps its usual words; anything else is about this file. */
function failedWords(error: unknown, failedTitle: string | undefined): ErrorWords {
  const words = describeError(error, { call: 'result' });
  if (failedTitle === undefined || (error instanceof ApiError && error.status === null)) {
    return words;
  }
  return {
    title: failedTitle,
    text: 'Try again. If it stays like this, send the technical detail to the team.',
    detail: words.detail,
  };
}
