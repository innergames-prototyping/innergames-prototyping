# 0012. Tests use recorded LLM responses

Status: proposed (2026-10-15)

## Decision

Tests do not use the network or a real LLM. They use recorded LLM responses.

## Why

- Real LLM calls cost tokens, are slow and give a different answer each time.
- Tests must be cheap and repeatable.

## Rules

- Never call a real LLM or the network in a test.
- Store recorded responses next to the tests that use them: a recorded run folder in `backend/tests/recorded/<game>/`, a recorded session message stream in `backend/tests/recorded/sessions/` (ADR 0015). `backend/tests/recorded/README.md` says which run each file came from.
- A hand-written fake answer is allowed for control flow: a session that fails, stops or ends without a result.
- A test that depends on the content of a real answer uses a recorded answer.
- Replace Claude at the seam the code uses: the seam of `claude.py` with a recorded or hand-built message stream for an Agent SDK session (ADR 0015; do not monkeypatch `query`, which today's tests still do until #176 is built), a fake skill or analysis function and `RecordedReader` for `RunManager`, a fake `claude` on the `PATH` for code that starts the CLI.
- A real Claude call is an end-to-end run by hand, never part of the suite.
- Details and examples: `docs/project/TestingStrategy.md`.

## Consequences

- A test suite run costs no tokens and gives the same result each time.
- When a prompt or a skill changes, record new responses in the same pull request.
- Nothing blocks the network in tests yet; the review checks it.
