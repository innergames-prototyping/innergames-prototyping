import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { DemoState } from "./Button";
import styles from "./Tab.module.css";

/*
  Tab, built from the Figma component "V5 / Tab" (node 450:231).

  Used for the five result views on the results screen. The unselected tab
  draws a border in the surface colour rather than no border at all, so the
  row does not jump by two pixels when a tab becomes selected.

  role="tab" only means something inside an element with role="tablist".
  Step 8 puts these in a TabList; until then the demo page supplies one.
*/

interface TabProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean;
  demoState?: DemoState;
  children: ReactNode;
}

export function Tab({
  selected = false,
  demoState,
  type = "button",
  className,
  children,
  ...rest
}: TabProps) {
  const classes = [styles.tab, selected && styles.selected, className]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type={type}
      role="tab"
      aria-selected={selected}
      className={classes}
      data-demo-state={demoState}
      {...rest}
    >
      {children}
    </button>
  );
}
