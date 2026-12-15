import { Chip } from '../../components/Chip';
import type { AnalysisLine, AnalysisPart } from './analysisLog';
import { Chapter } from './Chapter';
import { chapterTime } from './chapterTime';
import { LogItem } from './LogItem';
import { LogList } from './LogList';
import { SaidText } from './SaidText';

type AnalysisChapterProps = {
  title: string;
  /** The number of its step in "What happens next". */
  number: number;
  part: AnalysisPart;
  isCurrent: boolean;
};

/** A part of the analysis: what the AI said and ran, newest on top. */
export function AnalysisChapter({ title, number, part, isCurrent }: AnalysisChapterProps) {
  return (
    <Chapter
      badge={number}
      title={title}
      time={chapterTime(part.from, part.to, isCurrent)}
      isCurrent={isCurrent}
    >
      {part.lines.length > 0 && (
        <LogList
          isFolded={false}
          lines={part.lines.map((line, index) => (
            <AnalysisLineItem key={`${line.at}-${String(index)}`} line={line} />
          ))}
        />
      )}
    </Chapter>
  );
}

function AnalysisLineItem({ line }: { line: AnalysisLine }) {
  return (
    <LogItem at={line.at} actor={line.actor}>
      {line.actor === 'ai' ? <SaidText text={line.text} /> : <p>{line.text}</p>}
      {line.files && (
        <div className="row gap-2">
          {line.files.map((file, index) => (
            <Chip key={`${file}-${String(index)}`} variant="plain">
              <span className="chip-text" title={file}>
                {file}
              </span>
            </Chip>
          ))}
        </div>
      )}
      {line.detail && (
        <details className="detail">
          <summary>{line.detail.label}</summary>
          <pre>{line.detail.text}</pre>
        </details>
      )}
    </LogItem>
  );
}
