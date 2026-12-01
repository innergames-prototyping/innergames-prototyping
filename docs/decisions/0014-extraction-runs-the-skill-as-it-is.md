# 0014. The extraction runs the skill as it is

**Status:** proposed (2026-11-30)

## Context

The extraction began as Luc's `extract-game-components` skill: `SKILL.md` for the judgment and `extract.py` for the mechanical steps and the bulk reading. PR #122 ported it to the backend as a second implementation, with its own prompt and tools. Since then the skill went through ten generations of the extraction optimizer (text layer, count ledger, second opinions, a Sonnet handover, a rules audit). The port has none of them, and every change to the skill would have to be ported again (#127, #132).

`extract.py` makes its reader calls with `claude -p`. Accepted ADR 0013 says every Claude call in the backend goes through the Claude Agent SDK and forbids `claude -p`.

## Decision

The backend runs the skill in `.claude/skills/extract-game-components` as it is. The orchestrator runs in an Agent SDK session (`backend/app/extraction/skill.py`) with the setup of the skill's own `run.sh`. The `claude -p` calls that `extract.py` makes stay as they are.

The backend adds one thing to that setup: a `PreToolUse` hook that denies every tool call of the session and its subagent that names a path outside the run's `work/skill/` folder. `run.sh` is run by hand on known PDFs; the backend runs the session on uploaded PDFs, which can carry instructions, and its API serves every file in the run folder. Claude Code already refuses file tools and output redirection outside the working directory, but the Bash rule for `extract.py` allows any arguments, so `--work` or `export` can write anywhere. Replayed over the tool calls of three test runs, the hook denies only calls that Claude Code refused too.

This is an exception to ADR 0013 for the skill's own calls only. Every call the backend code starts itself still goes through the Agent SDK.

## Options

| Option | For | Against |
| --- | --- | --- |
| Run the skill as it is (chosen) | One implementation; the setup its graded test runs used; a new skill version is a copy of the folder | Breaks the `claude -p` rule of ADR 0013; needs `claude` and `nix-shell` on the PATH |
| Keep the port and port the ten generations | Keeps ADR 0013 | A second implementation that lags the skill; every skill change is ported again |
| Change `extract.py` to call the Agent SDK | Keeps ADR 0013 | A fork of the skill that its tests and the optimizer no longer cover |

## Consequences

- `extract.py`'s calls use the same Claude access as the SDK: the API key when `ANTHROPIC_API_KEY` is set, else the local Claude Code login. The open question of ADR 0013 about subscription use for end users covers them too.
- `extract.py` isolates its calls with its own flags (`--safe-mode`, no tools, `--strict-mcp-config`), not with `backend/app/claude.py`.
- The skill picks the models of its calls (Haiku readers, Sonnet checks), not `settings.py` (ADR 0009).
- The backend reads the cost of the skill's calls from the files `extract.py` writes.
- The machine needs `claude` and `nix-shell` on the PATH: `extract.py` starts its own nix-shell.
- Cancelling a run stops `extract.py` and its calls: Claude Code ends the whole process tree of a Bash call when the SDK stops it.
- The hook checks every word of a Bash command and denies commands that expand a variable, so it can deny a command that would have been harmless; the session then runs it another way. The Read tool may also open the session's own folder in Claude Code's `projects`, where Claude Code saves tool output that is too long to show.
- If the team rejects this ADR, the options are the other two rows above.

## Sources

- Issue #126 (backend map), #127 and #132 (Luc's extraction changes after the port).
- ADR 0013.
- `backend/app/extraction/skill.py` and the skill's `SKILL.md` and `extract.py`.

The short version for agents is [`context/decisions/0014-extraction-runs-the-skill-as-it-is.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0014-extraction-runs-the-skill-as-it-is.md).
