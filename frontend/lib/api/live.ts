/*
  The real backend, behind the same function names the mock uses.

  Nothing in here is called while USE_MOCK_DATA is true. index.ts picks
  between this file and mock.ts, and that is the whole of the switch.

  NOT VERIFIED AGAINST THE RUNNING BACKEND. The backend was not reachable on
  this machine while this was written, so these calls were checked against a
  stub that serves the shapes backend/app/extraction/run_models.py and
  run_results.py define (scripts/stub-backend.mjs, scripts/check-live.mjs).
  That proves the paths, the mapping and the error handling. It does not
  prove the backend agrees. Run the two scripts against the real service
  before trusting it.
*/

import { endpoints } from "./endpoints";
import { getJson, getJsonOrNull, postForm, postJsonOrNull } from "./http";
import { insideOneLessonShare, playerCounts, typicalPlayMinutes } from "./select";
import type { HeadlineResult, RunStatus, SavedGame } from "./types";

export async function liveGetRunStatus(runId: string): Promise<RunStatus | null> {
  return getJsonOrNull<RunStatus>(endpoints.runStatus(runId));
}

export async function liveGetHeadline(runId: string): Promise<HeadlineResult | null> {
  return getJsonOrNull<HeadlineResult>(endpoints.headline(runId));
}

export async function liveCancelRun(runId: string): Promise<RunStatus | null> {
  return postJsonOrNull<RunStatus>(endpoints.cancelRun(runId));
}

export async function liveStartRun(files: File[]): Promise<RunStatus> {
  const form = new FormData();
  /*
    One part named "files" per file. That repeated name is what FastAPI reads
    as list[UploadFile] in start_run.
  */
  for (const file of files) form.append("files", file, file.name);
  return postForm<RunStatus>(endpoints.startRun(), form);
}

/*
  TURNING RUNS INTO SAVED GAMES. THIS NEEDS CONFIRMING WITH THE TEAM.

  The backend has no games. It has runs, and a run is one attempt at one set
  of PDFs. The Version 5 "Saved games" screen shows games. Somebody has to
  bridge that, and until there is an endpoint for it, this does.

  What it does:

    - lists the runs
    - asks for the review of every run that finished, at the same time
    - a run with a review is a game, named by the review (headline.game)
    - a run without one is still shown, named after its first file, so a run
      that failed or is still going does not vanish from the screen

  What it does not do, on purpose: merge two runs of the same game into one
  row. Which run should win, the newest or the one that finished, is a
  product question, not a frontend one.

  The cost is one request per finished run. That is fine for the handful a
  class produces and wrong for a thousand. If the list ever gets long, the
  fix is a games endpoint, not a cleverer loop here.
*/
export async function liveListSavedGames(): Promise<SavedGame[]> {
  const runs = await getJson<RunStatus[]>(endpoints.listRuns());

  const withReview = await Promise.all(
    runs.map(async (run) => {
      if (run.state !== "done") return null;
      /*
        A finished run can still have no headline: an extraction only run
        writes no analysis. getJsonOrNull turns that 404 into a null, which
        is the same "no review" as not having finished.
      */
      return liveGetHeadline(run.id).catch(() => null);
    }),
  );

  return runs.map((run, index) => {
    const result = withReview[index];
    if (result === null) {
      return {
        id: run.id,
        name: nameFromFiles(run.files),
        hasReview: false,
        typicalPlayMin: null,
        insideOneLessonShare: null,
      };
    }

    const headline = result.headline;
    /*
      The chart compares one number per game, so one player count has to
      stand for the game. The lowest is used, because it is the one every
      row in the table has. Confirm with the team whether that is the number
      a designer expects to see on the overview.
    */
    const counts = playerCounts(headline);
    const count = counts.length > 0 ? Math.min(...counts) : 0;

    return {
      id: run.id,
      name: headline.game || nameFromFiles(run.files),
      hasReview: true,
      typicalPlayMin: count > 0 ? typicalPlayMinutes(headline, count) : null,
      insideOneLessonShare: count > 0 ? insideOneLessonShare(headline, count) : null,
    };
  });
}

/*
  A run with no review still needs a name on the screen. The file it was
  started from is the only thing the backend knows about it, so the first
  file's name without its extension is the best available guess, and it is
  the same thing the designer typed when they saved the PDF.
*/
function nameFromFiles(files: string[]): string {
  const first = files[0];
  if (!first) return "Untitled game";
  return first.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim() || "Untitled game";
}
