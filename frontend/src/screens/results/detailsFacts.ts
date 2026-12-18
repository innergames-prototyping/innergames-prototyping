/**
 * What the Details tab shows, from `headline.json` and the run status. The facts are placeholders
 * that will be revisited with the simulation's output, so the whole mapping stays in this one file.
 */
import type { Headline, RunStatus } from '../../api/types';
import { formatCost, formatCount, formatCountOf } from '../../format/format';
import type { Fact } from './FactList';

export type Untested = Headline['untested'][number];

const CLOCKS: Record<string, string> = {
  low: 'lowest of three',
  typical: 'middle of three',
  high: 'highest of three',
  sampled: 'drawn per action',
};

const DATE_TIME = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

/** The card "Behind this result": how the result was made, for the chosen player count. */
export function behindThisResult(headline: Headline, run: RunStatus, playerCount: number): Fact[] {
  return [
    { label: 'Games simulated', value: count(headline.games_executed) },
    { label: 'Engine version', value: engineVersion(headline, playerCount) },
    { label: 'Questions for the designer', value: formatCount(headline.designer_questions.length) },
    { label: 'Checks', value: checks(run) },
    { label: 'Clock used', value: CLOCKS[headline.headline_clock] ?? headline.headline_clock },
    { label: 'Last run', value: run.finished ? DATE_TIME.format(new Date(run.finished)) : null },
    { label: 'Cost', value: cost(run) },
  ];
}

/** The card "What was tested": counts of what the simulation tried. */
export function whatWasTested(headline: Headline): Fact[] {
  const readings = headline.interpretations;
  const tested = readings.filter((reading) => reading.tested_arm_ids.length > 0);
  return [
    {
      label: 'Rule readings tested',
      value: `${formatCount(tested.length)} of ${formatCount(readings.length)}`,
    },
    { label: 'Alternatives simulated', value: formatCount(headline.d8_arms.length) },
  ];
}

/** A reason as a sentence: the analysis writes it in lower case, without a full stop. */
export function asSentence(reason: string): string {
  const sentence = reason.charAt(0).toUpperCase() + reason.slice(1);
  return /[.!?]$/.test(sentence) ? sentence : `${sentence}.`;
}

function count(value: number | null): string | null {
  return value === null ? null : formatCount(value);
}

/** The last engine, and the engine of the chosen player count's figures when it differs. */
function engineVersion(headline: Headline, playerCount: number): string {
  const final = headline.engine_version_final;
  const row = headline.playtime.find((playtime) => playtime.player_count === playerCount);
  const used = row?.engine_version;
  return used === undefined || used === final ? final : `${final}, figures from ${used}`;
}

/** The validator's exit code and the repair rounds it took. Without a code it is unknown. */
function checks(run: RunStatus): string | null {
  const code = run.analysis_validator;
  if (code === null || code === undefined) return null;
  if (code !== 0) return 'Not passed';
  const rounds = run.analysis_repair_rounds;
  if (rounds === 0) return 'Passed, no repairs needed';
  return `Passed after ${formatCountOf(rounds, 'repair round')}`;
}

/**
 * The reading, its readers, the analysis and the Supervisor together. A run that reused a reading
 * paid only for the analysis and the Supervisor. An unknown part makes the sum a lower bound.
 */
function cost(run: RunStatus): string | null {
  if (run.source_run && run.analysis_cost_usd === null) return null;

  const paid = [run.analysis_cost_usd, run.supervisor_cost_usd];
  const parts = run.source_run ? paid : [run.agent_cost_usd, run.reads_cost_usd, ...paid];
  const known = parts.filter((part): part is number => part !== null && part !== undefined);
  if (known.length === 0) return null;
  const total = formatCost(known.reduce((sum, part) => sum + part, 0));
  const bounded = known.length < parts.length ? `at least ${total}` : total;
  return run.source_run ? `${bounded}, reading reused` : bounded;
}
