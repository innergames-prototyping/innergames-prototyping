import type { ReactNode } from 'react';
import { plural } from '../../format/format';

type LogListProps = {
  /** The lines, newest first. */
  lines: ReactNode[];
  /** Show one line and fold the others: the line at `shown`, else the newest. */
  isFolded: boolean;
  shown?: number;
};

/** The lines of a chapter. A chapter that is over shows one line and folds the rest. */
export function LogList({ lines, isFolded, shown = 0 }: LogListProps) {
  if (!isFolded || lines.length < 2) return <ul className="log">{lines}</ul>;
  const others = lines.filter((_line, index) => index !== shown);
  const count = others.length;
  const which = shown === 0 ? 'earlier' : 'more';
  return (
    <ul className="log">
      {lines[shown]}
      <li>
        <details className="log-more">
          <summary>
            {count} {which} {plural(count, 'line')}
          </summary>
          <ul>{others}</ul>
        </details>
      </li>
    </ul>
  );
}
