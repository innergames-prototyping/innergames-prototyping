# 0008. One orchestrator watches every run

Status: proposed (2026-11-30)

## Decision

One orchestrator watches every step of a run. It checks each step's result before the next step starts, and decides to continue, retry or stop. Only Anthropic models, through the Claude Agent SDK (ADR 0013).

## Why

- No single step sees the whole run, so nothing notices when one step's output does not fit the next.
- One place decides what happens when a step fails.

## Rules

- Start every extraction and analysis step through the orchestrator.
- Use only Anthropic models. Do not add another provider, LiteLLM, LangChain or OpenRouter.
- Write each orchestrator decision to the run's events.

## Consequences

- The backend does not have the orchestrator yet. It is built in #148.
- A fixed pipeline without an orchestrator stays an option; revisit this ADR if the orchestrator adds cost without catching errors.
