import { useId } from 'react';
import './PlayTimeChart.css';
import { formatMinutes } from '../../format/format';
import { playTimeAxis, type PlayTimeAxis } from './playTimeAxis';
import { playTimeFigures } from './playTimeRows';
import { formatTolerance } from './playTimeWords';
import { PlayTimeRange } from './PlayTimeRange';
import type { ResultsProps } from './resultsProps';

/**
 * The play-time chart: per player count the range of the play time against the target, drawn in
 * SVG. Issue #67.
 */
export function PlayTimeChart({ headline, playerCount }: ResultsProps) {
  const titleId = useId();
  const { rows, tolerancePct } = playTimeFigures(headline);
  const axis = playTimeAxis(rows);
  const tolerance = tolerancePct === null ? null : formatTolerance(tolerancePct);
  return (
    <section className="card" aria-labelledby={titleId}>
      <div className="card-head">
        <h2 className="card-title" id={titleId}>
          How long a game takes
        </h2>
        {tolerance && <span className="range-label-target">target {tolerance}</span>}
      </div>
      <div className="range-chart">
        {rows.map((row) => (
          <PlayTimeRange
            key={row.playerCount}
            row={row}
            axis={axis}
            tolerancePct={tolerancePct}
            isCurrent={row.playerCount === playerCount}
          />
        ))}
        <AxisRow axis={axis} />
      </div>
      <p className="small muted mt-3">
        Bar: 8 in 10 simulated games end inside it. Mark: the middle game. Line: the target.
        {tolerance && ` Shaded: the target time ${tolerance}.`}
      </p>
    </section>
  );
}

/** The minutes under the chart, in the middle column of the rows. */
function AxisRow({ axis }: { axis: PlayTimeAxis }) {
  return (
    <div className="range-row" aria-hidden="true">
      <span />
      <div className="range-axis">
        {axis.ticks.map((minutes) => (
          <span key={minutes} style={{ left: axis.percentOf(minutes) }}>
            {formatMinutes(minutes)}
          </span>
        ))}
      </div>
      <span />
    </div>
  );
}
