# The service boundary

Every screen gets its data from `lib/api` and from nowhere else. Today the
data is mock. At step 12 the mock bodies become real fetches and no screen
changes. That is the whole point of the boundary.

## What is in each file

| File | Holds | Touches the network? |
| --- | --- | --- |
| `endpoints.ts` | every backend URL, in one place | no, it only builds strings |
| `types.ts` | the backend's shapes, mirrored by hand | no |
| `index.ts` | the functions screens call | yes, from step 12 |
| `mock.ts` | stand in data, every number null | no |
| `progress.ts` | turns a run status into a progress bar | no |
| `select.ts` | picks one player count out of a headline | no |

`lib/format.ts` sits beside it and turns a number into text. A null becomes
`XX min` or `XX%`, which is how the wireframe's placeholders and the
backend's "not known yet" turn out to be the same thing.

The split matters: four of the six files are pure. They can be read, reasoned
about and checked without a server, which is why `npm run check:api` can
verify them today.

## Backend facts, read from the code

Routes come from `backend/app/extraction/api.py` on `staging`. There are two
routers and the split is not obvious:

- `/api/v1/extractions` holds listing, status, events, files and cancel
- `/api/v1/runs` holds starting a run and reading its results

**A real discrepancy, needs confirming with Youri.**
`docs/backend/pipeline-flow.md` lists `GET /api/v1/runs`,
`GET /api/v1/runs/{id}` and `POST /api/v1/runs/{id}/cancel`. None of the three
is in the code; the working versions are under `/api/v1/extractions`.
`endpoints.ts` follows the code, because the code is what answers a request.

**The backend takes PDFs only.** `start_run` refuses anything else with a 400
and the message "Only PDF files (real PDFs) are accepted". The wireframe
dropzone names PDF, PNG, JPG and plain text. The screens say the file types
need confirming rather than promising four.

## Two numbers worth arguing about

**Typical playtime** is the median of `play_min` on the clock the headline
names in `headline_clock`. Play time only, setup excluded.

**Inside one lesson** is `1 - p_play_exceeds_target`. It is deliberately NOT
`p_play_within_tolerance`: that field is the chance of landing inside the
tolerance band around the target, a narrower question that would read lower.
Both are shares from 0 to 1 and both look plausible on screen, so picking the
wrong one would be a believable mistake. Confirm before step 12.

## The progress bar is an estimate

The backend reports `state` and `phase`. It reports no percentage and no
"step 2 of 3". Both of those are the wireframe's idea. `progress.ts` turns
the phase into a coarse position, so the bar moves in jumps rather than
smoothly, and shows nothing at all when the run is waiting or has stopped.
No percentage is ever shown to the user as if it were measured.

## Checking it

```
npm run check:api
```

Runs the pure functions and prints a pass or fail per case. There is no test
runner in this project yet, which waits on issue #111, so this is a plain
script. When the runner arrives these become real tests and the script goes.

## Changed in step 7

`RunProgress` gained an `activity` field, and `progress.ts` gained
`RUN_ACTIVITY` beside `RUN_STEPS`.

Figma names the three steps twice and differently. The side panel lists
"Prepare the run". The line above the progress bar reads "Step 2 of 3,
preparing the run". Both wordings are real, so both are written down rather
than one being bent into the other by a string trick that would break on the
next step name.

`RunStatus` from the backend already carries an `activity` field which will
eventually be a better source than a fixed list. It is not used yet, because
nothing has confirmed what it contains. Step 12 revisits it.

`ChosenFile.sizeBytes` became `number | null`. A file the designer has just
picked always has a size. A file that comes back from a run does not:
`RunStatus.files` is a list of names with nothing attached. Null renders as
the wireframe's "XX KB".

`cancelRun` is still unused. The backend has the endpoint and this boundary
wraps it, but the Version 5 processing frame has no Cancel button, so no
screen calls it. Noted rather than guessed at.

## Added in step 8

`select.ts` gained the selectors the results screen needs: `playtimeRows`,
`targetMinutes`, `verdictFor`, `timingsWereMeasured`, `openQuestionCount`,
`outcomeSlotApplies`, `mostUnfairSeat` and `mostUnfairRole`. `lib/format.ts`
gained `NOT_APPLICABLE`, `formatOutOf`, `formatFairLine`, `formatClock` and
`formatWhen`.

**The designer's own layer names confirm the "inside one lesson" field.**
The Figma metric slot is named `Slot / playtime.p_play_within_target`. There
is no such field in the backend. There is `p_play_exceeds_target`, and
"within target" is its opposite, which is what `insideOneLessonShare`
computes. That is the best evidence available that the two numbers above are
read the right way round, and it was found independently of the reasoning
already written down here.

**The targets are keyed by player count as a string.** `min_by_player_count`
arrives as a JSON object, and JSON keys are always strings, so
`targetMinutes` looks up `String(playerCount)`. A player count with no target
gives null rather than borrowing another count's.

**A slot that does not apply says so in words.** Figma writes the rule on
node 482:370: a slot that does not apply shows "not applicable for this game"
instead of a number. Which slots apply is decided from the backend's own
`mode` field, not guessed from whether a number happens to be missing. A
cooperative game has no winning score and no tied games; a competitive one
has no team result. A zero in those boxes would read as a measurement, and
it would be a measurement of nothing.

**The fairness lines name the seat and role furthest from fair**, because
that is the one a designer would look at. With nothing measured there is no
such seat, so the line stays a placeholder rather than picking the first one
and presenting it as interesting.

### Fields the results screen shows that the backend has no source for

