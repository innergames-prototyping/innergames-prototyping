# Rules and component extraction: every test, step by step

Working log of the extraction experiments of 8 October to 3 December 2026. Goal: turn a game's source files
(PDFs) into (1) the rules as plain text and (2) every component as structured JSON, with values that
are correct every time, for about $1 per game. Extraction only: no analysis, no spelling fixes
(typos must survive for a later static-analysis stage).

Test game: **The Bottom Line** (Maastricht Immersive Learning Lab). Four PDFs: two rules pages
(`spelRegels_page01/02`) and two card sheets (110 cards per sheet, fronts on page 1, backs on page 2).
Second game: **Catan** (12-page rulebook, components only pictured). Third game: **Stratego**
(6-page scanned rulebook, no component files). From step 19 on also **Lethal Dungeon**, **Love
Letter**, **7 Wonders Duel Solo** and **Dixit** (print-and-play PDFs), and **Catan** again, run
several times each to see whether runs agree. From step 32 on the whole pipeline (extraction into
the simulation), from step 37 **KansenKeren** and from step 40 **Sociality**, both InnerGames games.

Costs are USD at list price. "Main agent" = the orchestrating Claude Code session, priced from its
transcript (lower bound: hidden thinking isn't logged). "Reads" = the script's headless model calls.

## Where the skills and runs are

The `~/…` paths in this log, the skill repo with its tags and branches, and the optimizer, eval and
experiment kits of steps 52–56 are the author's own skill and test repos. They are kept outside this
repository and are not part of it. A commit hash in the steps names a commit in either this
repository or the skill repo; the runs and tags are all in the skill repo.

Since 18 November 2026 the skill and its tests are in one local git repo, `~/Documents/extraction-skill`
(see its README). A skill version is a commit (tagged by step), the latest test of each game is in
`runs/<game>/run-N/` with its `scores.md` and transcripts, and older tests are in the history. New
tests start with `scripts/run-tests.sh <game>`. The history starts at step 0, dated when each step
happened: every tested skill version is a commit followed by one with its runs, and experiments that
were never merged are `exp/` branches. The folder names in the steps below are the old folders in
`~/Documents`; this is where each one is in the repo:

| Old folder (`~/Documents/…`) | In the repo |
|---|---|
| `bottom-line-test/test-runs/*` (steps 5–18), run folders of steps 19–40 (`love-letter` … `sociality-runs/run-1..5`) | `runs/<game>` in the commit "Step N runs: …" after the skill it ran (tags `step-03` … `step-40`) |
| run folders of the experiments of steps 11, 13 and 28–30 (`bottom-line-test-dsh`, `lethal-dungeon-sonnet`, `-escalate`, `-survey`, `-survey-haiku`) | branches `exp/deepseek`, `exp/sonnet-readers`, `exp/escalate`, `exp/survey` |
| `skill-master` as of step 41 (InnerGames afd35ec) | tag `step-41`, branch `main` |
| `sociality-runs/rerun` | `runs/sociality` at 50ffbc1 |
| `kansenkeren/rerun2`, `catan-rerun`, `stratego-rerun` | `runs/{kansenkeren,catan,stratego}` at tag `step-42` |
| `catan-heldout`, `7wd-heldout`, `bottom-line-heldout` | `runs/{catan,7-wonders-duel,bottom-line}` at tag `step-43-runs` |
| `skill-master` now (with the CUT check) | tag `step-43`, tip of `main` |
| `catan-staged-try1` (its skill and run.sh) | tag `step-44-try1` (branch `stages`), runs at 939a803 |
| `catan-staged` | tag `step-44-try2`, runs at 304c214 |
| `skill-master-staging`, `bottom-line-staged` | tag `step-44`, runs at ba08f73 |
| `skill-master-staging3`, `kansenkeren-staged3` | tag `staging3`, runs at c6a6d66 (`bottom-line-staged3` never ran) |
| `sociality-staged4` (four stages before the board fix) | tag `step-44-four`, runs at 9309921 |
| `skill-master-staging4`, `bottom-line-staged4` | tag `staging4`, runs at 59f1498; `AUDIT.md` is `notes/staging4-audit.md` |
| `skill-master-staging5`, `bottom-line-staged5-netfail`, `bottom-line-staged5` | tags `staging5` and `step-45`, runs at a13c92e and bd6dc44; `OVERNIGHT.md` is `notes/staging5-overnight.md` |
| `skill-master-staging6`, `sociality-staged6`, `kansenkeren-staged6` | tag `staging6`, runs at 6dc6e61 (tip of `stages`) |
| `skill-master-staging7` | tag `staging7`, branch `review`, with its `EXPERIMENT.md` |
| `extraction-skill-overnight` (step 48) | branch `overnight` off 41a9c20: pass 1 at de3033f, pass 2 at b72324c, `overnight.sh` and the review in `notes/overnight/` |
| `review-test` (step 46) | `notes/staging7-part-a/` on branch `review`: the findings, logs and transcripts (the runs themselves are their source commits) |
| `bottom-line-test/assessment`, `bottom-line-test/extracted`, `kansenkeren/reference`, `sociality-runs/reference` | `references/{bottom-line,kansenkeren,sociality}/` (Bottom Line without the card and page images) |
| `lethal-dungeon-copy`, `share/lethal-dungeon-board-photo` | `references/lethal-dungeon/` (the reference made with the board photo, and the hand-corrected output) |

## Scoring

- Reference: `bottom-line-test/extracted/cards.json` (220 cards, 538 checkable values, 185 titles)
  and `extracted/rules/rules.md` (2,496 words, typos kept, no commentary, no page furniture, no text
  from inside pictures, score-sheet steps 1–7 as a numbered list).
- `assessment/score.py <results dir>`:
  - Rules: word-level diff after normalising case, punctuation and markup. *Recall* = share of
    reference words found in order; *precision* = share of extracted words that are in the reference.
    Same-length replacements that differ by a letter or two are listed as spelling changes (almost
    always a reader correcting a typo).
  - Components: items matched to reference cards by sheet/row/col (or by file name for image input).
    Each run names its own fields, so fields are aligned to reference attributes automatically.
    Values: asset colour/gold/silver, liability gold/rate, market RFR/MRP/5 signs.
  - Scorer fixes made along the way: a name-hint bug (liability rate scored 0/67 for test2, really
    67/67); values kept in free text (`"RFR + 3%"`) count; signs written as one string (`"0---0"`)
    and compound colour names (`"yellow-gold"`) are understood.
- The reference itself: 22 of 220 first-pass Haiku readouts were wrong (mostly card mix-ups within a
  row) and were corrected by hand. A blind re-read of every card one by one (220 Haiku agents, $1.01)
  agreed on 217/220. The 3 disagreements were errors in the re-reads. Two small known errors remain
  (a Head of R&D corner numeral; one back copied from the wrong card); neither affects scored values.

## Step 0 – first attempt (Opus, abandoned)

- Opus rendered the PDFs and wrote a cut-line splitter; it found 204 cards + 8 back designs (220
  exist). Abandoned and cleared before any output. ~$1.15.
- Time: 11 min, until it was interrupted (includes about 1 min spent answering a question).

## Step 1 – reference extraction (Opus orchestrator + Haiku subagents)

- Cards cut on the printer's cut lines (220 fronts + 220 backs). 22 Haiku subagents, one per sheet
  row, each reading 10 cards (front, rotated front, back). $0.35 for the readers.
- One reader delegated to a Sonnet subagent; discarded and re-run (~$0.28 wasted).
- Rules: text layer unusable (words broken up), so Opus read the page images.
- Result: 22/220 readouts wrong (10%), found via rulebook count reconciliation (every market/event
  design is printed twice) and by eye; corrected by hand. Orchestrator ~$6.2.
- Lesson: per-row readers mix up which card is which; one item per reader is much safer.
- Time: n/a for the orchestrator, which ran inside the long analysis conversation mixed with
  discussion. The 22 reader subagents ran in parallel and took about 4 min in total.

## Step 2 – wrong scope (game model + spec)

- Built a full game-model schema and had Opus/Sonnet/Haiku write a spec from the extracted data;
  a blind Opus assessor scored them 92/87/65. Costs: Opus $3.30, Sonnet $2.66, Haiku $0.28, assessor
  $4.01.
- Dropped: the task is extraction only. Archived.
- Time: the three spec writers ran in parallel: Opus 16 min, Sonnet 14 min, Haiku 20 min. The blind
  assessor took 72 min.

## Step 3 – single agent, PDFs only, no script

- Instructions + schema + validator, one agent does everything.
- Haiku ($0.16): rules recall 0.89 / precision 0.96; types 220/220, titles 182/185, values 444/538
  (82.5%). Market conditions worst (MRP 18/32, RFR 10/32): it read one copy per market title and
  assumed the rest were identical.
- Sonnet: died on the spend limit at ~$6.03 halfway; a clean retry was stopped at $2.25.
- Lesson: one agent reading everything is either inaccurate (Haiku) or far too expensive (Sonnet).
- Time: Haiku 13 min. Sonnet died on the spend limit after 24 min; the retry was stopped after
  12 min.

## Step 4 – skill + script (`extract.py`), Opus-built

Design: the agent only makes judgment calls; a script does all mechanical work and all reading.

- `render` pages; `crop` items (default `segment`: ink segmentation, any shape; `grid`/`boxes`
  fallbacks); `group` pixel-identical fronts into designs (220 cards → ~150 designs); `read` each
  design with independent `claude -p --model haiku` calls (one item per call, JSON schema output),
  ≥2 reads, more until every value has a majority (max 5); `check` (conflicts, back groups, counts
  from the rules); `rules` (regions read until every word has a majority, word-level merge);
  `assemble` + schema validation.
- Headless Haiku read ≈ $0.0015 per card read, about 3× cheaper than a subagent per card ($0.0046).
  (The ~13× first quoted here came from a $0.0005 test read, not a real card read.)
- Tests: synthetic hex sheet 31/31 items cut cleanly; Bottom Line 220/220 found without a grid.
- Result (Opus orchestrating, script reads only counted): values 538/538, titles 185/185, rules
  recall 0.929 / precision 0.818 (copied text from inside pictures). Reads $0.54.
- Time: n/a. This was a development run inside the analysis conversation, not a separate session.

## Step 5 – test2: Sonnet runs the skill (old skill)

- Fresh folder, only the 4 PDFs + skill. Sonnet main agent.
- Items 204/220 (skipped the 16 "OUT OUT OUT" filler cards deliberately), types 204/204, titles
  185/185, **values 538/538**.
- Rules recall 0.996, precision 0.819 (copied text printed inside illustrations); 1 typo corrected
  (dividion → division).
- Cost: main agent $2.24 (45 requests, ~123k context per turn, 31 images viewed) + reads $0.61 =
  **$2.85**.
- Time: 24 min (about 10 min of it waiting for the script's reads).
- Lessons: values are solved by the script; cost is dominated by the main agent's turns; rules need a
  stricter definition.

## Step 6 – rules step reworked

Decisions (from the user): don't copy text inside pictures; score-sheet steps as their own numbered
list; keep typos (a later stage flags them); drop page numbers etc. Reference rules rewritten
accordingly.

- New rules prompt (copy letter by letter incl. typos, `[image]` for pictures, no page furniture,
  per-region `note` for exceptions like the pictured score sheet).
- Rules regions enlarged to 1568 px before reading (kept "dividion" intact).
- Proofreading pass: each region split into two overlapping enlarged halves, Haiku lists misspelled
  words; the script flags SPELLING where the transcription has a corrected form. Test: whole regions
  caught "Summerize" 1/3 times; enlarged halves caught "Summerize" and "dividion" 3/3.
- Reads cached per region definition (hash), so editing regions can't reuse a stale read.
- `work/review.html`: each region image beside its text, fixes and flags highlighted.
- Scratch test of the new rules step: recall 1.0, precision 0.984 (only extra: a header the test
  config kept); the one typo correction was flagged. $0.56 total incl. components.

## Step 7 – cheaper main agent: lean launcher + rounds

- `run.sh`: `claude --safe-mode` (no CLAUDE.md, skills, plugins, hooks, MCP, memory), only
  Bash/Read/Write/Edit, skill text as the whole system prompt, plus one line about NixOS. Base
  context ~8.9k tokens.
- SKILL.md gained "Keep turns few" and five rounds (survey → layout and regions → kinds and
  reading → resolve → reply), chaining commands and opening images in parallel.
- Fix: `run.sh` used `$0`, which breaks under `source run.sh`; now `${BASH_SOURCE[0]}`, no `exec`.

## Step 8 – test3: Haiku main agent (new rules step, lean launcher)

- Items 220/220, types 220/220, titles 184/185, values 528/538.
- Rules recall 0.967, precision 0.994; no typo corrections in the rules.
- Cost: main agent **$0.066** (19 requests, 22 images) + reads $0.569 = **$0.64**.
- Time: 19 min (about 11 min of it waiting for the script's reads).
- Errors:
  - All 10 wrong values = 2 all-minus "Bear Market" cards read as all-zero. Haiku never set
    `rotate`, cards were read sideways, and a sideways "−" in a circle looks like "0" to every
    reader, so voting can't catch it.
  - "WORKER'S COUNSIL" corrected to COUNCIL in a card title (cards had no typo protection yet).
  - Rules: the final MILL paragraph had no region (judged credits); two box-contents lines swapped.

## Step 9 – checks moved from the agent into the script

1. **Orientation**: readers also report text direction. `read` first reads every design once; if
   designs are sideways it stops and prints ORIENTATION lines per page (rows/items + how far to
   turn). Reads are now keyed to the exact crop image, so re-cropping re-reads only changed items.
   `assemble` refuses while items are sideways.
2. **Typos on cards**: reader prompt copies titles/text letter by letter; readers list misspelled
   words; SPELLING flag when the voted title/text has a corrected form.
3. **Rules coverage** (no model calls): finds text-like print outside every region (glyph-sized marks
   in lines, on plain background so picture texture doesn't count); UNCOVERED blocks drawn on the
   previews; each must get a region or a `rules_excluded` entry with a reason; `assemble` refuses
   otherwise. Misses page numbers, very short lines and light text on coloured bands.

Tested on a copy of test3 (~$0.01): both sideways cards caught after one read each, re-read upright
as all "−"; COUNSIL copied correctly; coverage flagged exactly logo, credits header and the MILL
paragraph. Rescored: rules recall 0.996, titles 185/185, values 533/538 (the 5 left were a card left
sideways on purpose).

## Step 10 – Catan

- **Catan, Sonnet, old setup** (`catan-test`): treated page 3 (pictured components list) as a
  component page and cut 49 designs (all checked by eye against page 3: correct). Rules good, but one
  sentence duplicated (region edge through a line) and the white "INTRODUCTION" heading missed.
  Cost: main $1.00 + reads $0.28 = $1.28. Time: 14 min.
- **Catan, Haiku, new skill** (`catan-test-haiku`): rules matched Sonnet's on 2,484 of ~2,530 words
  and was cleaner (no duplicate, has the heading). Treated the rulebook as having no component
  sheets: 0 items, counts recorded in `not_in_files`. Re-run on request to treat page 3 as
  components. Cost incl. the redo: main $0.13 + reads $0.24 = $0.37. Time: 19 min active (35 min
  wall; the 17 min between the first run and the redo request was idle).
- Open question: a pictured components list should probably be one item per design with the printed
  quantity as a field.

## Step 11 – DeepSeek as main agent and readers (dsh)

Same script with `claude -p` swapped for DeepSeek's Anthropic-style API (`deepseek-flash`, thinking
off for structured reads, schema via forced tool call, peak/off-peak pricing). Old skill (as test3).

| | dsh max effort | dsh low effort |
|---|---|---|
| Values | 533/538 | 528/538 |
| Titles | 181/185 | 182/185 |
| Rules recall / precision | 0.959 / 0.979 | 0.994 / 0.990 |
| Typos corrected | 3 | 4 |
| Reads | $0.19 | $0.19 |
| Total | ~$0.35 (user estimate) | main agent not measured |
| Time | 38 min (about 9 min of it switching the script to DeepSeek) | 36 min |

- Errors are real misreads that win the vote: circle counts one too low (4→3, 5→4), a colour, MERCER
  for MERGER, RFR→RFP, `&amp;` in titles, a market design with two signs swapped.
- Max run dropped most of the score-sheet text (only 1 of 5 reads had it, so voting kept the short
  version; one read invented "a tax rate of 25%"), and moved 27 dissenting colour reads aside to
  re-vote (biases the vote).
- Low run behaved well (rotation set, no read juggling, sensible overrides).

## Step 12 – fixes from the dsh errors + skill trimmed

- Script: unescape `&amp;` and literal "null"; flag passages ≥5 words that only a minority of reads
  have (dropped text) instead of voting them away; a `kind` override re-votes that kind's fields so
  unset ones stay in CONFLICT. Tested on the dsh data: the dropped score-sheet text and the d020
  missing circle counts are both flagged.
- Skill: one rule added (never delete/move/edit reads to change a vote); "Rounds" and "Steps in
  detail" merged into five rounds. 2,654 → 2,077 words (test3's was 2,231).

## Step 13 – dsh with the new skill (`bottom-line-dsh-new`)

Worst run, all from the agent's judgment:

- 10×10 grid starting one row down: the top row of both sheets (20 cards: 16 OUT, Chairman, an
  R&D LAB, 2 bonds) never cut. 200/220 items.
- Bypassed the orientation check with 134 "upright" overrides instead of rotating.
- Fields defined for sideways cards and incomplete: no silver count on assets (0/60), no gold count
  on liabilities (0/67). Market signs read fine (158/160).
- Rules regions overlapped heavily, so text was transcribed twice and spliced: recall 0.891,
  precision 0.728; "dividion" corrected.
- Titles 180/185 (rows shifted to undo the offset). Reads $0.22.
- Time: 40 min.
- Lessons: run-to-run variance in the agent's judgment is large; a check the agent can wave through
  isn't a check. Candidates: flag uncut objects on component pages, flag overlapping regions, refuse
  mass orientation overrides.

## Step 14 – preformatted input (`bl-preformat-test`)

Question: if the designer gives us the source files, does skipping the PDF cutting help? Setup: the
two rules PDFs as before, plus `cards/` with 220 PNGs, one per card front, no backs, all upright
(made from the reference crops; the three portrait-scanned character cards turned to landscape like
the other five). Skill branch: a `files` layout (one item per image, file name = item id, optional
backs), page-cutting instructions removed (1,853 words), back checks skipped without backs, schema
`pages` optional, bug fix (coverage check assumed every layout has a page). Haiku main agent via
`run.sh`.

- Items 200/220: the 16 OUT placeholders and 4 credit images skipped deliberately, with reasons.
- Types 200/200, **titles 185/185, values 538/538**. No typos corrected anywhere.
- Rules recall 0.968, precision 0.897: it also transcribed the score sheet *pictured on page 1*
  (box contents) as a form, duplicating the page-2 score sheet; it excluded the MILL paragraph as a
  credit block (recorded in `rules_excluded`, so a visible decision).
- Cost: main agent $0.098 (23 requests, 17 images) + reads $0.56 = **$0.66**.
- Time: 25 min (about 16 min of it waiting for the script's reads).
- Lesson: with clean per-item files the component side is solved by Haiku for ~$0.66; remaining
  issues are rules-text judgment calls.

## Step 15 – preformatted input, DeepSeek main agent + Haiku readers (`bl-preformat-test-dsh`)

Same folder and skill as step 14 (the readers were meant to be DeepSeek but the script was the
Claude one, so Haiku read; this isolates DeepSeek's judgment as main agent).

- Stalled: the dsh process stayed alive but nothing changed after 15:52, no results, the rules step
  never ran.
- Before stalling it: turned 40 already-upright images sideways (`rotate_items`), skipped 24 items,
  defined odd fields ("language", "sentiment") and none for market signs, RFR/MRP or liability
  amounts, left 31 conflicts open, and moved 446 reads into `work/reads_backup` despite the skill's
  rule against touching reads.
- Time: stalled. The user stopped it after 46 min (15:17 to 16:03); the last 10 min were a re-read
  that never finished.
- Lesson: same as step 13. DeepSeek as main agent is unreliable at the judgment steps, even with
  clean input and Haiku doing the reading.

## Step 16 – Tesseract as a rules reader (no model calls)

Tesseract 5.5.3 (English) on the two spelRegels pages, scored with `score.py` (brackets stripped
first: a stray `[` in OCR output makes the scorer's `[image]` regex eat text up to the next `]`).
Tried 150–600 dpi, colour / greyscale / black-and-white, page segmentation modes 1/3/4/6, dictionary
on and off. Both pages take about 4 s.

| Setup | Recall | Precision |
|---|---|---|
| Whole page, best (600 dpi) | 0.931 | 0.853 |
| test3's regions, 400 dpi, black-and-white | 0.940 | 0.981 |
| Same + one region for the MILL paragraph | **0.968** | **0.981** |
| Haiku test3, for comparison | 0.967 | 0.994 |

- Prose regions come out essentially perfect, typos kept ("dividion", "Boardmeeting"), and the
  ligatures the PDF text layer breaks ("liabilies", "acons") come out right. The dictionary setting
  made no difference.
- Fails where the AI is strong: the "Contents of the box" grid (words right, order scrambled because
  the text sits between pictures) and the score-sheet form (numbered circles lost, "×" dropped, small
  print misread, the "summerize" line dropped). One stray error elsewhere ("us" → "wus").
- Settings matter unevenly: 400 dpi best, 600 picks up picture noise, 200 loses words; 300 dpi
  black-and-white made 9 misreads where 300 dpi colour made 3.
- Whole pages break reading order (columns mixed, text inside pictures), so regions are needed.
- Lesson: Tesseract and the AI fail in different places, so Tesseract works as an independent second
  reader for prose.

## Step 17 – speed changes (`*-fast` skill)

Measured first: in the preformat run, component reads took 11.4 min (379 reads, 8 at a time), rules
reads 4.4 min (only after the component reads), agent turns and other steps about 9 min. One card read
takes 9–10 s, about 8 s of it writing ~1,100 output tokens; starting `claude -p` adds ~1.3 s.

Changes (one game-neutral skill, copied unchanged into three folders):

- 12 parallel reads instead of 8 (each `claude` process uses ~250 MB, and three runs shared ~10 GB
  free). On a rate limit (429) a read waits 30 s, doubling up to 480 s, instead of failing.
- No rounds: one queue. A design gets its next read as soon as its own reads disagree, and `read`
  reads rules regions in the same queue as the cards. A design read sideways is read once and
  reported at the end.
- Shorter reader output: observations only for where values are printed and symbol-by-symbol
  counting, no descriptions of pictures.
- Tesseract shortcut: each rules region is also OCR'd (400 dpi, black-and-white). If the first AI
  read has exactly the same words (case-sensitive), the region is done: no second read, no
  proofreads. Any difference falls back to voting and proofreading, so Tesseract only skips reads,
  it never decides text.
- Not done: letting the script fill in config instead of the agent (risk to correctness).
- Dry runs only (cached reads, fake reader) before the real runs.

## Step 18 – fast runs: Bottom Line, Catan, Stratego (`bottom-line-fast`, `catan-fast`, `stratego-fast`)

Three Haiku sessions in parallel, started with a plain prompt ("there are one or more pdfs in this
folder. Could you extract its data into a markdown file with the written rules, plus an assets
json? Use the provided skill…"), not `run.sh`, so each also wrote `rules.md` and `assets.json`
copies. Third game: **Stratego**, a 6-page black-and-white scan of the rulebook only.

- **Bottom Line, raw PDFs:** types 220/220, **titles 185/185, values 538/538**, the first perfect
  component score from the raw PDFs. Rules recall 0.967, precision 0.993; "summerize" corrected
  (flagged as NO MAJORITY with "Summerize" as the alternative plus proofreader hits, but the agent
  didn't fix it; 8 reads, not the shortcut); MILL paragraph missed again (no region covered it).
  Cost: main $0.21 + reads $1.08 = $1.29. Time: 37.6 min.
  - Slower, not faster: most cards sit sideways on the sheets and the agent needed two rotation
    passes (9.1 and 2.8 min), re-read with `--max-reads 8` instead of settling conflicts from the
    images, and opened about 60 crops. 796 component reads (preformat: 379). Tool time 24.2 min,
    model time 13.4 min, 34 requests.
  - The queue change made this worse: upright designs are read in full before ORIENTATION is
    reported, so the agent hears about sideways cards after minutes instead of one quick pass. Fix
    (not implemented): stop queueing once every design has one read and some are sideways.
  - Tesseract confirmed 3 of 8 regions; 22 rules reads + 20 proofreads (preformat: 80 calls).
- **Catan:** 47 items (Sonnet: 49; no card backs, 2 card trays); every value shared with the Sonnet
  run matches (number discs, colours, terrains, resources, development card titles). Left the
  component overview page out of the rules, with a reason, so its printed counts (~35 words) are
  missing. Tesseract confirmed 17 of 39 regions (78 reads + 88 proofreads). Cost: main $0.12 + reads
  $0.18 = $0.30. Time: 14.9 min.
- **Stratego:** 0 items, 6 components in `not_in_files` (gameboard, fortress screen, 40 red and 40
  blue army pieces, display tray, label sheet). Rules 1,627 words, matching a separate Tesseract pass
  apart from OCR noise; where they differed the AI was right ("remember", "either"; Tesseract read
  "rememper", "cither"). Tesseract confirmed 10 of 29 regions (58 reads + 76 proofreads). Cost: main
  $0.04 + reads $0.07 = $0.12. Time: 5.0 min.
- Reads: 60–90 per minute across the three runs, no rate limiting. Tesseract confirmed 30 of 76
  regions in total and cost no typos ("dividion" survived).

## Step 19 – components named only in the rules (`rules_items`, `from_rules`)

The skill used to list components the files don't show in `not_in_files`, a list of names outside
`items`. A Haiku session changed this in two test folders; I checked the change and kept it with
fixes:

- `rules_items` replaces `not_in_files` (a config still using it is refused). Each entry has a kind,
  a count, the rules page and only the values the rules state; `assemble` turns it into `count` items
  marked `"from_rules": true` (every file item gets `false`). `check` compares `count_in_rules` with
  file items plus rules items.
- The skill says: whatever the rules give a number for but no file shows still goes into
  `components.json`; nothing mentioned in passing, no guessed counts.

Runs (Haiku, `run.sh`):

- **Lethal Dungeon, rules only** (a .docx converted to PDF): rules exact against the .docx apart
  from two en dashes ("Shovel – Red") where it has hyphens. 222 items, all from the rules: all 20 game
  piece counts, the 11 room card types (50 cards) and 6 round types (12) match a separate extraction
  that also had a photo of the board. Error: 4 item cards that duplicate the player cards (218
  expected). The 36 map tiles have no type, rightly: only the board photo shows corners, T-junctions
  and crosses. Main $0.04 + reads $0.05, 7.4 min.
- **Stratego, rules only:** 166 items, all from the rules; per army 33 movable pieces with the right
  rank counts, 6 bombs and 1 flag. The 80 army labels and 2 logo labels next to the label sheet are
  probably counted twice. Rules match the step 18 run on 1,618 words; new errors: a print smudge
  "corrected" into "rememþer", and a region edge cutting a line (one line doubled, one word read as
  "creen"). Main $0.05 + reads $0.06, 4.8 min.

## Step 20 – Love Letter: three runs in parallel (`love-letter/run-1..3`)

Same skill (fast skill + step 19) copied into three folders, started by hand with the same prompt.
2-page rulebook (a folded leaflet) and 6 card sheets: 16 character cards, 4 reference cards, 1 quick
reference card, plus 13 favour tokens the players gather themselves.

- Components: all three found the 16 character cards with the right values, the 4 reference cards
  and 13 favour tokens from the rules; none counted the folding example, the Chancellor or Spy (full
  game only) or the card backs. Run 3 left the quick reference card out of the components (only in the
  rules text).
- Run 1 and 3 added a copy-count field (dots on each card): run 1 read the Countess as 0 (one dot);
  for the Guard (5 red dots and a gold one) run 1 said 6 and run 3 overrode its readers to 5 because
  "the rules say five".
- Rules: word-for-word the same in all three, no real error against the PDF text layer. Order
  differed: run 1 read page 1 and run 2 the card-effects page column by column across the leaflet's
  panels; run 3 had both right. Runs 2 and 3 wrote hyphens where the cards print en dashes.
- Reads $0.05–0.08 per run, 6–7 min each; main agent not measured (sessions still open).

## Step 21 – 7 Wonders Duel Solo and Dixit: five runs each (`7-wonders-duel`, `dixit`)

Same skill plus the fixes from step 20 (listed in step 22), five folders per game, started by a script
(`skill-master/batch.sh`): `run.sh -p "<the manual prompt>" --permission-mode auto --output-format
json`, five at a time. The JSON gives the exact main-agent cost. Readers at 8 parallel calls per run
instead of 12 (memory: 5 runs × 12 readers at ~0.27 GB would nearly fill the 17 GB free; the lowest
seen was 10.7 GB). A Sonnet agent looked at each game's PDFs first to say what to expect. No crashes,
no permission denials.

**7 Wonders Duel Solo:** 2 rules pages (raster; a 4-panel sheet whose bottom half is upside down,
with the printed typo "Fortificiation"), 5 Leader and 12 Decision cards with backs on separate pages.

| Run | Items | Decision cards wrong | Rules | Total | Time |
|---|---|---|---|---|---|
| 1 | 34 (backs as items) | 3 | typo kept | $0.43 | 14.1 min |
| 2 | 17 | 4 | typo flagged (proofreaders + Tesseract), dismissed unseen | $0.25 | 12.5 min |
| 3 | 17 | 4 | typo lost; "cards," for "cards;" | $0.26 | 11.7 min |
| 4 | 17 | 4 | typo lost; "leader", "coins" lowercased | $0.35 | 13.0 min |
| 5 | 17 | 2 | typo lost; "leader", "city" lowercased | $0.21 | 10.8 min |

- Rules otherwise the same in all five, in the right panel order, upside-down half read correctly.
- Decision cards: every error was in a design that `group` had merged. It compared crops in
  greyscale, where this red and green have the same brightness, so cards with red and green swapped
  became one design.
- The typo: runs 3–5 asked the readers in a region `note` to turn the upside-down text. They can read
  it, but corrected the typo, and Tesseract read nothing. Runs 1–2 made their own flipped PDF.
- Leader cards: mostly right; a "victory points" field picked up numbers printed inside progress
  tokens in 2 runs.
- Main $0.13–0.33, reads $0.06–0.10 per run.

**Dixit:** 1 rules page (six panels, one advertising the retail game: "84 large cards, voting
tokens, ..."), 36 picture cards with no printed values, one shared back with the logo.

- All five: the 36 cards, and rules word-for-word identical and correct (only the page badges and
  speech bubbles inside pictures left out, rightly).
- Runs 2 and 3 added 48 cards "from the rules" to reach the retail game's 84.
- 1–16 cards per run got the back's "DiXit" logo as title or text.
- $0.11–0.32 per run (main $0.03–0.11), 7–13 min.

The agents' own cost estimates: all gave the reads cost exactly from `extract.py cost`; none can see
its own cost, and their guesses ranged from half to about ten times the real figure.

## Step 22 – fixes from steps 20–21 (`skill-master`)

All game-neutral; the step 20–21 folders keep the skill they ran with.

- `group` compares crops in colour. Regrouping each 7 Wonders Duel run's crops gives exactly the true
  designs; Bottom Line goes from 150 to 151 designs, Love Letter adds one, so the cost is a few reads.
- Rules regions take `rotate` (degrees clockwise): readers, Tesseract and proofreaders see the text
  upright. Tested on the typo's region: 2 of 3 reads and Tesseract keep "Fortificiation", both
  proofreaders flag it. The skill says not to ask readers to turn text in a note.
- A SPELLING flag says when Tesseract also reads the word as printed; the skill says never to dismiss
  one without opening the image.
- Readers take title and text from the front only; the back only helps recognise the kind.
- Skill text: a page of backs always goes in its fronts' `back_page`; components of another product
  or edition (full version, expansion, advert) never go in `rules_items`; panels of a leaflet are read
  one at a time in their order; a reference or summary card is a component; marks of different types
  get separate fields; an override records only what the image shows, never what the rules say.
  Readers copy dashes and quotes as printed.

## Step 23 – 7 Wonders Duel again with the fixes (`7-wonders-duel-v2`)

Five runs, same setup as step 21.

| Run | Items | Decision cards wrong | Leader values wrong | Rules | Total | Time |
|---|---|---|---|---|---|---|
| 1 | 17 | 0 | 0 | typo kept | $0.26 | 13.9 min |
| 2 | 17 | 0 | 1 | typo kept | $0.28 | 12.3 min |
| 3 | 17 | 0 | 1 | typo kept | $0.23 | 13.4 min |
| 4 | 17 | 0 | 1–2 | typo restored from the SPELLING flag | $0.18 | 12.7 min |
| 5 | 17 | 0 | 5 | typo kept | $0.27 | 12.7 min |

- Every run: 17 items, all 12 Decision cards right at high confidence, every upside-down region
  rotated, "Fortificiation" kept, capitals and punctuation as printed.
- What's left is the agent's field design on the Leader cards: "victory points" fields that pick up
  the numbers inside progress tokens, and the colour swatch read as its brown frame (2 runs). Run 5
  also wrote 0 for a missing laurel.
- $1.22 for the five (step 21: $1.50).

## Step 24 – field guidance, then Dixit and Love Letter again (`dixit-v2`, `love-letter-v2`)

The step 23 Leader errors came from the agent's fields: a field named `victory_points` was filled
with numbers printed inside tokens, and a colour field read a swatch's frame. Skill change before
these runs: open full-size crops of the 2–3 designs that differ most per kind (was: at most one);
name a field after where its value is printed (`wreath_number`), not after its meaning; when the same
sort of mark appears in several places, say which one to read; for a colour, say which shape carries
it; a value that isn't printed is null, never 0.

**Dixit** (5 runs): 36 cards in all, no advert cards (step 21: 2 of 5 runs added 48), and no card
with the back's logo as title or text (step 21: 1–16 per run). New: runs 1 and 3 applied "another
product" to the rules text too and excluded the advert panel. $0.09–0.10 per run, 6–8 min.

**Love Letter** (5 runs): all five have the same 34 items with every value right, and the rules in
the right panel order (step 20: 2 of 3 in the wrong order). Four count the Guard's dots as printed
(6); run 2 split them into 5 hollow and 1 filled, as the new guidance asks; run 3 said 7. Runs 1–4
copied the reference cards' list into the rules as well, invited by my step 22 wording ("even when
its text also goes into the rules"); run 3 wrote hyphens where the cards print en dashes. $0.12–0.22
per run, 8–11 min.

Skill changes after these runs: text on a component (a reference card too) is that component's
text, not rules; text on a component sheet outside every component (an assembly note) is rules; the
"another product" rule is only about `rules_items`.

## Step 25 – Catan, five runs (`catan`)

Same setup with the step 24 skill. Input: the 12-page rulebook only; the components are pictured and
the overview page prints their counts.

| Run | Items | How | Rules words | Total | Time |
|---|---|---|---|---|---|
| 1 | 270 | all from the rules' counts | 2,781 | $0.37 | 15.6 min |
| 2 | 270 | all from the rules' counts | 3,065 | $0.41 | 15.4 min |
| 3 | 270 | 52 read from the pictures + 218 from the rules | 2,757 | $0.54 | 20.0 min |
| 4 | 270 | all from the rules' counts | 2,732 | $0.57 | 19.0 min |
| 5 | 270 | all from the rules' counts | 3,027 | $0.41 | 17.9 min |

- Components: all five have the same 270 items (the overview's counts) with the same sub-types:
  14 Knight, 5 Victory Point and 2 each of the other development cards; number discs 2 and 12 once,
  the others twice; 19 of each resource; 4/4/4/3/3 terrain hexes and 1 desert. The earlier Catan runs
  listed only the 47–49 pictured designs, without counts.
- Four runs read no picture at all; run 3 read the pictured designs (so some number discs also have
  pip counts and colours) and added the rest from the rules. The skill doesn't say whether a component
  pictured in a rulebook counts as shown in the files, so both are defensible, but they give
  differently detailed items.
- Rules: no two runs disagree on how a word reads (ignoring table separators). They differ in what
  they include: run 2 the text on the pictured bonus tiles and the credits, run 5 the pictured player
  aids, an expansion advert and a support note. The sentence the Sonnet run doubled is there once in
  all five, as in the PDF.
- Main agent $0.25–0.46, reads $0.11–0.24 per run.

## Step 26 – the skill moves into the repo (14–15 October)

Why: the project's backend (user story 1, "supply the prototype files") has to run extractions
itself instead of me starting them by hand.

- `skill-master` copied into `innergames-prototyping` as the `extract-game-components` skill
  (d4d4e51), later moved under `.claude/`. The backend (FastAPI with a minimal React frontend) takes
  PDFs and runs the skill through a Python version of `run.sh`; the result is written as `rules.md`
  (ff8b9b6).
- `batch.sh` and `summary.py` stayed out of the repo: they only existed for the repeated test runs.
  `run.sh` was kept as a reference because it set the conditions every result was measured under:
  Haiku, `--safe-mode`, `--strict-mcp-config`, `--no-chrome`, only Bash/Read/Write/Edit, the skill as
  the whole system prompt plus three lines (PDFs are in the working directory, `nix-shell -p` for
  other tools, don't delete files).
- Direction for other input formats, written down but not built (fa31dc2): `render` picks a
  conversion by extension. A docx is unzipped (text from `word/document.xml`, images from
  `word/media/`, no LibreOffice), txt/md is copied, an image is a one-page document, a zip is
  unpacked first. Exact text skips reading and voting. New judgment calls for the skill: what an
  image file is, pairing fronts with backs by name, where counts come from, and where a text source
  sits among the rules regions.
- First backend job: *Kansen Keren-Senior* (`2740f8b5a974`, 15 October, 78 items), scored in step 37.

## Step 27 – Stratego, five runs (`stratego`, 26 October)

Why: I needed a usable Stratego output to send to a teammate with the other games, and the one run
I had (step 19) had a smudge read as "rememþer" and a doubled line.

- All five have the 80 pieces exactly right (per army 1 Marshal, 1 General, 2 Colonels, 3 Majors,
  4 Captains, 4 Lieutenants, 4 Sergeants, 5 Miners, 8 Scouts, 1 Spy, 6 Bombs, 1 Flag).
- Runs 1–3 then list the board, screen, tray and label sheet, as the rules' contents list does.
  Runs 4–5 count the 80 army labels and 2 logo labels as items instead of the label sheet.
- Rules word for word the same in all five, apart from curly or straight quotes and heading case.
  The old errors ("rememþer", "creen", the doubled line) are gone.
- $0.11–0.16 per run including the main agent, 5–7 min each.
- Run 1 went into `~/Documents/share/game-extractions.zip`, with 7 Wonders Duel v2 run 1,
  `bottom-line-fast` and Catan runs 1 and 3, a README and the schema.

## Step 28 – Sonnet readers for files with few images (`lethal-dungeon`, 26 October, stopped)

Why: on the Lethal Dungeon board photo Haiku doesn't get the map tiles' shapes. The idea was to use
Sonnet as the reader only where a file holds fewer than 10 images.

- Mistake in the setup: the rule was applied to every reader call. The rules PDF (a .docx export)
  holds 0 images, so the rules text went to Sonnet too, and so did every one of the ~65 pieces cut
  from the photo.
- A Sonnet read cost about $0.0105 against $0.0006 for Haiku (~18×). The five runs spent about $7
  on component reads before the monthly spend limit stopped them; none finished.
- Only run 5 made a field for the corridor shape. Its Sonnet reads of 34 tiles: 8 cross, 9 corner,
  8 T, 6 straight, 3 dead end, and its two reads agreed on every tile. Runs 1 and 4 made fields for
  the small x/+ marks instead, runs 2 and 3 none.
- Lesson: the Haiku main agent usually never asks for the shape, so the reader's model doesn't
  matter until a field exists.

## Step 29 – escalate to Sonnet only where Haiku is unsure (`lethal-dungeon-escalate`, 26 October)

Why: step 28 showed Sonnet everywhere is unaffordable. Escalation is decided by the script first and
by the main agent only second, within a fixed budget.

Changes in a copy of `skill-master` (only for pieces cut from a photo or scan, detected as a page
that is one embedded image with no text layer):

- Haiku reads as before. Then Sonnet re-reads designs where Haiku has no majority, disagrees or left
  a field empty, plus a spot check: two designs per kind that Haiku agreed on. If Sonnet contradicts
  one, the whole kind is escalated. One Sonnet read per design, more only if it disagrees.
- Hard cap: `--escalate-budget`, $0.60 of Sonnet per extraction. `read --escalate` by the main agent
  only gets what's left and is refused for non-photo kinds.
- `check` prints a CHECK line when 5 or more photo designs of a kind have no fields; `--reread`
  ignores old reads without deleting them. The rules text is always Haiku.

| Run | Main agent | Haiku reads | Sonnet reads | Total | Time | Tiles typed (of 36) |
|---|---|---|---|---|---|---|
| 1 | $0.30 | $0.14 | $0.58 | $1.07 | 15 min | 11 |
| 2 | $0.37 | $0.14 | $0.59 | $1.15 | 15 min | 24 |
| 3 | $0.34 | $0.11 | $0.30 | $0.80 | 15 min | 0 |
| 4 | $0.39 | $0.17 | $0.58 | $1.20 | 15 min | 15 |
| 5 | $0.45 | $0.28 | $0.59 | $1.37 | 18 min | 11 |

- $5.59 for the five, plus $0.05–0.06 of rules reads per run. A Sonnet read cost $0.0135–0.016.
- Rules word for word the same as the .docx in all five. Player cards right, but two runs got the
  Backpack's slots wrong (4 and 3 instead of 5).
- Tiles (reference: 10 corner, 9 T, 8 cross, 6 straight, 3 dead end) mostly came out "other":
  Haiku said "other" unanimously, which the triggers took as a real answer; the spot checks caught
  it but had used most of the budget, so 16–29 tiles were cut; run 3 marked the tiles `alike` ("the
  hand-drawn wall layout is not a value").
- Decision the next day: this is overfitting. The escalation only switches on for photos, and the
  client's games are clean designer PDFs. Not merged into `skill-master`. What carries over: Haiku
  can be unanimously wrong, so voting doesn't catch it, and "other" should count as no answer
  (neither built).

## Step 30 – a page survey before the kinds are written (`lethal-dungeon-survey`, `lethal-dungeon-survey-haiku`, 27 October)

Why: steps 28–29 showed the problem is the main agent never making a field for the tile shape, not
the reader. So ask a model directly what differs between pieces of each kind, before kinds are
written.

- One call each on the board photo with the same prompt ("what differs between pieces of the same
  kind, and where"): Sonnet $0.045, Haiku $0.0044. Both named the corridor shapes. Sonnet also caught
  the slot grid that differs between player cards (the Backpack's 5); Haiku copied text it was told
  not to read and made up a few things ("the number of hearts varies"). So for the signal that
  mattered, the prompt did most of the work, not the model.
- Image size: models from Claude 4.7 on take 2,576 px on the long edge (up to 4,784 visual
  tokens), but `extract.py` shrinks every image to 1,568 px because of an outdated comment. A
  full-size image costs about $0.0005 on Haiku. Not changed and not tested on clean PDFs.

**Sonnet survey** (5 runs, survey at `render`, files of 3 pages or fewer; SKILL.md says to read the
notes in round 1 and make a field for each difference):

| Run | Total | Survey | Tile field | Tiles typed (of 36) |
|---|---|---|---|---|
| 1 | $0.69 | $0.029 | number of corridor openings | 32 (3/13/10/6 by openings; truth 3/16/9/8) |
| 2 | $0.59 | $0.040 | line shape | 7 (28 "other") |
| 3 | $0.68 | $0.042 | none | 0 |
| 4 | $0.60 | $0.027 | corridor shape | 30 (corners 10/10, dead ends 3/3, T 3/9) |
| 5 | $0.77 | $0.041 | path shape | 26 |

- $3.33 for the five. Run 3 followed Sonnet's notes into a `slot_pieces` field that counts loose
  tokens lying on the cards. Only run 1 got the Backpack's 5.

**Haiku survey** (5 runs, survey at the end of `crop`, on the pages the config gives a layout,
at 2,193×1,645):

| Run | Total | Survey | Tile field | Tiles typed (of 36) |
|---|---|---|---|---|
| 1 | $0.45 | $0.0027 | number of open edges | 33 (3/15/8/7; truth 3/16/9/8) |
| 2 | $0.59 | $0.0029 | path type, added after reading | 0 (all empty) |
| 3 | $0.55 | $0.0022 | none: "drawn, not printed as a value" | 0 |
| 4 | $0.58 | $0.0032 | line pattern | 12 (23 "other") |
| 5 | $0.54 | $0.0030 | none: "not recorded as values" | 0 |

- $2.73 for the five. Every survey named the shapes; the main agents still dropped them, for three
  reasons: SKILL.md defines fields as values "printed" on the item, which rules out hand-drawn
  shapes; a field added after reading is never read (no re-read when kinds change); and "other" is
  an escape. The Backpack's 5 was missed in every run.
- Proposed, not made: "printed, drawn or written"; a warning or re-read when a field is added after
  reading; "other" counts as no answer. The second one came back on 29 October as part of d7376fc
  (step 33).
- No run typed all 36 tiles, so the Lethal Dungeon output I shared was corrected by hand (all 36
  tiles typed, charge and scrap tokens fixed, missing pieces added, inventory slots 4 each and 5 on
  the Backpack; 218 items, matching every count in the rules), with
  `lethal-dungeon-survey/logs/correct-components.py`.

## Step 31 – a simpler export (27 October)

Why: `components.json` pointed into the PDFs (sources, page/row/column, ids built from file names),
which the next stage shouldn't have and doesn't need. Identical pieces were listed one by one.

- `results/components.json` is now the export: each kind once (id, name, fields, back) and each
  different piece once with a `count`. No sources, ids, notes, confidence or `from_rules`. A piece
  counted from the rules merges into the one shown variant with the same kind and fields, so 3 shown
  charge tokens and 9 from the rules become one entry of 12.
- `work/components.json` keeps every item with its source as the paper trail, validated against
  `components.schema.json`. It stays separate from `config.json` because the main agent edits that
  file by hand. `extract.py export` builds the export at the end and `assemble` validates both
  files; the export against the new `export.schema.json` (`additionalProperties: false`, `count`
  of at least 1, a per-piece `back` so pieces that differ only by their back aren't merged).
- Tests: Lethal Dungeon gives 50 entries for 218 pieces, 10.4 KB instead of 71.6 KB; `assemble` on a
  copy of a Dixit run writes and validates both; a deliberately broken export fails on all three
  breakages.
- Finding: all 36 Dixit cards merge into one "36× image_card", because no field records the picture.
  That's faithful to the data, but a later stage can't tell the cards apart.
- Made in `skill-master` only; it reached the repo on 28 October (e86aa33).

## Step 32 – extraction into the simulation (backend job `ed3fb089f5f9`, 28 October)

Why: the first run of the whole pipeline. The skill (e86aa33) was merged with `staging`, which has a
teammate's simulation, and the simulation was set up to take the extraction's output. Test game: The
Bottom Line.

- Simulation: found some issues (gold running out), not all. It simulated 2–4 players, Lethal
  Dungeon's count, where The Bottom Line is for 4–7. Results mostly useless. The run cost €17; the
  extraction's reads were $0.89, its main agent wasn't measured.
- Extraction, scored against the reference: kinds 220/220, titles 185/185, rules recall 0.967 /
  precision 0.994, but **values 367/538**. Asset gold, silver and colour right on only 10 of 60
  cards (50 all null); liability gold 46/67 (21 say 0 instead of 1). Liability rates and market
  values all right. The closing MILL paragraph went to `game.credits`. The 78 items counted from
  the rules (30 cash tokens, 40 markers, 7 balance sheets, 1 card stand) match the rules.
- Cause, the main agent, not the readers:
  1. It described the kinds as the cards lie sideways on the sheet ("circles at the top left",
     "yellow coins along the bottom left").
  2. It then turned the cards upright with `rotate_items`, as the skill says, and only changed
     "Landscape card" to "Card, landscape or portrait". The positions stayed wrong.
  3. Readers correctly said the upright asset cards matched no description (`other` in 247 of 313
     reads) and found no coins at the bottom left of the liabilities (0, all agreeing, so nothing
     flagged it).
  4. Editing a description did nothing, since reads were kept as long as the crop hadn't changed.
     So it forced the kind on 52 designs by override, and `assemble --force` let 50 of them through
     with no values.
- A review of the simulation side the next day found no check between the two stages: `pipeline.py`
  only checks that the files exist, so the simulation got null fields and guessed the values.

## Step 33 – fixes, part 1: catch a wrong description (29 October)

Why: the coaches asked on 15 October whether the orchestrator actually follows the skill and, when
it's wrong, where exactly it goes wrong. Step 32 answered part of it: the rules were in the skill,
but not in front of the orchestrator at the moment they applied. So the fixes are script checks and
messages that arrive with the problem, rather than more SKILL.md text.

- **d7376fc, re-read after a description changes.** Each read records the definition of the kind
  its reader chose; changing a kind makes the next `read` read it again, plus everything readers
  called `other`. Readers report where a description doesn't match (a new `mismatch` field), and
  `check` raises DESCRIPTION when most reads of a kind do. A kind override against most reads is
  reported. `--force` refuses designs with no value for any field. This catches errors where voting
  can't, because every reader makes the same mistake.
- **b92226f, ORIENTATION and DESCRIPTION print their next steps.** ORIENTATION names the kinds
  involved and says to rewrite their positions after turning; DESCRIPTION says to rewrite and read
  again. SKILL.md drops the text the script now prints.
- **f6fcc1f, every flag prints its own instructions.** Round 4 was about 540 words for flags that
  may not occur, read long before they apply. Now each flag type prints its instructions once, under
  its flags. `group` warns when overrides use design numbers, which it renumbers. SKILL.md went from
  3,142 to about 2,560 words (d7376fc had added about 250).
- **2d2a7bb, notices out of the rules text.** d7376fc made a one-off paragraph about the game (the
  MILL paragraph) count as rules text, but its wording ("where to send feedback") pulled Catan's
  support and copyright block in. Now: a paragraph about the game's design is rules text; legal and
  support notices go to `game.credits`.
- **c3d39f5, no crash on designs read once.** My code in d7376fc assumed every design has a voted
  kind; sideways designs are read once on purpose and have none, so the first `read` crashed with a
  `KeyError` before printing ORIENTATION. The regression test fails without the fix.
- Proof on a copy of job `ed3fb089f5f9`: `check` names the 52 overridden designs and `assemble
  --force` refuses exactly the 50 empty ones; with the asset description rewritten for the upright
  card every asset is recognised; liability under its old description raises DESCRIPTION on 99 of
  99 reads; with correct descriptions readers object in about 5% of reads, under the threshold.
  Values went from 367 to **538/538** with two re-reads for $0.52.

## Step 34 – runs after part 1 (`stratego-check`, `catan-check`, `stratego-check3`, `catan-check3`, `bottom-line-check3`)

| Run | Time | Cost | Result |
|---|---|---|---|
| `stratego-check` | 6.5 min | $0.15 | normal |
| `catan-check` | 11.4 min | $0.40 | |
| `stratego-check3` | 4.4 min | $0.12 | rules 0.999 / 0.999, best of seven Stratego runs, 80 pieces |
| `catan-check3` | 15.7 min | $0.64 | rules 0.991 / 0.993, support and copyright block in `game.credits` |
| `bottom-line-check3` | 53 min | $2.21 | values 538/538, titles 185/185, rules 0.996 / 0.992, MILL paragraph kept |

- Catan read the pictured components this time (hence above the old $0.37–0.57). Readers said the
  number discs were golden, not beige; the main agent rewrote the description and the kind was read
  again, the intended route. Two problems it didn't catch: it filled `rules_items` fields (disc
  numbers, piece colours) from reads, which the skill forbids, and all readers read the 10 disc as
  two dots where it has three (voting can't catch that; it noticed and didn't check).
- Bottom Line: the main agent again described the kinds from the sideways cards. The first `read`
  crashed (the c3d39f5 bug); it then turned the cards from raw reads and turned eight liability
  designs 270° instead of 90°, so they were turned and read again. DESCRIPTION then fired on four
  kinds; it rewrote them and read again instead of overriding. So the script-side catch worked, the
  SKILL.md rule didn't. Main agent $0.85, reads $1.36.
- Where the reads went: 798 component reads, 333 counted ($0.43), 465 thrown away ($0.87, old crop
  or old description), rules 37 transcriptions ($0.035) and 36 proofreads ($0.025). One component
  read costs about $0.0016: front and back image, an 8,200-character prompt with all 14 kinds, a
  3,600-character schema. 130 of 151 designs settled at 2 reads; the second read stays, because it's
  the only independent check.
- Where the main agent's context went: 60 calls, context grew from 9.6k to 243k tokens, 9.26M
  tokens re-sent in total. Thinking ~48% of re-sent context (two blocks of ~19k tokens, while writing
  the regions and the kinds), images ~23%, the skill as system prompt 8%, SKILL.md read again 3.5%,
  everything the script printed only ~4%. In money, thinking was about half of the $0.85.
- Time: component reads ~19 min (about 11 of them thrown away), `group` ~15 min (5 min per call,
  three calls as cards were turned), model ~11 min, the rest ~5 min.

## Step 35 – fixes, part 2: settle orientation before the kinds (29 October)

Why: orientation was found during `read`, and `read` needs kinds, so kinds were always written
before the cards were turned. In both Bottom Line runs that threw the reads away twice: once when
turning, once when rewriting the descriptions. And one read per design proved a bad basis for a turn.

- **39ac59f, `orient` before kinds.** A cheap pass after `group` reads each design twice with only
  the front image and one question, which way the text runs; a third read settles a disagreement. It
  prints what to turn, and only turned crops are read again. SKILL.md runs `crop && group && orient
  && preview` in round 2 and starts round 3 only when nothing is left to turn. Test: four designs
  with one sideways, it named exactly that one for $0.0025.
- **7787b5f, stop reading a wrongly described kind.** `read` stops a kind once it has at least four
  reads and most report a mismatch, as it already did for sideways designs. A wrong description now
  costs one read per design instead of up to five. Side fix: DESCRIPTION groups mismatch reports by
  the kind each reader chose, so it also fires for designs read once. Test: liability under its old
  description, DESCRIPTION on 35 of 35 reads; with correct descriptions nothing stopped.
- **3f7a0a2, don't read SKILL.md.** The skill is already the whole system prompt, yet the main agent
  read the file; its 4,350 tokens were then re-sent with each of its last 58 calls. `run.sh` and the
  backend prompt now say so.
- Decided, not built: no hard thinking budget (in the Sonnet tests a cap ran out before the reads
  that mattered; the two big thinking blocks are the judgment calls), but test effort levels later,
  at least two Bottom Line runs per level. A driver script with a fresh main agent per stage (survey
  and layout, kinds and reading, resolve) would stop the early thinking and images being re-sent;
  planned after this run.

**Bottom Line rerun** (`bottom-line-check4`, after 39ac59f, 7787b5f and 3f7a0a2):

| | check3 (step 34) | check4 |
|---|---|---|
| Time | 53 min | 38.9 min |
| Cost | $2.21 | $1.36 |
| – main agent | $0.85 | $0.55 |
| – reads | $1.36 | $0.81 (orient $0.19, components $0.58, rules $0.04) |
| Component reads | 798 | 449 (+ 575 orient reads) |
| DESCRIPTION flags | 4 kinds | none |
| Context re-sent to the main agent | 9.3M tokens | 4.4M tokens |
| Rules recall / precision | 0.996 / 0.992 | 0.994 / 0.992, MILL paragraph kept |
| Titles | 185/185 | 185/185 |
| Values, as scored | 538/538 | 474/538 |

- The descriptions were written for upright cards and no kind needed rewriting.
- The 474 isn't a misread: every value was read correctly. The main agent put RFR and MRP into one
  field and the readers joined them in their own words, which the scorer can't match. I decided
  format differences like this are fine, since the next stage can read them.
- Still over the €1 budget, and the main agent ($0.55) is now the biggest single cost.

## Step 36 – cost bookkeeping and a faster `group` (29 October)

- **2dd1b9f, orient reads in the cost.** `orient` stores its reads in `work/orient`, which `extract.py
  cost` and `summary.py` skipped, so check4 first reported $0.62 of reads instead of $0.81.
- **2f620c9, `group` in seconds.** Where check4's 39 min went: `crop + group + orient + preview` about
  3 times 19.9 min, model 9.9 min, `read` 7.0 min, `render` 1.4 min. Almost all of the first part was
  `group`: a 49-shift pixel comparison of every item with every other, 1,322 comparisons for 69
  matches on cards that share a template. A test on 1/8-size images now rejects clear non-matches
  first, and the rest runs in parallel. `group` on Bottom Line takes 30 s instead of 282 s. Groups are
  byte-identical to before on Bottom Line, Lethal Dungeon, Dixit, Catan and 7 Wonders Duel. Not
  rewritten in Rust: the rest of the script time is waiting on reads, and `group` was slow because of
  its method.
- Do larger images inflate the main agent's cost? The largest it opened were 1,936 px contact sheets;
  everything over 1,568 px adds 3,000–6,000 tokens per run, 1–3% of new context, a cent or two. Not
  changed. The real image cost is how many are opened and re-sent with every later call.

## Step 37 – KansenKeren, five runs (`kansenkeren`, 4 November)

New game, an InnerGames game in Dutch: 3 PDFs with a text layer, 49 cards (20 Gebeurteniskaart, 10
Kanskaart, 10 Interventiekaart, 9 Profielkaart), a ring-shaped board of 23 spaces, 25 fiches, 1 pawn,
2 dice. Each profile's 9 starting fiches are coloured dots in the rulebook. `skill-master`, 8
parallel readers.

- Reference, built from the text layers (checked against the rendered pages) with the dot colours
  taken from the PDF itself: 4,522 rules words, 49 cards, 23 board spaces, 9 profiles × 9 dots. Its
  limits: my own choices of fields and rules pages, lenient board
  scoring (a space name counts if it's anywhere in the output, so a run without the board still gets
  6/23) and rules words counted regardless of order. It cost about $2.50 of Opus time including a
  scorer fix. For a game without a text layer no independent
  reference is possible this way.
- Errors in the PDFs themselves: page 7 says "tien" scores where every profile has 9; the theme
  explanations start on page 31, not 33; two board spaces are named differently in the rules; a few
  typos ("houd" for "huid").
- The old backend job (`2740f8b5a974`, older skill): rules 0.88 / 1.00 (left out the profile
  introductions, which are also on the profile cards), profile dots 36/36, cards 49/49, board names
  6/23.

| Run | Time | Cost | Rules recall | Profile dots | Cards | Board names |
|---|---|---|---|---|---|---|
| 1 | 31 min | $1.50 | 1.00 | `[image]` | 49/49 | dropped |
| 2 | 20 min | $1.36 | 0.88 | 36/36 | 49/49 | 23/23 |
| 3 | 21 min | $1.27 | 1.00 | `[image]` | 49/49 | dropped |
| 4 | 18 min | $1.11 | 0.88 | `[image]` | 49/49 | 18 (5 misread) |
| 5 | 20 min | $1.05 | 1.00 | `[image]` | 49/49 | 22 |

- Pieces right in all five. Average $1.26, over the budget.
- All five crashed in `crop` at page 62. `trim()` dropped any ink smaller than 0.5% of the page, and
  every letter on a plain-text card is smaller than that: the Interventiekaart fronts came out
  empty, and pages 2–60 were cut down to their title without any run noticing. Runs 1, 3, 4 and 5
  worked around it by exporting each page as an image (`files`). Run 2 patched its own copy of
  `extract.py` (through the full Nix-store path to Python, which only worked because `batch.sh` runs
  in auto mode). Run 2 also "fixed" "hersens" into "hersen", although the skill says never to
  correct text.
- **08700db, trim fix.** Nearby blobs are measured together, so a block of text counts as one; long
  thin or sparse marks (lines, brackets, crop marks) are left out of the grouping. Regression test:
  fails on the old script (49/49 fronts cut short), passes on the new. Re-cropping 12 earlier runs:
  Bottom Line, Catan, Dixit and Lethal Dungeon byte-identical; 7 Wonders Duel and the first Love Letter
  run keep up to 25 px more card edge. Cropping Bottom Line takes 10.0 s instead of 8.2 s. Run 2's
  own fix (no trimming for boxes) was not taken: it changes every box crop in other games. Left
  open: the `segment` method still splits a plain-text card into 40–70 words.

## Step 38 – coloured dots as text, then two reruns (`kansenkeren/rerun`, 4 November)

Why: four of five runs wrote `[image]` for the profile dots, so their output lacks each profile's
starting setup. This is about dots in the rules text only; card readers are unchanged, so it
doesn't touch the Love Letter dot counts on the cards.

- **4816cec.** Rules readers write a coloured dot in a line of text as `●(colour)`, from a fixed list
  (red, orange, yellow, green, blue, purple, pink, brown, black, white, grey); other icons stay
  `[image]`. The script puts a space around each dot before the vote. Two first attempts dropped:
  free colour names split votes ("magenta" against "purple"), and a rule for all symbols made 7
  Wonders Duel readers describe icons in their own words and turn the printed `Ⓐ` into "(A)". The red
  fiches come out as `●(purple)`, because that's how they're printed.
- Test on run 2's regions, about $0.10 of Haiku reads: the old prompt gave `[image]`, plain ●●● or
  nothing; with the new one all 15 reads of three profiles have every dot in the right colour and
  order, and page 7's example dots come out right; 7 Wonders Duel,
  Catan and Bottom Line regions read the same as before.

| | Run 1 | Run 2 |
|---|---|---|
| Time | 15.6 min | 15.1 min |
| Cost | $0.84 | $0.68 |
| Rules recall / precision | 1.000 / 0.983 | 1.000 / 0.981 |
| Profile dots | 32/36 | 36/36 |
| Cards | 49/49 | 49/49 |
| Board names | left out | left out |

- Both under $1, but how much of the drop is the fixes is unknown (the first five all lost time to
  the crash). Precision is lowered only by the colour words. Kay's dots were lost in run 1 because 2
  of 3 reads wrote the headings without dots and the vote dropped them; keeping dots when any read
  has them would fix it (not made).
- Both runs counted the board from the rules and left out its 23 space names, now the biggest gap.
  Their reasons were about scope ("board artwork; its text is part of the picture"), not orientation.
  Where runs did read the board, the errors were all on the bottom half, where the labels run upside
  down.
- Looked into, not changed: reading the rules before writing the kinds. Where the PDF has a text
  layer (KansenKeren, Catan, Love Letter, Dixit, Lethal Dungeon rules), 88–100% of `rules.txt` is
  already in it, but the skill says to use it "at most as a cross-check", so main agents only skim it.
  Readers stay blind to the rules, otherwise `check` loses its independence. A Sonnet sort of 30 past
  errors: 11 setup errors the rules could have prevented (3 borderline), 6 reader misreads, 7 setup
  errors unrelated to the rules, 6 judgment calls.

## Step 39 – level tilted crops, and a Bottom Line run (4 November, `skill-master` only)

Why: the ring board has text at every angle, and `orient` only turns by 90°. I didn't want to rely
on the PDF's own text (it returns each board label whole with its angle), because files without a
text layer would then fail. And it had to stay batched, not a measurement per card.

- `crop` measures each crop's tilt from the pixels, with no model calls, and levels it to the nearest
  of level, sideways or upside down; `orient` still decides the 90° turns per design. Crops where no
  single angle stands out are left alone. It uses thin strokes only (the long edges of coloured areas
  outweighed the letters) and counts columns as well as rows (near-vertical single words were
  measured wrong). Cutoff 1.5: the highest score on a straight Bottom Line crop is 0.96, a real tilt
  scores at least 1.84.
- SKILL.md: a piece with text in several directions, like the ring board, is cut with `boxes` into
  parts whose text runs one way.
- Tests: on Bottom Line 0 of 440 crops are levelled and all are byte-identical to check4's. 40 cards
  tilted by 3–40° all come back within 1°. On the KansenKeren board, with one box per space placed by
  me, all 20 labels come out within 1° of their PDF angle, and `orient` turned them upright in three
  passes for $0.016. No main agent has cut the board by itself yet.

**Bottom Line run** with this skill (also the first with 2f620c9):

| | check4 (step 35) | This run |
|---|---|---|
| Items / kinds | 220 / 220 | 220 / 220 |
| Titles | 185/185 | 185/185 |
| Values | 474/538 | **538/538** |
| Rules recall / precision | 0.994 / 0.992 | 0.997 / 0.991 |
| Cost | $1.36 | $1.24 |
| Time | 38.9 min | 27.4 min |
| Orient reads | 575 ($0.19) | 584 ($0.19) |

- No card was levelled, so the levelling isn't what changed the score. The values and cost are
  ordinary run-to-run difference. The 11.5 min saved fits the 10–13 min expected from 2f620c9, but
  that's my reading, not a measurement.
- Not committed and not in the repo yet. Still open: a skill rule that a component with its own
  file (the board) is cut and read, not only counted from the rules.

## Step 40 – Sociality, five runs (`sociality-runs`, 16 November)

New game, an InnerGames game in Dutch made with the HAN: 4 PDFs with a text layer, 126 pages. A
20-page rulebook, 8 quality cards and 2 jokers, 42 story cards in two stories, and a board. Both card
files have the front and back of each card on alternating pages, and both sides carry text. Each
story card has a code (1A, 2B …), three quality cards to lay on the board, a pawn space and the codes
of the cards you can go to next. `skill-master` as of step 39, 5 runs in parallel, nothing changed.

- Reference, built from the text layers and checked against the rendered pages: 1,535 rules words
  (rulebook and the sticker on pages 5–6), the 42 story cards with their links, the 10 quality cards
  front and back, and 20 board labels (4 fields, 8 card slots, START, 1–6, FINISH). The board's
  rules box counts in either the board or the rules. Its limits: my own choice of rules pages, and
  the quality cards' labels are also in the sentence on each card, so that check mostly tests the
  condition names.
- Errors in the PDFs themselves: rulebook page 12 stops mid-sentence ("… zeker van kan zijn dat
  basisbehoeften"); Skatepark 5C says "collecief"; typos "uitgnodigd", "sociaal werkt", "varieren".
- Checked afterwards (a Haiku agent over the transcripts, and my own grep): no run read the
  reference, the source folder or another run's folder. Run 5 did list the other runs' processes
  with `pgrep`, which showed their command lines.

| Run | Time | Cost (main + reads) | Rules R/P | Story card text | Quality card backs | Board labels |
|---|---|---|---|---|---|---|
| 1 | 33.0 min | $1.06 (0.74 + 0.31) | 0.993 / 0.952 | photo side only | 0/8 | 1/20 |
| 2 | 30.6 min | $0.55 (0.25 + 0.30) | 0.993 / 0.990 | photo side only | 0/8 | 20/20, typed by the main agent |
| 3 | 40.1 min | $1.01 (0.48 + 0.53) | 0.989 / 0.994 | 36/42 exact, 0.998 of words | 0/8 | 8/20 |
| 4 | 42.2 min | $1.34 (0.34 + 0.99) | 1.000 / 0.995 | 27/42 exact, 0.992 of words | 0/8 | 20/20 |
| 5 | 34.7 min | $0.77 (0.45 + 0.32) | 0.993 / 0.989 | photo side only | 0/8 | 4/20 |

- Every run found the same 53 pieces (42 + 8 + 2 jokers + board) and left out the pawn, which has no
  printed count. The rules are complete in all five; precision is lowered by the board's rules box
  in the rules (run 1) and the readers' `#` before headings.
- Half the game's text is lost on one side of the cards. The readers are told to "take no title or
  text from the back" (from step 22, where Dixit runs took the logo on the back as a title). So the
  explanation on the back of every quality card is gone in all five, and runs 1, 2 and 5, which
  called the photo side of the story cards the front, have only "SPELKAART" and the code for each
  story card: no story text, no links, no pawn spaces.
- Runs 3 and 4 have the story text. What keeps cards from exact: line-break hyphens, the small
  captions under the quality card pictures (some reads include them), and two words both runs'
  readers changed, "zelfs" to "zelf" (4A) and "skateparkje" to "skatepark" (5B). A shared misread
  gets through the vote.
- The board: every run cut it as one piece, none with `boxes`, so the levelling of step 39 wasn't
  used. Run 4's readers got all 20 labels; run 2's main agent typed them from an enlarged image after
  the readers disagreed; runs 1, 3 and 5 kept only the rules box or nothing.
- Cost $0.55–1.34. Times are longer than they should be: the five runs' `group` steps overlapped
  (load average 40 on 16 cores), and the Tesseract check renders the whole page at 400 dpi for every
  rules region with `pdftoppm`, about 15 s per page on this photo-heavy rulebook. PyMuPDF and
  pypdfium2 render the same page in 1.2–1.4 s and 2.5–2.6 s.

## Step 41 – own backs, tiled boards, pypdfium2; Sociality three more runs (`sociality-runs/rerun`, 16 November)

Fixes in `skill-master` from step 40:

- **Own backs are read.** A back shared by several designs is a deck back (logo, card type); a back
  that belongs to one design alone is part of that component. Those designs are read with both sides
  and the back's text goes into `back`, voted and checked like the front. On Sociality all 52 designs
  have their own back; on KansenKeren none; on Bottom Line two (an arrow with no text, and the
  credits card).
- **Large components are read in tiles.** A component over twice the reader's image size (only the
  Sociality board, 5,434 px) is sent scaled down plus a grid of overlapping tiles, with the instruction
  that the names printed on a board are its content.
- **Order doesn't make text uncertain.** The board was flagged TEXT UNCERTAIN because readers listed
  the same labels in a different order; a span now only counts as uncertain when an alternative has a
  word the kept text doesn't.
- **pypdfium2 renders instead of `pdftoppm`**, for pages and for the Tesseract crops: same sizes, 7–10×
  faster per page (Bottom Line card sheet 2.8 s against 19.9 s).
- **A run can't change its script.** In step 40 one run patched its copy of `extract.py`. `run.sh` now
  makes the skill read-only, denies file tools in `.claude` and leaves out user settings (which added
  extra working directories). The same change is in the repo as a1a8c06 (each backend job gets a
  read-only copy and reports any file that changed).

Re-reading step 40's run 1 with the new script (`fixtest-run-1`, $0.36): story cards 39/42 exact,
quality cards 10/10, board 20/20. Then three new runs in parallel:

| Run | Time | Cost (main + reads) | Rules R/P | Story cards: exact / all words / facts | Quality cards | Board labels |
|---|---|---|---|---|---|---|
| 1 | paused¹ | $1.74 (0.73 + 1.02) | 1.000 / 0.993 | 17 / 38 / 42 of 42 | 10/10 | 20/20 |
| 2 | paused¹ | $0.88 (0.41 + 0.47) | 0.993 / 0.989 | 38 / 38 / 42 | 10/10 | 20/20 |
| 3 | 18.8 min | $1.39 (0.74 + 0.64) | 0.993 / 0.984 | 39 / 39 / 42 | 10/10 | 20/20 |

¹ Runs 1 and 2 were frozen for about 4 hours to wait for the usage limit, so their times mean nothing.

- Both fixes work in every run: the quality cards' explanations (0/8 in step 40) and all 20 board
  labels (2 of 5 runs in step 40), each read by the readers rather than typed by the main agent.
- "Exact" made run 1 look much worse than it is. Run 1 put each card's three quality card names in a
  `condition_tags` field and left them out of the card text; the scorer compares words in order, so
  every story card loses a little. Two scores were added to the scorer to tell this apart:
  - *all words*: every word of the card is somewhere in the item, in any order;
  - *facts*: everything the game needs from the card is there: the code, the choice ("gaat over
    Sociale inclusie, het is formeel en collectief"), the three quality cards to lay, the pawn's
    space, the codes of the next cards and the end of a track.
- By facts, all three runs got 42/42. Step 40's runs, rescored: 1, 1, 34, 28 and 1. Runs 1, 2 and 5
  had no story text; run 3 lost the space number on 8 cards ("Zet je pion op vakje / SOCIALE
  COHESIE"); run 4 lost space numbers and next-card links on 14 cards. So the difference between the
  batches is real, and "exact" had hidden it in step 40 too.
- What is left between *all words* and 42: spellings the readers corrected ("spelbord" to
  "speelbord", "skateparkje" to "skatepark", "oprechte" to "oprecht") and the cut-off "Uitleg op de"
  in the small joker picture on Apothekersassistente 5A. All three runs also wrote Skatepark 5C's
  "collecief" as "collectief"; the facts score accepts either.
- Run 1's reads cost more because its readers said the story card description didn't match the
  cards (43 of 70); it rewrote the description and those cards were read again (290 read files against
  206 for run 3).
- No run read the reference, the source folder or another run's folder (grep over the transcripts).
  Runs 1 and 2 wrote scratch files in `/tmp` (`/tmp/read.log`, `/tmp/gen/`), with different names.
- Pausing a run: freezing the processes (`kill -STOP`) works, but timers keep running. Run 1's read
  had been started with `timeout 590`, whose alarm went off while frozen, so on resume the read was let
  finish before `timeout` and the session were woken. Run 2's main agent then waited on its read with
  `until ! pgrep -f "extract.py read"`, which matches its own command line; the 10-minute limit moved
  it to the background and the agent finished normally.

Bottom Line with both renderers (render, crop and group only, no model calls, same config as step
39's run): `pdftoppm` gives exactly step 39's 151 designs; pypdfium2 renders in 27 s instead of 80 s
and cuts the same 220 items (boxes within 4 px, nine within 20 px, every card whole), with the same
rotations, levels and back pairs. It groups them into 118 designs: it joins 25 sets that `pdftoppm`
kept apart and splits 8 it kept together. In step 39's reads, every joined set has the same kind and
values, and the ones checked by eye are identical copies, so it only joins copies that were split
before. About 20% fewer designs to read; counts don't change.

## Step 42 – KansenKeren, Catan and Stratego again with the step 41 skill (`kansenkeren/rerun2`, `catan-rerun`, `stratego-rerun`, 17 November)

Why: a regression check of the step 39 and 41 changes on three earlier games, the skill as pushed in
afd35ec. Three runs per game at once, one game after the other (`skill-master/batch.sh`), no
changes. Each folder has a `logs/scores.md`.

**KansenKeren** (scored against its reference):

| Run | Time | Cost (main + reads) | Rules R/P | Profile dots | Cards exact | Board labels |
|---|---|---|---|---|---|---|
| 1 | 17.6 min | $0.72 (0.35 + 0.37) | 1.000 / 0.981 | 36/36 | 41/49 | 23/23 |
| 2 | 15.2 min | $0.62 (0.27 + 0.35) | 0.880 / 0.978 | 36/36 | 47/49 | 6/23, board from the rules |
| 3 | 13.0 min | $0.57 (0.25 + 0.32) | 0.880 / 0.978 | 36/36 | 43/49 | 22/23 |

- Profile dots 36/36 and pieces right in every run (step 38: 32 and 36). Cheaper and a little faster
  than step 38 ($0.68–0.84, 15–16 min).
- Recall 0.88: runs 2 and 3 left the nine profile pages out of the rules, as two runs of step 37 did.
  Their text is in the profile cards, so nothing is lost from the extraction.
- The cards that aren't exact are layout and spelling, as in step 41: the age moved to
  `fields.age_years` without "jaar" (8 cards in run 1, 5 in run 3), "Lees verder op pagina" moved to
  `fields.page_reference` (2 in run 1), and "rood fiche" written as "rode fiche" (1 card each in runs
  2 and 3).
- Board: the board PDF is four pages, one quarter each. Runs 1 and 3 read all four and export four
  `spelbord` items of count 1, which reads as four boards. Run 3 read the curved "Meekomen" as
  "Meedoen" and space 23 as 22. Run 2 again took the board from the rules only.

**Catan** (no reference; rules compared with `catan-check3`, pieces with the overview's 270):

| Run | Time | Cost (main + reads) | Rules vs check3 | Pieces |
|---|---|---|---|---|
| 1 | 9.5 min | $0.34 (0.21 + 0.13) | 0.987 / 0.973 | 270, from the rules' counts |
| 2 | 13.7 min | $0.53 (0.25 + 0.28) | 0.987 / 0.987 | 274: pictures read too; player aid fronts and backs as separate kinds (4 + 4) |
| 3 | 8.5 min | $0.24 (0.12 + 0.12) | 0.987 / 0.973 | 270, from the rules' counts |

- Faster than step 25 (15–20 min) and no dearer ($0.37–0.57).
- **Words cut by a region edge.** Run 2's rules region for "Collect resources" (page 6) has its left
  edge inside the text, where the lines wrap round a picture: "ollect", "xes", "oduce", "oducing",
  "ceive", "milarly". Run 3 lost the end of "you may not build any more cards" to a right edge
  ("build an"). Every check sees the region image as cut: the readers, Tesseract and the proofreaders
  all agree on "milarly", so voting and SPELLING pass it. UNCOVERED doesn't catch it either: it counts
  a glyph as covered when its centre is in a region, and only reports blocks of 15 or more glyphs, so
  two or three letters per line outside the edge never add up to a block. SKILL.md says no line may
  be cut by a region edge; nothing checks it.
- The other rules differences are what is included: runs 1 and 3 add the bonus tiles' text (Longest
  Route, Largest Army), run 1 leaves out the expansion advert, run 3 adds "scan to discover more".

**Stratego** (rules compared with `stratego-check3`):

| Run | Time | Cost (main + reads) | Rules vs check3 | Pieces | Labels |
|---|---|---|---|---|---|
| 1 | 5.2 min | $0.11 (0.04 + 0.07) | 0.998 / 0.998 | 80, every rank right | 82 labels and the label sheet |
| 2 | 6.8 min | $0.18 (0.04 + 0.14) | 0.999 / 0.999 | 80, every rank right | the label sheet only |
| 3 | 6.4 min | $0.11 (0.04 + 0.07) | 0.999 / 0.999 | 80, every rank right | 80 army + 2 logo labels and the sheet |

- Same as step 27: pieces and rules right in all; runs 1 and 3 list the labels both as items and as
  the sheet they come on.

Nothing from steps 39 and 41 made these games worse. What varies is the agent's judgment again
(what counts as rules, the board from the rules or the files, labels as items), plus the one new
failure that no check covers: rules regions drawn through the text.

## Step 43 – a check for region edges that cut text, tuned on old runs and tried on new ones (`catan-heldout`, `7wd-heldout`, `bottom-line-heldout`, 17 November)

Why: step 42's cut words pass every model check, because every reader sees the same cut image. A
check on the page pictures themselves needs no model calls. Before building it into the skill, it was
tried on saved runs: tuned on the old ones, then frozen and run on nine new runs it had never seen.

**The check** (a script for now, not in the skill). For each rules region and each of its four
edges it looks for glyph-sized marks (the same filter as UNCOVERED) that the edge goes through, or
that sit just outside it on a line that goes on inside the region and isn't in another region. A mark
counts only when the edge passes through its middle 80% (not the tip of a descender) and it sits on
plain background (not in a photo or drawing). A top or bottom edge needs 5 such marks. Each flag comes
with a picture of the edge.

**Tuning on 94 old runs** (11 games, 1,971 rules regions). Every flag was labelled by eye: real (text
lost or garbled), harmless (an edge clips a letter but the reader got the word) or false alarm (no
text cut):

| Version | Flags | Real | Harmless | False alarms | Runs flagged |
|---|---|---|---|---|---|
| v2: edge crosses or touches a mark | 98 | 25 | 11 | 62 | 32 |
| v3: + middle of the mark, plain background | 51 | 22 | 3 | 26 | 20 |
| v4: + 5 marks for top/bottom edges, tighter middle | 31 | 25 | 6 | 0 | 15 |

v4 found one real cut v2 missed (`catan-check3` region 14, "front" without its f) and misses one
harmless one (a decorative "SOLO" title in 7 Wonders Duel). Since it was tuned on the same flags, the
zero false alarms was likely too good.

**The new runs.** Three runs each of Catan, 7 Wonders Duel (solo) and Bottom Line with the step 41
skill, no changes. v4 was frozen (md5 47b84e19) before they started.

| Game | Time | Cost per run | Regions | Flags |
|---|---|---|---|---|
| Catan | 9.7–10.4 min | $0.28–0.34 | 68, 87, 59 | run 1: 1 harmless; run 3: 1 real, 1 false |
| 7 Wonders Duel | 6.0–9.8 min | $0.12–0.17 | 10, 9, 9 | run 1: 2 real (one cut, seen from both sides); run 2: 1 real, 2 false; run 3: 1 false |
| Bottom Line | 20.8–23.0 min | $0.55–0.67 | 8, 18, 12 | run 1: 2 harmless (one heading split between two regions); run 2: 1 real |

- **Real (5 flags, 4 runs).** 7WD run 1's GAMEPLAY column loses its first letters ("uring Age I",
  "eader's Turn", "ways choose"); 7WD run 2's right column loses its line ends ("chosen car", "apply
  its ef", "scores of yo", 8 lines); Bottom Line run 2 reads a half-cut line twice, so "The purpose of
  the game" appears twice with a sentence fragment; Catan run 3's region reaches into the next box and
  writes "Th / se / fro / Ex / on" into the rules. All four are in the final `rules.txt`.
- **False alarms (4).** Three are the Greek key border strip of the 7WD rules, which a vertical edge
  cuts where two columns meet: a row of small identical marks on a plain band looks like text. The
  fourth is a top edge through the descenders of a line that the region above already has.
- **Missed cuts: none found.** Each run's rules were compared word by word with the other two runs and
  with the earlier runs of the game (`catan-check3` and `catan-rerun`, `7-wonders-duel-v2`,
  `bottom-line-level`), looking for words short of letters and short spans that one run lacks. Every
  cut word found is in a flagged region. The other gaps are section tabs a run excluded on purpose.
- **Cost.** A flagged run spends one round of the main agent (look at the pictures, then fix the
  region or note why the edge is fine): about $0.04 at the context size the agent has by then, plus
  $0.003 per flag. Over the nine runs the check costs $0.30 in all, $0.14 of it on the 3 runs whose
  flags were only false or harmless: $0.015 per run, against $0.0014 per run on the tuning set. That
  is 2–12% of a run's cost and catches cuts in 4 of 9 runs.

The check generalises for what it is meant to catch: every real cut, on three games it wasn't tuned
on. The false alarms didn't: zero on the tuning runs, four here, from a kind of decoration the old
runs never had cut. Changing the check to drop them would tune it on these runs as well, so the skill
keeps v4 as it is and lets the agent accept a flagged edge with a short note instead.

**Were the nine runs right?** Apart from the cut words above, mostly yes:

- **Catan** (no reference; compared with `catan-check3` and `catan-rerun`): all three runs have the
  270 pieces with the same counts per sub-type (5 development cards, 5 resources, 6 terrains, 18
  number discs) as the earlier runs. Rules recall / precision against check3 0.984–0.993 /
  0.985–0.992, the same as step 42; the differences are what is included, plus run 3's fragments.
- **Bottom Line** (scored against the reference): runs 1 and 2 have every title and value right
  (185/185, 538/538). Run 3 has all titles and one wrong value: an asset with 4 gold read as 5. The
  scorer gives run 3 473/538, because it put each card's rates into one text field ("RFR + 2% MRP +
  4%"); all 99 of those texts are right. Run 2 left out the 4 credits cards. Rules recall / precision
  0.996 / 0.995, 0.996 / 0.987 (the duplicated heading) and 1.000 / 0.998.
- **7 Wonders Duel** (truth from step 21, Leader cards checked on the card images): all 12 Decision
  cards right in every run. The Leader cards have 1, 3 and 3 wrong or missing values, the same kind
  as in step 23: the numbers printed inside the progress tokens (Philosophy's 7, Mathematics' 3)
  taken as the card's own victory points, Agriculture's 4 or Hammurabi's X left out, Hammurabi's
  yellow as brown, and in run 1 Bilkis's two turn symbols in a field that holds one.

## Step 44 – a coordinator with one agent per stage (`catan-staged`, `bottom-line-staged`, `kansenkeren-staged3`, `sociality-staged4`, 17 November)

Why: the main agent carries every image it has opened to the end of the run, and every turn sends it
all again. Once a prompt passes 100,000 tokens, Haiku costs five times as much per token. The idea:
split the work into stages, each done by a fresh agent with only the shared rules and its own
stage's instructions, and hand over through files (`work/config.json` and a new `work/notes.md`)
instead of through context. A coordinator (the session itself) only starts the stage agents and
passes on their replies. It never opens a file, so it costs $0.002–0.006 a run. A stage can send the
work back to the layout stage (at most twice). Everything ran in copies (`skill-master-staging`,
`-staging3`, `-staging4`, now branch `stages` of `extraction-skill`); nothing changed in
`skill-master` or the InnerGames repo.

Set-up notes. `--safe-mode` silently ignores `--agents`, so the stages are built-in general-purpose
agents whose first act is to read their two instruction files. In `-p` mode a subagent runs in the
background and is cut off after about 10 minutes unless `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` is
set (try 1's run 2 lost its second agent this way).

**Two stages (layout | components)** on Catan and Bottom Line, three runs each:

| Game | Run | Time | Agents (coordinator + stages) | Total | Baseline total (step 43) |
|---|---|---|---|---|---|
| Catan | 1 | 10.4 min | $0.107 | $0.22 | $0.28–0.34 |
| Catan | 2 | 11.2 min | $0.089 | $0.20 | |
| Catan | 3 | 11.1 min | $0.113 | $0.25 | |
| Bottom Line | 1 | 28.0 min | $0.184 | $0.86 | $0.55–0.67 |
| Bottom Line | 2 | 28.9 min | $0.299 | $0.84 | |
| Bottom Line | 3 | 26.4 min | $0.198 | $0.68 | |

- **Catan, try 1 failed.** All three layout agents took the rulebook's box-contents page for a
  component sheet; the single agent had never done this. The rule that told it otherwise sat in the
  part of the instructions the layout agent no longer had. With one line added to the layout stage
  (try 2): 270 pieces with the same sub-type counts as before in all three, rules recall / precision
  against check3 0.978–0.982 / 0.990–0.992. All three left out the expansion advert, for the same
  reason: "text about another product is rules text" was only in the components stage.
- **Catan is 30% cheaper**, the agents 43%. **Bottom Line is 29% dearer**, the agents 75%: its
  components agent opened the design sheets, region previews and 14 crops again (the single agent
  opened 6), thought 9–13K tokens per turn while writing the kinds, and went over 100K in 7–12
  requests. Results: every title right in all three; run 1 has no asset colour field (60 values lost),
  run 2 left out the 16 OUT cards, the 4 credits cards and a paragraph (recall 0.970), run 3 read 6
  purple colours as null and yellow as "gold". Rules recall / precision 0.970–0.996 / 0.989–0.998.

**Lesson:** splitting the instructions can take a rule away from the stage that makes the decision.
Every rule has to sit in the stage that decides, even when that means repeating it.

**Three stages (layout | kinds | resolve)** on KansenKeren, three runs:

| Run | Time | Agents | Layout / kinds / resolve | Result |
|---|---|---|---|---|
| 1 | 8.6 min | $0.269 | $0.267 / – / – | stuck in layout |
| 2 | 14.4 min | $0.318 | $0.280 / $0.023 / $0.012 | done, $0.65 with the reads (baseline $0.57–0.72) |
| 3 | 19.1 min | $0.262 | $0.221 / $0.038 / – | stuck in kinds |

- **Two runs stopped on the ring board.** Its text runs round the ring, so whichever way a quarter
  is turned, `orient` says it is sideways, and a different way each time. The layout stage was told to
  finish with no ORIENTATION lines, so run 1 gave up there. In run 3 the kinds agent didn't know the
  `orientation: upright` override, which the single agent gets from `read`'s hint. Both reported
  "stuck" to ask the user what to do, which ends the run.
- **Run 2 was as good as the baseline or better:** rules recall / precision 1.000 / 0.981, profile
  dots 36/36, cards 48/49 exact, pieces right. But it left the board out (6/23 labels, as baseline run
  2 did), and the resolve agent's `text` override for one card replaced the whole text with the
  paragraph it was fixing.
- **No saving: the layout stage is nearly all the cost.** It opens 42 page previews (about 110K
  tokens), and then makes 10–14 more requests above 100K to run and check the crops. The kinds and
  resolve agents together cost $0.035.

**Four stages (survey | layout | kinds | resolve)** on Sociality, three runs. Fixes from KansenKeren:

- A **survey** stage renders the pages, looks at the text layer first, opens the previews (a sample of
  a file with many pages in one format), writes the first config and the notes in one turn, and
  stops. The images it opened are never sent again.
- The **layout** stage starts without those images, runs the crops and previews and fixes them. It
  may leave an item whose text runs in several directions as printed, and name it in the notes; the
  kinds and resolve stages record it as upright. A board printed in parts is a component.
- A `text` override starts from the readers' full text. "Stuck" is only for a script failure with no
  way round it or a missing file, and no agent stops to ask a question.

| Run | Time | Agents | Script reads | Total | Baseline (step 41) total / agent | Stages |
|---|---|---|---|---|---|---|
| 1 | 38.8 min | $0.120 | $0.683 | $0.80 | $1.74 / $0.73 | sent back to layout once |
| 2 | 25.1 min | $0.096 | $0.444 | $0.54 | $0.88 / $0.41 | once each |
| 3 | 22.5 min | $0.171 | $0.48 | $0.65 | $1.39 / $0.74 | once each |

| Run | Rules R/P | Story cards exact / all words / facts (of 42) | Quality cards | Board labels |
|---|---|---|---|---|
| 1 | 0.993 / 0.952 | 6 / 37 / 41 | 10/10 | 20/20 |
| 2 | 0.993 / 0.944 | 39 / 39 / 40 | 10/10 | 20/20 |
| 3 | 0.993 / 0.952 | 35 / 35 / 40 | 10/10 | 20/20 |
| baseline | 0.993–1.000 / 0.984–0.993 | 17–39 / 38–39 / 42 | 10/10 | 20/20 |

- **The agents cost 77–84% less**, the runs 39–54% less. Only one request in all three runs went over
  100K (run 3's survey, which opened all 35 previews instead of a sample). Run 1 took the board's
  orange back page for separate pieces, was sent back to layout once and fixed; the re-run stages
  explain its higher read cost and its time.
- **Rules precision 0.944–0.952:** all three surveys put a rules region on the board page, so the
  rules box printed on the board is in `rules.txt` as well as in the board's own text. Nothing is
  lost. The fix: text on a board counts as the board's text, like text on a card.
- **Facts 40–41 of 42:** "Speel kaart 5C" (and "4C" in runs 2 and 3) read as "5€". Some baseline
  readers made the same misread but were outvoted. It isn't clear that the stages caused it.
- Run 1's 6 exact cards are a matter of where the text sits, not lost content (98–99% of the words, as
  in baseline run 1).

The stages pay off once the images are opened by an agent that stops right after: Sociality's agents
cost a fifth of the single agent's, at nearly the same quality. Splitting without that (two and three
stages) saved 30% on Catan and nothing or worse on the others. What it costs is robustness: each
stage knows less, so a rule in the wrong stage, or a stage that gives up, breaks a run that a single
agent would have finished. The four-stage version is tried on one game so far.

## Step 45 – four stages on Bottom Line, an audit, and a second version (`bottom-line-staged4`, `bottom-line-staged5`, 17–18 November)

Why: step 44 tried the four stages on Sociality only, and two stages had made Bottom Line dearer.
Bottom Line has a reference and few pages, so it shows whether the stages cost quality and whether
they save anything when there are few images to carry. Everything ran in copies
(`skill-master-staging4`, `-staging5`, now tags `staging4` and `staging5`) with step 41's `extract.py` (md5 070d775d), the same script
as the held-out baseline of step 43, so neither has the CUT check.

Baseline, Bottom Line held out (step 43, single agent): 20.8–23.0 min, $0.55–0.67 per run, of which
the agent $0.105–0.165 and the component reads $0.30–0.34 (244–269 reads); titles 185/185, values
538/538 in 2 runs; rules R/P 0.996–1.000 / 0.987–0.998.

**staging4** is step 44's four stages plus the Sociality fix: text printed on a board gets no rules
region. Before the runs, a read-only Opus agent audited it (`skill-master-staging4/AUDIT.md`, in the
repo `notes/staging4-audit.md`). Its
two main predictions for Bottom Line: kinds and resolve may skip pieces as junk, while the rule that
every printed piece is a component sits only in the layout stage; and the kinds stage still writes the
kinds, runs `read` and fixes descriptions in one context, so it would carry what the two-stage
components agent did.

**Test 1: staging4**, three runs:

| Run | Time | Agents | Script reads | Total | Designs | Items matched | Values | Rules R/P |
|---|---|---|---|---|---|---|---|---|
| 1 | 40.5 min | $0.314 | $1.206 | $1.52 | 165 | 220/220 | 538/538 | 0.994 / 0.907 |
| 2 | 36.6 min | $0.122 | $0.934 | $1.06 | 185 | 200/220 | 473/538 | 0.999 / 0.903 |
| 3 | 39.1 min | $0.231 | $0.562 | $0.79 | 118 | 220/220 | 538/538 | 0.996 / 0.901 |

- Every title right in all three, every value in runs 1 and 3. Run 2's 473: RFR and MRP in one field,
  which the scorer can't match (64 values), and one asset colour.
- **A guessed grid doubled the reads.** The cards are printed edge to edge, so the surveys of runs 1
  and 2 wrote `grid` with a box estimated from the preview. Each copy of a card was cut with a slightly
  different margin and `group` couldn't match the copies: 165 and 185 designs (132 and 173 of them
  single copies) against 118 with `segment`. Run 1 made 824 component reads for $0.96. The layout
  stage checked that every item was cut whole, which it was, but not that the copies grouped.
- **The score-sheet form twice (precision 0.90 in all three).** Rules page 1 pictures the box
  contents, with a small score-sheet pad. Every survey gave that picture its own region as a pictured
  form, so the End of Game form is in `rules.txt` from page 1 and again from page 2, where it is
  printed in full.
- **Run 2 skipped the 16 OUT cards and the 4 credits cards** as "not game components", as the audit
  predicted.
- **Kinds over 100K:** 18 requests in run 1 (up to 144K), 7 in run 3's second kinds agent. Run 3 was
  also sent back to layout for an upside-down back that is printed that way.

**staging5** = staging4 plus most of the audit's items and fixes for test 1:

- The rule that every printed piece is a component (credits and placeholder cards too) and the
  page-type rules moved to `core.md`, which every stage reads. Kinds and resolve may no longer skip a
  printed piece.
- `read` moved from kinds to resolve. Kinds ends after one config edit and its notes, which say per
  field where it is printed and name designs by id and crop path.
- Count CHECKs: fix a count only where it doesn't match what the rules print; otherwise note it and
  don't open designs.
- `segment` first; `grid` only with cut lines measured by `extract.py lines`, never a box guessed from
  a preview. A small picture of a form printed in full elsewhere is a picture. Work goes back to layout
  only for a cut that is visibly wrong.
- Smaller items: a 10-minute timeout on every `extract.py` call, a preview budget for the survey
  (every rules page, samples of repeated formats), the override formats in `core.md`, page `rotate`
  with exceptions, and a coordinator that passes on only what a reply leaves open.
- Held back: the CUT check (it changes `extract.py`, so the comparison with step 43 would be lost) and
  limits on thinking.

**Test 2: staging5**, three runs. The first attempt died in all three runs at once on a network
outage during the layout stage (kept in `bottom-line-staged5-netfail`); these are the restarted runs.

| Run | Time | Agents | Script reads | Total | Designs / component reads | Items matched | Values | Rules R/P |
|---|---|---|---|---|---|---|---|---|
| 1 | 26.2 min | $0.115 | $0.50 | $0.62 | 118 / 277 | 220/220 | 529/538 | 0.993 / 0.991 |
| 2 | 30.1 min | $0.124 | $0.65 | $0.77 | 118 / 370 | 220/220 | 531/538 | 0.996 / 0.994 |
| 3 | 26.7 min | $0.109 | $0.54 | $0.65 | 118 / 289 | 220/220 | **538/538** | 0.899 / 0.893 |

- **No request over 100K** in any stage (largest 85–96K); every stage ran once, nothing was sent back
  or stopped. The coordinator costs $0.003.
- **The fixes worked:** 118 designs in every run and component reads back to $0.37–0.53; the OUT and
  credits cards kept (220/220 matched in all); the form transcribed once in runs 1 and 2 (precision
  0.991 and 0.994).
- **Purple assets in the wrong kind (runs 1 and 2: 9 and 7 asset colours null).** The layout notes
  called a group of purple asset cards "overview cards"; kinds kept that and gave the real overview
  cards a kind of their own. The count lines showed it (assets 51 against 60, overview 9 against 7),
  but the new count rule told resolve not to open designs unless the notes name one.
- **Run 3 kept the small copy of the form** from the box-contents picture and left out the full one
  on page 2, reading the new rule the wrong way round. All the words are there (2,512 against 2,496),
  but the form sits elsewhere in `rules.txt`, and the scorer counts a moved block as missing and extra.
- **Slower:** 26–30 min against 21–23; the stages run one after the other and each reads its files
  again.

On Bottom Line the four stages cost about what the single agent does (agents $0.11–0.12 against
$0.105–0.165, totals $0.62–0.77 against $0.55–0.67). It has only six page previews, so there is
nothing to save; Sociality saved because its survey opened the images and stopped. After one round of
fixes the quality is close to the baseline: every title and item, every value in one run. Both
remaining faults are wording (a count rule that is too strict, a form rule read the wrong way round),
and test 1 showed how one guessed number can double a run's cost without changing a value. Not yet
made, staging5 is left as tested: open a crop when one kind's count is too high and another's too low,
transcribe the largest copy of a form, and say that what the layout notes call a kind is a guess.

## Step 46 – three Haiku reviewers on 12 finished runs (staging7 Part A, `review-test`, 18 November)

Why: since step 44 every round of wording fixes moved the same judgment faults around (pieces left
out or counted twice, designs in the wrong kind, rules text missing, doubled or cut). staging7 (branch
`review`) adds three Haiku reviewers after the stages, each checking one part against the pages:
pieces, kinds and rules. Part A tests the reviewers alone on 12 finished runs whose faults are known:
nine with 15 faults between them, and three controls that scored well. They only write findings,
each marked `sure: yes`, `likely` or `unsure`. All 12 ran at once.

- Time and cost: 1.7–3.3 min per run, $0.03–0.11 per run, $0.76 for all 12.
- **Caught 11 of the 15 known faults**, plus one of run 9's three wrong Leader values: the 25 missing
  KansenKeren fiches, its board split into four pieces, the purple asset cards in the overview kind,
  the skipped OUT and credits cards, the board counted from the rules only, the missing card backs on
  Sociality, Catan's player aids counted twice, and words cut by a region edge in Catan, 7 Wonders Duel
  and Bottom Line. Nearly all were marked `sure: yes`.
- **Missed all three whole-block rules faults**: Bottom Line's score sheet transcribed from the small
  picture with the full form left out, the End of Game form twice, and KansenKeren's nine profile pages
  left out. Each time the reviewer read that area, judged what was there right and wrote that nothing
  was missing. It doesn't notice what isn't there.
- Found real faults no score measures, also in two controls: words cut on two more KansenKeren pages
  (losing the "25" of "25 fiches") and a profile's name line missing; on Sociality "4.A" for the
  printed "4A", "Individualgericht" for "Individugericht" and a line read twice; on KansenKeren's board
  cut-off corner titles ("Kansk", "Intervent").
- **Wrong findings, all on Bottom Line:** in all five Bottom Line runs the pieces reviewer holds the
  rulebook's box contents (50 liabilities, 16 + 9 market cards, 7 overview cards) against the proof
  sheets, which print 67 liabilities, every market card twice and 14 overview cards, so it reports
  pieces counted twice that are really printed twice. Five such `sure: yes` findings in the control
  run alone. And twice a reviewer "corrected" a printed typo: "Summerize" (`sure: yes`) and "dividion"
  (`likely`, though its own zoomed crop shows "dividion").
- Against the bar set beforehand: 11 of 15 caught (pass, at least 8), under $0.20 per run (pass), at
  most one wrong `sure: yes` per control (fail: 0, 0 and 5). Every false alarm on a control comes
  from the one count mistake.

**Round 2**, with two changes to `stages/review.md` (3180974), kept short on purpose: the pages decide
how many copies exist (more items than the rules count is a finding only when the pages don't print
them, fewer only when no page shows the pieces), and the rules reviewer goes page by page, finds every
printed block in `rules.txt` by its first and last sentence and writes down where. The same 12 runs,
the same evening:

- 1.2–3.7 min and $0.03–0.09 per run, $0.78 for all 12.
- **Caught 12 of 15** (round 1: 11), plus the same one Leader value. The block list found run 3's
  left-out score sheet (as `unsure`: it half accepts the exclusion). Still missed: the End of Game form
  transcribed from both of its printed copies, which the block list counts as two blocks "once each",
  and KansenKeren's profile pages, "excluded correctly" as pictured cards. A block list finds a block
  that is gone, not one the reviewer agrees shouldn't be there.
- **Wrong `sure: yes` on the controls: 0, 0 and 1** (round 1: 0, 0 and 5). The Bottom Line count
  findings dropped to `unsure` in three runs ("printed twice, not counted as errors") but stayed
  `likely` in one. The one wrong sure finding is the same count mistake from the kinds reviewer, whose
  instructions still compare kind counts with the rules. The control's other sure findings were all
  true and new: a card printing OUT three times where the results have two, the credits card's first
  line missing, symbols not recorded, notes like "(upside down, bottom band)" in a card's text.
- Against the bar: 12 of 15, 0/0/1 wrong sure findings on the controls, under $0.10 per run, so
  **round 2 passes and Part B (the whole pipeline with the review, three runs per game) is next.**
  Left as it is: the kinds reviewer's count comparison, and one wrong "dividion" → "division" finding
  (`likely`) that also came back.
- Write-ups with every finding checked: `notes/staging7-part-a.md` on branch `review` (round 1
  ee21ac8, round 2 fbfedfb), the reviewers' files and transcripts in `notes/staging7-part-a/`.

## Step 47 – the whole pipeline with the review, one run per game (staging7 Part B, `runs/` on branch `review`, 18 November)

Why: Part A (step 46) showed the three Haiku reviewers find most known faults on finished runs.
Part B asks the real question: does feeding their findings to a decisions agent (resolve, after the
review) make the results better? EXPERIMENT.md planned three runs per game, one game after the
other; to get a first picture for less, this ran one run each of KansenKeren, Sociality and Bottom
Line, all three at once (`scripts/run-tests.sh <game> 1`, skill commit fbfedfb). The scores before
the review come from the copy of `results/` that resolve keeps in `work/review/before/` (for
Bottom Line only the rules can be scored that way).

| Game | Time | Total | Review cost | Rules R/P before → after | Components | Fixed / rejected / left |
|---|---|---|---|---|---|---|
| KansenKeren | 24.9 min | $0.66 | – | no results | no results | – |
| Sociality | 35.9 min | $0.96 | $0.15 | 1.000 / 0.996 → same | facts 41/42, exact 39/42, quality 10/10, board 20/20; same before | 4 / 0 / 1 |
| Bottom Line | 34.1 min | $0.87 | $0.11 | 0.996 / 0.994 → 0.995 / 0.993 | 220/220, titles 185/185, values 474/538 (RFR and MRP in one field) | 7 / 2 / 2 |

- **KansenKeren stopped before resolve.** Layout cut the board's four quarter pages into 71 items;
  kinds sent it back; layout found no way to join four pages into one item, and the coordinator ended
  the run asking the user what to do. No results, no review. It is the ring-board loop staging7 left
  unchanged. The new kinds fix did work: the 25 fiches, the pion and both dice came from the rules'
  box list.
- **Sociality: four fixes, all right, none scored.** Both 4A backs "4.A" → "4A", five line-end
  hyphens joined in the rules, a stray "[image]" line removed. The one fact short of staging6's
  42/42 (story 2 card 4A without its three quality-card labels) wasn't found: the kinds reviewer
  compares three designs per kind.
- **Bottom Line: four fixes right, one half, two wrong.** Right: OUT tiles print OUT three times, the
  stakeholder card's ∞ corners and the CSO card's empty text, the two credits cards recorded the same
  way, "Trade / Credit" on two register designs. Half: a patent seal now copies its siblings'
  misreading ("OF ICE OF JOY" for "OFFICE OF JOY"). Wrong: the rules reviewer said, `sure: yes`, that
  the page prints "Summarize" and "division"; it prints "Summerize" and "dividion", which the first
  resolve agent had kept on purpose. The decisions agent removed those two fixes, so the rules score
  dropped.
- The review costs $0.11–0.15 and 3.5–6 min per run, under the $0.25 bar.
- Against the bar set beforehand: no stuck run (fail), at least staging6's quality (fail on
  KansenKeren and Sociality), review under $0.25 (pass), no fix that makes a score worse (fail).

Feeding the findings back made the results a little truer to the pages, but only where the
scorers don't look, and two `sure: yes` findings were wrong in the way the reader was wrong: a
reviewer reading small text corrects spelling just as the reader does, so it agrees with the reader's
mistake. The decisions agent accepted them without checking. The worst run never reached the
review. Not yet tried: spelling findings checked on a zoomed crop (or never fixed), and a coordinator
that may not stop a run to ask. Write-up: `notes/staging7-part-b.md` on branch `review` (a133af2),
the runs in 857a44b, c753919 and 3b2f454.

## Step 48 – eight new games, references, and the PDF text layer (`text-layer`, 19–20 November)

Why: until step 47 every game but KansenKeren and Sociality was a game the skill had been tuned on.
Eight new games were added on 18 November (README of `extraction-skill`): Zeespiegelspel, Zombie in
My Pocket, Etymonopoly, LINDDUN GO, Dobble, the Game of the Goose, Blessuretijd and Elevation of
Privilege. Two overnight passes ran them with the step 43 skill (41a9c20, branch `overnight`).

- **References and a generic scorer** (02da089): each game got `rules.txt`, `components.json` and a
  README, built from the text layer where there is one and checked against the pages (Zombie in My
  Pocket has none: OCR corrected by eye). `references/score.py` scores any game: rules recall and
  precision per paragraph plus whole-text reading order, each reference copy matched to a result item
  by its words, and *facts*, regexes for what the game runs on (board spaces with their numbers, card
  values, symbols, A/B labels, identifiers, suit and rank). Where both overnight runs disagreed with a
  reference, the page decided; that fixed two reference mistakes.
- **The text layer** (df29086): the overnight runs lost things every reader missed the same way
  (LINDDUN GO's card identifiers, the K and A lines of an EoP card, Etymonopoly's trade values, a typo
  added on a Blessuretijd card), and six of the eight PDFs print them in a text layer. `crop` now
  saves the layer inside each item, readers get it as a hint, a rules region whose first read equals
  the layer (and Tesseract agrees) is done, and `check` flags words the layer has that a reading
  lacks. Also new: flags for a field null on every design, identical readings of three designs, rules
  only on components, ORDER (a region ending mid-sentence before a new section), and `join` for parts
  printed apart.

| Game | Rules recall / precision | Pieces | Facts | Cost (overnight) |
|---|---|---|---|---|
| Goose game | 1.00 / 1.00 | 3/3 | 18/18 (8/18) | $0.04 ($0.03) |
| Blessuretijd | 0.99 / 1.00 | 73/73 | 73/74 (72/74) | $0.63 ($0.41) |
| Elevation of Privilege | 0.98 / 0.76 | 85/85 | 155/155 | $0.97 ($0.41–0.77) |
| LINDDUN GO | 0.94 / 0.23 | 33/40 | 66/106 (73/106) | $0.74 ($0.60) |
| Zeespiegelspel | 1.00 / 0.93 | 40/40 | 26/34 (28–31/34) | $0.56 ($0.47) |
| Dobble | 1.00 / 0.41 | 23/24 | 65/84 (74/84, 12/84) | $0.22 ($0.14–0.19) |
| Zombie in My Pocket | 0.98 / 0.98, order 0.58 | 25/25 | 44/45 | $0.55 ($0.17–0.25) |
| Etymonopoly | 1.00 / 0.99 | 179/180 | 218/320 (256–284/320) | $2.19 ($1.52–1.69) |

- Better: the goose board has every special space and goose; Etymonopoly's board is joined from its
  six tiles; Blessuretijd's added typo is gone; every Zeespiegelspel option keeps its A or B label.
- Worse: `trim()` in `crop` dropped small ink groups set apart from the main print, so the
  identifiers, the EoP score card title and the trade values were cut off the crops; the text-layer
  check flagged them and the agents, not allowed to patch the script, dropped the fields. Fixed the
  next day (5cf81f5, 2169e21): a group holding a letter of the text layer is kept, letters count from
  4.5 pt and only inside the area most of a sheet's items print in. Checked on 160 run configs (16,376
  crops) without model calls.
- Still wrong: Zeespiegelspel's team is printed only on the shared back and recorded nowhere; LINDDUN
  GO and Dobble put component text in the rules (the new rule on rules printed on components);
  Etymonopoly's facts gap is half the scorer (values right, in fields the regexes don't match).
- Cost: $5.90 for the eight runs against $4.47 and $3.83 for the overnight passes: the text-layer
  hints made reads dearer.

Also on 18–19 November, on branch `review`: the stages never stop to ask (dc627b2). KansenKeren on it
(4c5abdf): 52.3 min, $1.58, results written, rules 1.000 / 0.981, profile dots 36/36, cards 40/49
exact, board labels 23/23; the review cost $0.51 and changed no score. That ended the staged line:
it was no better than the single agent and dearer.

## Step 49 – the cost branch: Haiku's price over 100K tokens (`cost`, 20–23 November)

Why: on the step 48 runs, Haiku 5.5's 5x price for requests over 100K tokens made up 70–98% of the
orchestrator's cost, and opening every page preview in Round 1 is what pushed the context over that
line (51 previews took LINDDUN GO's orchestrator from 16K to 115K tokens in one turn).

| Commit | Change |
|---|---|
| d86b244 | `render` writes survey sheets of 12 pages; Round 1 opens those, full previews only where needed |
| 243012c | list fields vote without case, punctuation and articles |
| 032f8b3 | `read` prints REREAD when a rewritten kind is read again from the start |
| b00d48c | readers at `--effort low`; every read saves its token usage |

Round 1, Sociality and KansenKeren, three runs each: Sociality $0.57–1.37 (baseline $0.88–1.74),
KansenKeren $0.57–0.65 (baseline $0.57–0.72). Every orchestrator still crossed 100K tokens, now from
thinking and script output instead of images. Low effort cost KansenKeren's score dots (readers
called them "yellow": profile scores 35/36 and 34/36), and Sociality runs 1 and 3 put rules regions
over all 42 story cards (rules precision 0.20, step 48's rule misfiring on a game with a rulebook).

Round 2 (75706f9 readers at default effort again, aef635d rules regions on components only without a
rulebook), six runs at once:

| Run | Orchestrator | Reads | Total |
|---|---|---|---|
| Sociality 1–3 | $0.19–0.42 | $0.44–0.50 | $0.67–0.89 |
| KansenKeren 1–3 | $0.21–0.36 | $0.35–0.40 | $0.61–0.76 |

- Sociality: rules precision 0.98–0.99, 41/42 story cards exact in all three (5A loses "uitleg"),
  everything else full marks.
- KansenKeren: profile scores 36/36, no yellow dots. The ring board stayed the weak spot: one run
  stopped before `assemble` (tile d052 read no field at any turn), one recorded the board as `other`
  (6/23 labels), one got 23/23. Cards 46/49 and 42/49 exact: profile cards lose "jaar" and "Lees
  verder op pagina" into fields.
- Verdict (`notes/cost-branch.md`): keep the survey sheets, the list vote, REREAD and the narrowed
  rule; drop low effort. Cheaper than the baseline on Sociality, level on KansenKeren.

## Step 50 – the ring board (`board`, 23 November, now `main`)

Why: KansenKeren's ring board got 23/23 labels in one run of three. Text on a ring runs every way, so
readers call each tile sideways whatever its turn, a sideways design was read once, and one read
can't settle anything.

- d96954b: a design read sideways gets a second read; readers may answer "several directions"; list
  fields vote per entry (an entry stays when two reads list it, or one does and Tesseract sees all its
  words); Tesseract reads every crop (eng+nld) and settles a disputed passage when it sees the words of
  exactly one version.
- Runs (e5d3f35), KansenKeren ×3: board labels 23/23 in all three (last round 6, none and 23), profile
  scores 36/36, cards 46, 47 and 42 of 49 exact, rules recall 0.88/1.00/0.88, $0.61–0.75.
- Fault found: on board tiles Tesseract, which reads only the logo there, replaced "Zelf bepalen" and
  two deck names with "kans". 7eee40b: not seeing a word counts against a reading only where
  Tesseract sees at least 80% of the words all readers agree on. Replayed on the runs' reads: the
  board picks are gone, the card fixes stay. This is the tip of `main`, the last Haiku skill.

## Step 51 – an Opus orchestrator and Sonnet second opinions (`opus`, 23–24 November)

Why: since step 44 the faults were judgment, not reading: layout, fields, what counts as rules, panel
order, whole blocks left out. Comparing Haiku, Sonnet and Opus on the same crops showed bigger readers
don't fix transcription, so only the orchestrator moved up: Opus 5.5 at high effort
(`--max-budget-usd 12` only stops a loop). From 23 November the goal is perfect output first, then the
lowest cost that keeps it; runs are judged by hand against the reference, not only by the scorer.

061f967: Sonnet checks Haiku where more votes can't help: an arbiter for values still split after
five reads, second opinions on the two fullest designs of each kind, and an audit of every rules page,
block by block, against `rules.txt`. Each word Tesseract or a proofreader sees spelled otherwise is
cut out and read alone (restores "dividion"). 3580515: a 3-hour watchdog per run.

| Round | Skill | Game | Cost (orchestrator + calls) | Time | Scorer | By hand |
|---|---|---|---|---|---|---|
| 1 | 061f967 | KansenKeren | $3.96 ($2.47 + $1.49) | 27.6 min | rules 1.0 / 1.0, dots 36/36, cards 49/49 exact, board 23/23 | board titled "Bescherming", page-edge fragments ("Gebeurten", "elkaart"), spaces 6/12/18 missing, "Profielkaarten" twice, risico's, five line-end hyphens kept, six words cut by the spelling pass (restored by the agent) |
| 1 | 061f967 | Bottom Line | $3.37 ($1.80 + $1.57) | 29.7 min | titles 185/185, values 538/538, rules 0.998 / 0.996 | 16 OUT cards left out as placeholders, formulas lose their fractions, blank "D =", "ß =", one PATENT lacks "FICE", CFO corner number missing |
| 2 | 2c33936 | KansenKeren | $3.09 ($1.69 + $1.40) | 18.7 min | rules 1.0 / 0.981, dots 36/36, cards 49/49, board 23/23 | heading "Joke" missing, spaces 6/12/18 "dark segment, no label", board text lacks five deck and theme names, one "waar- om" |
| 2 | 2c33936 | Bottom Line | $3.25 ($1.27 + $1.99) | 27.6 min | titles 185/185, values 538/538, 220/220 cards, rules 0.995 / 0.994 | "D = Debt = …", "ß = Beta", CFO corner 3 (prints 5), PATENT "OF ICE"/"OF ICY", credits cards titled differently |
| 3 | 76375e8 | Bottom Line | $6.12 ($1.87 + $4.24) | 28.5 min | rules 1.0 / 1.0, 220/220, titles 185/185, values 538/538 | stray "ß =", "THE THE PATENT", "OFFICER OFFICER" (arbiter passages carrying their context), Banker, Regulator and Stakeholder texts wrong |

- 2c33936 (between rounds 1 and 2): `stitch` joins a board printed in quarters into one picture before
  layout; the spelling pass no longer pairs words that differ at one end; `layer_forms` puts back the
  text layer's quotes and line-end hyphens; fractions on one line; OUT-style cards are components; a
  divider page repeating the next heading is left out. b83bcbc: the audit flags a missing heading of
  one or two words ("Joke").
- 76375e8 (round 3): Sonnet reads every design once, and each difference from the Haiku majority goes
  to the arbiter with the image; the script drops writing boxes. It made Bottom Line scorer-perfect,
  but the calls nearly tripled ($4.24) and the arbiter introduced new faults by hand.
- 45b230b (not run yet): a text of up to 40 words is disputed whole, `fit_passage` drops words an
  arbiter passage adds from its context, only captions of up to three words keep a box label, and
  fields naming symbols are enums (30 of 79 arbiter calls in round 3 were two models wording an icon
  differently).

The Opus branch is the most correct skill so far (scorer-perfect on both games, faults by hand only),
at 4–9 times the Haiku skill's cost and over the €5 a run cap on Bottom Line's last round. Sociality
and the other games have not been run on it.

## Step 52 – Uno, references for every game, and a kit to optimize unattended (`~/Documents/extraction-optimizer`, 26 November)

Why: the Opus branch is the most correct skill, but it has run on two games, one at a time, by hand.
To try many strategies on many games without someone running each step, the work moves into a kit a
teammate can run for ten generations: games, references for all of them, a grade per run, a harness
and an optimizer skill.

**Uno baseline** (`runs/uno` in `extraction-skill`, cd1d430): a new game, one printable sheet of 60
card faces and a bilingual (English/Spanish) rules leaflet whose text layer is garbled after the
contents list. The all-Haiku skill (`main`, 7eee40b): $0.34 (orchestrator $0.09, reads $0.25), 13.8
min. Rules exact (English half, 1,589 words, recall/precision/order 1.0). Components 106/112 copies,
card facts 171/208: the upside-down corner of three 9s read as 6; two of the four Wild Draw 4 designs
typed as Wild; the rules' second copies added as 48 items with a colour and no symbol instead of count
2 on each design. Grade 88.1 of 100.

**References for all 18 games**, in one format (`references/<game>/components.json` with items,
counts and *facts*, `rules.txt`, a README). New: Catan, Stratego, 7 Wonders Duel, Love Letter, Dixit,
Uno. Converted from their own formats, with checks that the old scorers' verdicts survive:
KansenKeren (profile dots as *rules facts*), Sociality, Bottom Line, Lethal Dungeon. Every reference
was then compared with every earlier run of its game (178 runs, `history/past-runs/`): where runs
disagreed with it, the page decided. That fixed, among others: Sociality 5A's "uitleg" (hidden text in
the PDF, so the long-standing "5A loses uitleg" fault was the reference's), Zeespiegelspel's coins (40,
printed twice), facts that passed on the wrong words (the goose fact on the word "goose" in the title,
EoP's rank A on every card), regexes that failed right values (Etymonopoly's `data owed amount 2`),
and Bottom Line's PATENT seal ("OF FICE", misread by 23 runs). Doubts left for a person:
`references/DOUBTS.md` (29).

**Scorer** (`references/score.py`): facts on the rules text (`rules_facts`); a line-end hyphen
before the export's " / " joined like one before a newline; a sign that starts a number kept ("-1
HEALTH" and "+1 HEALTH" differ; before, both scored right); equally right wordings as a list (a piece
named in the singular or plural). Checked by grading all 178 past runs before and after: every change
was a hyphen join (Sociality and Zeespiegelspel up), a dropped or wrong sign now caught, or a regex
that didn't allow a signed word (fixed).

**Grade** (`scripts/grade.py`): 0–100 per run, 40% rules (F1 of recall and precision, reading order,
rules facts) and 60% components (facts 40%, word recall 20%, exact items 20%, copies 20%, extra copies
counted against), plus cost (the session's `total_cost_usd` and every `cost_usd` file under
`work/`, which matched `summary.py` to the cent on two Opus runs). Best past grade per game:

| Game | Runs | Best | Median | Best skill |
|---|---|---|---|---|
| KansenKeren | 26 | 99.3 | 94.5 | 2c33936 (Opus) |
| Sociality | 22 | 99.4 | 94.6 | aef635d |
| Bottom Line | 26 | 99.95 | 97.9 | 76375e8 (Opus) |
| 7 Wonders Duel | 13 | 100.0 | 98.0 | 789d996 |
| Love Letter | 8 | 99.6 | 97.6 | 3a32449 |
| Dixit | 10 | 100.0 | 98.9 | 389c6bd |
| Stratego | 12 | 99.6 | 93.7 | 5a6c87f |
| Catan | 20 | 93.8 | 76.0 | 5376c33 |
| Lethal Dungeon | 17 | 90.7 | 56.9 | 21a345e |
| Zeespiegelspel | 3 | 85.0 | 82.3 | 41a9c20 |
| Zombie in My Pocket | 3 | 96.4 | 96.2 | df29086 |
| Etymonopoly | 3 | 95.2 | 93.8 | 41a9c20 |
| LINDDUN GO | 2 | 82.6 | 82.6 | 41a9c20 |
| Dobble | 3 | 92.2 | 76.0 | 41a9c20 |
| Goose game | 3 | 100.0 | 82.2 | df29086 |
| Blessuretijd | 3 | 99.7 | 99.2 | df29086 |
| Elevation of Privilege | 3 | 98.8 | 97.8 | df29086 |
| Uno | 1 | 88.1 | 88.1 | 5355aca |

**The optimizer** (`.claude/skills/optimize-extraction/`): an Opus session runs ten generations of
eight runs: KansenKeren and Sociality every time, four games drawn at random (seeded, games run less
often first), and two repeats it chooses. Generation 1 measures 45b230b as it is. At least three of
the first six generations must be architecture bets, not wording; correctness first, then cost under
$5 a run; every run also reviewed by hand by a Sonnet subagent; references and grading read-only to it;
no game-specific instructions in a candidate. Budget about $240 of runs, a hard stop at $350.

**Doubts settled (27 November).** The 29 judgment calls the reference builders left open were
answered by hand (`references/DOUBTS.md`), and the table above is graded after them. The thread
through the answers: rules are judged on meaning. Text that changes nothing about the game (credits,
notes to the printer, picture labels, figure callouts without their figure, a translation) is now
*optional*, marked `{{…}}` in `rules.txt` and counted neither way by the scorer; a line-end hyphen
is never part of a word. Three references got stricter where the answers said a component carries
meaning: Catan's six sea frame pieces are now separate items with their harbours (no past run lists
them), Stratego's board must mention its lakes, and Bottom Line's score form keeps its "D =" and "ß ="
labels. Catan's number-disc dots and red print were dropped (they restate the number). The optimizer
now also decides after each generation whether to push cost (when the champion is correct) or the
system as a whole (when not), and keeps a full paper trail in its folder, its own sessions included.

## Step 53 – ten generations by the optimizer (`~/Documents/extraction-optimizer`, 27–28 November)

Why: step 52's kit, run unattended. A teammate ran it on their own Debian machine, in another agent
harness (omp) instead of Claude Code, from 27 November 12:47 to 28 November 00:41. The folder came
back on 30 November (21 GB, mostly the runs' page images), and its commits are now in the local
`extraction-optimizer` repo. It spent $250.18 of the $350 cap: $235.65 on 80 runs and $14.53 on
smoke tests, plus $19.83 on the Sonnet reviews. Every generation ran 8 runs: KansenKeren and Sociality
(the anchors) every time, plus drawn games and repeats. Because the drawn games differ, a
generation's mean grade can't be compared with another's; the anchors can.

| Gen | Kind | Change | Kept | Mean (8 runs) | Anchors | Anchor cost |
|---|---|---|---|---|---|---|
| 1 | baseline | `opus-45b230b` as it was | – | 95.94, $3.36 | 99.06 | $4.51 |
| 2 | bet | the text layer decides the words; reads only witness them | yes | 93.47, $3.82 | 99.71 | $4.42 |
| 3 | fix | count ledger and `copies` (each printed design N times) | yes | 91.05, $3.33 | 99.77 | $4.43 |
| 4 | bet + fixes | a Sonnet subagent for Rounds 4–5; read pieces printed only as pictures; printed names as enum values | yes, for the fixes | 98.61, $3.51 | 99.61 | $4.53 |
| 5 | cost | no second read where the text layer settles a design | yes | 86.40, $2.48 | 99.55 | $2.88 |
| 6 | bet | a fresh Opus checkpoint of the setup before reading | no: +$1 a run, no gain | 91.25, $3.71 | 99.53 | $3.98 |
| 7 | cost | Opus at medium effort; a pictured form stays rules; kinds named as printed | yes | 99.39, $2.74 | 99.34 | $2.48 |
| 8 | cost | the text layer settles the rules audit instead of Sonnet | no: cut regions got through | 98.04, $2.46 | 99.00 | $1.81 |
| 9 | cost | gen 8 plus a text-layer CUT check and a page-level audit condition | yes | 99.43, $2.21 | 99.36 | $2.20 |
| 10 | fix | line-end hyphens decided by the files' own words (`layer_join`) | yes, final | 96.42, $1.82 | 99.47 | $2.16 |

The champion (`candidates/champion`, gen-10-joins) is Opus at medium effort as orchestrator, with
Haiku readers, Sonnet for the second opinions, the arbiter and the rules audit, and one Sonnet
subagent for Rounds 4–5. Its own runs: KansenKeren 99.20 and 99.77, Sociality 99.47 and 99.42, 7 Wonders
Duel 99.93, Zeespiegelspel 99.37, Dixit 98.68 and Stratego 75.53, at $1.09–2.22 a run. Stratego left
out the piece names; gen 3's run had them (99.59). Most games ran once on the champion, and Catan,
Lethal Dungeon, Dobble, LINDDUN GO and Uno never did.

Faults that remain, from the Sonnet reviews:

- Setup judgment on games without a text layer drops what a sibling run had right, about one run in
  four or five: Stratego's names, Uno's counts, Lethal Dungeon's kinds.
- Board text joined from parts has fragments and missing deck names, though the fields are right.
- Small or turned marks are misread, like Bottom Line's sideways corner digits.
- Etymonopoly's board spaces are listed per tile instead of in ring order.
- Passing mentions in the rules become extra pieces.

The grades are from `grade.py`; "by hand" here means Sonnet reviews, not a person.

What the generations showed:

- The text layer settles words wherever a PDF has one (gen 2).
- Second reads only pay off where readers must judge pictures. Skipping them where the layer settles
  the text cost nothing (gen 5). Skipping them where the Haiku reads agree loses shared Haiku mistakes
  (replayed in gen 9).
- Handing part of the orchestrator's work to a cheaper model saved nothing. Rounds 1–3 are 70–85% of
  its cost (gen 4).
- A second Opus look at the setup agreed with the first, mistakes included (gen 6).
- Lowering Opus to medium effort cut its cost without a fault anyone could find (gen 7).
- A cheaper check needs its own check for what it can't see (gens 8–9).

## Step 54 – reference questions settled, and a full test handed out (`~/Documents/extraction-eval`, 30 November)

**ISSUES.md**, the four questions the optimizer raised, settled by hand:

- Dobble stays 24 separate cards.
- The "octopus" is the Dobble hand mascot, and both "light bulbs" (p3-2, p3-6) are the igloo drawn
  turned and stretched. Dobble stays a test game, although it is far from the client's games.
- References keep the page's text, typos included. Zombie in My Pocket: "zombies. You can", "slip on
  nasty goo.", "something icky…".
- Line-end hyphens follow `layer_join`'s fixed rule, never a model's judgment per word: the hyphen
  stays only when the files print the word hyphenated on one line elsewhere, or when the next part is
  itself hyphenated. Otherwise the word is joined. A model deciding what seems most logical for one
  word adds variance. Whether a joined word should have a hyphen is for a spelling check after
  extraction to raise, and false positives there are fine.

  A check of every game's text layer against the rule changed three references: "securitysensitive"
  (EoP), "assistenttrainer" (Blessuretijd) and "lowervalue" (Love Letter, whose rules fact now accepts
  either form). One known misfire is left: Zeespiegelspel's "housewar-/ming-cadeau", where the rule
  keeps "housewar-ming-cadeau".

Earlier runs regraded:

- Dobble: +2.6 to +3.5 on the gen 5 and 6 runs.
- Elevation of Privilege: +0.3.
- Blessuretijd: +0.1.
- Love Letter: −0.04.

`references/BASELINES.md` is rebuilt.

**Full test of the champion** (`~/Documents/extraction-eval`): all 18 games twice (36 runs, about
$80, plus $9 of Sonnet reviews), so every game has a grade and a spread on one skill. It carries the
games, references and champion, and one script, `scripts/run-all.sh`, which runs everything:

1. a smoke run of the Game of the Goose;
2. every game once, then every game a second time, four runs at a time;
3. a review of each run;
4. `eval/RESULTS.md`.

Started again after a usage limit or crash, it reruns only the runs that were cut off. That was tested
with stub runs. Handed to the teammate; not run yet.

## Step 55 – the champion on all 18 games, twice (`~/Documents/extraction-eval`, 30 November)

Why: step 54's full test, so every game has a grade and a spread on one skill. The teammate ran it
on 30 November from 12:12 to about 15:35, in Claude Code, three runs at a time instead of four
because their machine had only about 9 GB of memory free. The results came back on 1 December. All
36 runs ended `ok`, none with an error, timeout or usage limit. Mean grade 93.95 at $2.10 a run:
$75.65 for the runs and $7.83 for the 36 Sonnet reviews. A run took 5.8–34.9 min and cost
$0.98–5.35. Bottom Line and Etymonopoly, the two biggest games, cost $4.33–5.35. The rest cost
$0.98–3.01.

| Game | Run 1 | Run 2 | Best before | Median before |
|---|---|---|---|---|
| Goose Game | 100.0 | 100.0 | 100.0 | 82.19 |
| Love Letter | 99.77 | 99.86 | 99.55 | 97.52 |
| Blessuretijd | 100.0 | 99.34 | 99.58 | 99.07 |
| KansenKeren | 99.46 | 99.77 | 99.29 | 94.5 |
| Bottom Line | 99.88 | 99.10 | 99.95 | 97.92 |
| Zombie in My Pocket | 100.0 | 98.93 | 96.42 | 96.2 |
| Sociality | 99.42 | 99.31 | 99.39 | 94.58 |
| Elevation of Privilege | 98.74 | 98.87 | 98.45 | 98.22 |
| Dixit | 98.87 | 98.68 | 100.0 | 98.87 |
| Etymonopoly | 99.19 | 98.18 | 95.21 | 93.76 |
| 7 Wonders Duel | 100.0 | 97.15 | 99.95 | 98.04 |
| Catan | 96.66 | 98.87 | 93.81 | 75.95 |
| LINDDUN GO | 98.45 | 93.81 | 82.55 | 82.55 |
| Zeespiegelspel | 99.37 | 87.24 | 84.98 | 82.31 |
| Stratego | 75.53 | 99.59 | 99.59 | 93.67 |
| Uno | 89.52 | 89.52 | 88.11 | 88.11 |
| Dobble | 61.43 | 77.99 | 90.57 | 75.98 |
| Lethal Dungeon | 67.23 | 62.32 | 90.74 | 56.94 |

"Before" is every earlier run graded against the current references (`references/BASELINES.md`).
Some grades equal step 53's champion runs to two decimals, such as Stratego's 75.53 and
Zeespiegelspel's 99.37, but the output files differ: these are new runs.

The low grades, from the Sonnet reviews:

- **Lethal Dungeon (67, 62)**: the rules are right, the components have gaps. Map tiles record only
  how many openings they have, so corner and straight tiles can't be told apart. 47 of 50 room cards
  have no title or text. The backpack's `bottom_boxes` is null, though the page shows 5. Three tiles
  got the title of a card lying on top of them.
- **Dobble (61, 78)**: every symbol set and back text is right, but the run makes 12 cards with a
  front and a back. The reference keeps 24 separate pieces, as settled in step 54, so the grader
  misses half the copies.
- **Uno (89.52 both)**: no value or text faults. The action cards are named only in the kind id, with
  empty `text`, and the grader matches on text. The run reads the 6 and 9 as printed ("6 / 6 / 9"),
  while the reference reads the upside-down bottom corner as the card's number.
- **Stratego run 1 (75.53)**: facts 0.0, because the pieces have no names. This is the same fault as
  step 53's champion run. Run 2 had the names (99.59).
- **Zeespiegelspel run 2 (87.24)**: one real value fault. The coins are counted once (20), though the
  rules say to print the sheet twice (40). It also keeps "housewar-ming-cadeau", the known misfire of
  the hyphen rule.
- **LINDDUN GO run 2 (93.81)**: two cards have no `card_identifier` (D2 and Nc4), and the hotspot backs
  have labels and descriptions out of order.

No review suspected a reference error.

What the test showed:

- On 14 of 18 games the better of the two runs matches or beats the best earlier run. On 11 the mean
  of the two does too. That includes three of the five games the champion never ran on in step 53:
  Catan (best before 93.81), LINDDUN GO (82.55) and Uno (88.11). Dobble and Lethal Dungeon, the
  other two, fall short.
- Run-to-run spread is small on most games: 9 of 18 within one point. The big swings (Stratego 24,
  Dobble 17, Zeespiegelspel 12) are setup judgment, not reading: whether the pieces get names, and
  how the copies are counted.
- Lethal Dungeon is the one game the champion does clearly worse on than an earlier skill (best
  90.74). Its faults are fields never defined, not values misread.

## Step 56 – two experiments with a bigger budget, then a combined version (`~/Documents/extraction-experiments`, 1 December)

Why: step 55 left six weak games, all with faults in setup decisions rather than in reading. These are Lethal
Dungeon, Dobble, Uno, Stratego, Zeespiegelspel and LINDDUN GO. The question was what a 3–4× budget (aim €10 a
run, €15 at most) and Claude Fable 5.2 could fix. KansenKeren and Sociality ran as anchors. The kit ran two
independent lines on the same 8 games, one run each:
- **Line A:** Fable orchestrates all five rounds and first writes an inventory of the pieces, which the script
  holds the output to.
- **Line B:** the champion runs unchanged, then a second Fable reading of every page, a diff and a Fable judge.

A final phase combined what earned its cost and ran the 8 games once more. Each phase was a Fable session in
Claude Code. The teammate ran it on a Debian server on 1 December, typing only "Start line A.", "Start line B."
and "Start the final phase.". All 24 runs ended `ok`, with no repair run and no usage-limit stop. The results came
back on 3 December. I regraded every run with the kit's own grader and got the same scores.

| Game | Champion 1 | Champion 2 | Line A | Line B | Final |
|---|---|---|---|---|---|
| Lethal Dungeon | 67.23 | 62.32 | 95.95 | 89.59 | **99.17** |
| Dobble | 61.43 | 77.99 | 99.91 | 61.43 | **99.91** |
| Uno | 89.52 | 89.52 | 86.35 | 89.52 | **96.29** |
| Stratego | 75.53 | 99.59 | 93.70 | 99.17 | **99.95** |
| Zeespiegelspel | 99.37 | 87.24 | 98.87 | 98.85 | **99.73** |
| LINDDUN GO | 98.45 | 93.81 | 98.60 | 98.25 | **100.0** |
| KansenKeren | 99.46 | 99.77 | 99.77 | 99.62 | **99.77** |
| Sociality | 99.42 | 99.31 | 99.99 | 99.89 | **99.99** |
| **Mean grade** | 86.30 | 88.69 | 96.64 | 92.04 | **99.35** |
| **Mean cost** | $2.00 | $1.81 | $5.42 | $8.12 | **$5.50** |

The three phases cost $205.12 in API-equivalent dollars:

| Phase | Smoke tests | Runs | Reviews |
|---|---|---|---|
| Line A | $16.74 | $43.37 | $1.78 |
| Line B | $16.91 | $64.92 | $1.89 |
| Final | $13.33 | $44.02 | $2.16 |

The sessions' own Fable work is not counted. A final run took 18 min on average and 33 at most. The champion's
runs took 15 min on average.

- **Line A** fixed most setup decisions:
  - Lethal Dungeon went from about 65 to 95.95: tile shape became a field, the room and round cards got their
    texts, and all 218 copies were found.
  - Dobble had 24 of 24 pieces. A rule written after a Round 1 test on Dobble decided this, so it is weak
    evidence.
  - Stratego got all 12 rank names.
  - Zeespiegelspel steadily had 40 coins.
  - The pawn was gone from Sociality.

  It also brought two script faults of its own:
  - Uno's number cards were all titled "number cards", and Fable would not spread "19 cards, 0–9" over the
    designs shown.
  - Stratego's Label Sheet was refused because the contents list gives it no number.

  The inventory held the deciding fact before any layout in all 8 runs. The checks against it rarely fired: the
  gain came from writing the inventory first and from the script building pieces from it. Fable as the
  orchestrator was 83% of the cost.
- **Line B** gained 4.6 points over its own champion pass for $6 a run more. The real gains were Lethal Dungeon
  (66 → 90, room-card texts) and Stratego (75.5 → 99.2, names). The judge changed right output in 4 of 8 runs:
  - it removed a listed piece;
  - it read a file list as pieces;
  - it broke Dobble's structure, for −10.

  Its second reading did read Lethal Dungeon's tile shapes and backpack exactly right, but the judge threw that
  away.
- **The final version** (`f1`) is line A's candidate with six general fixes:
  - a quoted text may run over a page break;
  - no type-name title for pieces known by a value;
  - a contents-list line without a number is one piece;
  - a stated count is spread over the designs shown, with a note;
  - documents and instruction pages are not pieces;
  - no field for hand-drawn marks.

  It also has one part of line B: a whole-page Fable read that only fills picture and mark fields on pages without
  a text layer. That read cost $0.11 a run and changed 2 values in 8 runs, both toward the reference.

  The by-hand reviews found no value fault and no text fault that changes play.
  - Uno's 3.71-point loss is the grader's word order. The reference has "red skip"; the run has the name as title
    and the colour in a field.
  - Lethal Dungeon's 0.83 is an item the reference says can't score above 0.5.
  - Two games outside the 8 also ran as smoke tests: Catan 99.96 for $7.89 and Zombie in My Pocket 99.86 for
    $4.82, both at or above the champion.

What the test showed:

- The champion's weak spots were setup decisions, and writing the inventory first, from all documents, fixed
  them. That doesn't depend on one grade: the transcripts show the fact written down first and the output
  following it. A second reading after the fact, with a judge, fixes less and costs more. It also breaks right
  output, as the review step 47 already found.
- The extra cost is almost all the Fable orchestrator: $4.33 of the final's $5.50. The script's own model calls
  cost about what they did in the champion. Writing the inventory by itself cost $0.94–2.35 with Fable in line A's
  tests.
- One run per game. The champion's spread on these games is up to 24 points, so only the larger gains are firm:
  Lethal Dungeon, and the script fixes on Uno and Stratego. The fixes were made from faults seen on these 8
  games, so the two games outside the 8 are the fairer check.
- On easy games Fable bought nothing. Line A's smoke runs on Love Letter (98.51) and Goose Game (95.37) were
  lower than the champion and cost 3–5× as much.

## Step 57 – the final version's ideas without Fable, on four games (`exp/experiments-final`, 3 December)

Why: step 56's final version scored 99.35, but it needs Fable 5.2, which the user's subscription doesn't have, and
it costs about 2.5× the champion. The question was how much of the gain comes from its structure rather than from
Fable, at about the champion's cost. Branch `exp/experiments-final` in `~/Documents/extraction-skill` (commit
378ebdb, off `main`) takes these parts of the final version:
- the inventory in Round 1 and `inventory.py`;
- `work/doctext`;
- the six fixes;
- the refusal of unknown config keys and the `export()` merge fix;
- the whole-page read, with Opus instead of Fable.

It keeps the champion's models: Opus at medium effort for Rounds 1–3, the Sonnet subagent for Rounds 4–5, and
Haiku readers. The final version's automatic Sonnet readers for picture kinds are left out, because line A
found no gain from them for up to $1.82 a run.

I chose four games where the champion's faults were setup decisions and that are cheap to run: Lethal Dungeon,
Dobble, Uno and Stratego. Each ran once, at the same time, on 3 December. All four runs ended with exit 0. They
were graded with the experiments kit's grader and references. This repo's references lack Lethal Dungeon's
`rules.txt`, so `score.sh` failed on that game.

| Game | Champion (step 55) | Final with Fable (step 56) | This branch | Cost (champion's mean) | Time |
|---|---|---|---|---|---|
| Lethal Dungeon | 67.23, 62.32 | 99.17 | 95.05 | $3.04 ($3.00) | 14.8 min |
| Dobble | 61.43, 77.99 | 99.91 | 95.94 | $1.30 ($1.05) | 7.8 min |
| Uno | 89.52, 89.52 | 96.29 | 96.65 | $2.56 ($1.87) | 18.0 min |
| Stratego | 75.53, 99.59 | 99.95 | 99.52 | $1.65 ($1.19) | 10.7 min |
| **Mean** | 77.89 | 98.83 | **96.79** | **$2.14 ($1.78)** | |

What each run still gets wrong, checked by hand against the reference:

- **Lethal Dungeon** improved the most:
  - tile shape is a field, and the 50 room cards and the round cards have their texts;
  - the tile shapes come out corner 11, T 9, crossroads 7, straight 6, dead end 3, where the reference has
    10/9/8/6/3. The Opus whole-page read ($0.25) moved most of the way there; the final version with Fable got
    the totals exactly;
  - still wrong: no field for the player cards' inventory slots, so the Backpack's 5 is lost;
  - the rules list the shift round cards as "(x2) – 2 Types", and the run made four designs of one card each. The
    reference has two designs of two cards each, each carrying both texts. The rules can be read either way.
- **Dobble** has 24 of 24 pieces, against 12 in both champion runs. Five symbol names are worded differently by
  the Haiku readers. Line A's Sonnet readers got them right for $0.24.
- **Uno** has the names on action and wild cards and all 112 cards. The loss is grader pairing: the "draw 2" word
  order, and blank cards filed under one kind, "card".
- **Stratego** has all 12 rank names. The Label Sheet ended up under `not_pieces`: Opus applied the stickers rule
  ("what becomes part of another listed piece is not a type") to the sheet itself.

What the test showed:

- **Structure versus model.** On these four games the structure without Fable gets most of the gain: 77.89 →
  96.79, against 98.83 with Fable. It costs $0.37 a run more than the champion (+21%), against +$2.89 with Fable.
  The main agent costs $0.03–0.43 more than in the champion's runs, from the inventory. The script's calls go
  from $0.12 less (Lethal Dungeon) to $0.28 more, the whole-page read ($0–0.25) included.
- **Where Fable still did better.** Stratego's Label Sheet, Dobble's symbol names (through Sonnet readers, not
  Fable itself), and the exact tile totals.
- **The noise caveat.** One run per game, and the champion's spread on these games is up to 24 points. The firm
  parts are the ones visible in the output itself, not only in a grade: Dobble's 24 pieces, Stratego's names,
  Lethal Dungeon's card texts and tile field. The other 12 games did not run, so this test doesn't show whether
  anything got worse there.

**The two text-layer anchors, run afterwards (3 December).** KansenKeren and Sociality are where the champion
already scores above 99, so they show whether the inventory round costs anything when nothing needs fixing. One
run each, at the same time, on the same commit:

| Game | Champion (step 55) | Final with Fable (step 56) | This branch | Cost (champion's) | Time |
|---|---|---|---|---|---|
| KansenKeren | 99.46, 99.77 | 99.77 | 99.60 | $2.66 ($2.54, $2.10) | 16.9 min |
| Sociality | 99.42, 99.31 | 99.99 | 99.99 | $2.65 ($2.68, $2.07) | 20.8 min |

- **KansenKeren:** components perfect (78 of 78 copies, all text exact); the one loss is a rules fact, Joke's
  heading with the age.
- **Sociality:** components perfect (53 of 53 copies) and all 9 rules facts. No pawn was invented: the four kinds
  are the board, the playing cards, the joker cards and the social-quality cards.
- **No regression on either,** and Sociality matches the Fable version. The cost is at the top of the
  champion's range: $2.65 against its $2.10–2.68.

**Bottom Line, run afterwards (3 December).** Graded 93.83 for $6.59 (main $2.57, script $4.02), against 99.95
for $6.12 in the Opus branch's run (76375e8), the best of 26 earlier runs (median 97.92). The run hit the
subscription's 5-hour usage limit after 27 minutes, just as the handover subagent started. Rounds 1–3 were done,
so the same session was resumed and started the handover again; the cost is the session's total over both parts.

- **Values 538/538, titles 183/185.**
- **The four credits cards are missing** (copies 295/299). Opus put them under `not_pieces` because of the
  final version's rule that credits printed at the size of the cards are documents. Here they are cards on the
  card sheet, and the reference counts them. The rule needs narrowing: only for a credits page that isn't cut
  like its neighbours.
- **The end-of-game score sheet's text went into a component instead of the rules.** The inventory made the
  score sheet pad a piece cut from the contents picture, and its formulas came out as that item's text. The
  reference has them as rules text under "illustrated below", so 8 of 26 rules facts are lost. That placement
  is fine; what matters is that the formulas are right. The item's reading put the printed "dividion" right, and
  the final-score line reads "Total FCF / (10 × WACC) / D / 3 / + / CASH": the line separator " / " can't be told
  from the fraction bar, and the "+" between the two fractions is lost.
- **Two OUT cards have "OUT / OUT" as text.** The card prints OUT three times. Every reader (two Haiku, one Sonnet)
  took the first OUT as the title and left it out of the text. The 14 copies of the other OUT design came out
  with three, because one Haiku read had all three and the readers split. The two designs are the same card with
  a pixel difference, so the same card got two transcriptions.

**Decision (3 December).** The skill stays at the champion (PR 150). The branch is parked: it helped on the four
games it was built for, but it made Bottom Line worse and costs more. More changes are more likely to break
what already works than to help. The Fable experiments are kept for later.
- Two character cards' corner numbers and one OUT card's text.

## Overview

Bottom Line (reference: 220 cards, 185 titles, 538 values, 2,496 rules words). R/P = rules recall /
precision. Costs in USD; "n/m" = not measured. Time is wall clock from the first prompt to the final
reply that finished the extraction.

| Step | Run | Items | Titles | Values | Rules R/P | Typos fixed | Main agent | Reads | Total | Time |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | Haiku, one agent, no script | 220 | 182 | 444 | 0.89 / 0.96 | n/m | – | – | 0.16 | 13 min |
| 4 | Opus + script (dev run) | 220 | 185 | 538 | 0.929 / 0.818 | n/m | n/m | 0.54 | – | n/a⁵ |
| 5 | test2: Sonnet, old skill | 204¹ | 185 | 538 | 0.996 / 0.819 | 1 | 2.24 | 0.61 | 2.85 | 24 min |
| 8 | test3: Haiku, lean launcher | 220 | 184 | 528 | 0.967 / 0.994 | 1 | 0.066 | 0.57 | 0.64 | 19 min |
| 11 | dsh max (DeepSeek agent + readers) | 220 | 181 | 533 | 0.959 / 0.979 | 3 | ~0.16² | 0.19 | ~0.35² | 38 min⁶ |
| 11 | dsh low | 220 | 182 | 528 | 0.994 / 0.990 | 4 | n/m | 0.19 | n/m | 36 min |
| 13 | dsh, new skill | 200³ | 180 | ~400⁴ | 0.891 / 0.728 | 1 | n/m | 0.22 | n/m | 40 min |
| 14 | preformat: Haiku, PNG cards | 200¹ | 185 | **538** | 0.968 / 0.897 | 0 | 0.098 | 0.56 | **0.66** | 25 min |
| 15 | preformat: DeepSeek agent, Haiku readers | stalled | | | | | | | | stalled⁷ |
| 18 | fast: Haiku, raw PDFs, queue + Tesseract | 220 | **185** | **538** | 0.967 / 0.993 | 1 | 0.21 | 1.08 | 1.29 | 37.6 min |
| 32 | backend job, into the simulation | 220 | 185 | 367 | 0.967 / 0.994 | n/m | n/m | 0.89 | n/m | n/m |
| 34 | check3: after the description fixes | 220 | 185 | **538** | 0.996 / 0.992 | n/m | 0.85 | 1.36 | 2.21 | 53 min |
| 35 | check4: orientation before kinds | 220 | 185 | 474⁸ | 0.994 / 0.992 | n/m | 0.55 | 0.81 | 1.36 | 38.9 min |
| 39 | levelling + fast `group` | 220 | **185** | **538** | 0.997 / 0.991 | n/m | n/m | n/m | 1.24 | 27.4 min |

¹ OUT placeholders (and in step 14 the 4 credit images) skipped on purpose. ² From the user's
estimate of the whole run. ³ Top row of both sheets never cut. ⁴ Scorer says 240/538; most of the gap
is fields it never defined (no silver, no liability amounts); market signs counted by hand. ⁵ Ran
inside the analysis conversation, so there is no separate session to time. ⁶ Includes about 9 min
switching the script to DeepSeek. ⁷ Stopped by the user after 46 min; it never finished. ⁸ Every value
read correctly; RFR and MRP went into one field, which the scorer can't match.

Catan (no reference; compared run against run):

| Run | Result | Main agent | Reads | Total | Time |
|---|---|---|---|---|---|
| Sonnet, old setup | 49 pictured designs, all correct; rules good but one sentence doubled, one heading missed | 1.00 | 0.28 | 1.28 | 14 min |
| Haiku, new skill (incl. redo) | rules 2,484/~2,530 words same as Sonnet and cleaner; components first skipped, then redone | 0.13 | 0.24 | 0.37 | 19 min active (35 min wall) |
| Haiku, fast skill | 47 items, all values shared with Sonnet match; component overview left out of the rules | 0.12 | 0.18 | 0.30 | 14.9 min |

Stratego (fast skill, Haiku): rulebook only, 0 items and 6 components in `not_in_files`; rules 1,627
words, agrees with Tesseract apart from OCR noise. Main $0.04 + reads $0.07 = $0.12, 5.0 min.

Repeated runs (steps 20–45, Haiku; no reference except KansenKeren's and Sociality's, checked
against the printed sheets):

| Step | Game | Runs | Components | Rules | Total per run | Time per run |
|---|---|---|---|---|---|---|
| 20 | Love Letter | 3 | all right; 1 run missed the quick reference card, 1 misread a dot count | same words in all; 2 runs in the wrong panel order | reads $0.05–0.08 | 6–7 min |
| 21 | 7 Wonders Duel | 5 | 2–4 of 12 Decision cards wrong in every run (merged designs); 1 run counted backs | typo kept by 1 of 5 | $0.21–0.43 | 11–14 min |
| 21 | Dixit | 5 | 36 cards in all; 2 runs added 48 cards from an advert; logo from the back as title | identical and correct | $0.11–0.32 | 7–13 min |
| 23 | 7 Wonders Duel, fixed skill | 5 | all Decision cards right in all; 0–5 Leader values wrong | typo kept by 5 of 5 | $0.18–0.28 | 12–14 min |
| 24 | Dixit, fixed skill | 5 | 36 cards in all; no advert cards, no titles from the back | same words; 2 runs left out the advert panel | $0.09–0.10 | 6–8 min |
| 24 | Love Letter, fixed skill | 5 | same 34 items, every value right; 1 dot count wrong | right panel order in all; 4 copied card text into the rules | $0.12–0.22 | 8–11 min |
| 25 | Catan | 5 | same 270 items and sub-type counts in all; 4 from the rules only, 1 also read the pictures | same words; differ in what extra text they include | $0.37–0.57 | 15–20 min |
| 27 | Stratego | 5 | 80 pieces right in all; 2 runs count the labels as items | same words in all | $0.11–0.16 | 5–7 min |
| 29 | Lethal Dungeon, Sonnet escalation | 5 | 0–24 of 36 tiles typed; Backpack wrong in 2 | same as the .docx in all | $0.80–1.37 | 15–18 min |
| 30 | Lethal Dungeon, Sonnet survey | 5 | 0–32 of 36 tiles typed | | $0.59–0.77 | |
| 30 | Lethal Dungeon, Haiku survey | 5 | 0–33 of 36 tiles typed; Backpack wrong in all | | $0.45–0.59 | |
| 37 | KansenKeren | 5 | 49/49 cards in all; dots in 1 run; board names 23/23 in 1 run | recall 0.88–1.00 | $1.05–1.50 | 18–31 min |
| 38 | KansenKeren, trim + dots fixed | 2 | 49/49 cards; dots 32/36 and 36/36; board left out | recall 1.000 | $0.68–0.84 | 15–16 min |
| 40 | Sociality | 5 | 53 pieces in all; story text in 2 runs; quality card backs in none; board labels 20/20 in 2 | recall 0.989–1.000 | $0.55–1.34 | 31–42 min |
| 41 | Sociality, own backs + tiles | 3 | 53 pieces; story card facts 42/42, quality card backs 10/10 and board 20/20 in all | recall 0.993–1.000 | $0.88–1.74 | 18.8 min (1 run)² |
| 42 | KansenKeren, step 41 skill | 3 | 49/49 cards; dots 36/36 in all; board names 23/23 in 1 run | recall 0.88–1.00 | $0.57–0.72 | 13–18 min |
| 42 | Catan, step 41 skill | 3 | 270 items in 2 runs, 274 in 1 (player aid sides); words cut by a region edge in 2 | recall 0.987 against check3 | $0.24–0.53 | 8.5–13.7 min |
| 42 | Stratego, step 41 skill | 3 | 80 pieces right in all; 2 runs count the labels as items | recall 0.998–0.999 against check3 | $0.11–0.18 | 5–7 min |
| 43 | Catan, held out | 3 | 270 items with the same sub-type counts in all | 1 run with words cut by a region edge | $0.28–0.34 | 9.7–10.4 min |
| 43 | 7 Wonders Duel solo, held out | 3 | all 12 Decision cards right in all; 1–3 Leader values wrong | 2 runs with words cut by a region edge | $0.12–0.17 | 6–10 min |
| 43 | Bottom Line, held out | 3 | every title right; values 538/538 in 2 runs, 1 wrong in 1 | 1 run with a heading read twice at a region edge | $0.55–0.67 | 21–23 min |
| 44 | Catan, two stages | 3 | 270 items with the same sub-type counts in all; expansion advert left out | recall 0.978–0.982 against check3 | $0.20–0.25 | 10–11 min |
| 44 | Bottom Line, two stages | 3 | every title right; 60 values lost in 1 run, 20 cards left out in 1, 18 values wrong in 1 | recall 0.970–0.996 | $0.68–0.86 | 26–29 min |
| 44 | KansenKeren, three stages | 3 | 2 runs stuck on the board; 1 run: 48/49 cards, dots 36/36, board left out | recall 1.000 (1 run) | $0.65 (1 run) | 9–19 min |
| 44 | Sociality, four stages | 3 | quality cards 10/10 and board 20/20 in all; story card facts 40–41/42 | recall 0.993, precision 0.944–0.952 (board's rules box twice) | $0.54–0.80 | 22–39 min |
| 45 | Bottom Line, four stages (staging4) | 3 | every title right; values 538/538 in 2 runs; 20 cards left out in 1; a guessed grid doubled the reads in 2 | precision 0.90 in all (score-sheet form twice) | $0.79–1.52 | 37–41 min |
| 45 | Bottom Line, four stages (staging5) | 3 | every title right, 220/220 matched; values 538/538 in 1 run, 7 and 9 asset colours lost in 2 | recall / precision 0.993–0.996 / 0.991–0.994 in 2 runs; 1 run took the small copy of the form | $0.62–0.77 | 26–30 min |
| 48 | Eight new games, text layer | 1 each | see step 48: facts full on 3 games, Etymonopoly 218/320, LINDDUN GO 66/106 | precision 0.23–1.00 (component text in the rules on 3) | $0.04–2.19 | – |
| 49 | Sociality, cost branch round 2 | 3 | 41/42 story cards exact, everything else full | recall 1.000, precision 0.98–0.99 | $0.67–0.89 | – |
| 49 | KansenKeren, cost branch round 2 | 3 | dots 36/36; board 23/23 in 1 run, 6/23 in 1, no results in 1 | – | $0.61–0.76 | – |
| 50 | KansenKeren, board branch | 3 | board 23/23 in all, dots 36/36, cards 42–47/49 exact | recall 0.88–1.00 | $0.61–0.75 | – |
| 51 | KansenKeren, Opus orchestrator | 2 | every scorer count full; by hand board fragments, deck names, a heading missing | recall 1.0, precision 0.981–1.0 | $3.09–3.96 | 19–28 min |
| 51 | Bottom Line, Opus orchestrator | 3 | 220/220, titles 185/185, values 538/538 in all; by hand doubled words and wrong character texts | 0.995–1.0 / 0.994–1.0 | $3.25–6.12 | 28–30 min |
| 53 | KansenKeren, gens 7–10 (Opus medium) | 7 | grade 97.53–99.77 (mean 99.21); board fragments and deck names by hand | – | $1.95–3.15 | 21–29 min |
| 53 | Sociality, gens 7–10 (Opus medium) | 7 | grade 98.85–99.77 (mean 99.41); board text by hand | – | $1.63–2.54 | 24–40 min |
| 55 | All 18 games, champion | 36 | grade 61.43–100 (mean 93.95); Lethal Dungeon, Dobble, Uno and one Stratego run below 90 | – | $0.98–5.35 | 5.8–34.9 min |
| 56 | 8 games, line A (Fable + inventory) | 8 | grade 86.35–99.99 (mean 96.64); Uno and Stratego lost to two script faults | – | $2.63–7.75 | 11–31 min |
| 56 | 8 games, line B (champion + Fable second reading and judge) | 8 | grade 61.43–99.89 (mean 92.04); the judge broke right output in 4 runs | – | $3.31–15.82 | 12–59 min |
| 56 | 8 games, final (line A + fixes + whole-page read) | 8 | grade 96.29–100 (mean 99.35); no value or text fault by hand | – | $2.46–8.84 | 7–33 min |
| 57 | Lethal Dungeon, Dobble, Uno, Stratego: final's structure with Opus | 4 | grade 95.05–99.52 (mean 96.79; champion 77.89 on these) | – | $1.30–3.04 | 7.8–18.0 min |
| 57 | KansenKeren, Sociality: same branch, the two anchors | 2 | grade 99.60, 99.99 (champion 99.31–99.77); no regression | – | $2.65–2.66 | 16.9–20.8 min |
| 57 | Bottom Line: same branch (resumed after a usage limit) | 1 | grade 93.83 (best earlier 99.95, median 97.92); credits cards dropped, score sheet text in a component | – | $6.59 | 27.1 min + resume |

² The other two runs were paused for the usage limit.

**Current skill: branch `main` of `~/Documents/extraction-skill` (fast skill + steps 19 and 22).**
It is the fast skill with the `rules_items` change and the fixes from the repeated runs, and is what
new games start from (`scripts/run-tests.sh <game>`; until 18 November `skill-master/run.sh`, and
`batch.sh` for several runs at once). Since step 26 the InnerGames repo's copy on
`feature/extraction-to-simulation` follows it, with the export (step 31), the 29 October fixes
(steps 33–36) and the trim and dots fixes (08700db, 4816cec). The levelling of step 39 and the
fixes of step 41 (own backs, tiles, pypdfium2) followed on 16 November (3d39aae, afd35ec; tag
`step-41`). The cut check of step 43 is on `main` since 17 November (tag `step-43`: `preview` prints
CUT, `assemble` refuses, `edges_ok` accepts an edge), not yet in the InnerGames repo. The stage
versions of steps 44–45 and staging6 are on branch `stages`, staging7 (the stages plus three Haiku
reviewers, step 46) on branch `review`; neither is merged into `main`. Since 23 November `main` also
has the text-layer, cost and board work of steps 48–50 (tip 7eee40b, the last all-Haiku skill), and
branch `opus` (step 51) the Opus orchestrator, the most correct version (tip 45b230b, not yet run).
From 26 November the optimization goes on in `~/Documents/extraction-optimizer` (step 52), which
has references and a 0–100 grade for all 18 games. After its ten generations (step 53) the current
skill is that kit's `candidates/champion` (gen-10-joins), tested on all 18 games in
`~/Documents/extraction-eval` (steps 54–55). Step 56's final version (`final/candidates/f1` in
`~/Documents/extraction-experiments`) scored 99.35 on the 8 weakest games, but it needs Fable 5.2 as the
orchestrator at about 2.5× the champion's cost, so it is not the current skill. Its structure without Fable
(step 57, branch `exp/experiments-final` of `~/Documents/extraction-skill`) scored 96.79 on four of those
games at $2.14 a run, against the champion's 77.89 at $1.78; it has not been run on the other games yet. The
paragraph below is about the fast skill as tested on Bottom Line.

**Best-performing skill: the fast skill (step 17), used in step 18.** It is the only skill that got
every title and value right from the raw PDFs (538/538, 185/185), its rules scores match the best
earlier ones (0.967 / 0.993), it takes both PDFs and per-item image files, and it was the fastest and
cheapest on Catan and Stratego. Known weakness: cards that sit sideways on the sheets make it slow
(the orientation fix in step 18 isn't made yet). It is tag
`step-17` in `~/Documents/extraction-skill`, with its launcher `scripts/run.sh`.

Main conclusions:

- Values: solved by the script (crop → group → independent one-item reads → majority → checks).
  Remaining value errors come from errors every reader shares (sideways cards, a weaker reader
  undercounting); fixes are script checks, not more voting.
- Cost: lean launcher + rounds took the main agent from $2.24 (Sonnet) to $0.07–0.10 (Haiku). Reads
  (~$0.55) were then ~85% of the cost. That no longer holds: with the skill grown and `orient`
  added, check4 had the main agent at $0.55 of $1.36 (reads ~60%), and the KansenKeren reruns had
  reads at about $0.33 of $0.68–0.84. The main agent is now the biggest single cost.
- Agent judgment (layout, fields, regions, overrides) varies a lot between runs and models; DeepSeek
  failed it twice. Checks the agent can't wave through are the way to make this reliable.
- Rules text: the remaining issues are judgment calls (what counts as credits, pictured forms).
- Pre-cut item images from the designer remove the hardest judgment step; Haiku got every value right
  for $0.66.
- The fast skill got every title and value right from the raw PDFs too, but took 37.6 min and
  $1.29 because of sideways cards (two rotation passes, 796 reads). On Catan and Stratego it was
  fast (14.9 and 5.0 min) and cheap ($0.30, $0.12).
- Tesseract is a free, independent second reader for prose: it confirmed 30 of 76 rules regions
  after one AI read without costing a typo. It fails on forms and text between pictures.
- Repeated runs agree far more than they disagree: the rules came out word-for-word the same across
  runs of every game. Where they disagreed, it mostly pointed at a flaw in the script or skill (greyscale
  grouping, no rotation for rules regions, back logos read as titles) rather than at Haiku. With those
  fixed, five 7 Wonders Duel runs got every Decision card and the rules typo right.
- What still varies is the agent's own judgment: which fields it defines and how it describes them,
  what counts as a component (an advert's contents, a quick reference card), and reading order.
  Guidance in the skill moved most of these: after it, Love Letter's five runs had identical items and
  reading order, and Dixit's had no advert cards or stray titles. Each new sentence can also be
  over-applied (the advert panel left out of the rules), so every wording change needs a rerun.
- With `rules_items`, a rulebook-only game now comes out with physical counts: five Catan runs all
  produced the same 270 items and sub-type counts.
- A stronger reader doesn't fix a field the main agent never defined (steps 28–30): escalating to
  Sonnet cost more and typed fewer tiles than a cheap survey, and with the survey the main agents
  still dropped the field because of one word ("printed") in the skill.
- Does the main agent follow the skill (steps 32–35)? Partly. Rules in SKILL.md were there but not in
  front of it when they applied; it still described sideways cards first after b92226f. Checks and
  messages that arrive with the problem worked (DESCRIPTION, `--force` refusing empty designs), and
  moving the order into the script (`orient` before kinds) fixed what instructions couldn't:
  check4 wrote every description for upright cards.
- Where it goes wrong is mostly in ordering judgment steps, not in reading: in check3, 465 of 798
  reads ($0.87 of $1.30) were thrown away because kinds were written before the cards were turned.
- The latest Bottom Line run (step 39) got every title and value right for $1.24 in 27.4 min, still
  over the €1 target.
- Cards with text on both sides were the gap in step 40: the readers ignored the back by design, so
  whatever the agent called the back was lost, and on Sociality that was the story text in 3 of 5
  runs. Reading a back that belongs to one design alone (step 41) closed it: three runs had every
  story card's facts, every quality card back and every board label.
- A word-for-word score mixes up lost content with layout and corrected spelling (step 41): 17/42
  "exact" was 42/42 by what the game needs. Scoring the facts a game runs on separately from the text
  is what tells the two apart; whether the rest of the text means the same is still a judgment.
- Voting only catches errors the readers don't share. A rules region drawn through the text (step 42)
  gives every reader, Tesseract and every proofreader the same cut words, so they agree on them. That
  kind of error has to be caught where the region is drawn, against the page. A check on the page
  picture (step 43) caught every such cut on nine runs it wasn't tuned on, for about $0.015 per run
  in false alarms.
- The main agent's cost is the images it keeps (step 44): a stage agent that opens the page previews,
  writes what it saw to a file and stops, followed by fresh agents that start from that file, cut
  Sociality's agent cost to a fifth at nearly the same quality. A split that keeps the images in a
  long-running stage saves little or nothing, and every rule has to sit in the stage that decides.
  On Bottom Line, with six page previews, the four stages cost about what the single agent does
  (step 45): the saving needs many pages, and after one round of fixes the quality was close to the
  baseline.
