import type { ReactNode } from "react";
import styles from "./TwoColumns.module.css";

/*
  The two column body used by four Version 5 screens: saved games empty,
  saved games with a game, import and processing.

  The left column is flexible and the right one is a fixed 330px. That is how
  Figma builds it too: Left is "flex 1 0 0" and Right is "shrink-0 w-330".
  So the page keeps its shape on a wider or narrower desktop without any
  breakpoint, because the side panel is written to a fixed measure and the
  main column takes whatever is left.

  The side panel is an <aside>, which is the landmark for content that
  supports the main column rather than being it.
*/

interface TwoColumnsProps {
  children: ReactNode;
  aside: ReactNode;
  asideLabel: string;
}

export function TwoColumns({ children, aside, asideLabel }: TwoColumnsProps) {
  return (
    <div className={styles.columns}>
      <div className={styles.left}>{children}</div>
      <aside className={styles.right} aria-label={asideLabel}>
        {aside}
      </aside>
    </div>
  );
}
