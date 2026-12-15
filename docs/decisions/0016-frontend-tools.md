# 0016. Frontend tools: Vite, React Router and API types from OpenAPI

**Status:** accepted (2026-12-15)

## Context

ADR 0003 chose React with TypeScript and left the build tool, the router, the test tools and the way to call the API open (#64, #111). The web UI is built by several people and agents at once, each on its own screen, so the tools and the shared parts must be fixed before the screens. The backend is FastAPI, which describes its API in OpenAPI. The screen designs in `docs/design/` use the font Manrope.

## Decision

The frontend in `frontend/` is a Vite app with React 19, TypeScript 5.9 in strict mode and React Router.

- **API types** are generated from the backend's OpenAPI description with openapi-typescript. `npm run generate:api` imports the backend app and asks it for the description, so no server has to run. `npm run check:api` fails when the committed `src/api/schema.ts` differs from what the backend describes. A small client in `src/api/` uses those types; there is no client library.
- **Tests** use Vitest with Testing Library and jsdom. Vitest reads the Vite config, so the tests need no second build setup.
- **Lint and format**: ESLint with typescript-eslint (type-aware rules) and Prettier. The ESLint config enforces the measurable rules of the code guidelines: 40 lines per function, 300 lines per file, 4 parameters, nesting depth 3, no `any`, no non-null assertion, no floating promise, no empty block.
- **Markdown** files of a run (the rules text, the dossier) are shown with react-markdown.
- **Font**: Manrope is self-hosted from `frontend/src/assets/fonts/manrope/`, the variable font in two subsets (Latin and Latin Extended), with its licence (SIL Open Font License 1.1). A file in the repository works offline, at a client and on a train, and sends nothing about the user to a font service. A package would also work, but adds a dependency for two files.
- **TypeScript 5.9** and not 6: openapi-typescript 7 and typescript-eslint 8 support only TypeScript 5.

The full list of packages: react, react-dom, react-router, react-markdown; and for development vite, @vitejs/plugin-react, typescript, openapi-typescript, vitest, jsdom, @testing-library/react, @testing-library/dom, @testing-library/jest-dom, @testing-library/user-event, eslint, typescript-eslint, prettier, @types/react, @types/react-dom and @types/node. Some of these come with the chosen tools: Vitest needs jsdom for a browser, React needs its Vite plugin and its types.

## Options

| Option | For | Against |
| --- | --- | --- |
| Vite (chosen) | Named by the React docs for an app without a framework; fast; proxy for `/api` | One more tool beside the backend |
| Next.js or React Router framework mode | Routing and data loading in one | Needs a Node server or a static export; the backend is FastAPI |
| Generated types (chosen) | The types follow the FastAPI models; a check catches drift | A generated file in git |
| Handwritten types | No generator | Drift between backend and frontend |
| openapi-fetch or a generated client | Less code to write | Another dependency; the client is small |
| Component library (MUI, Chakra) | Many ready components | The design has its own components and tokens |
| Font from a CDN | No file in git | Needs the internet; tells a third party who uses the tool |

## Consequences

- `scripts/check.sh` takes `backend` or `frontend`, and runs both without an argument. CI runs each part in its own job; the frontend job uses Node 24.
- The pre-commit hook runs only the backend checks when npm or `frontend/node_modules` is missing, and says so.
- `frontend/src/styles/tokens.css` and `components.css` are copies of the files in `docs/design/`; `scripts/check.sh` fails when they differ.
- The mono font of `tokens.css` (IBM Plex Mono) is not shipped. The technical detail in error boxes uses the system's mono font.
- Still open: how the built app reaches designers. FastAPI can serve the built files, or the app is packaged with the backend for Windows (ADR 0004).

## Sources

- Issues #64, #111 and #117.
- ADR 0003.
- `docs/design/README.md`, the screen designs.

The short version for agents is [`context/decisions/0016-frontend-tools.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0016-frontend-tools.md).
