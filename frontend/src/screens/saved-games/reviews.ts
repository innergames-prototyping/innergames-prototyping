/**
 * The review figures of the done runs. Each run's headline loads on its own: one that is missing
 * or does not read leaves only that run without figures, never the whole page.
 */
import { getHeadline } from '../../api/runs';
import type { Headline } from '../../api/types';
import { headlineCards, type ResultCardContent } from '../../run/headlineCards';
import { formatCountOf } from '../../format/format';

/** The figures of one review at its largest player count, the count its results open on. */
export type ReviewFigures = {
  playerCount: number;
  typical: ResultCardContent;
  endsInTime: ResultCardContent;
  verdict: ResultCardContent;
};

/** Per run id: the figures, or null when the run has none to show. */
export type Reviews = Map<string, ReviewFigures | null>;

/** Loads the reviews of the runs in `runIds`, ids joined with a comma. */
export async function loadReviews(runIds: string, signal: AbortSignal): Promise<Reviews> {
  const ids = runIds.split(',');
  const figures = await Promise.all(ids.map((runId) => figuresOf(runId, signal)));
  return new Map(ids.map((runId, i) => [runId, figures[i] ?? null]));
}

async function figuresOf(runId: string, signal: AbortSignal): Promise<ReviewFigures | null> {
  let headline: Headline;
  try {
    headline = (await getHeadline(runId, signal)).headline;
  } catch (error) {
    if (signal.aborted) throw error;
    // The run shows its state without figures; its results screen says what went wrong.
    return null;
  }
  return reviewFigures(headline);
}

/** The cards of Results, at the player count Results opens on. */
function reviewFigures(headline: Headline): ReviewFigures | null {
  const playerCount = headline.player_counts.at(-1);
  if (playerCount === undefined) return null;
  const [typical, endsInTime, verdict] = headlineCards(headline, playerCount);
  if (typical === undefined || endsInTime === undefined || verdict === undefined) return null;
  return { playerCount, typical, endsInTime, verdict };
}

/** `28 min at 4 players, short`, or null without a typical playtime. */
export function reviewLine(figures: ReviewFigures | null | undefined): string | null {
  if (!figures || figures.typical.value === null) return null;
  const verdict = figures.verdict.value === null ? '' : `, ${figures.verdict.value.toLowerCase()}`;
  return `${figures.typical.value} at ${players(figures.playerCount)}${verdict}`;
}

/** `4 players` */
export function players(count: number): string {
  return formatCountOf(count, 'player');
}

/** The review of one run as a screen part has it: still loading, none, or its figures. */
export type Review = ReviewFigures | null | 'loading';
