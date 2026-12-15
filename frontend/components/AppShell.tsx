import type { ReactNode } from "react";
import { Sidebar } from "./Sidebar";
import styles from "./AppShell.module.css";

/*
  The frame every screen sits in: sidebar on the left, page on the right.

  It lives in a layout, so React keeps the sidebar mounted while only the page
  swaps. Moving between routes does not rebuild or re-scroll the sidebar.

  The skip link is the first thing in the tab order. Someone using a keyboard
  can jump straight past three navigation rows to the page itself, which
  matters more on every screen after the first.
*/

export const MAIN_CONTENT_ID = "main-content";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className={styles.shell}>
      <a className={styles.skipLink} href={`#${MAIN_CONTENT_ID}`}>
        Skip to main content
      </a>
      <Sidebar />
      <main className={styles.main} id={MAIN_CONTENT_ID} tabIndex={-1}>
        <div className={styles.content}>{children}</div>
      </main>
    </div>
  );
}
