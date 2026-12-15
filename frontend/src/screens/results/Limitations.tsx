import { RUN_FILES } from '../../api/runs';
import { Card } from '../../components/Card';
import { useRunMarkdown } from '../../run/useRunMarkdown';
import { MarkdownFileState } from './MarkdownFileState';

/** What the analysis says its estimate leaves out: `D09_limitations.md`. */
export function Limitations({ runId }: { runId: string }) {
  const limitations = useRunMarkdown(runId, RUN_FILES.limitations);
  return (
    <Card title="Limitations">
      <MarkdownFileState
        file={limitations}
        label="the limitations"
        missing="The limitations of this run are not available."
        failedTitle="The limitations could not be loaded"
      />
    </Card>
  );
}
