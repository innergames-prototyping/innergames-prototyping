# The output check (00i_check_outputs.py): what it does and how to use it
Project Pipeline / InnerGames. Output check version 1.5 (2026-12-08), for output contract v2.4
(`00b_output_contract.md`) and brief v5.4. Kit v5.4.

**Where it lives.** The check is one file, `system/00i_check_outputs.py`. It is the ninth instruction
file: the backend copies it into the run's folder with the other `00` files, hash-checked and
read-only, and the run calls it itself before it finishes (contract §3). After the run, the
backend calls it again through `tools/check_outputs.py`, which only forwards to `00i`, with the
RUNLOG line. `tools/timings.py` forwards to the timings code in `00i` the same way. So there is one
source, and the run is held to the same check it ran itself.

**What changed in v1.5** (each measured on real runs, §8):
- **M7:** names may start with a digit when the rulebook's name does (cards `1a`, `6_sided_dice`),
  and the baseline id `B0` may be declared in the `strategies` vocabulary.
- **H7:** `summary.json → strategies` may list the baseline `B0`. In a game without scores
  (every player's `score` null in the D8 records), `score_diff` keeps its object with `mean` and
  `ci95` null, strategy arms are
  judged on the `win_diff_pp` CI, and reading arms have `significant` = `null`.
- **P1:** a test or debug game of a D8 arm may use the D8 id form (`debug/v0/S1/3001`).
- **S2 (new, WARN):** a D4, D5, D7 or D8 batch run again on a newer engine supersedes the older
  one. The older games stay in their files and the ledger (P1–P3 and the event checks still see
  them); S1, H4–H7 use the newest batch only.
- **H0 (new):** `headline.json` has the shape of `00e_template_headline.json`, which is the shape
  the backend loads. Objects stay objects and lists stay lists, with `null` inside for a figure
  that could not be measured; text is text; the template's keys are there. A `ci95` may be `null`,
  and so may a reading arm's `win_diff_pp`, as the backend allows. Before H0, 30 fields could be
  written as a bare `null`, pass the check and still break the backend (review of #199). When H0
  fails, the later headline checks report what they can instead of crashing the check.
- **P3:** a seed of 0 is inside its ledger batch (from #215).
- **H2, S1 (kit v5.4):** the manifest's `config` is read in one place. A player count that is not a
  whole number, a target that is not one number of minutes (such as `"30-60"`), a tolerance that
  is not a number, or a `target_basis` other than `play` fails H2 (player counts also S1) and is left
  out of the later checks. Before, such a value stopped the check with exit 2, which ends the
  run without a repair round (review of #161). Targets are compared with play time only; a range
  in the rules is recorded as its middle (brief CONTEXT).
- **M1b:** the check for operator files (RUN-END, RESEND) among the game material is gone: kit v5.4
  runs through the API only.
- From kit v5.4's player counts and targets (PR #161): D4 and D7 at the largest player count in
  `config.player_counts`; `p_play_exceeds_target` needs only a target; the tolerance shares and the
  verdict need a tolerance too; without a target all of them are `null`.

## 1. What it is, in one paragraph
The output check is a small Python program that inspects one run's output folder and tells you
whether the run followed the output contract. It checks four things:
1. that the right files are there with the right names, packaged the right way;
2. that the fixed names inside them are used;
3. that the counts add up;
4. that the numbers in `headline.json` (the file the UI will read) can be rebuilt from the raw
   per-game data.

It prints a list of checks, each marked PASS, FAIL, WARN or SKIP, and ends with one line:
`RESULT: PASSED` or `RESULT: FAILED`. It only reads; it never changes, moves or creates anything
in the folder it checks.

What a PASS means: the run's files are complete and consistent, so the UI can load them safely.
It does **not** mean the analysis is correct. That stays your grading job (§7).

## 2. What you need
- Python 3.8 or newer. Nothing else: only Python's built-in modules.

## 3. Running it
| What you want | Command (Windows: `py` instead of `python3`) |
|---|---|
| What the run does itself, from its working folder | `python3 00i_check_outputs.py out` |
| Check a run's output folder by hand | `python3 kit.py check <out folder>` or `python3 tools/check_outputs.py <out folder>` |
| With the RUNLOG and a JSON result (as the backend does) | add `--runlog "<line>" --json <file outside the folder>` |
| Quick check, skipping the large event logs | add `--skip-events` |

**Run time:** a fake run (7,621 records) takes a few seconds; a real run of about 15,000 records,
events included, takes under a minute [C].

**Exit codes:** 0 = no failures (warnings allowed); 1 = at least one failure; 2 = the check
couldn't run (it says why and that the result is incomplete).

## 5. Reading the output
Each line looks like `[FAIL] F3  extra file: 'REPORT (1).md'`, followed by a `fix:` hint where
the script can tell what went wrong.
- **PASS:** checked and passed. **FAIL:** the run broke the contract. **WARN:** worth a look,
  not a breach. **SKIP:** couldn't be checked (usually a missing file); a SKIP is never a pass.

**Read from the top.** One root problem often causes several failures further down: a missing
`per_game_other.jsonl.zip` fails F2 and also P2 (ledger vs records). Fix the first failure in
each section, then run the check again.

## 6. Every check, in order
### Section 1: Files
| ID | Checks |
|---|---|
| F1 | No subfolders in `out\` |
| F2 | All 26 fixed-name files are present, with exact names (v1.4: `D03_duration_table.json`, `D11_data_needed.md`) |
| F2e | At least one `D02_engine_v<n>.py` |
| F3 | No files other than the contract's; names the likely cause (a copy with ` (1)` in its name, wrong case, bundle zip, archive type, PDF or Office file) |

### Section 2: Text files
| ID | Checks |
|---|---|
| T1 | Every Markdown and Python file is UTF-8 and not empty |
| T3 (WARN) | Windows line endings |
| T4 | `REPORT.md` is under 1,200 words |

### Section 3: JSON files
| ID | Checks |
|---|---|
| J1–J4 | `run_manifest.json`, `headline.json`, `summary.json`, `D01_board_layout.json` are strict JSON (no `NaN`/`Infinity`) |

### Section 4: Manifest
| ID | Checks |
|---|---|
| M1 (WARN) | No `run_id` or `condition` field |
| **M1c** | `run.d1_source` is `extraction` or `raw`. On `extraction`, `upstream_files` lists `01_rules.txt` (and `01_components.json`); on `raw`, it is empty. `user_input_files` lists only `01_timings.json` / `01_focus.json` |
| **M1b** | `run.game_material_files` lists the game material, with no `00` or `01` file and nothing inside a zip or folder. Empty is allowed only on the extraction path |
| M2 | Every ledger entry has exactly the 13 fixed keys |
| M3 | Ledger values use the fixed strings |
| M4 | `totals` = the ledger sums |
| M5 / M5b | One engine file per declared version; the ledger uses only declared versions |
| M6 | Vocabulary uses only the 17 fixed categories |
| **M7** | Vocabulary names are lowercase snake_case and may start with a digit, except ids in `readings` (`I<n>`, `R-I<n>[a-z]`) and `strategies` (`S<n>`, `B0`) |
| M8 (WARN) | The same name in two categories |
| M9 | The `files` list names every delivered file |
| M10 | Each file's size, SHA-256 and record count match the list |

### Section 5: Per-game data
| ID | Checks |
|---|---|
| Z1–Z5 | Readable zip; one member named like the zip at the root; DEFLATE (WARN); not truncated; every line valid JSON |
| **P1** | `game_id` unique (repeats allowed in `per_game_other` only), well-formed and consistent (test and debug games of an arm may use the D8 form); fixed strings incl. `outcome.mode`; cooperative games carry `team_result` and agree with `winner_seats`; D8 arm fields; purposes in the right file |
| P2 | Ledger vs records, batch by batch: every simulated game has a record, test and debug games included |
| P3 | Every seed lies inside its ledger batch's range |

### Section 6: Sample sizes
| ID | Checks |
|---|---|
| **S1** | D4 = 1 + 1,000 and D7 = 1,000 (1,001 WARN) at the largest player count; D5 = 1,000 per player count; D8 = 400 per baseline and 400 per arm, each arm on the seeds of the baseline of **its own engine version** |
| S2 (WARN) | Batches run again on a newer engine: the older ones are named and left out of S1 and section 8 |

### Section 7: Event logs
| ID | Checks |
|---|---|
| Z1–Z5 | As above |
| E1 | Every event has `game` and `type` (`dur` is checked in section 10) |
| E2 | No events for games that don't exist |
| E3 | Events for every D4, D5 and D7 game, and for the 100 lowest-seed games of the D8 baseline and each arm |

### Section 8: headline.json
| ID | Checks |
|---|---|
| **H0** | `headline.json` is an object in the shape of `00e_template_headline.json` (objects, lists, text and numbers where the template has them; `null` inside objects for unknown figures) |
| H1 / **H1b** | Top-level keys exactly as in the template (v2 adds `timings`, `focus_items`); `schema` = `headline_v2` |
| H2 / H3 | Player counts are whole numbers and each target one number of play minutes (`target_basis` `play`); player counts, targets, `games_executed` and final engine version match the manifest |
| **H4** | Playtime and outcome per player count **recomputed from the D5 games**, and agreement with `summary.json`. Competitive: seat and role win shares. Cooperative: `team_success_share`, empty seat/role lists. Mode matches the records |
| H5 | D4 single game and batch percentiles match the D4 records |
| H6 | D7 before/after medians match; gaps found = fixed + unfixed |
| **H7** | D8 arms match the per-game data; `summary.json` may list `B0`; `significant` agrees with the score CI (games without scores: the win CI, and `score_diff` with null values); score (and, for strategy arms, win or team-success) differences recomputed from pairs with the same seed and engine version |
| **H8** | Interpretation ids and tags; at most 5 designer questions, ranked; cited arms exist; duration table rows declared in any vocabulary category, with a fixed `category` and `value_source` |
| **H9** (new) | 1–3 focus items; each a declared name; `chosen_by` `input` or `run` with a reason; `outcome_metric` fits the outcome mode; every `spread` = largest − smallest option outcome |

Recompute rules: percentiles by linear interpolation (numpy's default); ties split wins equally;
tolerances are rounding only (minutes ±0.011, shares ±0.0025, points ±0.011, win difference ±0.11 pp).

### Section 10: Durations (new)
| ID | Checks |
|---|---|
| D1 | `D03_duration_table.json`: schema, unique row ids, declared names, fixed `category`, `per` and `value_source`, 0 ≤ low ≤ typical ≤ high, `assumed` values kept, `scale_factors` present |
| D2 | `headline.duration_table` has the same rows and values as the table |
| D3 | `headline.timings` lists the same provided / inferred / assumed categories and scale factors as the table; `timings_file` set only when something was provided |
| D4 | Every event carries `dur {row, n}` with a known row, and every D5 game's low, typical and high `play_min` equals the sum of its events' durations (contract §7.2) |

### Section 9: RUNLOG (only with `--runlog`)
| ID | Checks |
|---|---|
| L1 | `games_simulated` equals the manifest total |
| L2 | `files_written` lists exactly the contract's files, in order (wrong order = WARN) |
| **L3** | `files_failed` is present; `none` passes; any listed file fails, because the run could not write it |

## 7. What it does **not** check
- **Whether the analysis is right.** A wrong game model or a missed exploit passes. Grading stays
  with you.
- The text of the Markdown deliverables (D11 included), `summary.json` beyond the D5 playtime and
  the strategy list, statistic labels, event content beyond `game`, `type` and `dur`, and the CI
  values themselves.
- Whether the duration values are realistic. D4 proves the clocks follow from the table, not that
  the table is right. That is what measured timings and `playtime_recompute.py` are for.
- Whether the engines and `D02_run.py` run. It never executes code from a run, by design.
- **Runs before v5.1** fail F2, M1c, P1 (`outcome.mode`), H1/H1b, H8 and H9
  because those files and fields didn't exist yet. That shows the contract changed, not that the
  runs broke it.

## 8. How it was tested (2026-12-08, H0 and the seed fix 2026-12-15, H2/S1 2026-12-16) [C]
- **Five synthetic runs** written to contract v2.4, for 4–7 players (7,621 games each): raw
  competitive, extraction competitive and raw cooperative with a target and a tolerance, raw
  competitive with a target but no tolerance, and with no target. All **PASSED**.
- **97 cases**, one at a time (`tests/mutation_tests.py`): 64 earlier breakages (the operator-file
  case is gone), the seed-0 case from #215, 10 for v1.5, 8 from #161's third review (five target
  shapes H0 must catch, a player count written as text, a target written as a range, a session
  basis) and 7 for H0 (a bare `null` for
  `score_diff`, for a share object, for a list and for a text field, a key left out of a D8 arm,
  a `null` `arm_id`, and an allowed `null` `ci95`), and 7 from the reviews of #240 and #241
  (numbers past Python's int-string limit of 4,300 digits must fail their item, not crash the
  check: an engine version of 4,301 digits in a record and of 5,000 in the manifest, a seed of
  5,000 digits in a `game_id` and also as a JSON number, a `games_simulated` of 5,000 digits,
  ledger `games` whose sum has more than 4,300 digits, an event with a number of 5,000 digits).
  Five are allowed changes that must still pass: `B0` declared and
  listed in `summary.json`, names starting with a digit, test games named in the D8 form, a D5
  batch re-run on a newer engine, a game without scores. Five must fail: a name starting with
  `_`, `B0` as a D8 arm in the headline, a test id with a made-up middle part, a D5 batch
  duplicated on the same engine, `score_diff` filled in for a game without scores. **Every
  breakage caught, every allowed change passes.** Validator 1.4.1 fails all five allowed changes,
  on the same check ids as the real runs below.
- **H0 against the backend:** every field of a passing headline set to `null`, and every key left
  out, one at a time (310 cases): no case passes the check and then fails to load in the
  backend's `Headline` model, and none makes the check crash.
- **Ten real runs** (Run16–Run25, Sociality and Kansen Keren on kit v5.2, 30 Nov), events included:

  | Run | 1.4.1 | 1.5 |
  |---|---|---|
  | Run16 Soc1 | FAIL: M7 `B0`, H7 `B0` in summary | PASS |
  | Run17 Soc2 | PASS | PASS |
  | Run18 Soc3 | PASS (M8 warn) | PASS (M8 warn) |
  | Run19 Soc4 | FAIL: M7 card names `1`, `1a`… | PASS (M8 warn) |
  | Run20 Soc5 | FAIL: M7 `B0` | PASS |
  | Run21 KsKr1 | PASS | PASS |
  | Run22 KsKr2 | FAIL: S1, H4, H7 (D5 and five D8 arms run twice) | PASS, S2 warn: 7,400 superseded games named; H4 and H7 recomputed from the newest batches |
  | Run23 KsKr3 | PASS | PASS |
  | Run24 KsKr4 | PASS | PASS |
  | Run25 KsKr5 | FAIL: M7 `B0` | PASS |

  No run that passed under 1.4.1 changed result. The games-without-scores rule (H7) and the
  test-game id rule (P1) are tested on synthetic runs only: the runs that showed them (Goose Game
  and Lethal Dungeon, 7 Dec, #166) are not on this PC.

## 9. Troubleshooting
| Symptom | Likely cause and fix |
|---|---|
| `py` / `python3` not found | Windows: reinstall Python with "Add python.exe to PATH", or use `python`. macOS: `xcode-select --install` once. Linux: install `python3` |
| `No 'runs' folder found` | The kit folder isn't next to `runs\`. Move it, or add `--runs <folder>` once |
| F2 for files the RUNLOG lists | The run didn't write them to `out/`. Run the step that writes them again |
| M10 hash mismatch on one file | The file changed after the manifest was written. Rebuild the manifest from the files |
| "the checker itself crashed", exit 2 | A checker bug or a very unusual file; keep the error text |

## 10. If the contract changes
The fixed lists sit together at the top of the script under `# contract constants`
(`FIXED_FILES`, `PURPOSES`, `END_CONDITIONS`, `LEDGER_KEYS`, `VOCAB_CATEGORIES`, `ID_KEYS`,
`D1_SOURCES`, `UPSTREAM`, `USER_INPUTS`, `OUTCOME_MODES`, `HEADLINE_KEYS`, `EXPECTED`,
`EVENTS_D08_PER_ARM`); the duration categories sit in the timings section of the same file. Change the contract and
these lists together, bump `VERSION`, regenerate `tools/kit_hashes.json` (the check is a hashed
instruction file), and re-run the tests before using it on real runs:
`py tests\make_fake_run.py <empty folder>\out raw competitive` (also `extraction competitive`,
`raw cooperative`, `raw competitive no_tolerance` and `raw competitive no_target`), then
`py tests\mutation_tests.py <competitive out> tools\check_outputs.py <cooperative out> <no_tolerance out> <no_target out>`.
