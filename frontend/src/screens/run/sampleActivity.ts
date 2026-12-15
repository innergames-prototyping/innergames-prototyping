/** A made-up activity of a run, for the tests of the Logbook and the replay. */
import type { ActivityFeed, Design, Kind, LogEntry, Region, Round } from '../../api/types';
import { RUN_ID } from '../../test/samples';

const STARTED = Date.UTC(2026, 11, 11, 13, 1);

/** The time `minutes` after the start of the run. */
export function atMinute(minutes: number): string {
  return new Date(STARTED + minutes * 60_000).toISOString();
}

export function sampleEntry(minute: number, changes: Partial<LogEntry> = {}): LogEntry {
  return {
    at: atMinute(minute),
    until: null,
    round: 1,
    actor: 'ai',
    is_subagent: false,
    kind: 'message',
    text: 'A line',
    result: '',
    tool: null,
    commands: [],
    input: '',
    output: '',
    is_cut: false,
    is_error: false,
    target: null,
    images: [],
    ...changes,
  };
}

export function sampleDesign(id: string, title: string, changes: Partial<Design> = {}): Design {
  return {
    id,
    items: [],
    copies: 1,
    image: `work/skill/work/items/${id} front.png`,
    back: null,
    state: 'agree',
    kind: 'room_card',
    title,
    text: null,
    fields: {},
    reads: [],
    agreed: [],
    votes: [],
    at: atMinute(6),
    read_at: atMinute(11),
    ...changes,
  };
}

const ROUND_NAMES = ['Look through', 'Cut out', 'Read', 'Check', 'Deliver'];

/** The five rounds; those before `current` are done, the later ones wait. */
export function sampleRounds(current: number, startMinutes = [0, 5, 10, 25, 33]): Round[] {
  return ROUND_NAMES.map((name, i) => {
    const number = i + 1;
    const state = number < current ? 'done' : number === current ? 'active' : 'waiting';
    const next = startMinutes[i + 1];
    return {
      number,
      name,
      doing: name,
      state,
      started: number <= current ? atMinute(startMinutes[i] ?? 0) : null,
      ended: state === 'done' && next !== undefined ? atMinute(next) : null,
    };
  });
}

const LOG: LogEntry[] = [
  sampleEntry(2, { text: 'Three PDFs: a rulebook and two sheets.' }),
  sampleEntry(5, {
    round: 2,
    actor: 'tool',
    kind: 'tool_call',
    tool: 'Bash',
    commands: ['group'],
    text: 'Puts identical pieces together',
    result: '6 pieces are 3 different designs',
    input: 'python extract.py group',
    output: '6 items -> 3 designs',
  }),
  sampleEntry(10, {
    round: 3,
    actor: 'tool',
    kind: 'tool_call',
    commands: ['read'],
    text: 'Sends every design and rules block to the readers',
  }),
  sampleEntry(11, { round: 3, actor: 'readers', kind: 'read', target: 'd001' }),
  sampleEntry(12, { round: 3, actor: 'readers', kind: 'read', target: 'region 0' }),
  sampleEntry(13, { round: 3, actor: 'readers', kind: 'read', target: 'd002' }),
];

const DESIGNS: Design[] = [
  sampleDesign('d001', 'Spike Trap Card', { copies: 2 }),
  sampleDesign('d002', 'Fire Exit Card', { state: 'disagree', read_at: atMinute(13) }),
  sampleDesign('d003', 'Turret', { copies: 3, state: 'unread', read_at: null, title: null }),
];

const KINDS: Kind[] = [
  {
    id: 'room_card',
    name: 'Room Card',
    description: '',
    designs: 2,
    copies: 3,
    in_rules: null,
    image: 'work/skill/work/items/d001 front.png',
    at: atMinute(8),
  },
  {
    id: 'die',
    name: 'Six-sided Die',
    description: '',
    designs: 0,
    copies: 0,
    in_rules: 2,
    image: null,
    at: atMinute(8),
  },
];

const REGIONS: Region[] = [
  {
    number: 0,
    document: 'Rulebook',
    page: 3,
    image: 'work/skill/work/rules/region_00.png',
    text: 'Each player takes one turn.',
    is_final: false,
    state: 'agree',
    reads: [],
    at: atMinute(9),
    read_at: atMinute(12),
  },
];

const MOMENT: ActivityFeed['moment'] = {
  started: atMinute(0),
  shown: atMinute(15),
  elapsed_s: 900,
  duration_s: null,
  ended: false,
};

const TIME_LEFT: ActivityFeed['time_left'] = {
  low_min: 6,
  high_min: 9,
  ready_from: atMinute(21),
  ready_to: atMinute(24),
  basis: 'The time left comes from 31 earlier runs.',
  is_over: false,
};

const COUNTS: ActivityFeed['counts'] = {
  pages: 5,
  items: 6,
  designs: 3,
  designs_read: 2,
  regions: 2,
  regions_read: 1,
  flags_open: 0,
};

/** A run that reads its pieces: round 3, two designs read, one not yet. */
export function sampleActivity(changes: Partial<ActivityFeed> = {}): ActivityFeed {
  return {
    schema_version: 1,
    run_id: RUN_ID,
    state: 'running',
    source_run: null,
    skill_version: 'fixture',
    agent_model: 'opus',
    title: 'Lethal Dungeon',
    moment: MOMENT,
    parts: [{ name: 'log', state: 'ok', reason: '' }],
    rounds: sampleRounds(3),
    time_left: TIME_LEFT,
    counts: COUNTS,
    log: LOG,
    documents: [],
    items: [],
    designs: DESIGNS,
    kinds: KINDS,
    regions: REGIONS,
    flags: [],
    check_output: null,
    cost: { steps: [], readers_usd: 0.94, readers_known_usd: 0.94, session_usd: null },
    results: [],
    files: [],
    ...changes,
  };
}
