import { useEffect, useState } from 'react';

/** How often the clock moves, in ms. */
const TICK_MS = 250;

export type ReplayClock = {
  /** Seconds since the start of the run. */
  elapsed: number;
  isPlaying: boolean;
  /** Seconds of the run per second. */
  speed: number;
  setElapsed: (elapsed: number) => void;
  setIsPlaying: (isPlaying: boolean) => void;
  setSpeed: (speed: number) => void;
};

/** The clock of a replay, kept in the page: play, pause, speed and position. */
export function useReplayClock(duration: number, startSpeed: number): ReplayClock {
  const [elapsed, setElapsedState] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [speed, setSpeed] = useState(startSpeed);
  const isOver = elapsed >= duration;

  useEffect(() => {
    if (!isPlaying || isOver) return;
    const timer = setInterval(() => {
      setElapsedState((before) => Math.min(duration, before + (speed * TICK_MS) / 1000));
    }, TICK_MS);
    return () => {
      clearInterval(timer);
    };
  }, [isPlaying, isOver, speed, duration]);

  const setElapsed = (next: number) => {
    setElapsedState(Math.min(duration, Math.max(0, next)));
  };
  return {
    elapsed: Math.min(elapsed, duration),
    isPlaying: isPlaying && !isOver,
    speed,
    setElapsed,
    setIsPlaying,
    setSpeed,
  };
}
