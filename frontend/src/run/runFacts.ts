/** What the screens read from a run's status. */
import type { RunStatus } from '../api/types';

/** The two files of a reading. With both, the game can be simulated again without reading it. */
const READING = ['results/rules.md', 'results/components.json'];

/** The run does nothing any more: it is done, failed, cancelled or interrupted. */
export function isEnded(run: RunStatus): boolean {
  return run.state !== 'running' && run.state !== 'waiting';
}

/** The reading of the files is kept, so `startAnalysis` can use this run. */
export function hasReading(run: RunStatus): boolean {
  return READING.every((file) => run.results.includes(file));
}

/**
 * The name of the game of a run. `title` is the one in its component file or headline; a run has
 * none until its files are read. Until then it is what the uploaded file names share.
 */
export function gameName(run: RunStatus, title?: string): string {
  if (title) return title;
  const names = run.files.map((file) => file.replace(/\.[^.]+$/, ''));
  const [first] = names;
  if (first === undefined) return 'Game without a name';
  return (names.length > 1 && sharedStart(names)) || first;
}

/** The whole words all names start with, without a separator at the end. */
function sharedStart(names: string[]): string {
  const [first = [], ...others] = names.map((name) => name.split(/([\s_-]+)/));
  const different = first.findIndex((word, i) => others.some((other) => other[i] !== word));
  const shared = different === -1 ? first : first.slice(0, different);
  return shared.join('').replace(/[\s_-]+$/, '');
}
