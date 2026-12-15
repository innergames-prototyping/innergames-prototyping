import type { Metadata } from "next";
import { ButtonLink, Callout, Card } from "@/components";
import styles from "./page.module.css";

/*
  Welcome, from Figma node 387:75 (V5 / 00 Welcome).

  This is the only screen with no page header. Figma centres one card in the
  whole of Main, so the card itself carries the page's h1 and there is no
  separate title block above it.

  All three controls change the page, so all three are links. See ButtonLink.

  Where each one goes is confirmed from the Figma prototype wiring on this
  frame, not guessed:

    Get started    ON_CLICK NAVIGATE_TO 387:112  V5 / 01 Home Empty
    Import a game  ON_CLICK NAVIGATE_TO 387:175  V5 / 02 Import game
    Skip           ON_CLICK NAVIGATE_TO 387:333  V5 / 05 Home With Game

  Get started and Skip both land on saved games. They point at different
  frames only because one shows the empty list and the other a filled one,
  and that is data rather than a route, so both are /saved-games here.

  The same wiring confirms the button kinds: the hover and pressed states
  point at the Primary, Secondary and Ghost variants of V5 / Button in that
  order.
*/

export const metadata: Metadata = {
  title: "Welcome",
};

export default function WelcomePage() {
  return (
    <div className={styles.centre}>
      <Card padding="lg" className={styles.card}>
        <p className={styles.eyebrow}>Before the next playtest</p>

        <h1 className={styles.title}>
          See how long a game takes before you test it again
        </h1>

        <p className={styles.body}>
          This tool estimates how long one session of a board game lasts and
          how often it finishes inside one lesson, so you can check a change
          to the game before you run more playtests with a class.
        </p>

        <Callout title="Saved games" headingLevel={2}>
          The list of games you have already prepared here. Each one opens its
          playtime review. Importing a game is optional, you can look around
          first.
        </Callout>

        <div className={styles.actions}>
          <ButtonLink href="/saved-games">Get started</ButtonLink>
          <ButtonLink href="/import" kind="secondary">
            Import a game
          </ButtonLink>
          <ButtonLink href="/saved-games" kind="ghost">
            Skip
          </ButtonLink>
        </div>
      </Card>
    </div>
  );
}
