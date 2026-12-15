import type { ReactNode } from 'react';

type PlaceholderProps = {
  /** The title of the part, as in its design. */
  title: string;
  /** The issue that builds it: "#67". */
  issue: string;
  children?: ReactNode;
};

/** Holds the place of a part that an issue still builds. Delete it with the last placeholder. */
export function Placeholder({ title, issue, children }: PlaceholderProps) {
  return (
    <section className="card" data-placeholder={issue}>
      <h2 className="card-title">{title}</h2>
      <p className="muted">Not built yet: issue {issue}.</p>
      {children}
    </section>
  );
}
