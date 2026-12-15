import type { MissingNumbersResult } from '../../api/types';
import { useRunContext } from '../../run/RunContext';
import { WhatHappensNext } from '../../run/WhatHappensNext';
import { StopRunButton } from '../../components/StopRunButton';
import { DurationsCaveat } from './DurationsCaveat';
import type { SteeringForm } from './useSteering';
import { YourInputCard } from './YourInputCard';

type SideColumnProps = {
  form: SteeringForm;
  /** What the designer gave, a line each. */
  lines: string[];
  /** Unknown while the durations load or when they could not be opened. */
  durations?: MissingNumbersResult;
};

/** The steps, the designer's input with the start, where the durations come from, and the stop. */
export function SideColumn({ form, lines, durations }: SideColumnProps) {
  const { run, reload } = useRunContext();
  return (
    <div className="stack">
      <WhatHappensNext />
      <YourInputCard lines={lines} form={form} />
      {durations && <DurationsCaveat durations={durations} />}
      {/* The readers' cost is not shown here: at B the reading is kept, which the dialog says. */}
      <StopRunButton run={run} readersCost={null} onStopped={reload} />
    </div>
  );
}
