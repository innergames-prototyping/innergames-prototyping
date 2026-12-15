import type { ReactNode } from 'react';
import { formatTime } from '../../format/format';
import { Chapter } from './Chapter';

type CheckedChapterProps = { title: string; at: string; children?: ReactNode };

/** A checkpoint the person has passed. */
export function CheckedChapter({ title, at, children }: CheckedChapterProps) {
  return (
    <Chapter badge="✓" isDone title={title} time={formatTime(at)}>
      {children}
    </Chapter>
  );
}
