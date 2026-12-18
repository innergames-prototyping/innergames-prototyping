# 0009. One model setting per kind of call

**Status:** proposed (2026-11-30)

## Context

Some calls need a strong model; others are simple. The extraction makes many small reader calls and a few judgments, and the analysis writes and runs a whole simulation. A strong model for every call costs too many tokens. Issue #102 asks to divide the work over models.

## Decision

Each kind of Claude call that the backend starts itself has its own setting in `backend/app/settings.py`, read from an environment variable. Only Anthropic models.

| Call | Variable | Default |
| --- | --- | --- |
| Extraction skill's orchestrator | `INNERGAMES_AGENT_MODEL` | `opus` |
| Game model proposal | `INNERGAMES_READER_MODEL` | `haiku` |
| Analysis session | `INNERGAMES_ANALYSIS_MODEL` | `claude-opus-5-5` |
| Supervisor ([ADR 0008](0008-one-orchestrator.md)) | `INNERGAMES_SUPERVISOR_MODEL` | `sonnet`, effort medium |

## Consequences

- The extraction runs the `extract-game-components` skill. The skill picks the models of its own calls: Haiku for the bulk reading, Sonnet for the arbiter, second opinions, rules audit and the handover after Round 3, Opus for the whole-page reads on pages without a text layer. These models are set in the skill, not in `settings.py`. The orchestrator's model is `INNERGAMES_AGENT_MODEL`, `opus` by default because the skill's test runs used Opus at medium effort.
- Model choice and cost tuning come after the demo (#126).
- This replaces the first version of this ADR (15 October 2026), which named GLM 5.3 Flash for light steps.

## Sources

- Issue #102 and #126.
- `backend/app/settings.py`.

The short version for agents is [`context/decisions/0009-model-per-call-kind.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0009-model-per-call-kind.md).