Both are left as placeholders rather than filled with something close
enough, and both need confirming with the group.

| On screen | Where | Why it is a placeholder |
| --- | --- | --- |
| Checks passed, "XX of XX" | Details view | `Headline` has no checks field at all |
| Do the physical pieces last the session | Outcome view, second card | there is no component supply model in the API |

**`Last run` is the one real value on the screen.** It is the mock run's own
finish time, which the prototype genuinely knows, so it is shown rather than
replaced by XX. Everything else that looks like a number is a placeholder.

## Checked in step 9 against real files, without reading them

A teammate produced two real runs. They are private InnerGames simulation
output, they live outside this repository, and nothing from them is in it.
What was read was the SHAPE of five JSON files: a script printed key paths
and value types and never printed a value.

**What that confirmed.** Every field the screens already use exists and is
spelled the way these types spell it. Two things that were guesses are now
verified: `targets.min_by_player_count` really is keyed by the player count
as a string, which is what `targetMinutes` looks up, and a seat win share
and a role win share really do carry a `fair` number next to `share`, which
is what the outcome view's two fairness lines read.

**What that added.** `types.ts` gained the fields the real files have and
these types did not: `ci95` on three types, three more playtime fields, four
more outcome fields, the timings scale factors, the duration table, the
designer question source arms, and the engine self audit. None is invented.
Most are not on a screen.

**What that left open.**

| Question | Why it matters |
| --- | --- |
| Does the endpoint return headline.json itself, or a wrapper around it? | the file has a `schema` string and no run id. `HeadlineResult`, with `schema_version` and `run_id`, is the envelope we assumed |
| Is "Checks passed, XX of XX" meant to be `d7_audit.gaps_fixed` out of `gaps_found`? | that is the only pair in the real file shaped like it. Step 8 could find no source at all, so this is a candidate, not an answer |
| Is there any source for the physical pieces card? | `components.json` counts the pieces a game has, but nothing seen says whether a supply runs short during a session |
| Which file or files will the backend actually serve to this app? | today the screens are built against headline.json. `summary.json` and `run_manifest.json` carry more, and nothing says which of the three an endpoint returns |

**One useful spin off.** `run_manifest.json` lists the run's own files as
`{ name, bytes, sha256, records }`. That is a real source for the file names
and the "XX KB" sizes on the import and processing screens, which until now
had none.

## Step 12, connecting the backend

The boundary did what it was built for: the screens did not change. Two new
files sit below `index.ts`, and each exported function now begins with one
line that picks a side.

| File | Holds | Touches the network? |
| --- | --- | --- |
| `mode.ts` | the one flag, `USE_MOCK_DATA` | no |
| `http.ts` | fetching, timeouts and what an error means | yes |
| `live.ts` | the real calls, and runs mapped to saved games | through `http.ts` |

### Turning it on

```
cp .env.example .env.local      # then set NEXT_PUBLIC_USE_MOCK_DATA=false
npm run dev
```

It defaults to the mock, because the backend is a separate service that has
to be started, and a dashboard showing placeholders is more use to somebody
opening this cold than one showing an error. `BACKEND_ORIGIN` says where the
backend is, and it is read in two places: `next.config.ts` proxies `/api/v1`
so the browser sees one origin and no CORS header is needed, and `http.ts`
calls the backend directly from the server rather than going out to our own
proxy and back.

### A 404 is an answer, not a failure

`getHeadline`, `getRunStatus` and `cancelRun` return `null` on a 404, and
throw on anything else. A null draws a page that says what is missing; a
thrown error reaches the error boundary. The difference is the whole reason
the screens can tell "no such run" apart from "the backend is down".

That distinction found a third state nobody had drawn: a run that finished
without writing an analysis. The run is real and done, and
`GET /runs/{id}/headline` answers 404. The review screen now says the run has
no review, rather than claiming the page does not exist.

### Runs are not games, and this needs confirming

The backend has no games. It has runs, and a run is one attempt at one set of
PDFs. The Version 5 "Saved games" screen shows games, so `liveListSavedGames`
bridges it: list the runs, fetch the review of each finished one, name a game
from its review, and fall back to the first file's name for a run with no
review so it does not vanish from the screen.

Three things about that are decisions, not readings, and all three want a
teammate's answer:

- two runs of the same game stay two rows. Which should win, the newest or
  the one that finished, is a product question
- the overview chart needs one number per game, and it uses the lowest
  player count, because that is the one row every game has
- it costs one request per finished run. Fine for a class, wrong for a
  thousand. The fix is a games endpoint, not a cleverer loop

### `activity` is now used

Step 7 wrote down that `RunStatus.activity` would eventually beat a fixed
list of three step names, once somebody confirmed what it contains. A run in
progress now shows it, with the fixed list as the fallback for an empty one.
`lib/format.ts` drops the capital on its first word so the line still reads
as one sentence, and leaves an acronym alone, so "Reading PDF" does not
become "reading pdf".

### What is verified, and what is not

The backend was not reachable on the machine where this was written. The live
path was run against `scripts/stub-backend.mjs`, which serves the shapes
`run_models.py` and `run_results.py` define, and checked by
`npm run check:live`:

```
npm run stub-backend                                     # one terminal
NEXT_PUBLIC_USE_MOCK_DATA=false BACKEND_ORIGIN=http://127.0.0.1:8099 npm run dev
npm run check:live                                       # a third
```

That proves the paths, the mapping, the 404 handling, a real multipart
upload and the error boundary when nothing answers. It does not prove the
real backend agrees with its own models. Run those three commands against
the real service before trusting it.
