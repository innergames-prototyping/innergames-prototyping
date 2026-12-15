import { cache } from "react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getHeadline, getRunStatus, listSavedGames, playerCounts } from "@/lib/api";
import { ButtonLink, PageMessage } from "@/components";
import type { ChartGame } from "@/components";
import { ResultsView } from "./ResultsView";

/*
  The playtime review, Figma node 387:288 (V5 / 04 Results).

  Split in two, the same way the processing screen is, and for the same
  reason. The run id is part of the address, which only the server knows,
  and in the App Router it arrives as a promise that has to be awaited. So
  this file is a server component: it reads the id, fetches, and hands plain
  data to the client component next door.

  Put shortly: the server gets the data, the client handles the clicking.

  Three calls, not one:

    getHeadline     the review itself, every number on the screen
    listSavedGames  the other games, so the overview chart has bars to
                    compare this one against
    getRunStatus    when the run finished, which the details view shows

  Everything passed across is plain data, which is what crossing from a
  server component to a client one requires. No functions, no class
  instances, nothing clever.

  STEP 10 ADDED THE TWO WAYS THIS SCREEN CAN HAVE NOTHING TO SHOW.

  There is no such run. Somebody followed an old link or mistyped the
  address. layout.tsx next door catches that first, before the response
  starts, which is what lets it send a real 404; see the note there. The
  check below stays all the same, because the types allow a null here and a
  guard that only works because of what another file does is a guard
  waiting to be wrong.

  The run exists but has not finished. There is no review yet, and the
  screen refuses to draw a review shaped page full of XX as though the only
  thing missing were the numbers. It says the run is still going and sends
  you to the screen that shows that.
*/

/*
  The review is wanted twice in one request: once for the tab title and once
  for the screen. cache() from React holds the first answer for the length of
  that one request, so the second ask is free and the second fetch never
  happens. Nothing is kept between requests, which is what a run that is
  still changing needs.
*/
const headlineOnce = cache(getHeadline);

interface ResultsPageProps {
  params: Promise<{ runId: string }>;
}

/*
  The tab title carries the game name, because a designer comparing two
  reviews will have two of these tabs open and "Review" twice tells them
  nothing.
*/
export async function generateMetadata({
  params,
}: ResultsPageProps): Promise<Metadata> {
  const { runId } = await params;
  const result = await headlineOnce(runId);
  return { title: result === null ? "Review" : result.headline.game };
}

export default async function ResultsPage({ params }: ResultsPageProps) {
  const { runId } = await params;

  const [result, saved, status] = await Promise.all([
    headlineOnce(runId),
    listSavedGames(),
    getRunStatus(runId),
  ]);

  /*
    There is no such run. layout.tsx next door catches this first, before the
    response starts, which is what lets it send a real 404. The check stays
    all the same, because the type allows a null here and a guard that only
    works because of what another file does is a guard waiting to be wrong.
  */
  if (status === null) notFound();

  if (status.state !== "done") {
    return (
      <PageMessage
        eyebrow="Not ready"
        title="This review has not finished"
        actions={
          <>
            <ButtonLink href={`/runs/${runId}`}>See how far it has got</ButtonLink>
            <ButtonLink href="/saved-games" kind="secondary">
              Back to saved games
            </ButtonLink>
          </>
        }
      >
        <p>
          The run is still going, so there are no numbers to read yet. The
          progress screen says which step it is on.
        </p>
      </PageMessage>
    );
  }

  /*
    STEP 12 ADDED THIS ONE. The run finished and still has no review.

    It happens against the real backend: a run can do the extraction and
    stop there, and then GET .../headline answers 404 while the run itself
    is perfectly real and done. That is not "no such page", so it is not a
    404 here. It is a finished run with nothing to read, and saying so is
    more use than a not found screen for a run the designer can see sitting
    in their own list.
  */
  if (result === null) {
    return (
      <PageMessage
        eyebrow="Nothing to read"
        title="This run has no review"
        actions={
          <>
            <ButtonLink href={`/runs/${runId}`}>See what the run did</ButtonLink>
            <ButtonLink href="/saved-games" kind="secondary">
              Back to saved games
            </ButtonLink>
          </>
        }
      >
        <p>
          The run finished without writing a playtime review. Starting it
          again from the game files is the way to get one.
        </p>
      </PageMessage>
    );
  }

  const headline = result.headline;

  /*
    The chart compares this game against the others. Which bar is "this
    game" is decided by name, because that is the only field the review and
    the saved games list share. A real backend would give both a run id and
    a game id, and this is one of the things step 12 gets to tidy up.
  */
  const games: ChartGame[] = saved.map((game) => ({
    id: game.id,
    name: game.name,
    typicalPlayMin: game.typicalPlayMin,
    insideOneLessonShare: game.insideOneLessonShare,
    isCurrent: game.name === headline.game,
  }));

  return (
    <ResultsView
      headline={headline}
      playerCounts={playerCounts(headline)}
      games={games}
      finishedAt={status.finished}
    />
  );
}
