/**
 * Turns an error of the API into words for the designer, after the table "Words for API errors"
 * in `docs/design/README.md`. `ErrorState` shows them.
 */
import { formatTime } from '../format/format';
import { hasReading } from '../run/runFacts';
import { ApiError } from './request';
import type { RunStatus } from './types';

export type ErrorWords = {
  title: string;
  text: string;
  /** Lines under the text, such as the reason for each refused file. */
  items?: string[];
  /** What the backend said, for "Technical detail". */
  detail?: string;
};

/** What the screen asked the API for. */
export type ApiCall =
  'run' | 'activity' | 'startRun' | 'startAnalysis' | 'continue' | 'replay' | 'result';

export type ErrorContext = {
  call: ApiCall;
  /** The run whose result was asked for. It tells why a result is not there. */
  run?: RunStatus;
  /** The name of the game that is running, for a 409 on a start. */
  busyGame?: string;
  /** When that game started, as the API writes a time. */
  busyStarted?: string;
  /** The names of the files sent on a start, to find each refused file in the API's message. */
  fileNames?: string[];
};

const UNREACHABLE: ErrorWords = {
  title: 'InnerGames is not running',
  text: 'This page cannot reach InnerGames on this computer. Start InnerGames again, then try again. Runs that were busy show as interrupted; waiting runs still wait for you.',
};

const BAD_RESULT: ErrorWords = {
  title: 'This review could not be opened',
  text: 'The run finished, but its result file is not in the shape InnerGames expects. Try again in a minute; if it stays like this, send the technical detail to the team.',
};

const MISSING_RESULT: ErrorWords = {
  title: 'The review file is missing',
  text: 'The run finished, but its result file is not in the run folder. Send the technical detail to the team.',
};

const REFUSED_WITH_REASONS: ErrorWords = {
  title: "Some files can't be used",
  text: 'InnerGames gave a reason for each file. Remove these files, or fix them and add them again.',
};

/**
 * After `Refused: ` the backend names each file with its reason: `a.bin: not a PDF; b.pdf: …`. A
 * name or a reason can hold `; ` too, so an item starts only where a sent file is named.
 */
const REFUSED_FILES = /Refused: (.+)$/;
const ITEM_SEPARATOR = '; ';
/** How a browser writes these characters of a file name in the form it sends (HTML standard). */
const SENT_NAME_ESCAPES: [string, string][] = [
  ['"', '%22'],
  ['\r', '%0D'],
  ['\n', '%0A'],
];

/** The words for a status the table does not name, when the call has its own. */
const OTHER_STATUS: Partial<Record<ApiCall, ErrorWords>> = {
  activity: {
    title: 'The Logbook of the reading could not be loaded',
    text: 'This does not change the run. Try again; if it stays like this, send the technical detail to the team.',
  },
};

const WORDS: Partial<Record<`${ApiCall} ${number}`, ErrorWords>> = {
  'startRun 400': {
    title: "Some files can't be used",
    text: 'InnerGames reads PDFs, images and plain-text files. Remove these files, or save them as PDF and add them again.',
  },
  'startAnalysis 404': {
    title: 'That run is gone',
    text: 'Import the files again to start a new run.',
  },
  'startAnalysis 422': {
    title: "The reading of that run can't be used",
    text: 'Import the files again, so they are read anew.',
  },
  'continue 409': {
    title: "This run can't continue now",
    text: 'It is no longer waiting, or another run is busy. Look at the run, then try again.',
  },
  'continue 422': {
    title: 'The changes could not be used',
    text: 'The run still waits for you. Correct the changes, then send them again.',
  },
  'replay 409': {
    title: 'There is no replay yet',
    text: 'A replay can start when the run has finished.',
  },
  'result 404': MISSING_RESULT,
  'result 500': BAD_RESULT,
  'run 404': {
    title: 'This run is not here',
    text: 'InnerGames has no run at this address. Open it from your saved games.',
  },
};

/** The words for a failed call. Takes any caught value; what it does not know stays readable. */
export function describeError(error: unknown, context: ErrorContext = { call: 'run' }): ErrorWords {
  if (!(error instanceof ApiError)) {
    return unknownError(error instanceof Error ? error.message : String(error));
  }
  if (error.status === null) return UNREACHABLE;

  const { call, run } = context;
  if (call === 'result' && error.status === 404 && run && run.state !== 'done') {
    return describeMissingResult(run);
  }
  const detail = `${String(error.status)} ${error.detail}`;
  if (error.status === 409 && (call === 'startRun' || call === 'startAnalysis')) {
    return { ...describeBusy(context.busyGame, context.busyStarted), detail };
  }
  if (call === 'startRun' && error.status === 400) {
    const items = refusedFiles(error.detail, context.fileNames ?? []);
    if (items) return { ...REFUSED_WITH_REASONS, items, detail };
  }
  const words = WORDS[`${call} ${error.status}`] ?? OTHER_STATUS[call];
  return words ? { ...words, detail } : unknownError(detail);
}

