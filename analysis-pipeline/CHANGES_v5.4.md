# Kit v5.4: change list (draft, 2026-12-08, updated 2026-12-16)

Status: **draft, not frozen.** v5.2 is the current stable kit (its files are in git history).
Labels in this draft: kit `v5.4-draft`, brief v5.4, output contract v2.4, output check 1.5.
This draft was labelled `v5.3-draft` until 16 Dec; the content is the same kit, renamed v5.4.
The kit is for API runs only (the backend); the chat-app procedure is gone.

## A. Suggested by others (PR #161, Oxey; review fixes by Yoeri)
| # | Change | Files |
|---|---|---|
| A1 | Player counts come from the rules ("every player count the rules allow") | `00a` |
| A2 | Target playtime only when the rules state one; otherwise no target, and every share and verdict that needs it is `null` | `00a`, `00b`, `00e`, `00g` |
| A3 | D4 and D7 at the largest player count | `00a`, output check |
| A4 | Share over target needs only a target; tolerance shares and verdict need a tolerance | output check |
| A5 | `playtime_recompute` gives no verdict without a tolerance | `tools/playtime_recompute.py` |
| A6 | No names or examples from a specific game (instructions, help text, tests, timings template) | `00b`, `00d`, tools, tests, templates |
| A7 | `usage_extract` no longer flags "lethal"/"dungeon" skills | moot: `usage_extract.py` removed (C3) |
| A8 | Tests for 4-7 players, no tolerance, no target; `recompute_tests.py`; mutation suite exits 1 on a miss | `tests/` |

