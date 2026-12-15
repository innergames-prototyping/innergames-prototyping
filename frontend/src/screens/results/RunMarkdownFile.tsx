import type { RunFile } from '../../api/runs';
import { useRunMarkdown } from '../../run/useRunMarkdown';
import { MarkdownFileState } from './MarkdownFileState';

type RunMarkdownFileProps = { title: string; runId: string; path: RunFile };

/** One Markdown file of a run under its own heading. A missing file is not available. */
export function RunMarkdownFile({ title, runId, path }: RunMarkdownFileProps) {
  const file = useRunMarkdown(runId, path);
  return (
    <section className="mt-4">
      <h3 className="strong">{title}</h3>
      <MarkdownFileState
        file={file}
        label={title}
        missing="Not available for this run."
        className="mt-2"
      />
    </section>
  );
}
