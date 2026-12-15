import type { ReactNode } from 'react';
import { formatTime } from '../../format/format';

export type Actor = 'ai' | 'readers' | 'tool' | 'you';

const ACTOR_NAMES: Record<Actor, string> = {
  ai: 'AI',
  readers: 'Readers',
  tool: 'Tool',
  you: 'You',
};

/** Who did something, as a label. */
export function ActorLabel({ actor }: { actor: Actor }) {
  return <span className={`actor actor-${actor}`}>{ACTOR_NAMES[actor]}</span>;
}

type LogItemProps = { at: string; actor: Actor; children: ReactNode };

/** One line of the Logbook: when, who, and what. */
export function LogItem({ at, actor, children }: LogItemProps) {
  return (
    <li className="log-line">
      <time dateTime={at}>{formatTime(at)}</time>
      <span>
        <ActorLabel actor={actor} />
      </span>
      <div>{children}</div>
    </li>
  );
}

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
            {count} {which} {count === 1 ? 'line' : 'lines'}
          </summary>
          <ul>{others}</ul>
        </details>
      </li>
    </ul>
  );
}
