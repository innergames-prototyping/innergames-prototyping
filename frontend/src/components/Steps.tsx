import type { ReactNode } from 'react';
import { classNames } from './classNames';

/** A step. `runSteps` gives the steps of a run in this shape. */
export type StepItem = {
  label: ReactNode;
  /** Without a state, a step is shown as a next step. */
  state?: 'done' | 'current' | 'next';
  /** The run waits for the designer at this step. */
  isYou?: boolean;
};

type StepsProps = {
  steps: StepItem[];
  /** Yellow badges, as on Saved games, or orange badges for a ranked list. */
  variant?: 'yellow' | 'ranked';
};

/** Numbered steps, with the done ones and the current one marked. */
export function Steps({ steps, variant }: StepsProps) {
  return (
    <ol className={classNames('steps', variant && `steps-${variant}`)}>
      {steps.map((step, index) => (
        <li
          key={index}
          className={classNames(
            'step',
            step.state === 'done' && 'is-done',
            step.state === 'current' && 'is-current',
            step.isYou && 'is-you',
          )}
          aria-current={step.state === 'current' ? 'step' : undefined}
        >
          <span className="step-badge">{index + 1}</span>
          <span className="step-label">{step.label}</span>
        </li>
      ))}
    </ol>
  );
}
