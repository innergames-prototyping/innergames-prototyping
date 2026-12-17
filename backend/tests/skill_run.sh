#!/usr/bin/env bash
# Starts Claude with no user customisations or user settings (so none of its extra working
# directories), no MCP servers and only the tools the extraction needs, with the skill as the whole
# system prompt. The skill is made read-only and file tools are denied in .claude, so a run can't
# patch its script. The orchestrator is Opus at medium effort: its judgment (layout, fields, regions,
# decisions) is where the Haiku runs went wrong, and at high effort its thinking was a sixth of a
# run's cost; the bulk reading in extract.py stays with Haiku.
# After Round 3 it hands Rounds 4-5 to one Sonnet subagent (Agent tool) with a fresh context; a
# subagent in -p mode runs in the background and is cut off unless background tasks are disabled.
# --max-budget-usd only stops a run that loops; a normal run's orchestrator costs a few dollars.
# Arguments are passed on to claude.
cd "$(dirname "${BASH_SOURCE[0]}")"
export CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1
skill=.claude/skills/extract-game-components
chmod -R a-w "$skill"
prompt="You extract a tabletop game's rules and components from the PDF files in the working directory ($PWD), following the instructions below. Run the script as $skill/extract.py <command> from the working directory; components.schema.json is in $skill. The machine is NixOS: run other tools through nix-shell -p <package> --run \"<command>\". Don't delete files. Don't change the files in $skill: if the script fails, say where in your final reply instead of patching it. The instructions below are all of SKILL.md, so don't read that file yourself (the subagent of the handover does).

$(awk 'f >= 2 {print} /^---$/ {f++}' "$skill/SKILL.md")"
claude --safe-mode --setting-sources project,local --strict-mcp-config --no-chrome --model opus --effort medium --max-budget-usd 12 \
  --tools "Bash,Read,Write,Edit,Agent" --permission-mode acceptEdits \
  --allowedTools "Bash($skill/extract.py *)" --disallowedTools "Edit(.claude/**)" \
  --system-prompt "$prompt" "$@"
