import type { ReactNode } from 'react';
import { classNames } from './classNames';

type CardProps = {
  title?: ReactNode;
  /** Shown at the right of the title, such as a count or a label. */
  aside?: ReactNode;
  isCompact?: boolean;
  className?: string;
  children?: ReactNode;
};

/** A white box with a border, the main container of the screens. */
export function Card({ title, aside, isCompact, className, children }: CardProps) {
  const heading = title === undefined ? null : <h2 className="card-title">{title}</h2>;
  return (
    <section className={classNames('card', isCompact && 'card-compact', className)}>
      {aside === undefined ? (
        heading
      ) : (
        <div className="card-head">
          {heading}
          {aside}
        </div>
      )}
      {children}
    </section>
  );
}
