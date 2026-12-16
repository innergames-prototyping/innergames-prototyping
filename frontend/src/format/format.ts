/** How the screens write numbers and times. An unknown value is a dash, never 0. */

type Unknown = null | undefined;

const UNKNOWN = '–';
const LOCALE = 'en-GB';

const count = new Intl.NumberFormat(LOCALE);
const time = new Intl.DateTimeFormat(LOCALE, { hour: '2-digit', minute: '2-digit' });
const date = new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'short' });

function formatKnown(value: number | Unknown, write: (value: number) => string): string {
  return value === null || value === undefined ? UNKNOWN : write(value);
}

/** `28 min` */
export function formatMinutes(minutes: number | Unknown): string {
  return formatKnown(minutes, (known) => `${count.format(Math.round(known))} min`);
}

/** A share of 1 as `22%`. Only exactly 0 and 1 are written as 0% and 100%. */
export function formatPercent(share: number | Unknown): string {
  return formatKnown(share, (known) => {
    const rounded = Math.round(known * 100);
    const isExact = known === 0 || known === 1;
    if (isExact || (rounded > 0 && rounded < 100)) return `${String(rounded)}%`;
    return `${Math.min(Math.max(known * 100, 0.1), 99.9).toFixed(1)}%`;
  });
}

/** `6,621` */
export function formatCount(value: number | Unknown): string {
  return formatKnown(value, (known) => count.format(known));
}

/** The word for `count` things: `piece` or `pieces`. */
export function plural(count: number, one: string, many = `${one}s`): string {
  return count === 1 ? one : many;
}

/** `1 piece`, `51 pieces` */
export function formatCountOf(count: number, one: string, many?: string): string {
  return `${formatCount(count)} ${plural(count, one, many)}`;
}

/** The seconds of one action as `0:10`. */
export function formatSeconds(seconds: number | Unknown): string {
  return formatKnown(seconds, (known) => {
    const whole = Math.round(known);
    return `${String(Math.floor(whole / 60))}:${String(whole % 60).padStart(2, '0')}`;
  });
}

/** How long a run took, in seconds, as `1 h 12 min`. */
export function formatDuration(seconds: number | Unknown): string {
  return formatKnown(seconds, (known) => {
    const minutes = Math.max(1, Math.round(known / 60));
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    if (hours === 0) return `${String(rest)} min`;
    return rest === 0 ? `${String(hours)} h` : `${String(hours)} h ${String(rest)} min`;
  });
}

/** `$7.18` */
export function formatCost(dollars: number | Unknown): string {
  return formatKnown(dollars, (known) => `$${known.toFixed(2)}`);
}

/** `2.1 MB` */
export function formatFileSize(bytes: number): string {
  return `${Math.max(bytes / 1_000_000, 0.1).toFixed(1)} MB`;
}

/** `15:03`, in the time of this computer. Takes a time as the API writes it. */
export function formatTime(at: string): string {
  return time.format(new Date(at));
}

/** `11 Dec` */
export function formatDate(at: string): string {
  return date.format(new Date(at));
}

/** `11 Dec, 15:03` */
export function formatDateTime(at: string): string {
  return `${formatDate(at)}, ${formatTime(at)}`;
}

/** Whole minutes from `from` to `to`, at least 1 once a run has begun. */
export function minutesBetween(from: string, to: string | number): number {
  const end = typeof to === 'number' ? to : Date.parse(to);
  return Math.max(1, Math.round((end - Date.parse(from)) / 60_000));
}
