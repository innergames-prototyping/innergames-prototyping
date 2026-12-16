import type { ReactNode } from 'react';
import { classNames } from './classNames';

type CaveatBoxProps = {
  title: ReactNode;
  /** An error or a warning: the box gets the accent bar and is announced. */
  isAlert?: boolean;
  /** Buttons, shown in a row under the text. */
  actions?: ReactNode;
  className?: string;
  children?: ReactNode;
};

/** A cream box for a caveat, a note or an error. The base design has no red. */
export function CaveatBox({ title, isAlert, actions, className, children }: CaveatBoxProps) {
  return (
    <div
      className={classNames('caveat', isAlert && 'is-alert', className)}
      role={isAlert ? 'alert' : undefined}
    >
      <p className="caveat-title">{title}</p>
      {children}
      {actions === undefined ? null : <div className="row">{actions}</div>}
    </div>
  );
}
