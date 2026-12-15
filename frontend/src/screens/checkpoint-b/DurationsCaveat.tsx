import type { MissingNumbersResult } from '../../api/types';
import { CaveatBox } from '../../components/CaveatBox';

type DurationsCaveatProps = { durations: MissingNumbersResult };

/** Where the durations of the simulation come from. */
export function DurationsCaveat({ durations }: DurationsCaveatProps) {
  const { rows } = durations;
  if (rows.length === 0) {
    return (
      <CaveatBox title="Every duration is yours">
        <p>The simulation uses the times you gave for every action.</p>
      </CaveatBox>
    );
  }
  if (rows.some((row) => row.value_source === 'inferred')) {
    return (
      <CaveatBox title="Some durations are scaled from your times">
        <p>
          The analysis scaled the actions you did not time from the ones you did. Your numbers
          replace them in the review.
        </p>
      </CaveatBox>
    );
  }
  return (
    <CaveatBox title="Every duration is assumed">
      <p>Nobody timed this game yet. Your numbers replace the assumed ones in the review.</p>
    </CaveatBox>
  );
}
