import styles from "./ProgressBar.module.css";

/*
  The progress bar on the processing screen, from Figma node 453:286.

  Read the warning at the top of lib/api/progress.ts before trusting the
  number this draws. The backend reports which phase a run is in, not a
  percentage, so the position is worked out from the phase and moves in
  jumps. It is an indication that something is happening, not a measurement.

  Two things make it readable without seeing it:

  role="progressbar" with aria-valuenow is what a screen reader needs to say
  "57 percent". When the position is not known, which is what a stopped or
  waiting run gives, aria-valuenow is left off entirely. That is the correct
  way to say "indeterminate": a bar claiming 0 percent would be a lie, and a
  bar claiming any other number would be a bigger one.

  The same progress is also written in words above the bar, which matters
  because the orange fill and the grey track are close in lightness. That
  pair measures about 1.1 to 1, well under the 3 to 1 that WCAG 1.4.11 asks
  of a graphic you have to read. The colours are Figma's and are left alone;
  the sentence above the bar is what carries the meaning, so nothing is lost
  if the bar itself cannot be made out. This is written down rather than
  quietly fixed, because it is a question for the designer.
*/

interface ProgressBarProps {
  /** 0 to 1, or null when there is nothing honest to show. */
  fraction: number | null;
  /** What the bar is measuring, for anyone who cannot see where it sits. */
  label: string;
}

export function ProgressBar({ fraction, label }: ProgressBarProps) {
  const percent = fraction === null ? null : Math.round(fraction * 100);

  return (
    <div
      className={styles.track}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent ?? undefined}
      aria-valuetext={percent === null ? "Not known yet" : `${percent}%`}
    >
      {/*
        The one inline style in the app. The width is the data itself, not a
        design decision, so it cannot live in a token or a stylesheet.
      */}
      <div className={styles.fill} style={{ width: `${percent ?? 0}%` }} />
    </div>
  );
}
