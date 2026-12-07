# 0015. One module starts every Claude session

Status: accepted (2026-12-07)

## Decision

`backend/app/claude.py` starts every session and reader call of the backend, by its kind: extraction session, analysis session, reader call, and later the supervisor (#148). The guard and the reader become part of it, so they move from `extraction/` to the shared modules. This changes the parts of ADR 0011.

## Why

- Three modules each built the SDK options and read the message stream with their own cost, error and retry rules, so every session fix (#156, #167, #169) had to land in more than one place.
- `analysis/` needs the guard (#156), and under ADR 0011 it may import only the shared modules.

## Rules

- Start every session and reader call through `claude.py`. Do not import `query` or build `ClaudeAgentOptions` anywhere else in `backend/app/`.
- The module owns each kind's tools, permission mode, guard, budget and environment. The caller gives only what differs per call: the prompt, the system prompt, the folder, the session to resume and the answer schema.
- Every kind with file tools gets the guard on its folder.
- Only reader calls are tried again: 3 tries, 600 s per try, and a rate limit (429) waits 30 s, doubling up to 480 s, without using up a try. A session is never tried again by the module; that is a supervisor decision (ADR 0008).
- A session that ends with an error result returns its outcome with the reason, the cost and the reply. `SessionError` is raised only when no result comes: a crash, a timeout, or a reader call that used up its tries.
- An unknown cost stays unknown (`None`); never count it as 0.
- Session events have one fixed set of kinds: a tool call with a short description, and text.
- Tests replace the SDK at the module's own seam with a recorded or hand-built message stream. Do not monkeypatch `query`. Record one real stream per kind in `backend/tests/recorded/` with the recording setting in `settings.py`, which is off by default.
- `.claude/skills/extract-game-components/extract.py` runs in the skill's folder and cannot import `claude.py`. It keeps its own options, checked by the parity test.

## Consequences

- The shared modules of ADR 0011 now also hold `guard.py` and the reader (`Reader`, `ClaudeReader`, `RecordedReader`). `extraction/` keeps the skill session's prompt and folder setup, and the game model proposal.
- `ReaderError` goes; `run/` catches `SessionError`.
- `analysis_cost_usd` in `run.json` can be `null`.
- Built in #176, after PR #157 and PR #170.
