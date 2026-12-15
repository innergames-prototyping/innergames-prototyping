import type { PlaytimeRow } from "@/lib/api";
import { formatMinutes, formatShare } from "@/lib/format";
import styles from "./views.module.css";

/*
  The playtime view, from Figma node 455:288.

  A real <table>. Figma draws it out of plain boxes, because Figma has no
  idea what a table is, but this is tabular data in the strict sense: every
  row is one player count and every column means the same thing all the way
  down. Using the real element means a screen reader announces "row 2,
  Players 3 players, Middle XX min" instead of reading six loose numbers in
  a line, and it costs nothing to do it properly.

  scope="col" and scope="row" are what tie a cell to its headings. Without
  them a table this wide is read as a list of values with no labels.

  Short end and long end are the 10th and 90th percentile, not a best and
  worst case. The note under the table is Figma's own wording.
*/

interface PlaytimeViewProps {
  rows: PlaytimeRow[];
}

export function PlaytimeView({ rows }: PlaytimeViewProps) {
  return (
    <div className={styles.panel}>
      <div className={styles.tableCard}>
        <table className={styles.table}>
          <caption className="visually-hidden">
            Session time and share inside one lesson, by player count
          </caption>
          <thead>
            <tr>
              <th scope="col">Players</th>
              <th scope="col">Short end</th>
              <th scope="col">Middle</th>
              <th scope="col">Long end</th>
              <th scope="col">Inside one lesson</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.playerCount}>
                <th scope="row">{row.playerCount} players</th>
                <td>{formatMinutes(row.shortEnd)}</td>
                <td>{formatMinutes(row.middle)}</td>
                <td>{formatMinutes(row.longEnd)}</td>
                <td>{formatShare(row.insideShare)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className={styles.note}>
        Short end and long end are the spread around the middle value. Setup
        and clearing up are counted separately.
      </p>
    </div>
  );
}
