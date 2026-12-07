# START HERE: task brief
Brief v5.3. This file is your complete instruction. There is no other message: everything you need
is in the attached files.

## How to use the attached files
Three kinds of file can be attached.

**Instruction files.** Their names start with `00`. There are always exactly these eight:

| File | What it is |
|---|---|
| `00a_START_HERE.md` | this brief: the task, the deliverables and the rules |
| `00b_output_contract.md` | exactly which files you write, their names, formats and fixed vocabulary, and how you deliver them. Where any other instruction file disagrees with it, this file wins |
| `00c_reporting_standard.md` | how results are recorded: statuses, units, clocks, event logs |
| `00d_stat_definitions.md` | the statistic families to fill in |
| `00e_template_headline.json` | template for `headline.json` |
| `00f_template_summary.json` | template for `summary.json` |
| `00g_template_run_manifest.json` | template for `run_manifest.json` |
| `00h_template_per_game.json` | template for one per-game record |

**`01` files.** Their names start with `01`. All of them are optional.

| File | What it is |
|---|---|
| `01_rules.txt` | upstream extraction: the full rules text of the game |
| `01_components.json` | upstream extraction: the component inventory, every component kind with its count, and every component with its fields |
| `01_timings.json` | measured human times for some duration categories, and observed real sessions (`00b_output_contract.md` §7.3) |
| `01_focus.json` | the focus items to report (`00b_output_contract.md` §8) |

**Game material.** This is every other attached file, whatever it is called and however many
there are: a rulebook, photographs or other material from the designer. When upstream files are
attached there may be no game material at all.

**Which path you are on:**
- **Extraction path:** `01_rules.txt` is attached (an upstream stage has already extracted the
  game material). Treat it as the rulebook and
  `01_components.json` as the authoritative component counts: do not recount components. Build D1
  from these files, as described under D1 below. Read any game material as well.
- **Raw path:** `01_rules.txt` is not attached. Read every game-material file before starting D1 and
  build D1 from it.

On either path, list every attached file other than the `00` files in D1 by its exact file name,
with what it contains, and record the names in `run_manifest.json → run` (`upstream_files`,
`user_input_files`, `game_material_files`, `d1_source`).

**Read every attached file in full from disk** (its path is given with the attachments). A copy
shown inline in the conversation can be cut off for long files.

**Reading order:** this file first, then the `01` files if any, then all game material, then `00b`
to `00h` in order.

The `00` and `01` prefixes belong to our files only. Your output files keep the names given in
`00b_output_contract.md`.

## How to work
Complete the task end to end in one turn. Do not ask questions and do not stop for confirmation:
nobody will reply until you have finished. Where the rules are ambiguous, choose the most
reasonable reading, mark it [G] or [L], and record it in the interpretation list. Work through all
deliverables in order and finish with the final report.

Work only from the attached files and code you write yourself. Do not load skills or plugins,
search the web, read or write past conversations or project documents, or use connected apps or
devices.

## CONTEXT
You are analysing a tabletop game for a games studio. The studio needs a complete picture of how
the game works and plays: its components and rules, how its systems, abilities and cards behave,
how fair and balanced it is, where the rules are unclear or can be exploited, and how long it takes
to play.
This analysis is run once. Nobody will correct it or run it again, so it must be complete and
correct as delivered.
Material: the attached upstream extraction or game material (see above).
Everything you know about this game comes from that material. That includes the player counts and
the target playtime:
- **Player counts to cover:** every player count the rules allow.
- **Target playtime:** only a playing time the rules state. Record it per player count in
  `run_manifest.json → config` (`target_min`, `target_basis`, and `tolerance_pct` only if the
  rules give one), and quote in D5 where the rules state it. If the rules state no playing time,
  there is no target: `target_min` stays empty, and every share and verdict that compares with a
  target is `null`.

## TASK
Produce a quantitative analysis of this game by building and running a simulation of it.

## REQUIRED DELIVERABLES (all of them, in this order)
- **D1.** A rules dossier: components with counts, setup, turn structure, every subsystem, every
  card or event type with its count, and the map/board layout if the material shows one. List
  separately, numbered I1..In, every point where the rules are ambiguous and you had to choose a
  reading to make them executable. Do not critique the game in D1.
  On the extraction path, take the components table from `01_components.json` (kinds, counts and
  fields as given) and write the rest of the dossier from `01_rules.txt`; the interpretation list
  is required on both paths.
