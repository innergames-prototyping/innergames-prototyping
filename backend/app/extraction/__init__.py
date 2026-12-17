"""Extraction: from the PDFs of a game to its rules, components and a first game model.

The extraction is the `extract-game-components` skill (`.claude/skills/` at the repo root), run as
it is in an Agent SDK session (`skill.py`). Its orchestrator makes the judgments in the five rounds
SKILL.md describes; `extract.py` does the mechanical steps and the bulk reading. After the session,
one reader call proposes the first game model (`proposal.py`).
"""
