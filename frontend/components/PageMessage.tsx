import type { ReactNode } from "react";
import { Card } from "./Card";
import styles from "./PageMessage.module.css";

/*
  A whole screen that says what happened and gives you a way on.

  Version 5 draws six screens and none of them is a missing state: no page
  for an address that does not exist, no page for a run that is not there,
  no page for a request that failed. That is normal for a wireframe, which
  shows the path that works. A real app spends part of its life off that
  path, so these states are built here rather than left to the browser's own
  error page or to the framework's red overlay.

  Nothing about it is invented visually. It is the welcome card, node
  452:195: one card, centred in Main, with a small label above a heading,
  one paragraph, and a row of controls. Same component, same tokens, same
  measure. A reader who has seen the welcome screen has already seen this
  screen's layout, which is the point.

  THE RULE IT FOLLOWS. Say what happened, say whether it is the reader's
  doing, and give one way on that is always safe. No apology, no blame, no
  code number on its own.
*/

interface PageMessageProps {
  /* The quiet line above the heading: "Not found", "Something went wrong". */
  eyebrow: string;
  title: string;
  children: ReactNode;
  /* Links or buttons. There should always be at least one. */
  actions: ReactNode;
}

export function PageMessage({
  eyebrow,
  title,
  children,
  actions,
}: PageMessageProps) {
  return (
    <div className={styles.centre}>
      <Card padding="lg" className={styles.card}>
        <p className={styles.eyebrow}>{eyebrow}</p>
        <h1 className={styles.title}>{title}</h1>
        <div className={styles.body}>{children}</div>
        <div className={styles.actions}>{actions}</div>
      </Card>
    </div>
  );
}
