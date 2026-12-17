import type { Headline, RunStatus } from '../../api/types';

/** What every part of the results gets. A part loads anything else it needs itself. */
export type ResultsProps = {
  run: RunStatus;
  /** `headline.json` of the run: `GET /api/v1/runs/{id}/headline`. */
  headline: Headline;
  /** The player count chosen in the header. One of `headline.player_counts`. */
  playerCount: number;
};
