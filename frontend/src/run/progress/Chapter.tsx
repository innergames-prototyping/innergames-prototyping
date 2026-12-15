import type { ReactNode } from 'react';
import { classNames } from '../../components/classNames';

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
