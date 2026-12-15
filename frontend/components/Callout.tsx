import type { ReactNode } from "react";
import styles from "./Callout.module.css";

/*
  A small bordered box with a bold heading and a line or two under it.
  Version 5 uses the same shape in two tones:

    "accent"  the pale yellow box on the welcome card (node 452:199)
    "plain"   the white "What you can import" box on the saved games and
              import screens (node 452:239), which is a touch smaller

  They are one component with a tone rather than two components, because the
  only thing that differs is the skin. If they drift apart later, split them.

  The accent tone fills with --color-secondary-tint and keeps the text dark
  and the border grey, because yellow is a fill behind dark text only, never
  text and never a thin line.

  The heading level is a prop because a callout sits at a different depth on
  different screens, and heading order has to stay in order down the page.
*/

type CalloutTone = "accent" | "plain" | "warning";

interface CalloutProps {
  title: ReactNode;
  tone?: CalloutTone;
  headingLevel?: 2 | 3 | 4;
  children: ReactNode;
}

export function Callout({
  title,
  tone = "accent",
  headingLevel = 3,
  children,
}: CalloutProps) {
  const Heading = `h${headingLevel}` as const;
  const toneClass =
    tone === "plain"
      ? styles.plain
      : tone === "warning"
        ? styles.warning
        : styles.accent;

  return (
    <div className={`${styles.callout} ${toneClass}`}>
      <Heading className={styles.title}>{title}</Heading>
      <div className={styles.body}>{children}</div>
    </div>
  );
}
