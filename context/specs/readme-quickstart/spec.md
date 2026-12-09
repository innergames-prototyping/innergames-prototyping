# README quickstart

Story: #86 (task #87)

Status: draft

## Spec

- Behaviour: a new student opens the README and gets from a fresh clone to a first analysis: the
  tools to install, the install, the API key set once, the server, one run, where the report is,
  and how to run the tests.
- Out of scope: the frontend (it has its own README when it lands), pinning dependencies (#90).

Success criteria:

- [x] The README names every tool a run needs, including Nix for `extract.py`, and says how
  Windows users run it.
- [x] The commands work on a fresh clone of `staging`.

## Tasks

1. [x] Task: write the quickstart in `README.md`.
   Check: a fresh clone of `staging`: `uv sync`, the server starts and `GET /api/v1/runs` answers.

## Done

- [x] Every task and its check passes.
- [ ] Status at the top is `done`.
