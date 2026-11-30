# 0009. One model setting per kind of call

**Status:** proposed (2026-11-30)

## Context

Some calls need a strong model; others are simple. The extraction makes many small reader calls, and the analysis writes and runs a whole simulation. A strong model for every call costs too many tokens. Issue #102 asks to divide the work over models.

## Decision

Each kind of Claude call has its own setting in `backend/app/settings.py`, read from an environment variable. Only Anthropic models.

| Call | Variable | Default |
| --- | --- | --- |
| Extraction agent | `INNERGAMES_AGENT_MODEL` | `haiku` |
| Reader calls | `INNERGAMES_READER_MODEL` | `haiku` |
| Analysis session | `INNERGAMES_ANALYSIS_MODEL` | `claude-opus-5-5` |

## Consequences

- Model choice and cost tuning come after the demo (#126).
- This replaces the first version of this ADR (15 October 2026), which named GLM 5.3 Flash for light steps.

## Sources

- Issue #102 and #126.
- `backend/app/settings.py`.

The short version for agents is [`context/decisions/0009-model-per-call-kind.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0009-model-per-call-kind.md).
