# 0013. Claude calls go through the Claude Agent SDK

Status: accepted (2026-11-30)

## Decision

Every Claude call in the backend goes through the Claude Agent SDK, not through `claude -p`.

## Why

- During development and tests the SDK runs on the team's Claude subscription, without an API key.
- The same code runs on an API key, so an end user may later choose between an API key and a subscription.

## Rules

- Do not call `claude -p` or start the Claude CLI as a subprocess.
- Start every session and reader call through `backend/app/claude.py`, by its kind (ADR 0015): it loads nothing from the user's own Claude Code setup. Do not import `query` or build `ClaudeAgentOptions` elsewhere. `extract.py` of the extraction skill is the exception; a parity test checks its options.
- Do not require `ANTHROPIC_API_KEY`. With the key set, use it. Without it, use the local Claude Code login.

## Consequences

- Only Anthropic models: the SDK runs Claude only.
- Subscription use for end users is not settled: the Agent SDK terms need an API key when the pipeline is hosted for others.
