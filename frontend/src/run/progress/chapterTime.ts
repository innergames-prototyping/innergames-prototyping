import { formatTime } from '../../format/format';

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
