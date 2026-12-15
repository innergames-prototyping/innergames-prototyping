# 0015. One module starts every Claude session

**Status:** accepted (2026-12-07)

## Context

The backend starts three kinds of Claude calls through the Agent SDK (ADR 0013): the extraction session, the reader call that proposes the game model, and the analysis session. The supervisor of #148 will be a fourth. Each module built its own SDK options and read the message stream in its own way:

| Module | Options | Message stream |
| --- | --- | --- |
| `extraction/skill.py` | `isolated_options`, then 8 fields replaced | keeps the cost of a failed session; unknown cost stays unknown |
| `extraction/reader.py` | `isolated_options` as is | 3 tries, a timeout and a wait on rate limits; unknown cost counted as 0 |
| `analysis/session.py` | `isolated_options`, then fields replaced and the guard added (PR #157) | an error result raises `AnalysisError`; unknown cost counted as 0 |

So every fix to session setup had to land in more than one place: the guard and the isolated options of the analysis session (#156, PR #157), the inherited environment that removed the handover subagent (#167, #169). Most changes to `skill.py` were session setup. The tests replaced the SDK by monkeypatching `query` in each module.

PR #157 moved the guard to the shared modules as `guard.py`. The reader is still in `extraction/`. Under ADR 0011 a shared module imports only other shared modules, so a `claude.py` that starts reader calls cannot use the reader where it is now.

This decision comes from the architecture review (#162) and its grilling of #176.

## Decision

`backend/app/claude.py` starts every session and reader call, by its kind. The caller says which kind it wants and gives only what differs per call: the prompt, the system prompt, the folder, the model, the session to resume and the answer schema. The module owns the rest:

- the isolation from the developer's own Claude Code setup and environment;
- the tools, permission mode, budget and environment of each kind;
- the guard, for every kind with file tools;
- reading the message stream, the final result, the cost and the reason for an error;
- trying a reader call again.

`claude.py` stays one module. It uses `guard.py`, which sits next to it in the shared modules. `reader.py`, also in the shared modules, uses `claude.py`, and `claude.py` does not import it.

Only reader calls are tried again (3 tries, 600 s per try, and a rate limit waits from 30 s up to 480 s without using up a try). A long session costs $7 to $9 and writes in the run's folder, so the module never starts it again; whether to retry is the supervisor's decision (ADR 0008). A session that ends with an error result returns its outcome. Only a call that gives no usable result raises `SessionError`: a crash, a timeout, a reader call that used up its tries, or a reader answer of the wrong type (not a JSON object, or not text). An unknown cost stays unknown, and so does a sum with one unknown part, such as a reader call with a try that gave no result. There is one exception until a later PR: a reader try or result without a cost counts as 0. A resumed session reports its running total, so the cost of the analysis session is its latest reported total and not a sum of rounds. It keeps the larger total when a round reports less, and it is unknown when the latest round reports none.

The reader moves from `extraction/` to the shared modules as `reader.py`. This changes the parts of ADR 0011.

Tests replace the SDK at the module's own seam with a recorded or hand-built message stream, not by monkeypatching `query`. This changes the seam that ADR 0012 and the [Testing Strategy](../project/TestingStrategy.md) name for an Agent SDK session. One real stream per kind is recorded once, in `backend/tests/recorded/sessions/`, with a setting that is off by default.

`extract.py` of the extraction skill runs in the skill's own folder and cannot import `claude.py`. It keeps its own options, and a test checks that they match.

## Options

| Option | For | Against |
| --- | --- | --- |
| One module with a fixed set of kinds (chosen) | A session fix lands once. One fake for every test. The supervisor reuses it. | The module knows the setup of every kind. |
| Callers pass options, the module adds isolation (as before) | Each phase keeps its own setup. | The same fixes in several places; the setups drifted apart. |
| Keep the reader in `extraction/`, and let `claude.py` only build its options | No change to ADR 0011. | The reader keeps its own retry, cost and error rules, so they drift from the other kinds again. |
| Retry sessions in the module too | A crash costs less work. | A second try of a $7 session without anyone deciding; the run folder is half written. |

## Consequences

- The code does not follow this decision yet. `skill.py`, `reader.py` and `analysis/session.py` build their own options and import `query` until #176 is built.
- The shared modules now also hold `reader.py` (`Reader`, `ClaudeReader`, `RecordedReader`), next to `guard.py` (PR #157). `extraction/` keeps the skill session's prompt and folder setup, and the game model proposal.
- `ReaderError` goes; `run/` catches `SessionError`, also for a reader answer of the wrong type.
- `analysis_cost_usd` in `run.json` can be `null`: when the latest round (repair round, resume) reports no cost.
- `cost_usd` in `work/proposal.json` can be `null`. A later PR makes this possible; until then the reader cost stays a number, and a reader try or result without a cost counts as 0 (#176).
- The module is built in #176. PR #157 and PR #170, which it waited for, are merged.

## Sources

- Issue #162 (architecture review) and #176 (one Claude session module).
- Issues #156, #167 and PR #169.

The short version for agents is [`context/decisions/0015-one-claude-session-module.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0015-one-claude-session-module.md).