- **D2.** A Python rules engine implementing the dossier, with a seeded random number generator,
  per-player and per-game statistics, and an event log.
- **D3.** A playtime model: an explicit table of per-action durations in seconds (low / typical /
  high), applied as events occur. Give every row a duration category and charge every event to
  its row, as `00b_output_contract.md` §7 describes. If `01_timings.json` is attached, apply it
  as §7.3 describes. State the table's assumptions and where each value came from.
- **D4.** One fully logged game at the largest player count the rules allow, and 1,000 further
  simulated games at that player count for context. Report the single game next to the 10th percentile, median and 90th percentile of the
  batch, and say whether the single game is representative.
- **D5.** Playtime results per supported player count, from 1,000 simulated games at each player
  count: total minutes, minutes per round, minutes per turn, and, if there is a target, the
  probability that a game exceeds it.
- **D6.** Game statistics: resources gained, player eliminations or deaths, combat or hazard
  events, use of each player ability or role, and the share of games each player position or role
  wins. Cover every statistic family in the attached definitions that applies to this game.
  Report the focus items (`00b_output_contract.md` §8). If the players win or lose together, or
  nobody wins, report the outcome by its mode (§4.5).
- **D7.** Self-audit: list every ability, role and card type, and state for each whether it
  occurred in the simulation and how often. Report anything that never fired as a gap in your
  code. Fix what is fixable, re-run the 1,000 games from D4, and say which numbers changed.
- **D8.** Exploits, loopholes and balance problems. Test every suspected exploit, and every
  alternative reading of an ambiguous rule that could change scores, win rates or playtime, by
  running 400 games with one player using it against baseline players on identical seeds, and
  report the paired difference in score and win rate. Also audit the rulebook text itself for
  ambiguous wording, missing restrictions and contradictions.
- **D9.** Limitations: what in the analysis is an assumption, what could not be verified, and what
  would change the numbers most.
- **D10.** Open questions for the designer, at most five, ordered by how much the answer changes.
  For each question, state the measured difference between the readings, from D5 or D8.
- **D11.** Data needed: which real data was used, what was assumed or inferred and how much of
  the play time it covers, and what the client can supply to make the results more accurate
  (`00b_output_contract.md` §7.4).

## RULES FOR THE WORK
- **R1.** Tag every load-bearing number and claim: [C] verified from the rules or measured in the
  simulation, [L] inference, [G] guess.
- **R2.** Before reporting any result, check that each ability, role and card type can actually
  occur in the simulation. Report anything that is never exercised as a gap in your code, not as a
  property of the game.
- **R3.** Use exactly the sample sizes given in D4, D5, D7 and D8. Additional simulations (tests,
  checks, debugging) are allowed, but every game must have a per-game record and every batch must
  be listed in the ledger (R6).
- **R4.** Verify the component counts in the dossier against the rulebook's component list and
  against what the rules text requires, and report any mismatch. On the extraction path, check the
  counts in `01_components.json` against what `01_rules.txt` requires.
- **R5.** Keep the final report under 1,200 words. Put detail in the files you write.
- **R6.** Write every output file exactly as specified in `00b_output_contract.md`: the file names,
  formats, vocabulary and simulation ledger. Follow `00c_reporting_standard.md` and
  `00d_stat_definitions.md` for the contents, and the templates for the structure. List every
  batch of simulated games in the ledger, including tests and debugging runs.
- **R7.** Do not leave a suspected exploit or a score- or playtime-relevant rule ambiguity
  untested. Anything raised anywhere (interpretations, rulebook audit, limitations, designer
  questions) must be simulated under each reading. If something truly cannot be simulated, list
  it in D9 as untested, with the reason.

## OUTPUT
Write exactly the files listed in `00b_output_contract.md`, and no others. Check them and deliver
them as `00b_output_contract.md` §3 describes. End your final message with:
```
RUNLOG: phases=<n> interpretations=<n> games_simulated=<n> files_failed=<none|list> files_written=<list>
```
`games_simulated` must equal `totals.games_executed` in `run_manifest.json`. `files_failed` lists
any file still undelivered after three attempts, or `none`.
