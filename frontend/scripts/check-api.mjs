/*
  Checks the pure parts of the service boundary by running them.

  There is no test runner yet, so this is a plain script that prints what each
  function returns and shouts if something is wrong. When the project gets a
  test runner at #111, these become real tests and this file goes.

  Usage: node scripts/check-api.mjs
*/
import { toRunProgress, RUN_STEPS, RUN_ACTIVITY } from "../lib/api/progress.ts";
import {
  insideOneLessonShare,
  mostUnfairRole,
  mostUnfairSeat,
  openQuestionCount,
  outcomeSlotApplies,
  playtimeRows,
  targetMinutes,
  timingsWereMeasured,
  typicalPlayMinutes,
  playerCounts,
  verdictFor,
} from "../lib/api/select.ts";
import {
  NOT_APPLICABLE,
  formatClock,
  formatFairLine,
  formatMinutes,
  formatOutOf,
  formatShare,
  formatFileSize,
  formatStepLine,
  formatLastReview,
  formatCountInWords,
  formatVerdict,
  formatWhen,
} from "../lib/format.ts";

let failures = 0;

function check(label, actual, expected) {
  const a = JSON.stringify(actual);
  const e = JSON.stringify(expected);
  const ok = a === e;
  if (!ok) failures += 1;
  console.log(`${ok ? "ok  " : "FAIL"} ${label}`);
  if (!ok) console.log(`       got ${a}, wanted ${e}`);
}

const base = {
  id: "r1",
  files: [],
  started: "",
  finished: null,
  activity: "",
  results: [],
  checkpoint: null,
  error: "",
};

console.log("run progress");
check(
  "running in extraction is step 2 of 3",
  (({ stepIndex, stepCount, fraction }) => ({ stepIndex, stepCount, fraction }))(
    toRunProgress({ ...base, state: "running", phase: "extraction" }),
  ),
  { stepIndex: 2, stepCount: 3, fraction: 0.35 },
);
check(
  "running in analysis moves the bar on",
  toRunProgress({ ...base, state: "running", phase: "analysis" }).fraction,
  0.75,
);
check(
  "done is step 3 and can view results",
  (({ stepIndex, fraction, canViewResults }) => ({ stepIndex, fraction, canViewResults }))(
    toRunProgress({ ...base, state: "done", phase: "analysis" }),
  ),
  { stepIndex: 3, fraction: 1, canViewResults: true },
);
check(
  "waiting shows no position, because there is none",
  toRunProgress({ ...base, state: "waiting", phase: "analysis" }).fraction,
  null,
);
check(
  "a failed run reports its problem and cannot be viewed",
  (({ fraction, canViewResults, problem }) => ({ fraction, canViewResults, problem }))(
    toRunProgress({ ...base, state: "failed", phase: "analysis", error: "the model stopped" }),
  ),
  { fraction: null, canViewResults: false, problem: "the model stopped" },
);
check("there are three steps", RUN_STEPS.length, 3);
check("every step has a matching activity", RUN_ACTIVITY.length, RUN_STEPS.length);
check(
  "a running run reports what it is doing, not what the panel calls it",
  toRunProgress({ ...base, state: "running", phase: "analysis" }).activity,
  "preparing the run",
);
check(
  "a finished run moves on to the last activity",
  toRunProgress({ ...base, state: "done", phase: "analysis" }).activity,
  "reading the review",
);
check(
  "the panel wording and the line wording stay different on purpose",
  toRunProgress({ ...base, state: "running", phase: "analysis" }).stepLabel,
  "Prepare the run",
);

console.log("\nselectors");
const headline = {
  player_counts: [2, 3],
  headline_clock: "typical",
  playtime: [
    {
      player_count: 2,
      play_min: { typical: { median: 42 }, sampled: { median: 50 } },
      p_play_exceeds_target: { typical: 0.25, sampled: 0.4 },
      p_play_within_tolerance: { typical: 0.1, sampled: 0.2 },
    },
    {
      player_count: 3,
      play_min: { typical: { median: null }, sampled: { median: null } },
      p_play_exceeds_target: { typical: null, sampled: null },
      p_play_within_tolerance: { typical: null, sampled: null },
    },
  ],
  outcome: [],
};

check("typical playtime reads the headline clock", typicalPlayMinutes(headline, 2), 42);
check("inside one lesson is one minus exceeds", insideOneLessonShare(headline, 2), 0.75);
check("it is NOT the within tolerance field", insideOneLessonShare(headline, 2) === 0.1, false);
check("a null stays null, it does not become zero", insideOneLessonShare(headline, 3), null);
check("an unknown player count gives null", typicalPlayMinutes(headline, 9), null);
check("player counts come through", playerCounts(headline), [2, 3]);

