/**
 * What the Outcome tab shows, from the `outcome` rows of `headline.json`. The figures are
 * placeholders that will be revisited with the simulation's output, so the whole mapping stays in
 * this one file.
 */
import type { Headline, Outcome } from '../../api/types';
import { formatPercent } from '../../format/format';
import type { Fact } from './FactList';

/** A figure card. A `value` of null is unknown: the card shows a dash, never 0. */
export type OutcomeFigure = { label: string; value: string | null; sub: string };

export type OutcomeFigures = {
  mode: string;
  figures: OutcomeFigure[];
  /** The seat and the role that win most and least, then the ones whose share is unknown. */
  winLines: string[];
  perGame: Fact[];
  /** Some figure shows its interval in brackets. */
  hasInterval: boolean;
};

type Ci95 = Outcome['team_success_share']['ci95'];
type WinShare = { name: string; share: number | null; ci95: Ci95; fair: number | null };

const NOT_APPLICABLE = 'n/a';
const MODES: Record<string, string> = {
  competitive: 'Competitive game',
  cooperative: 'Cooperative game',
  no_winner: 'Game without a winner',
};

/** The outcome for one player count, or null when the result has no row for it. */
export function outcomeFigures(headline: Headline, playerCount: number): OutcomeFigures | null {
  const row = headline.outcome.find((outcome) => outcome.player_count === playerCount);
  if (!row) return null;
  const seats = row.win_share_by_seat.map((seat) => ({
    ...seat,
    name: `Seat ${String(seat.seat)}`,
  }));
  const roles = row.win_share_by_role.map((role) => ({ ...role, name: readable(role.role) }));
  const winLines = [...mostAndLeast(seats), ...mostAndLeast(roles)].map(winLine);
  const teamInterval = interval(row.team_success_share.ci95);
  const hasWinInterval = [...seats, ...roles].some((share) => interval(share.ci95) !== null);
  return {
    mode: MODES[row.mode] ?? readable(row.mode),
    figures: [teamFinished(row, teamInterval), tiedGames(row), winningScore(row)],
    winLines,
    perGame: [
      { label: 'Score per player', value: oneDecimal(row.score_per_player_mean) },
      {
        label: 'Players who end without points',
        value: oneDecimal(row.players_with_zero_score_per_game_mean),
      },
      {
        label: 'Players who lose all lives',
        value: oneDecimal(row.players_reaching_zero_lives_per_game_mean),
      },
    ],
    hasInterval: (isCooperative(row) && teamInterval !== null) || hasWinInterval,
  };
}

function isCooperative(row: Outcome): boolean {
  return row.mode === 'cooperative';
}

/** Ties and a winning score exist only when players play against each other. */
function isCompetitive(row: Outcome): boolean {
  return row.mode === 'competitive';
}

function teamFinished(row: Outcome, teamInterval: string | null): OutcomeFigure {
  const label = 'Team finished';
  if (!isCooperative(row)) return notApplicable(label);
  const { share } = row.team_success_share;
  const sub = teamInterval === null ? 'of games' : `of games (${teamInterval})`;
  return { label, value: share === null ? null : formatPercent(share), sub };
}

function tiedGames(row: Outcome): OutcomeFigure {
  const label = 'Tied games';
  if (!isCompetitive(row)) return notApplicable(label);
  const value = row.tie_share === null ? null : formatPercent(row.tie_share);
  return { label, value, sub: 'competitive games only' };
}

function winningScore(row: Outcome): OutcomeFigure {
  const label = 'Winning score';
  if (!isCompetitive(row)) return notApplicable(label);
  const score = row.winning_score_median;
  const value = score === null ? null : String(Math.round(score * 10) / 10);
  return { label, value, sub: 'middle game, competitive only' };
}

function notApplicable(label: string): OutcomeFigure {
  return { label, value: NOT_APPLICABLE, sub: 'not applicable for this game' };
}

/** The highest and the lowest known share, then every unknown one. */
function mostAndLeast(shares: WinShare[]): WinShare[] {
  const known = shares
    .filter((share) => share.share !== null)
    .toSorted((first, second) => (second.share ?? 0) - (first.share ?? 0));
  const unknown = shares.filter((share) => share.share === null);
  const extremes = known.length > 1 ? [known[0], known[known.length - 1]] : known;
  return [...extremes.filter((share) => share !== undefined), ...unknown];
}

function winLine({ name, share, ci95, fair }: WinShare): string {
  if (share === null) return `${name}: how often it wins is not known`;
  const range = interval(ci95);
  const bracket = range === null ? '' : ` (${range})`;
  const fairShare = fair === null ? '' : `, fair share is ${formatPercent(fair)}`;
  return `${name} wins ${formatPercent(share)} of games${bracket}${fairShare}`;
}

/** The 95% interval of a share as `43–49%`, or null when an end is unknown. */
function interval(ci95: Ci95): string | null {
  const [low, high] = ci95 ?? [];
  if (low === null || low === undefined || high === null || high === undefined) return null;
  return `${formatPercent(low).replace('%', '')}–${formatPercent(high)}`;
}

function oneDecimal(value: number | null): string | null {
  return value === null ? null : value.toFixed(1);
}

/** `teleporter_yellow` as `Teleporter yellow`. */
function readable(name: string): string {
  const words = name.replaceAll('_', ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}
