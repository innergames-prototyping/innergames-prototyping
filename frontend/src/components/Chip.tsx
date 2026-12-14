import type { ReactNode } from 'react';
import { classNames } from './classNames';

type ChipProps = {
  /** Without a variant the chip is cream. */
  variant?: 'plain' | 'strong' | 'current' | 'tint' | 'yellow';
  children: ReactNode;
};

/** A small label, such as "Assumed" or the state of a run. */
export function Chip({ variant, children }: ChipProps) {
  return <span className={classNames('chip', variant && `chip-${variant}`)}>{children}</span>;
}