console.log("\nformatting");
check("a null minute count is the placeholder", formatMinutes(null), "XX min");
check("a share becomes a percentage", formatShare(0.75), "75%");
check("a null share is the placeholder", formatShare(null), "XX%");
check("an unknown file size is the placeholder", formatFileSize(null), "XX KB");
check("bytes become kilobytes", formatFileSize(2048), "2 KB");
check(
  "the step line reads as a sentence",
  formatStepLine(2, 3, "Prepare the run"),
  "Step 2 of 3, prepare the run",
);
check(
  "fed the activity, the line matches the Figma frame word for word",
  formatStepLine(
    toRunProgress({ ...base, state: "running", phase: "extraction" }).stepIndex,
    3,
    toRunProgress({ ...base, state: "running", phase: "extraction" }).activity,
  ),
  "Step 2 of 3, preparing the run",
);
check(
  "a game with no review says so",
  formatLastReview(null, null, false),
  "Not run yet",
);
check(
  "a reviewed game shows placeholders until real numbers arrive",
  formatLastReview(null, null, true),
  "Last review XX min, XX% inside one lesson",
);

console.log("\nthe results screen");

/*
  The same shape the backend sends, with just enough filled in to ask one
  question at a time. The player count keys are strings because the targets
  arrive as a JSON object and JSON keys always are.
*/
const review = {
  ...headline,
  targets: { basis: "play", tolerance_pct: 5, min_by_player_count: { 2: 60 } },
  timings: { timings_file: null },
  designer_questions: [{ rank: 1 }, { rank: 2 }],
};

check(
  "the playtime table has one row per player count",
  playtimeRows(review).map((row) => row.playerCount),
  [2, 3],
);
check(
  "a row carries the spread and the share together",
  playtimeRows(review)[0],
  { playerCount: 2, shortEnd: null, middle: 42, longEnd: null, insideShare: 0.75 },
);
check("the target is read by player count", targetMinutes(review, 2), 60);
check(
  "a player count with no target gives null, not a borrowed one",
  targetMinutes(review, 3),
  null,
);
check("no timings file means every duration is assumed", timingsWereMeasured(review), false);
check("open questions are counted, not guessed", openQuestionCount(review), 2);
check("an undecided verdict is empty, not a word", verdictFor(review, 2), "");

check("a cooperative game has a team result", outcomeSlotApplies("cooperative", "team_finished"), true);
check("and no winning score", outcomeSlotApplies("cooperative", "winning_score"), false);
check("a competitive game has tied games", outcomeSlotApplies("competitive", "tied_games"), true);
check("and no team result", outcomeSlotApplies("competitive", "team_finished"), false);

const measured = {
  mode: "competitive",
  win_share_by_seat: [
    { seat: 1, share: 0.3, fair: 0.25 },
    { seat: 2, share: 0.45, fair: 0.25 },
  ],
  win_share_by_role: [],
};
check(
  "the seat named is the one furthest from its fair share",
  mostUnfairSeat(measured).seat,
  2,
);
check(
  "with nothing measured there is no such seat, rather than the first one",
  mostUnfairSeat({ win_share_by_seat: [{ seat: 1, share: null, fair: null }] }),
  null,
);
check("no roles measured gives null too", mostUnfairRole(measured), null);

console.log("\nformatting the results screen");
check("a count out of a total, both unknown", formatOutOf(null, null), "XX of XX");
check("and both known", formatOutOf(3, 7), "3 of 7");
check(
  "a fair share line reads as a sentence even with nothing in it",
  formatFairLine("Seat", null, null, null),
  "Seat XX wins XX% of games, fair share is XX%",
);
check("the typical clock is written as what it is", formatClock("typical"), "middle of three");
check("an unknown clock is the placeholder", formatClock("something else"), "XX");
check("no finish time is the placeholder", formatWhen(null), "XX");
check("so is a time that will not parse", formatWhen("not a date"), "XX");
check("on_target is written as words", formatVerdict("on_target"), "on target");
check("an empty verdict is the placeholder", formatVerdict(""), "XX");
check(
  "a slot that does not apply says so in words, never with a number",
  NOT_APPLICABLE,
  "not applicable for this game",
);

console.log("\nthe saved games list");
check("a count under eleven is written as a word", formatCountInWords(2), "Two");
check("one game reads as One, not 1", formatCountInWords(1), "One");
check("and past ten the digit is shorter than the word", formatCountInWords(11), "11");
check("no games reads as No", formatCountInWords(0), "No");

console.log(failures === 0 ? "\nall checks passed" : `\n${failures} CHECK(S) FAILED`);
process.exit(failures === 0 ? 0 : 1);
