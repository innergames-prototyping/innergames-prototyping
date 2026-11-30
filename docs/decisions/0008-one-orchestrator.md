# 0008. One orchestrator watches every run

**Status:** proposed (2026-11-30)

## Context

A run is a fixed Python pipeline. It starts separate Claude Agent SDK sessions one after the other: the extraction agent, the reader calls and the analysis session. No session sees the whole run, so nothing notices when one step's output does not fit the next, and nothing decides what to do when a step fails.

The team agreed to use Anthropic models only.

## Decision

One orchestrator session watches every step of a run. It reads the events and results of each step, checks them before the next step starts, and decides to continue, retry or stop. The steps keep their own sessions.

## Options

| Option | For | Against |
| --- | --- | --- |
| One orchestrator (proposed) | Checks between steps; one place for retries and stops | Extra model calls per run |
| Fixed pipeline | Cheap and predictable; what the backend does now | Nothing checks a step's output against the next step |

## Consequences

- The orchestrator is built in #148.
- This replaces the first version of this ADR (15 October 2026), which proposed one adapter per provider. The team now uses only Anthropic models.

## Sources

- Issue #148.
- ADR 0013.

The short version for agents is [`context/decisions/0008-one-orchestrator.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0008-one-orchestrator.md).
