# Extraction: inventory of the pieces before reading

Story: #142

Status: ready

## Spec

- Behaviour: before anything is cut out or read, the extraction makes a list of what the game has, from the
  files' own words and pictures: every sort of piece, how many, and the facts the files give about it. The
  rest of the extraction is held to that list, so a piece or a fact the files name can't silently go
  missing from the results. Where a sheet without a text layer (a photo, a scan) has pieces whose
  pictures matter, the strongest model reads them once more with the whole page in view.
- Out of scope: lowering the cost of the extraction (#124), and where a card-sized "about" text goes
  (the components or also the rules text): it is in the results either way.

Success criteria:

- [x] On the skill's 14 test games, one run each, the mean score is at least that of the current skill:
  99.06 against 97.42 / 97.66 on the 13 games both ran, and Ontwikkeltijd 100.
- [x] A run costs at most about a quarter more than with the current skill: $2.60 against
  $2.15 / $2.04 a run on those 13 games.
- [x] A card cut from a card sheet like its neighbours stays a piece when it prints credits or a summary,
  and a sticker sheet the contents list names stays a piece (Bottom Line, Stratego).
- [x] A page printed in the design of the deck's cards stays a card where the PDF prints one card a page
  (LINDDUN GO: 40/40 copies in two backend runs, where an earlier one had 33/40).
- [x] The results keep their format: `components.schema.json` and `export.schema.json` don't change.

## Plan

- Stack and architecture: `.claude/skills/extract-game-components/` only: `SKILL.md` (a new Round 1,
  "Survey and inventory", and the inventory format), `extract.py` (an `inventory` command, the
  documents' text per page, two title fixes and the whole-page read) and the new
  `inventory.py`, which `extract.py` imports and which makes no model calls. Docs: Pipeline Flow,
  How It Works, the backend README and ADR 0009.
- Constraints: the copy of the skill is the tested one, except for the code of its reader calls, which
  goes through the Agent SDK as since #150, and the fixes from the review of #152 (task 5). Claude sees the same prompts and can run the same commands
  as in the test runs.
- Decisions: [0013](../../decisions/0013-claude-agent-sdk.md) (every model call, the new whole-page read
  too, goes through `ask()` and the Agent SDK) and [0009](../../decisions/0009-model-per-call-kind.md)
  (the skill picks the models of its own calls; the whole-page read uses Opus).

## Tasks

1. [x] Task: bring in the tested inventory skill, with `ask()` through the Agent SDK taking the effort
   the whole-page read asks for.
   Check: `extract.py` differs from the tested one only in the code of its reader calls and the
   nix-shell line; `test_a_call_runs_at_the_effort_it_asks_for` and the full backend suite pass.
2. [x] Task: keep credits cards cut from a card sheet and listed sticker sheets as pieces.
   Check: the Bottom Line (299/299 copies, both credits card designs) and Stratego (Label Sheet a piece)
   test runs.
3. [x] Task: describe the inventory and the whole-page read's model in the docs and ADR 0009.
   Check: the docs site builds.
4. [x] Task: keep pages in the design of the deck's cards as cards when the PDF prints one card a page.
   Check: two LINDDUN GO runs through `python -m app.extraction run` keep the 7 threat-type cards.
5. [x] Task: fix what the review of #152 found: flag a quote or document whose file wasn't rendered,
   refuse waivers for quote and file lines, note open INVENTORY lines in `extraction_notes`, keep the
   item readers' value where the whole-page read is unsure, and warn when it misnumbers the pieces.
   Check: `backend/tests/test_extract_inventory.py` passes, and its tests of these fixes fail on the
   skill before them.

## Done

The story is done when:

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [ ] Status at the top is `done`.
