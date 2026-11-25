import type { Progress, RunStatus } from '../progress/types'
import type { Activity, Estimate, RunEvent } from './types'

// The five rounds of the skill, in the words a designer would use.
export const STAGES = [
  {
    name: 'Looking through your files',
    short: 'Look through',
    explain:
      'Every PDF page becomes an image. The AI looks at a few sheets of each file to see what it holds: cards, a board, a rulebook.',
  },
  {
    name: 'Cutting out the pieces',
    short: 'Cut out',
    explain:
      'Every card, tile and board is cut out of the pages. Identical cards are put together, and the AI checks the cuts on pages with outlines drawn on them.',
  },
  {
    name: 'Reading every card',
    short: 'Read',
    explain:
      'A team of readers, small AI calls that work side by side, reads each card design at least twice, and the rulebook block by block. Where readers disagree, a card is read again.',
  },
  {
    name: 'Double-checking',
    short: 'Check',
    explain:
      "The readers' answers are compared with each other and with the PDF's own text. The AI looks into what doesn't add up and fixes it.",
  },
  {
    name: 'Writing it down',
    short: 'Deliver',
    explain:
      'The list of components and the rules text are written as components.json and rules.txt, and checked to be complete and valid.',
  },
]

export function currentStage(progress: Progress) {
  const i = progress.stages.findIndex((s) => s.state === 'active')
  return i === -1 ? STAGES.length : i
}

export function minutes(m: number) {
  if (m < 1) return 'under a minute'
  return `${Math.round(m)} min`
}

export function clock(m: number) {
  const s = Math.max(0, Math.round(m * 60))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export function timeOfDay(iso: string | Date) {
  return new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
}

export function remaining(e: Estimate) {
  if (e.over) return 'Taking longer than usual'
  if (e.high <= 1) return 'Less than a minute left'
  const lo = Math.max(1, Math.round(e.low))
  const hi = Math.max(lo + 1, Math.round(e.high))
  return `About ${lo} to ${hi} min left`
}

export function readyAround(e: Estimate) {
  const at = (m: number) => timeOfDay(new Date(Date.now() + m * 60000))
  return e.over ? null : `Ready between ${at(e.low)} and ${at(e.high)}`
}

export function cost(status: RunStatus) {
  return `$${(status.agent_cost_usd + status.reads_cost_usd).toFixed(2)}`
}

export function count(progress: Progress, id: string) {
  return progress.counts.find((c) => c.id === id)
}

export function runState(status: RunStatus, progress: Progress) {
  if (progress.finished && status.results.length)
    return 'Done: components.json and rules.txt are ready'
  if (status.state === 'running') return null
  return status.state === 'failed' ? `Stopped: ${status.error}` : `Run ${status.state}`
}

export function gameName(status: RunStatus, activity: Activity) {
  return activity.title ?? status.files.map((f) => f.replace(/\.pdf$/i, '')).join(', ')
}

export function latest(activity: Activity, n: number, skip: RunEvent['kind'][] = ['reads']) {
  return activity.events
    .filter((e) => !skip.includes(e.kind))
    .slice(-n)
    .reverse()
}

export const ACTORS: Record<RunEvent['kind'], string> = {
  says: 'The AI says',
  runs: 'The AI starts',
  result: 'The tool reports',
  looks: 'The AI looks',
  notes: 'The AI notes',
  files: 'Made',
  reads: 'A reader read',
  check: 'Comparison',
  delivered: 'Delivered',
}

// The first lines of what the AI wrote, without markdown marks, up to a table if it has one.
export function plain(text: string, max = 260) {
  const lines = text.split('\n')
  const table = lines.findIndex((l) => l.trim().startsWith('|'))
  const kept = table > 0 ? lines.slice(0, table) : lines
  const flat = kept
    .join('\n')
    .replace(/^\s*[-*] /gm, '· ')
    .replace(/[*`#]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
  return flat.length > max ? flat.slice(0, max - 1) + '…' : flat
}
