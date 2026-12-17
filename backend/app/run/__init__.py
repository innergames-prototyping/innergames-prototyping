"""The run: one folder per run, its phases, checkpoints and events, and the HTTP API of a run.

A run does the extraction (`extraction/`) and the analysis (`analysis/`) in a fixed order (ADR
0011). `runs.py` starts, continues and cancels runs; the paths of a run folder are in
`app/workspace.py`.
"""
