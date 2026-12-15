import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { DemoState } from "./Button";
import styles from "./Chip.module.css";

/*
  Chip, built from the Figma component "V5 / Chip" (node 450:224).

  Figma draws this as one component with two kinds, but they behave
  differently, so they are two exports here:

    FilterChip  a control you click, for example the player count on the
                results screen. It is a real <button> with aria-pressed, so a
                screen reader says whether it is on.
    StatusTag   a label you cannot click, for example "Not reviewed". It is a
                <span>, because making it a button would promise an action
                that does not exist.

  Figma draws the status chip with four states, including hover and selected.
  A label cannot be hovered into a new meaning and cannot be selected, so only
  two are kept: the normal tag, and a quieter "muted" one for a row with
  nothing behind it yet.

  The Figma note on this component says yellow is a fill behind dark text
  only, never text and never a thin line. The status tag follows that: the
  yellow tint is the background and the border is grey.
*/

interface FilterChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean;
  demoState?: DemoState;
  children: ReactNode;
}

export function FilterChip({
  selected = false,
  demoState,
  type = "button",
  className,
  children,
  ...rest
}: FilterChipProps) {
  const classes = [styles.chip, styles.filter, selected && styles.selected, className]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type={type}
      className={classes}
      aria-pressed={selected}
      data-demo-state={demoState}
      {...rest}
    >
      {children}
    </button>
  );
}

interface StatusTagProps {
  /* A tag with nothing behind it still reads as part of the row it sits in,
     so it is drawn quieter. */
  muted?: boolean;
  children: ReactNode;
}

export function StatusTag({ muted = false, children }: StatusTagProps) {
  const classes = [styles.chip, styles.status, muted && styles.muted]
    .filter(Boolean)
    .join(" ");

  return <span className={classes}>{children}</span>;
}
