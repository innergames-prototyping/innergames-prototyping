# Recorded runs

`lethal-dungeon/` is the run folder the result endpoint tests read (`test_run_results.py`). The test adds `run.json`.

- `results/components.json` is `games/LethalDungeon/01_components.json` in the skill's export format: identical items merged into one entry with a `count`. `results/rules.md` is `games/LethalDungeon/01_rules.txt`.
- `analysis/out/` comes from the kit's synthetic run: `python analysis-pipeline/tests/make_fake_run.py <dir> extraction competitive` (needs numpy). Its numbers and its D10 and D11 text are placeholders, not a real analysis.

Replace `analysis/out/` with the output of a real Lethal Dungeon run once one is recorded.
