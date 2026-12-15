import {
  ButtonLink,
  GameRow,
  MetricSlot,
  PageHeader,
  ResultCard,
  TwoColumns,
} from "@/components";
import type { SavedGame } from "@/lib/api";
import { formatCountInWords, formatLastReview, formatMinutes, formatShare } from "@/lib/format";
import styles from "./SavedGamesList.module.css";

/*
  Saved games with games in it, from Figma node 387:333 (V5 / 05 Home With
  Game).

  The wiring on that frame, read from the prototype rather than guessed:

    Open (both rows)     ON_CLICK NAVIGATE_TO 387:288  V5 / 04 Results
    Import a game        ON_CLICK NAVIGATE_TO 387:175  V5 / 02 Import game

  Both rows open the same screen, including the one that has not been run.
  That is the designer's own note at the bottom of the list, and it is kept
  word for word, because a reviewer reading this screen needs to know that
  the numbers behind it are not real yet.

  Everything here is static. No state, no client component, no "use client".
  The page has nothing to react to: there is no sorting, no filtering and no
  control that changes what is on screen. A screen that only reads data
  should stay on the server, where it costs the browser nothing.
*/

interface SavedGamesListProps {
  games: SavedGame[];
  lastReviewed: SavedGame | null;
}

export function SavedGamesList({ games, lastReviewed }: SavedGamesListProps) {
  const count = formatCountInWords(games.length);
  const plural = games.length === 1 ? "game" : "games";

  return (
    <>
      <PageHeader
        title="Saved games"
        subtitle={`${count} ${plural} prepared. Open one to read its playtime review.`}
        action={<ButtonLink href="/import">Import a game</ButtonLink>}
      />

      <TwoColumns
        asideLabel="Last review"
        aside={
          /*
            Figma titles this panel "Last review" and does not say which
            game it belongs to. With more than one game on screen that is a
            real question, so the game name goes in the card's note slot,
            which is a part the design already has, rather than a new line
            invented for it.
          */
          <ResultCard
            title="Last review"
            note={lastReviewed ? lastReviewed.name : undefined}
            headingLevel={2}
          >
            <MetricSlot
              framed={false}
              label="Typical playtime"
              value={formatMinutes(lastReviewed?.typicalPlayMin ?? null)}
              source="Play time only, setup excluded"
            />
            <MetricSlot
              framed={false}
              label="Inside one lesson"
              value={formatShare(lastReviewed?.insideOneLessonShare ?? null)}
              source="Group output needed"
            />
          </ResultCard>
        }
      >
        <div className={styles.panel}>
          <ul className={styles.list}>
            {games.map((game) => (
              <GameRow
                key={game.id}
                name={game.name}
                summary={formatLastReview(
                  game.typicalPlayMin,
                  game.insideOneLessonShare,
                  game.hasReview,
                )}
                /*
                  A game that has been reviewed says so on its own summary
                  line, so it gets no tag. A game that has not gets the one
                  tag Version 5 draws.
                */
                statusLabel={game.hasReview ? undefined : "Not reviewed"}
                href={`/runs/${game.id}/results`}
              />
            ))}
          </ul>

          {/*
            Figma writes "Both games open the same review screen". One word
            is changed, because the sentence has to stay true when the list
            is not two games long. The second half is the designer's own and
            is the most important line on the screen for a reviewer.
          */}
          <p className={styles.note}>
            Every game here opens the same review screen. Values are
            placeholders until the group output is connected.
          </p>
        </div>
      </TwoColumns>
    </>
  );
}
