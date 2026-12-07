# 0015. One module starts every Claude session

**Status:** accepted (2026-12-07)

## Context

The backend starts three kinds of Claude calls through the Agent SDK (ADR 0013): the extraction session, the reader call that proposes the game model, and the analysis session. The supervisor of #148 will be a fourth. Each module built its own SDK options and read the message stream in its own way:

| Module | Options | Message stream |
| --- | --- | --- |
| `extraction/skill.py` | `isolated_options`, then 8 fields replaced | keeps the cost of a failed session; unknown cost stays unknown |
| `extraction/reader.py` | `isolated_options` as is | 3 tries, a timeout and a wait on rate limits; unknown cost counted as 0 |
| `analysis/session.py` | built by hand | no guard, no handling of a failed result; unknown cost counted as 0 |

So every fix to session setup had to land in more than one place: the analysis session without the guard (#156), the inherited environment that removed the handover subagent (#167, #169). Most changes to `skill.py` were session setup. The tests replaced the SDK by monkeypatching `query` in each module.

ADR 0011 puts the guard and the reader in `extraction/`, and lets `analysis/` import only the shared modules. The analysis session needs the guard too, so the guard cannot stay in `extraction/`.

This decision comes from the architecture review (#162) and its grilling of #176.

## Decision

`backend/app/claude.py` starts every session and reader call, by its kind. The caller says which kind it wants and gives only what differs per call: the prompt, the system prompt, the folder, the session to resume and the answer schema. The module owns the rest:

- the isolation from the developer's own Claude Code setup and environment;
- the tools, permission mode, budget and environment of each kind;
- the guard, for every kind with file tools;
- reading the message stream, the final result, the cost and the reason for an error;
- trying a reader call again.

Only reader calls are tried again (3 tries, 600 s per try, and a rate limit waits from 30 s up to 480 s without using up a try). A long session costs $7 to $9 and writes in the run's folder, so the module never starts it again; whether to retry is the supervisor's decision (ADR 0008). A session that ends with an error result returns its outcome. Only a call that gives no result raises `SessionError`. An unknown cost stays unknown.

The guard and the reader move from `extraction/` to the shared modules. This changes the parts of ADR 0011.

Tests replace the SDK at the module's own seam with a recorded or hand-built message stream (ADR 0012). One real stream per kind is recorded once, with a setting that is off by default.

`extract.py` of the extraction skill runs in the skill's own folder and cannot import `claude.py`. It keeps its own options, and a test checks that they match.

## Options

| Option | For | Against |
| --- | --- | --- |
| One module with a fixed set of kinds (chosen) | A session fix lands once. One fake for every test. The supervisor reuses it. | The module knows the setup of every kind. |
| Callers pass options, the module adds isolation (as before) | Each phase keeps its own setup. | The same fixes in several places; the setups drifted apart. |
| Keep the guard and reader in `extraction/`, copy the guard to `analysis/` | No change to ADR 0011. | Two guards to keep in step. |
| Retry sessions in the module too | A crash costs less work. | A second try of a $7 session without anyone deciding; the run folder is half written. |

## Consequences

- The shared modules now also hold `guard.py` and the reader (`Reader`, `ClaudeReader`, `RecordedReader`). `extraction/` keeps the skill session's prompt and folder setup, and the game model proposal.
- `ReaderError` goes; `run/` catches `SessionError`.
- `analysis_cost_usd` in `run.json` can be `null` when the cost is unknown.
- The module is built in #176, after PR #157 and PR #170 are merged.

## Sources

- Issue #162 (architecture review) and #176 (one Claude session module).
- Issues #156, #167 and PR #169.

The short version for agents is [`context/decisions/0015-one-claude-session-module.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0015-one-claude-session-module.md).
