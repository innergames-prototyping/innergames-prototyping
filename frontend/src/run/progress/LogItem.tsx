import type { ReactNode } from 'react';
import { formatTime } from '../../format/format';
import { ActorLabel, type Actor } from './ActorLabel';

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
