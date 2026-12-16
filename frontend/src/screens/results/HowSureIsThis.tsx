import type { Headline } from '../../api/types';
import { CaveatBox } from '../../components/CaveatBox';
import { formatCount, formatPercent } from '../../format/format';
import type { ResultsProps } from './resultsProps';

/** The "How sure is this" note in the side column. Issue #65. */
export function HowSureIsThis({ headline, playerCount }: ResultsProps) {
  return (
    <CaveatBox title="How sure is this">
      <p>
        {assumedDurations(headline)} {simulatedGames(headline, playerCount)}
      </p>
    </CaveatBox>
  );
}

/** How much of the estimate rests on durations nobody gave or timed. */
function assumedDurations({ timings }: Headline): string {
  const share = timings.assumed_share_of_play_time;
  if (share === null) return 'How much of the play time rests on assumed durations is not known.';
  if (share === 0) return 'No duration is assumed.';
  if (share < 1) return `${formatPercent(share)} of the play time rests on assumed durations.`;
  return timings.sessions.length === 0
    ? 'Every duration is assumed: nobody timed this game yet.'
    : 'Every duration is assumed.';
}

function simulatedGames(headline: Headline, playerCount: number): string {
  const row = headline.playtime.find((playtime) => playtime.player_count === playerCount);
  const games = row?.n_games;
  if (games === null || games === undefined) return 'Each figure is a range from simulated games.';
  return `Each figure is a range from ${formatCount(games)} simulated games per player count.`;
}