/**
 * `name: reason` per refused file, or undefined when the detail gives no reason for each file, or
 * names a file that was not sent. The backend names a file as the browser sent it; the item names
 * it as the designer knows it.
 */
function refusedFiles(detail: string, fileNames: string[]): string[] | undefined {
  const listed = REFUSED_FILES.exec(detail)?.[1];
  if (listed === undefined) return undefined;
  const nameBySentName = new Map(fileNames.map((name) => [sentName(name), name]));
  const items: string[] = [];
  let rest = listed;
  let names = [...nameBySentName.keys()];
  while (rest !== '') {
    const name = namedAt(rest, 0, names);
    if (name === undefined) return undefined;
    names = names.filter((other) => other !== name);
    const end = nextItemStart(rest, name.length + 2, names);
    items.push(`${nameBySentName.get(name) ?? name}${rest.slice(name.length, end)}`);
    rest = rest.slice(end + ITEM_SEPARATOR.length);
  }
  return items;
}

function sentName(name: string): string {
  return SENT_NAME_ESCAPES.reduce(
    (sent, [character, escape]) => sent.replaceAll(character, escape),
    name,
  );
}

/** The longest of `names` that `listed` names at `position`, as `name: reason`. */
function namedAt(listed: string, position: number, names: string[]): string | undefined {
  const named = names.filter((name) => listed.startsWith(`${name}: `, position));
  return named.sort((first, second) => second.length - first.length)[0];
}

/** Where the separator before the next named file is, or the end of `listed`. */
function nextItemStart(listed: string, from: number, names: string[]): number {
  let separator = listed.indexOf(ITEM_SEPARATOR, from);
  while (separator !== -1) {
    if (namedAt(listed, separator + ITEM_SEPARATOR.length, names) !== undefined) return separator;
    separator = listed.indexOf(ITEM_SEPARATOR, separator + 1);
  }
  return listed.length;
}

/** How a failed, cancelled or interrupted run ended, and whether its reading is kept. */
export function describeEnding(run: RunStatus): ErrorWords {
  const kept = hasReading(run)
    ? 'The reading of your files is kept: you can simulate the game again without reading the files again.'
    : 'The reading is not kept: import the files again to start over.';
  const isReading = run.phase === 'extraction';

  if (run.state === 'cancelled') {
    const step = isReading ? 'before the simulation' : 'while simulating the game';
    return { title: 'You stopped this run', text: `It stopped ${step}. ${kept}` };
  }
  if (run.state === 'interrupted') {
    const step = isReading ? 'reading the files' : 'simulating the game';
    return {
      title: 'The run stopped when InnerGames was closed',
      text: `It was ${step}. ${kept}`,
    };
  }
  const { title, text } = describeFailedStep(run);
  return { title: `The run stopped: ${title}`, text: `${text} ${kept}`, detail: run.error };
}

function describeFailedStep(run: RunStatus): { title: string; text: string } {
  if (run.phase === 'extraction') {
    return {
      title: 'the files could not be read',
      text: 'Something went wrong while reading the files, so there is no review.',
    };
  }
  if (run.analysis_validator === 1) {
    const tries = run.analysis_repair_rounds;
    const repaired = tries > 0 ? `, even after ${String(tries)} tries to fix it` : '';
    return {
      title: 'the simulation did not pass its checks',
      text: `It did not pass its checks${repaired}, so there is no review.`,
    };
  }
  return {
    title: 'the simulation did not finish',
    text: 'Something went wrong while simulating the game, so there is no review.',
  };
}

function describeMissingResult(run: RunStatus): ErrorWords {
  if (run.state !== 'running' && run.state !== 'waiting') return describeEnding(run);
  const title = 'The review is not ready yet';
  if (run.state === 'waiting') {
    return { title, text: 'This run waits for you. The review appears here after the simulation.' };
  }
  const step = run.phase === 'extraction' ? 'reading the files' : 'simulating the game';
  return { title, text: `This run is ${step}. The review appears here when it is done.` };
}

function describeBusy(busyGame = 'Another game', busyStarted?: string): ErrorWords {
  const started = busyStarted === undefined ? '' : ` started at ${formatTime(busyStarted)} and`;
  return {
    title: 'Another game is being read',
    text: `InnerGames works on one game at a time. ${busyGame}${started} is still running. Start this one when it is done.`,
  };
}

function unknownError(detail: string): ErrorWords {
  return {
    title: 'Something went wrong',
    text: 'Try again. If it stays like this, send the technical detail to the team.',
    detail,
  };
}
