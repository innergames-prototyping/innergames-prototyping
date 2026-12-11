# 0013. Claude calls go through the Claude Agent SDK

**Status:** accepted (2026-11-30)

## Context

The extraction and the analysis kit both run Claude sessions. The analysis kit was written for the Claude app, and an earlier backend runner started it with `claude -p`. The backend needs one way to start these sessions that works on a developer's machine and later for end users.

## Decision

Every Claude call in the backend goes through the Claude Agent SDK. Every session starts from the options in `backend/app/claude.py`, which load nothing from the user's own Claude Code setup. Every `claude -p` flag that runner used maps to an SDK option (#128).

## Consequences

- While we develop and test, the backend runs on our Claude subscription. Nobody needs an API key.
- With `ANTHROPIC_API_KEY` set, the same code uses the key. An end user may later choose between an API key and their own subscription.
- The Agent SDK terms need an API key when we host the pipeline for others. Before we offer subscription use to end users, we must check that this is allowed.
- The SDK runs only Claude, so the backend uses only Anthropic models.
- Every session and reader call starts through `backend/app/claude.py`, by its kind (ADR 0015). Only `extract.py` of the extraction skill builds its own options, because it runs in the skill's folder; a test checks that they match.

## Sources

- Issue #126 (backend map) and #128 (how the Agent SDK runs the analysis the way `claude -p` does).
- `backend/app/claude.py` and `backend/app/settings.py`.

The short version for agents is [`context/decisions/0013-claude-agent-sdk.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0013-claude-agent-sdk.md).
