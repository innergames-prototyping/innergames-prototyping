import styles from "./StepList.module.css";
import { Card } from "./Card";

/*
  The numbered panel that explains what happens next.
  Version 5 uses it in two tones:

    "progress"  the processing screen (node 453:296). One step is happening
                now, so its number is orange and its label is bold, and the
                rest are quiet.
    "preview"   the saved games and import screens (node 452:243). Nothing
                has started, so every number is yellow and every label reads
                the same. There is no current step.

  Yellow here is a fill behind dark text with a grey border, never a yellow
  line, which is the palette rule.

  It is an ordered list, because the steps happen in an order and a screen
  reader should say so. The numbered square is drawn by CSS, so the number is
  written once in the markup and not repeated as decoration.

  "current" only means anything in the progress tone. It is the index of the
  step being worked on, counted from zero.
*/

type StepListTone = "progress" | "preview";

interface StepListProps {
  title: string;
  steps: string[];
  tone?: StepListTone;
  current?: number;
}

export function StepList({
  title,
  steps,
  tone = "progress",
  current,
}: StepListProps) {
  const isPreview = tone === "preview";

  return (
    <Card padding="sm" radius="card" className={styles.panel}>
      <h2 className={styles.title}>{title}</h2>
      <ol className={`${styles.list} ${isPreview ? styles.preview : ""}`}>
        {steps.map((step, index) => {
          const isCurrent = !isPreview && index === current;
          return (
            <li
              key={step}
              className={[styles.step, isCurrent && styles.current]
                .filter(Boolean)
                .join(" ")}
              aria-current={isCurrent ? "step" : undefined}
            >
              <span className={styles.number}>{index + 1}</span>
              <span className={styles.label}>{step}</span>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
