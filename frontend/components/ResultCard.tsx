import type { ReactNode } from "react";
import styles from "./ResultCard.module.css";

/*
  The card every result view is built from: a 15px heading, an optional note
  on the right of that heading, and whatever the view puts inside.

  Four of the five views draw exactly this shape at exactly these
  measurements, so it is one component rather than four copies:

    Chart / playtime distribution   node 455:259
    Assumption list                 node 455:326
    Run details                     node 455:360
    Fairness                        node 482:349

  The fifth, the playtime table, is deliberately not this card. Figma gives
  it a tighter inset and the smaller control radius, and no heading at all,
  so forcing it in here would mean a prop for every difference.

  The heading level is a prop because the card sits under the page title on
  one screen and under a section heading on another, and heading order has to
  stay in order down the page.
*/

interface ResultCardProps {
  title: string;
  /** The quiet line on the right of the heading, such as "target line at XX min". */
  note?: ReactNode;
  tone?: "plain" | "accent";
  headingLevel?: 2 | 3 | 4;
  children: ReactNode;
}

export function ResultCard({
  title,
  note,
  tone = "plain",
  headingLevel = 3,
  children,
}: ResultCardProps) {
  const Heading = `h${headingLevel}` as const;

  return (
    <section className={`${styles.card} ${tone === "accent" ? styles.accent : ""}`}>
      <div className={styles.head}>
        <Heading className={styles.title}>{title}</Heading>
        {note ? <p className={styles.note}>{note}</p> : null}
      </div>
      {children}
    </section>
  );
}