## B. Output check: fixes from the failure review (ours, 8 Dec)
Measured on Run16-25 (30 Nov) and the runs in #166/#192. Each fix removes a disagreement between
the contract and the check, or a case the contract didn't cover.
| # | Cause | Change | Files |
|---|---|---|---|
| B1 | Baseline `B0` failed M7 and H7 (4 runs) | `B0` allowed in the `strategies` vocabulary and in `summary.json`; still not a D8 arm in the headline | `00b` §4.1/§4.2, check |
| B2 | Names starting with a digit failed M7 (cards `1a`, `6_sided_dice`) | Allowed when the rulebook's name starts with one | `00b` §4.2, check |
| B3 | Games without scores had no way to fill `score_diff` (H7) | `score_diff` keeps its object with `mean` and `ci95` null; strategy arms judged on the win-share CI; reading arms `significant` null | `00b` §5, check |
| B4 | Debug games of an arm used the D8 id form (P1) | Either id form allowed for test and debug games | `00b` §4.1, check |
| B5 | A batch re-run on a newer engine counted twice (S1, H4, H7) | Newest batch counts; older ones stay in the files and are named in a new S2 warning | `00b` §4.4, check |
| B6 | The session never saw the real check | **The check is instruction file `00i_check_outputs.py`.** The run runs it before it finishes, fixes failures by producing the output again (never by editing it), at most five check runs | `00a`, `00b` §3, `system/00i_check_outputs.py` |
| B7 | A bare `null` for `score_diff` passed the check and broke the backend; 30 fields in all, and a null `arm_id` crashed the check (review of #199) | **New check H0:** `headline.json` has the shape of `00e_template_headline.json` (objects stay objects, lists stay lists, `null` inside for unknown figures). The contract (§5) and the brief name the object form | `00a`, `00b` §5, check, tests |
| B8 | P3 failed a run seeded from 0 (#211, fixed by #215 in the old file) | The same fix in `00i` | check |

How B6 is built: `system/00i_check_outputs.py` is the one source of the check and of the timings
code. `tools/check_outputs.py` and `tools/timings.py` only forward to it, so the backend's call
(`tools/check_outputs.py`) and the other tools work unchanged. The backend copies every `system/00*`
file listed in `kit_hashes.json`, so it picks up `00i` with no backend change [C, backend/app/analysis/kit.py].

## C. Lab conditions and chat-app files removed (ours, 8 Dec)
| # | Removed | Why |
|---|---|---|
| C1 | `00a`: "Do not load skills or plugins, search the web…" | Lab isolation; the backend sets the session's tools itself |
| C2 | `00a`: "Nobody will correct it or run it again" | Lab framing; untrue with repair rounds |
| C3 | `tools/usage_extract.py` (contamination, skills, cost from a chat transcript) | Chat transcript only; the backend records cost |
| C4 | `tools/after_run.py`, `AFTER_RUN.bat/.sh` | Chat downloads, RESEND, RUN-END |
| C5 | `tools/before_run.py`, `BEFORE_RUN.bat/.sh` | Manual upload set; the backend checks the kit hashes |
| C6 | `operator/` (RUN-END, RESEND, CONTINUE), incl. the RUN-END fix of 20 Nov | Chat-app operator messages |
| C7 | `00b` §3.2/§3.3 delivery in batches and retries; `files_failed` "after three attempts" | Chat delivery. §3.2/§3.3 stay as "removed" lines so the backend's prompt (§3.1, skip §3.2-3.3, §3.4) still fits |
| C8 | Check M1b's operator-file test; chat wording in check messages (browser copies, downloads, uploads, `after_run.py`) | Chat-app only |
| C9 | `AB_prompt_instruments_v5.2.md`, `docs/backend_spec.md` | Chat-app operator procedure and the pre-backend spec; both stay in v5.2 |
| C10 | Count of instruction files: nine in `session.py` (the session's prompt), `kit.py` and `docs/backend/pipeline-flow.md` | The brief says nine; the prompt said eight (review of #199) |
| C11 | Dead references after #161: `pipeline-flow.md` cited the moved instruments file; `backend/tests/recorded/README.md` named the deleted game folder; the v5.2 instruments record notes the removed chat-app files | Review of #199 |

## E. Review of #161, third round (Yoeri; fixed here, 16 Dec)
| # | Cause | Change | Files |
|---|---|---|---|
| E1 | Headlines without a target that passed the check but gave a 500 on `/headline`: a share written as a bare `null`, `targets` or `targets.basis` `null`, `min_by_player_count` `null` or left out, a `verdict` or `p_play_below_tolerance` key left out | Caught by H0 (B7); the brief says a share stays inside its object. Five mutation cases | `00a`, tests |
| E2 | The check stopped with exit 2, so no repair round, on a player count written as text (`["2", 3, 4]`) or a target written as a range (`"30-60"`) | The manifest's `config` is read in one place; a value of the wrong type fails H2 (player counts also S1) and is left out of the later checks | check, tests |
| E3 | With `target_basis` `session`, the check compared the target with play time, `playtime_recompute.py` with session time | Targets are play time only: `target_basis` is `play` in the brief and both templates, and H2 fails any other basis. A range in the rules is recorded as its middle, per player count | `00a`, `00e`, `00g`, check, tests |

## F. Review of the stack (#240 and #241; fixed here, 16 Dec)
| # | Cause | Change | Files |
|---|---|---|---|
| F1 | A number no run writes crashed the check (exit 2, so no repair round), such as an engine version of 4,301 digits: Python 3.11+ refuses to convert a text of more than 4,300 digits to a number | The check keeps that limit and bounds the digits it converts: at most 9 in an engine version, 20 in a seed in a `game_id`, in `games_simulated` and in a ledger entry's `games`. A longer value fails its item (P1, P2, M3, M5, L1); an event line the check cannot read fails D4. Seven mutation cases | check, tests |

## D. Outside the kit, so the rest of the repository matches (ours, 15 Dec)
| # | Change | Why |
|---|---|---|
| D1 | Web UI: API types regenerated; the Ends in time and Verdict cards say when there is no target or no tolerance | A2 makes `verdict` and the targets nullable; the UI's types and four lines of `headlineCards.ts` assumed a target |
| D2 | `docs/design/README.md`: the target comes from the rules, not 30/45/60 | A2 |
| D3 | `docs/project/TestingStrategy.md`: the output check is `system/00i_check_outputs.py`; a change to it needs the mutation suite, unlike the prompt files in `system/` | B6 (review of #199) |

Kept and adapted: `playtime_recompute.py` and `import_sqlite.py` find outputs in `analysis/out`,
`out`, `_check/out` or the run folder, and `check.json` next to them; `playtime_recompute.py`
looks for `games/` both in the kit folder (your PC) and next to it (the repository), so the same
files work in both places; `kit.py` gets `check`.

## Tests (2026-12-08, updated 2026-12-16) [C]
- Five synthetic runs: all PASS. Mutation suite: 97 cases, all caught (8 new for E1-E3, 7 for F1; on the previous check the text player count stops it with a crash); 1.4.1 fails
  all five new v1.5 allowed cases, on the check ids the real runs failed on.
- H0 against the backend's `Headline` model: every field of a passing headline set to `null`, and
  every key left out, one at a time (310 cases): none passes the check and then fails to load.
- Ten real runs (Run16-25): 1.4.1 fails 5, 1.5 passes all 10 (rechecked with E1-E3: all record `target_basis` `play`). The 5 that passed before still pass.
  Run22's re-run batches are named in S2. Run18 writes a reading arm's `win_diff_pp` as `null`,
  which H0 accepts, as the backend does.
- `recompute_tests.py` passes; SQLite import and recompute work on a backend-style run folder.
- `kit_hashes.json` matches all 9 `system\` files.
- **Not tested:** a real run on this kit. That is the test for B6 (does the session run `00i`,
  and how many check runs does it need?).

## Open
- The backend's prompt still names §3.2-§3.4 of the contract (it still fits). #173 and #166 can
  reference B6.
- The five-check-run limit is a guess; set it after the first real run.
- On hold: the playtime spread between runs (#190, #193), waiting for measured timings.
- Player counts when the rules state none (#174).
- E3 records a playing-time range as its middle (16 Dec, decided by the kit's maintainer); a
  tolerance comes only from the rules. Revisit when real rulebooks with ranges come in.
