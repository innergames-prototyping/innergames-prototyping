import type { KeyboardEvent, PointerEvent } from 'react';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { formatCount, formatDate, formatMinutes } from '../../format/format';
import type { ReplayClock } from './useReplayClock';

export const SPEEDS = [1, 10, 60];

/** How far the arrow keys move the replay, in seconds. */
const KEY_STEP_S = 60;

type ReplayControlsProps = {
  clock: ReplayClock;
  started: string;
  duration: number;
  /** Where the run waited for the person, in seconds since its start. */
  waits: number[];
};

/** Play, pause, speed and position of the replay. */
export function ReplayControls({ clock, started, duration, waits }: ReplayControlsProps) {
  const minutes = `at ${formatCount(Math.round(clock.elapsed / 60))} of ${formatMinutes(duration / 60)}`;
  return (
    <Card
      title={`Replay of the run of ${formatDate(started)}`}
      aside={<span className="muted num">{minutes}</span>}
    >
      <div className="replay mt-4">
        <Button onClick={() => clock.setIsPlaying(!clock.isPlaying)}>
          {clock.isPlaying ? 'Pause' : 'Play'}
        </Button>
        <SpeedSwitch speed={clock.speed} onSelect={clock.setSpeed} />
        <Scrubber clock={clock} duration={duration} waits={waits} label={minutes} />
        <Button
          variant="quiet"
          onClick={() => {
            clock.setElapsed(duration);
            clock.setIsPlaying(false);
          }}
        >
          Back to now
        </Button>
      </div>
      <p className="small muted mt-3">
        {waits.length > 0 && 'The line marks where the run waited for you. '}
        Nothing runs again: this is the recording.
      </p>
    </Card>
  );
}

function SpeedSwitch({ speed, onSelect }: { speed: number; onSelect: (speed: number) => void }) {
  return (
    <div className="switch" role="group" aria-label="Speed">
      {SPEEDS.map((option) => (
        <button
          key={option}
          type="button"
          className={option === speed ? 'switch-option is-current' : 'switch-option'}
          aria-pressed={option === speed}
          onClick={() => onSelect(option)}
        >
          {option}×
        </button>
      ))}
    </div>
  );
}

type ScrubberProps = Omit<ReplayControlsProps, 'started'> & { label: string };

/** The position of the replay: click or use the arrow keys to move it. */
function Scrubber({ clock, duration, waits, label }: ScrubberProps) {
  const share = (seconds: number) => `${String((seconds / Math.max(duration, 1)) * 100)}%`;
  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    clock.setElapsed(((event.clientX - box.left) / box.width) * duration);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const moves: Record<string, number> = {
      ArrowLeft: clock.elapsed - KEY_STEP_S,
      ArrowRight: clock.elapsed + KEY_STEP_S,
      Home: 0,
      End: duration,
    };
    const next = moves[event.key];
    if (next === undefined) return;
    event.preventDefault();
    clock.setElapsed(next);
  };
  return (
    <div
      className="scrubber"
      role="slider"
      tabIndex={0}
      aria-label="Position in the run"
      aria-valuemin={0}
      aria-valuemax={Math.round(duration)}
      aria-valuenow={Math.round(clock.elapsed)}
      aria-valuetext={label}
      onPointerDown={onPointerDown}
      onKeyDown={onKeyDown}
    >
      <span style={{ width: share(clock.elapsed) }} />
      {waits.map((wait) => (
        <em key={wait} style={{ left: share(wait) }} />
      ))}
      <b style={{ left: share(clock.elapsed) }} />
    </div>
  );
}
