import type { ReactNode } from 'react';
import { classNames } from '../../components/classNames';
import { formatTime } from '../../format/format';

type ChapterProps = {
  /** The number of the round or step, or ✓. */
  badge: ReactNode;
  title: ReactNode;
  /** When it happened: `chapterTime`. */
  time?: string;
  isCurrent?: boolean;
  isDone?: boolean;
  children?: ReactNode;
};

/** A chapter of the Logbook: a round of the reading, a part of the analysis, or a checkpoint. */
export function Chapter({ badge, title, time, isCurrent, isDone, children }: ChapterProps) {
  return (
    <section className={classNames('card chapter', isCurrent && 'is-current')}>
      <div className="chapter-head">
        <h2 className="chapter-title">
          <span
            className={classNames(
              'step-badge chapter-badge',
              isCurrent && 'is-current',
              isDone && 'is-done',
            )}
          >
            {badge}
          </span>
          {title}
        </h2>
        {time && <span className="small muted num">{time}</span>}
      </div>
      {children}
    </section>
  );
}

/** `from 14:09` while it goes on, `14:04 – 14:09` when it is over. */
export function chapterTime(
  from: string | null | undefined,
  to: string | null | undefined,
  isCurrent: boolean,
): string | undefined {
  if (!from) return undefined;
  if (isCurrent) return `from ${formatTime(from)}`;
  if (!to || formatTime(to) === formatTime(from)) return formatTime(from);
  return `${formatTime(from)} – ${formatTime(to)}`;
}

type CheckedChapterProps = { title: string; at: string; children?: ReactNode };

/** A checkpoint the person has passed. */
export function CheckedChapter({ title, at, children }: CheckedChapterProps) {
  return (
    <Chapter badge="✓" isDone title={title} time={formatTime(at)}>
      {children}
    </Chapter>
  );
}
