import type { ReactNode } from "react";
import styles from "./PageHeader.module.css";

/*
  The title block at the top of a page, from the Page header frames
  (nodes 452:225 and 453:277).

  The title is the page's h1. There is one per page and it is the first
  heading, so the headings below it start at h2 and the page reads in order.

  "action" is the optional button on the right, which the saved games screen
  uses for Import a game. It is a slot rather than a button prop, so the page
  decides what goes there and the header never has to know about buttons.
*/

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}

export function PageHeader({ title, subtitle, action }: PageHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.titles}>
        <h1 className={styles.title}>{title}</h1>
        {subtitle ? <p className={styles.subtitle}>{subtitle}</p> : null}
      </div>
      {action ? <div className={styles.action}>{action}</div> : null}
    </header>
  );
}
