import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps } from "react";
import styles from "./Button.module.css";

/*
  Button, built from the Figma component "V5 / Button" (node 450:207).

  Figma has twelve variants: three kinds times four states. Only "kind" is a
  prop here. Hover, pressed and disabled are things the browser already knows
  about, so they are CSS rules (:hover, :active, :disabled) instead of props.
  A screen should never have to tell a button that it is being hovered.

  One deliberate difference from the Figma component master. The master gives
  primary a 12px radius and the others 8px, but every button placed on a
  Version 5 screen uses the 6px control radius, and that is what the rendered
  frames show. The screens are the target, so 6px wins. The component
  description in Figma also claims a 2px outline; the real geometry is 1px.
*/

export type ButtonKind = "primary" | "secondary" | "ghost";

/* Only the demo page passes this, so all states can be compared against the
   Figma sheet in one screenshot. Screens never pass it. */
export type DemoState = "hover" | "pressed";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  kind?: ButtonKind;
  demoState?: DemoState;
}

export function Button({
  kind = "primary",
  demoState,
  type = "button",
  className,
  onClick,
  ...rest
}: ButtonProps) {
  /*
    A button this app cannot use right now is marked aria-disabled, not
    disabled. The difference matters. A disabled button is taken out of the
    tab order, so somebody moving through the page by keyboard never reaches
    it, never hears it, and never finds out why it cannot be pressed.
    aria-disabled leaves it reachable and has it announced as unavailable,
    and the screen puts the reason in text next to it.

    The click is swallowed here rather than in every screen, so no screen can
    forget to check. The look comes from the same CSS as :disabled.
  */
  const unavailable =
    rest["aria-disabled"] === true || rest["aria-disabled"] === "true";

  const classes = [styles.button, styles[kind], className]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type={type}
      className={classes}
      data-demo-state={demoState}
      onClick={unavailable ? undefined : onClick}
      {...rest}
    />
  );
}

/*
  The same button, but it goes somewhere instead of doing something.

  Version 5 puts three of these on the welcome card. They all change the
  page, so they are links, not buttons. That matters: a link can be opened in
  a new tab, copied, and is announced as "link" rather than "button", so
  nobody is told an action is about to happen when really the page changes.

  The rule to remember: goes somewhere, use ButtonLink. Does something here,
  use Button.
*/

interface ButtonLinkProps extends Omit<ComponentProps<typeof Link>, "className"> {
  kind?: ButtonKind;
  demoState?: DemoState;
}

export function ButtonLink({ kind = "primary", demoState, ...rest }: ButtonLinkProps) {
  return (
    <Link
      className={`${styles.button} ${styles[kind]}`}
      data-demo-state={demoState}
      {...rest}
    />
  );
}

/*
  The button's classes on their own, for the rare case where the control has
  to be a different element. The dropzone's "Choose files" is a <label>
  pointing at a file input, because a label is the one thing that can open a
  file picker without JavaScript. It still has to look like a button.
*/
export function buttonClassName(kind: ButtonKind = "primary"): string {
  return `${styles.button} ${styles[kind]}`;
}
