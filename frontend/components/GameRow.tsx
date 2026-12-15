import { ButtonLink } from "./Button";
import { StatusTag } from "./Chip";
import styles from "./GameRow.module.css";

/*
  One game on the saved games list, from Figma node 452:284.

  WHAT IT IS. A list row: a placeholder tile, the game name, a one line
  summary, a status tag, and the way in. The prototype wires the Open button
  on both rows to the results frame, 387:288, so Open goes somewhere and is
  therefore a link, not a button. The row itself is not clickable. One row,
  one target, so there is never a question about what a click will do.

  WHY IT IS AN <li>. Two games is a list of two games, and a screen reader
  says "list, 2 items" before reading them. The page supplies the <ul>; this
  supplies the item. Making the row a <div> would throw that away for
  nothing.

  WHY THE NAME IS A HEADING. It names everything else in the row, which is
  what a heading is for, and it lets somebody jump from game to game with
  the heading shortcuts their screen reader already has.

  WHY "OPEN" CARRIES A HIDDEN NAME. Two buttons both reading "Open" are two
  identical buttons to anyone who cannot see which row they are in. The
  visible word stays "Open", as Figma draws it, and the game name rides
  along as text that is never drawn.
*/

interface GameRowProps {
  name: string;
  summary: string;
  href: string;
  /* Drawn only when there is no review yet. See the note in the README. */
  statusLabel?: string;
  headingLevel?: 2 | 3;
}

export function GameRow({
  name,
  summary,
  href,
  statusLabel,
  headingLevel = 2,
}: GameRowProps) {
  const Heading = `h${headingLevel}` as const;

  return (
    <li className={styles.row}>
      {/*
        Version 5 draws this square empty. There is no icon set in the file,
        so it stays empty here and is hidden from screen readers rather than
        being announced as a graphic with nothing in it.
      */}
      <span className={styles.tile} aria-hidden="true" />

      <div className={styles.labels}>
        <Heading className={styles.name}>{name}</Heading>
        <p className={styles.summary}>{summary}</p>
      </div>

      {statusLabel ? <StatusTag>{statusLabel}</StatusTag> : null}

      <ButtonLink href={href}>
        Open<span className="visually-hidden">&nbsp;{name}</span>
      </ButtonLink>
    </li>
  );
}
