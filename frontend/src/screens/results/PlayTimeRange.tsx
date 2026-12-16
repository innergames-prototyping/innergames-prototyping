import { useState } from 'react';
import { formatMinutes } from '../../format/format';
import type { PlayTimeAxis } from './playTimeAxis';
import type { PlayTimeRow } from './playTimeRows';
import { describePlayTime, formatMinuteRange, formatPlayers, playTimeTip } from './playTimeWords';

type PlayTimeRangeProps = {
  row: PlayTimeRow;
  axis: PlayTimeAxis;
  tolerancePct: number | null;
  isCurrent: boolean;
};

/**
 * One player count of the play-time chart: the 10th to 90th percentile as a bar, the median as a
 * mark, the target as a line and the target ± the tolerance as a band. Its values show on hover
 * and on focus.
 */
export function PlayTimeRange({ row, axis, tolerancePct, isCurrent }: PlayTimeRangeProps) {
  const [isHovered, setIsHovered] = useState(false);
  const [isFocused, setIsFocused] = useState(false);
  const label = formatPlayers(row.playerCount);
  return (
    <div
      className={isCurrent ? 'range-row is-current' : 'range-row'}
      role="img"
      tabIndex={0}
      aria-label={describePlayTime(row, tolerancePct)}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onFocus={() => setIsFocused(true)}
      onBlur={() => setIsFocused(false)}
    >
      <span className={isCurrent ? 'strong' : 'muted'}>{label}</span>
      <div className="range-track">
        <RangeShapes row={row} axis={axis} />
        {(isHovered || isFocused) && <RangeTip row={row} axis={axis} tolerancePct={tolerancePct} />}
      </div>
      <span className="small num">
        {formatMinuteRange(row.shortEnd, row.longEnd)}
        <br />
        <span className="muted">target {formatMinutes(row.target)}</span>
      </span>
    </div>
  );
}

function RangeShapes({ row, axis }: Pick<PlayTimeRangeProps, 'row' | 'axis'>) {
  const { band, target, shortEnd, longEnd, middle } = row;
  const at = axis.percentOf;
  return (
    <svg className="range-svg" aria-hidden="true" focusable="false">
      {band && (
        <>
          <rect className="range-svg-band" x={at(band.low)} width={at(band.high - band.low)} />
          <line className="range-svg-edge" x1={at(band.low)} x2={at(band.low)} y2="100%" />
          <line className="range-svg-edge" x1={at(band.high)} x2={at(band.high)} y2="100%" />
        </>
      )}
      {target !== null && <rect className="range-svg-target" x={at(target)} />}
      {shortEnd !== null && longEnd !== null && (
        <rect className="range-svg-bar" x={at(shortEnd)} width={at(longEnd - shortEnd)} />
      )}
      {middle !== null && <rect className="range-svg-median" x={at(middle)} />}
    </svg>
  );
}

function RangeTip({ row, axis, tolerancePct }: Omit<PlayTimeRangeProps, 'isCurrent'>) {
  const anchor = row.middle ?? row.target;
  return (
    <span
      className="range-tip small"
      style={anchor === null ? undefined : { left: axis.percentOf(anchor) }}
    >
      {playTimeTip(row, tolerancePct).map((line) => (
        <span key={line}>{line}</span>
      ))}
    </span>
  );
}
