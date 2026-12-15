/*
  A stand in for the backend, for testing the frontend's live path.

  WHY THIS EXISTS. The real service was not reachable on the machine where
  step 12 was written, and "it type checks" is not the same as "it works".
  This serves the shapes the backend's own models define, so the fetching,
  the mapping and the error handling can be run rather than reasoned about.

  WHAT IT IS NOT. It is not the backend and it is not a mock of InnerGames
  data. Every number below is invented for this test and chosen to be
  obviously round. Nothing here is a measurement, and nothing here goes on a
  screen outside this test.

  The shapes come from, and only from:
    backend/app/extraction/run_models.py   RunStatus, RunState
    backend/app/extraction/run_results.py  HeadlineResult
    frontend/lib/api/types.ts              the same, as this app reads them

  Usage: node scripts/stub-backend.mjs [port]     default port 8099
*/
import { createServer } from "node:http";

const port = Number(process.argv[2] ?? 8099);

const NOW = "2026-01-01T10:00:00Z";
const LATER = "2026-01-01T10:40:00Z";

function status(id, state, files, extra = {}) {
  return {
    id,
    state,
    files,
    started: NOW,
    finished: state === "running" || state === "waiting" ? null : LATER,
    activity: state === "running" ? "Simulating sessions" : "",
    phase: "analysis",
    results: state === "done" ? ["results/components.json"] : [],
    checkpoint: null,
    error: state === "failed" ? "The rulebook could not be read." : "",
    ...extra,
  };
}

/* Four runs: finished with a review, finished without one, running, failed. */
const RUNS = [
  status("run-alpha", "done", ["alpha-rules.pdf"]),
  status("run-beta", "done", ["beta_rules.pdf"]),
  status("run-gamma", "running", ["gamma-rules.pdf"]),
  status("run-delta", "failed", ["delta-rules.pdf"]),
];

function minutes(median) {
  return { p10: median - 10, median, p90: median + 10, mean: median };
}

function share(value) {
  return { share: value, ci95: [value, value] };
}

/* Invented. Round on purpose, so no reader mistakes them for measurements. */
function headline(game, typicalMin, exceedsShare) {
  return {
    schema: "headline/1",
    game,
    rulebook_file: "rules.pdf",
    player_counts: [4],
    targets: { basis: "one lesson", tolerance_pct: 10, min_by_player_count: { 4: 60 } },
    headline_clock: "typical",
    engine_version_final: "stub",
    games_executed: 100,
    duration_table: [],
    timings: {
      timings_file: null,
      categories_provided: [],
      categories_inferred: [],
      categories_assumed: [],
      scale_factors: { low: 0.8, typical: 1, high: 1.2 },
      assumed_share_of_play_time: 0,
      sessions: [],
    },
    playtime: [
      {
        player_count: 4,
        engine_version: "stub",
        n_games: 100,
        play_min: {
          typical: minutes(typicalMin),
          sampled: minutes(typicalMin),
          low_median: typicalMin - 10,
          high_median: typicalMin + 10,
        },
        session_min_typical_median: typicalMin,
        round_min_typical_mean: 10,
        turn_min_typical_mean: 2,
        rounds_played_median: 5,
        turns_played_median: 20,
        p_play_exceeds_target: { typical: exceedsShare, sampled: exceedsShare },
        p_play_within_tolerance: { typical: 1 - exceedsShare, sampled: 1 - exceedsShare },
        p_play_below_tolerance: { typical: 0, sampled: 0 },
        verdict: "on_target",
      },
    ],
    outcome: [
      {
        player_count: 4,
        engine_version: "stub",
        mode: "competitive",
        n_games: 100,
        team_success_share: share(null),
        score_per_player_mean: 10,
        winning_score_median: 20,
        tie_share: 0,
        players_with_zero_score_per_game_mean: 0,
        players_reaching_zero_lives_per_game_mean: 0,
        win_share_by_seat: [{ seat: 1, share: 0.25, ci95: [0.2, 0.3], fair: 0.25 }],
        win_share_by_role: [],
      },
    ],
    d7_audit: {
      engine_before: "stub",
      engine_after: "stub",
      gaps_found: 10,
      gaps_fixed: 10,
      gaps_unfixed: 0,
      rerun_play_min_typical_median: { before: typicalMin, after: typicalMin },
    },
    designer_questions: [
      {
        rank: 1,
        question: "A placeholder question from the stub backend.",
        measured_difference: "none",
        source_arm_ids: [],
      },
    ],
  };
}

/* run-alpha has a review. run-beta finished but wrote no analysis, so 404. */
const HEADLINES = {
  "run-alpha": { schema_version: 1, run_id: "run-alpha", headline: headline("Alpha", 50, 0.2) },
};

const started = new Map();

function send(res, code, body) {
  const text = JSON.stringify(body);
  res.writeHead(code, { "content-type": "application/json", "content-length": Buffer.byteLength(text) });
  res.end(text);
}

function notFound(res, what) {
  send(res, 404, { detail: `no such ${what}` });
}

const server = createServer((req, res) => {
  const url = new URL(req.url, `http://127.0.0.1:${port}`);
  const path = url.pathname;
  const all = [...RUNS, ...started.values()];
  const find = (id) => all.find((run) => run.id === id);

  if (req.method === "GET" && path === "/api/v1/extractions") return send(res, 200, all);

  const cancel = path.match(/^\/api\/v1\/extractions\/([^/]+)\/cancel$/);
  if (req.method === "POST" && cancel) {
    const run = find(decodeURIComponent(cancel[1]));
    if (!run) return notFound(res, "run");
    return send(res, 200, { ...run, state: "cancelled", finished: LATER, activity: "" });
  }

  const one = path.match(/^\/api\/v1\/extractions\/([^/]+)$/);
  if (req.method === "GET" && one) {
    const run = find(decodeURIComponent(one[1]));
    return run ? send(res, 200, run) : notFound(res, "run");
  }

  const head = path.match(/^\/api\/v1\/runs\/([^/]+)\/headline$/);
  if (req.method === "GET" && head) {
    const id = decodeURIComponent(head[1]);
    if (!find(id)) return notFound(res, "run");
    const result = HEADLINES[id];
    return result ? send(res, 200, result) : notFound(res, "headline");
  }

  if (req.method === "POST" && path === "/api/v1/runs") {
    /* The body is read and thrown away: this checks that a multipart POST
       arrives and is answered, not what the backend would do with it. */
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      const id = `run-new-${started.size + 1}`;
      const run = status(id, "running", ["uploaded.pdf"]);
      started.set(id, run);
      send(res, 201, run);
    });
    return;
  }

  notFound(res, "route");
});

server.listen(port, "127.0.0.1", () => {
  console.log(`stub backend on http://127.0.0.1:${port}`);
});
