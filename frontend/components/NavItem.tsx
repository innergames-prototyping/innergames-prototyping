import Link from "next/link";
import type { ReactNode } from "react";
import type { DemoState } from "./Button";
import styles from "./NavItem.module.css";

/*
  Sidebar row, built from the Figma component "V5 / Nav item" (node 450:241).

  The selected row carries aria-current="page", which is how a screen reader
  says "this is the page you are on". The orange bar down the left edge is a
  CSS ::after on the selected row, not an extra element, because it is
  decoration and should never be read out.

  The square before the label is an icon tile. Version 5 draws it as an empty
  placeholder, so that is what it is here. There is no icon set in the file
  yet, which is on the list of things to ask about.
*/

interface NavItemProps {
  href: string;
  selected?: boolean;
  demoState?: DemoState;
  children: ReactNode;
}

export function NavItem({ href, selected = false, demoState, children }: NavItemProps) {
  const classes = [styles.item, selected && styles.selected].filter(Boolean).join(" ");

  return (
    <Link
      href={href}
      className={classes}
      aria-current={selected ? "page" : undefined}
      data-demo-state={demoState}
    >
      <span className={styles.iconTile} aria-hidden="true" />
      <span className={styles.label}>{children}</span>
    </Link>
  );
}
