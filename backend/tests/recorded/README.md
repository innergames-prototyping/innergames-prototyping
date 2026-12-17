# Recorded runs

`lethal-dungeon/` is the run folder the result endpoint tests read (`test_run_results.py`). The test adds `run.json`.

`check_failed.json` is the `check.json` the kit's validator wrote for a real Goose Game run on 7 December, with its `folder` cut to `analysis/out`: M7 and H7 FAIL, M8 WARN, the rest PASS. The repair round tests read it (`test_repair_rounds.py`).

- `results/components.json` is the Lethal Dungeon components file (`01_components.json`) in the skill's export format: identical items merged into one entry with a `count`. The game files are no longer in the repository (#160); the original is in the git history before #161.
- `analysis/out/` comes from the kit's synthetic run: `python analysis-pipeline/tests/make_fake_run.py <dir> extraction competitive` (needs numpy). Its numbers are placeholders, not a real analysis.

Replace `analysis/out/` with the output of a real Lethal Dungeon run once one is recorded.
