# 0012. Tests use recorded LLM responses

**Status:** proposed (2026-10-15)

## Context

LLM calls cost tokens, are slow and give a different answer each time. Tests must be cheap and repeatable.

## Decision

Tests use recorded LLM responses. They never call a real model or the network.

- A recorded response is the output of a real run, stored next to the tests that use it: a run folder in `backend/tests/recorded/<game>/`, a session message stream in `backend/tests/recorded/sessions/` (ADR 0015). `backend/tests/recorded/README.md` says which run each file came from.
- A hand-written fake answer is allowed when the test checks control flow: a session that fails, stops at the usage limit or ends without a result.
- A test that depends on the content of a real answer uses a recorded answer.
- A real Claude call is an end-to-end run by hand. It is never part of the test suite.
- An Agent SDK session is replaced at the seam of `backend/app/claude.py` with a recorded or hand-built message stream, not by monkeypatching `query` (ADR 0015). Until #176 builds that seam, the tests still monkeypatch the module's `query`.

The [Testing Strategy](../project/TestingStrategy.md) shows where the suite replaces Claude and gives an example of each way.

## Consequences

- When a prompt or a skill changes, the team records new responses in the same pull request.
- Nothing blocks the network in tests yet. The review checks the rule.

## Sources

- Code Guidelines draft (#107), rule X2.
- Issue #113, [Testing Strategy](../project/TestingStrategy.md).

The short version for agents is [`context/decisions/0012-tests-use-recorded-llm-responses.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0012-tests-use-recorded-llm-responses.md).
