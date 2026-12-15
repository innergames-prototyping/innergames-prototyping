/**
 * The Logbook of the analysis, from the run's events: what the AI said and ran, in a few words.
 * Calls in a row become one line: the files it wrote, or the commands it ran.
 */
import type { RunEvent, RunStatus } from '../../api/types';
import type { Actor } from './ActorLabel';
import { readToolCall } from './toolCall';
import { formatCountOf } from '../../format/format';

export type AnalysisLine = {
  at: string;
  actor: Actor;
  text: string;
  /** The names of the files a group of `Write` calls wrote. */
  files?: string[];
  /** The commands of a group of calls, or the whole of a long text. */
  detail?: { label: string; text: string };
};

export type AnalysisPart = { lines: AnalysisLine[]; from?: string; to?: string };

/** The analysis in two parts when the run stops at checkpoint B: before it and after it. */
export type AnalysisParts = {
  build?: AnalysisPart;
  /** When the person continued at checkpoint B. */
  checkedB?: string;
  simulate?: AnalysisPart;
};

type Group = 'files' | 'commands';
type Command = { words?: string; raw?: string };
type Draft = AnalysisLine & { group?: Group; items?: string[]; commands?: Command[] };

const SHORT_TEXT = 160;

/** The events of the analysis as lines, split at checkpoint B. Lines are newest first. */
export function analysisParts(run: RunStatus, events: RunEvent[]): AnalysisParts {
  const analysis = eventsOfAnalysis(events);
  if (run.phase !== 'analysis' && analysis.length === 0) return {};
  if (!run.verify.includes('B')) return { simulate: part(analysis) };

  const reachedB = analysis.findIndex(isCheckpointB('checkpoint_reached'));
  if (reachedB === -1) return { build: part(analysis) };
  const continued = analysis.find(isCheckpointB('checkpoint_continued'));
  const after = continued ? analysis.slice(analysis.indexOf(continued) + 1) : [];
  return {
    build: part(analysis.slice(0, reachedB + 1)),
    checkedB: continued?.at,
    simulate: continued ? part(after) : undefined,
  };
}

const isCheckpointB = (kind: RunEvent['kind']) => (event: RunEvent) =>
  event.kind === kind && event.checkpoint === 'B';

function eventsOfAnalysis(events: RunEvent[]): RunEvent[] {
  const start = events.findIndex(
    (event) => event.kind === 'phase_started' && event.phase === 'analysis',
  );
  return start === -1 ? [] : events.slice(start);
}

function part(events: RunEvent[]): AnalysisPart {
  return { lines: analysisLines(events).reverse(), from: events[0]?.at, to: events.at(-1)?.at };
}

/** The lines of `events`, oldest first. */
export function analysisLines(events: RunEvent[]): AnalysisLine[] {
  const drafts: Draft[] = [];
  for (const event of events) {
    const draft = lineOf(event);
    const last = drafts.at(-1);
    if (draft === null) continue;
    if (draft.group !== undefined && last?.group === draft.group) {
      last.items = [...(last.items ?? []), ...(draft.items ?? [])];
      last.commands = [...(last.commands ?? []), ...(draft.commands ?? [])];
    } else {
      drafts.push(draft);
    }
  }
  return drafts.map(finish);
}

function lineOf(event: RunEvent): Draft | null {
  const { at, text } = event;
  switch (event.kind) {
    case 'text':
      return said(at, text);
    case 'tool_call':
      return toolCall(at, text);
    case 'repair_started':
      return { at, actor: 'ai', text: repairWords(text) };
    case 'run_finished':
      return { at, actor: 'tool', text: 'The checks passed. The review is ready.' };
    case 'run_failed':
      return { at, actor: 'tool', text: `The run stopped: ${text}` };
    case 'run_cancelled':
      return { at, actor: 'you', text: 'Stopped the run' };
    default:
      return null;
  }
}

function said(at: string, text: string): Draft {
  const [first = ''] = text.trim().split('\n');
  const isShort = first === text.trim() && text.length <= SHORT_TEXT;
  if (isShort) return { at, actor: 'ai', text: first };
  const shown = first.length > SHORT_TEXT ? `${first.slice(0, SHORT_TEXT - 1)}…` : first;
  return { at, actor: 'ai', text: shown, detail: { label: 'Show all', text } };
}

/** A tool call in words. A call that says nothing, such as a handback, has no line. */
function toolCall(at: string, text: string): Draft | null {
  const call = readToolCall(text);
  if (call.tool === 'Write' || call.tool === 'Edit') {
    return { at, actor: 'tool', text: '', group: 'files', items: [call.file ?? 'a file'] };
  }
  const words = call.words ?? (call.file === undefined ? undefined : `${call.tool} ${call.file}`);
  if (words === undefined && call.raw === undefined) return null;
  return { at, actor: 'tool', text: '', group: 'commands', commands: [{ words, raw: call.raw }] };
}

function finish(draft: Draft): AnalysisLine {
  const { group, items = [], commands = [], ...line } = draft;
  if (group === 'files') {
    const count = items.length;
    return {
      ...line,
      text: `Wrote ${formatCountOf(count, 'file')}`,
      files: items,
    };
  }
  if (group === 'commands') return { ...line, ...commandWords(commands) };
  return line;
}

/** One command says what it does; raw shell text only ever goes under "Technical detail". */
function commandWords(commands: Command[]): Pick<AnalysisLine, 'text' | 'detail'> {
  const [only] = commands;
  if (commands.length === 1 && only !== undefined) {
    const detail = only.raw === undefined ? undefined : technical(only.raw);
    return { text: only.words === undefined ? 'Ran a command' : capital(only.words), detail };
  }
  const listed = commands.map((command) => command.words ?? command.raw ?? '').join('\n');
  return { text: `Ran ${String(commands.length)} commands`, detail: technical(listed) };
}

const technical = (text: string) => ({ label: 'Technical detail', text });

/** `repair 1/2: M7, H7` as `Repair 1 of 2: fixing the failed checks M7, H7`. */
function repairWords(text: string): string {
  const match = /^repair (\d+)\/(\d+): (.*)$/.exec(text);
  if (match === null) return capital(text);
  return `Repair ${match[1] ?? ''} of ${match[2] ?? ''}: fixing the failed checks ${match[3] ?? ''}`;
}

function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
