# 0015. One module starts every Claude session

Status: accepted (2026-12-07)

## Decision

`backend/app/claude.py` starts every session and reader call of the backend, by its kind: extraction session, analysis session, reader call, and later the supervisor (#148). `claude.py` stays one module. It uses `guard.py`, which PR #157 already moved to the shared modules. `reader.py`, the reader moved from `extraction/` to the shared modules, uses `claude.py`; `claude.py` does not import it. This changes the parts of ADR 0011.

## Why

- Three modules each built the SDK options and read the message stream with their own cost, error and retry rules, so every session fix (#156, #167, #169) had to land in more than one place.
- `claude.py` starts the reader calls, and under ADR 0011 a shared module imports only other shared modules. So the reader cannot stay in `extraction/`.

## Rules

- Start every session and reader call through `claude.py`. Do not import `query` or build `ClaudeAgentOptions` anywhere else in `backend/app/`.
- The module owns each kind's tools, permission mode, guard, budget and environment. The caller gives only what differs per call: the prompt, the system prompt, the folder, the model, the session to resume and the answer schema.
- Every kind with file tools gets the guard on its folder.
- Only reader calls are tried again: 3 tries, 600 s per try, and a rate limit (429) waits 30 s, doubling up to 480 s, without using up a try. A session is never tried again by the module; that is a supervisor decision (ADR 0008).
- A session that ends with an error result returns its outcome with the reason, the cost and the reply. `SessionError` is raised only when no usable result comes: a crash, a timeout, a reader call that used up its tries, or a reader answer of the wrong type (not a JSON object, or not text).
- An unknown cost stays unknown (`None`); never count it as 0. A sum with one unknown part is unknown, also a reader try without a result. One exception until a later PR: a reader try or result without a cost counts as 0. A resumed session reports its running total, so the cost of the analysis session is its latest reported total, not a sum of rounds; it keeps the larger total when a round reports less, and is unknown when the latest round reports none.
- Session events have one fixed set of kinds: a tool call with a short description, and text.
- Tests replace the SDK at the module's own seam with a recorded or hand-built message stream. Do not monkeypatch `query`. Record one real stream per kind in `backend/tests/recorded/sessions/` with the recording setting in `settings.py`, which is off by default. This replaces the `query` seam of ADR 0012.
- `.claude/skills/extract-game-components/extract.py` runs in the skill's folder and cannot import `claude.py`. It keeps its own options, checked by the parity test.

## Consequences

- The code does not follow these rules yet. `skill.py`, `reader.py` and `analysis/session.py` build their own options and import `query` until #176 is built.
- The shared modules of ADR 0011 now also hold `reader.py` (`Reader`, `ClaudeReader`, `RecordedReader`). `guard.py` is there already (PR #157). `extraction/` keeps the skill session's prompt and folder setup, and the game model proposal.
- `ReaderError` goes; `run/` catches `SessionError`, also for a reader answer of the wrong type.
- `analysis_cost_usd` in `run.json` can be `null`: when the latest round (repair round, resume) reports no cost.
- `cost_usd` in `work/proposal.json` can be `null`. A later PR makes this possible; until then the reader cost stays a number, and a reader try or result without a cost counts as 0 (#176).
- Built in #176.
