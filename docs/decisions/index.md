# Decisions

This folder explains each architecture decision for people: the context, the options and the reasons. The short versions for agents are in `context/decisions/`, with the same file names.

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-record-decisions-as-adrs.md) | Record decisions as ADRs | proposed |
| [0002](0002-backend-python-fastapi.md) | Backend: Python with FastAPI | accepted |
| [0003](0003-frontend-react-typescript.md) | Frontend: React with TypeScript | accepted |
| [0004](0004-web-ui-instead-of-cli.md) | Web UI instead of a CLI UI | accepted |
| [0005](0005-simulation-runs-locally.md) | Simulation runs locally, not through the LLM | accepted |
| [0006](0006-analysis-on-request.md) | Analysis only on request | accepted |
| [0007](0007-simulation-in-separate-process.md) | Simulation in a separate process with a time limit | proposed |
| [0008](0008-one-orchestrator.md) | A Supervisor checks every step of a run | accepted |
| [0009](0009-model-per-call-kind.md) | One model setting per kind of call | proposed |
| [0010](0010-one-model-per-data-format.md) | One Pydantic model per data format | proposed |
| [0011](0011-module-boundaries.md) | Module boundaries of the backend | accepted |
| [0012](0012-tests-use-recorded-llm-responses.md) | Tests use recorded LLM responses | proposed |
| [0013](0013-claude-agent-sdk.md) | Claude calls go through the Claude Agent SDK | accepted |
| [0014](0014-reuse-one-extraction-across-runs.md) | Reuse one extraction across runs | accepted |
| [0015](0015-one-claude-session-module.md) | One module starts every Claude session | accepted |
| [0016](0016-frontend-tools.md) | Frontend tools: Vite, React Router and API types from OpenAPI | accepted |

## Template

Copy [`template.md`](template.md) for a new decision. Also add the short version in `context/decisions/`.
