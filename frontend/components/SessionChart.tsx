"use client";

import { Fragment, useState } from "react";
import { formatCount, formatMinutes, formatShare } from "@/lib/format";
import styles from "./SessionChart.module.css";

/*
  The session time chart on the results overview, from Figma node 455:263.

  WHAT IT SHOWS. One bar per saved game, each the typical session time for
  that game, read against a dark line at the one lesson target. The game you
  are looking at is orange and the rest are yellow. That is a highlight, not
  a colour code: nobody has to learn which hue means which game, because
  every bar is named underneath it.

  WHY IT IS HTML AND NOT AN IMAGE OR A CHART LIBRARY. A bar's height is the
  number, so where things sit is the information. Figma draws this with
  absolutely positioned boxes and so does this, which keeps the two directly
  comparable. No library is pulled in for one chart, and the text stays real
  text that can be selected, searched and read out.

  THE COLOURS WERE MEASURED, NOT JUDGED BY EYE. The orange and the yellow
  were run through a colour vision validator against a white background:

    colour vision separation   deutan 15.9, tritan 23.1   pass, target is 8
    normal vision separation   21.8                       pass
    fill against white         orange 2.92:1, yellow 1.54:1   under 3:1

  The two fills are easy to tell apart, including for the commonest kinds of
  colour blindness. What they are not is strong enough against white on their
  own, and that is why every bar keeps the 1px outline Figma gives it: the
  darker orange outline measures 4.88:1 against white and the grey one
  4.98:1, so the shape of each bar is carried by its edge rather than by its
  fill. The same numbers are also written out in a table below the chart,
  never drawn but read out in full by a screen reader.

  WHEN THERE ARE NO NUMBERS. Every value in this prototype is null, because
  nothing has been simulated yet. A bar's height cannot be a placeholder the
  way "XX min" can, so no bar is drawn at all and the chart says why. The
  axes, the gridlines and the XX tick labels stay, which is what the Figma
  frame itself shows.
*/

export interface ChartGame {
  id: string;
  name: string;
  typicalPlayMin: number | null;
  insideOneLessonShare: number | null;
  isCurrent: boolean;
}

interface SessionChartProps {
  games: ChartGame[];
  targetMin: number | null;
}

/* Four gridlines, the bottom one at zero. Figma draws the same four. */
const TICK_COUNT = 4;

export function SessionChart({ games, targetMin }: SessionChartProps) {
  const [activeId, setActiveId] = useState<string | null>(null);

  const values = games
    .map((game) => game.typicalPlayMin)
    .filter((value): value is number => value !== null);

  /*
    The top of the scale. The target has to fit on the chart too, or a game
    that runs well over would push the line off the top, and the one
    comparison this chart exists to make would be the one you could not see.
  */
  const hasScale = values.length > 0 || targetMin !== null;
  const top = hasScale ? niceTop(Math.max(...values, targetMin ?? 0)) : null;

  const ticks = Array.from({ length: TICK_COUNT }, (_, index) => {
    const fraction = index / (TICK_COUNT - 1);
    return { fraction, value: top === null ? null : top * fraction };
  });

  return (
    <div className={styles.wrap}>
      <div className={styles.plot}>
        <p className={styles.axisTitle}>Session time (min)</p>

        <div className={styles.area}>
          {/*
            The line and its label are siblings, not parent and child. A
            label drawn inside the line counts as text on the line colour
            to a contrast checker, and scripts/check-contrast reported
            exactly that. Separating them keeps the drawing the same and
            puts the text back on the white plot where it belongs.
          */}
          {ticks.map((tick) => (
            <Fragment key={tick.fraction}>
              <div
                className={styles.gridline}
                style={{ bottom: `${tick.fraction * 100}%` }}
                aria-hidden="true"
              />
              <span
                className={styles.tickLabel}
                style={{ bottom: `${tick.fraction * 100}%` }}
                aria-hidden="true"
              >
                {tick.fraction === 0 ? "0" : formatCount(tick.value)}
              </span>
            </Fragment>
          ))}

          {top !== null && targetMin !== null ? (
            <div
              className={styles.targetLine}
              style={{ bottom: `${(targetMin / top) * 100}%` }}
              aria-hidden="true"
            >
              <span className={styles.targetLabel}>Target, one lesson</span>
            </div>
          ) : null}

          {top === null ? (
            <p className={styles.empty}>
              No session times yet. The bars appear once a review has finished
              with real numbers in it.
            </p>
          ) : null}

          <div className={styles.bands}>
          {games.map((game) => {
            const height =
              top === null || game.typicalPlayMin === null
                ? null
                : (game.typicalPlayMin / top) * 100;

            return (
              <div className={styles.band} key={game.id}>
                {activeId === game.id ? (
                  <span className={styles.tooltip} aria-hidden="true">
                    <span className={styles.tooltipName}>{game.name}</span>
                    <span className={styles.tooltipLine}>
                      {formatMinutes(game.typicalPlayMin)} typical session
                    </span>
                    <span className={styles.tooltipLine}>
                      {formatShare(game.insideOneLessonShare)} inside one lesson
                    </span>
                  </span>
                ) : null}

                {/*
                  The whole band is the control, not just the coloured part,
                  so a short bar is no harder to hit than a tall one. The
                  tooltip it opens is decoration: everything in it is already
                  in this button's name, which is what a screen reader reads.
                */}
                <button
                  type="button"
                  className={styles.hit}
                  aria-label={`${game.name}, ${formatMinutes(
                    game.typicalPlayMin,
                  )} typical session, ${formatShare(
                    game.insideOneLessonShare,
                  )} inside one lesson`}
                  onMouseEnter={() => setActiveId(game.id)}
                  onMouseLeave={() => setActiveId(null)}
                  onFocus={() => setActiveId(game.id)}
                  onBlur={() => setActiveId(null)}
                  onKeyDown={(event) => {
                    if (event.key === "Escape") setActiveId(null);
                  }}
                >
                  {height === null ? null : (
                    <span
                      className={`${styles.bar} ${
                        game.isCurrent ? styles.current : styles.other
                      }`}
                      style={{ height: `${height}%` }}
                    />
                  )}
                </button>
              </div>
            );
          })}
          </div>
        </div>

        <div className={styles.bandLabels} aria-hidden="true">
          {games.map((game) => (
            <span className={styles.bandLabel} key={game.id}>
              {game.name}
            </span>
          ))}
        </div>

        <p className={styles.axisX} aria-hidden="true">
          Game
        </p>
      </div>

      {/*
        The table view. It is never drawn, and it is the reason this chart can
        be read at all by somebody using a screen reader, or by anybody for
        whom a pale fill on white is hard going.
      */}
      <table className="visually-hidden">
        <caption>Typical session time for each game</caption>
        <thead>
          <tr>
            <th scope="col">Game</th>
            <th scope="col">Typical session</th>
            <th scope="col">Inside one lesson</th>
          </tr>
        </thead>
        <tbody>
          {games.map((game) => (
            <tr key={game.id}>
              <th scope="row">{game.name}</th>
              <td>{formatMinutes(game.typicalPlayMin)}</td>
              <td>{formatShare(game.insideOneLessonShare)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/*
  Round the top of the scale up to something a person would pick, so the tick
  labels read 0, 20, 40, 60 rather than 0, 17, 34, 51. The steps are thirds
  of the top, which is how Figma spaces its four gridlines.
*/
function niceTop(highest: number): number {
  if (highest <= 0) return 1;
  const step = highest <= 30 ? 3 : highest <= 150 ? 15 : 30;
  return Math.ceil(highest / step) * step;
}
