import { useState } from 'react';
import { RUN_FILES } from '../../api/runs';
import type { ResultsProps } from './resultsProps';
import { RunMarkdownFile } from './RunMarkdownFile';

/**
 * "Details behind this" in the side column: the limitations (D09) and the data that would make
 * the result sharper (D11). The files load when the designer opens it. Issue #66.
 */
export function DetailsBehindThis({ run }: ResultsProps) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <details
      className="card disclosure"
      onToggle={(event) => {
        setIsOpen(event.currentTarget.open);
      }}
    >
      <summary>Details behind this</summary>
      <p className="muted mt-2">Limitations and the data that would make this sharper.</p>
      {isOpen && (
        <>
          <RunMarkdownFile title="Limitations" runId={run.id} path={RUN_FILES.limitations} />
          <RunMarkdownFile
            title="Data that would make this sharper"
            runId={run.id}
            path={RUN_FILES.dataNeeded}
          />
        </>
      )}
    </details>
  );
}
