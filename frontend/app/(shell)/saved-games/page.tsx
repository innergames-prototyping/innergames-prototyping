import type { Metadata } from "next";
import { getLatestReviewedGame, listSavedGames } from "@/lib/api";
import { SavedGamesEmpty } from "./SavedGamesEmpty";
import { SavedGamesList } from "./SavedGamesList";

/*
  Saved games. One route, two frames:

    nothing imported yet   node 387:112  V5 / 01 Home Empty
    one or more games      node 387:333  V5 / 05 Home With Game

  Figma has to draw these as two screens, because Figma has no data. They
  are one screen with two states, and the state is decided by the only
  thing that can decide it, which is whether there are any games. There is
  no switch and no setting: import a game and the screen changes, remove
  them all and it changes back.

  That is why this file is so short. A page's job is to fetch and to choose.
  What each state looks like belongs to the two files next door, which is
  also what keeps the empty state from quietly rotting once there is data.

  Both branches are server rendered. Nothing on this screen reacts to
  anything, so nothing needs to run in the browser.
*/

export const metadata: Metadata = {
  title: "Saved games",
};

export default async function SavedGamesPage() {
  const [games, lastReviewed] = await Promise.all([
    listSavedGames(),
    getLatestReviewedGame(),
  ]);

  if (games.length === 0) return <SavedGamesEmpty />;

  return <SavedGamesList games={games} lastReviewed={lastReviewed} />;
}
