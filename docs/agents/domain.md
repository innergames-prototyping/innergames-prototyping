# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root: the terms of the pipeline (run, phase, extraction, analysis, checkpoint, ...).
- **`context/decisions/`**: the agent version of each ADR. Read the ADRs that touch the area you are about to work in. The version for people, with the same file name, is in `docs/decisions/`.

This repo has one context: one glossary and one set of ADRs.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR 0009 (one model setting per kind of call), but worth reopening because…_
