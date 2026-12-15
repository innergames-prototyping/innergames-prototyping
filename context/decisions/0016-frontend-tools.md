# 0016. Frontend tools: Vite, React Router and API types from OpenAPI

Status: accepted (2026-12-15)

## Decision

The frontend in `frontend/` is a Vite app with React 19, TypeScript 5.9 in strict mode and React Router. Its API types are generated from the backend's OpenAPI description with openapi-typescript. Vitest with Testing Library, ESLint with typescript-eslint and Prettier check it. Manrope is self-hosted from a file in the repository. This fills in ADR 0003 and closes #64.

## Why

- Vite is one of the build tools the React docs name for an app without a framework, and its dev server proxies `/api` to the backend, so the browser sees one origin.
- Generated types keep the frontend in step with the FastAPI models; a check fails when the committed types are out of date.
- Vitest uses the Vite config, so tests need no second build setup.
- TypeScript 5.9 is the newest version both openapi-typescript and typescript-eslint support.
- A font file in the repository works offline and sends nothing to a third party; Manrope's licence (OFL 1.1) allows it.

## Rules

- Add no dependency outside this list without a new ADR: react, react-dom, react-router, react-markdown; and for development vite, @vitejs/plugin-react, typescript, openapi-typescript, vitest, jsdom, @testing-library (react, dom, jest-dom, user-event), eslint, typescript-eslint, prettier and the `@types` packages. No component library and no chart library: build on `tokens.css` and `components.css`.
- Never edit `frontend/src/api/schema.ts` by hand. Change the backend, then run `npm run generate:api` in `frontend/` and commit the result.
- Call the API only through `frontend/src/api/`. Turn every API error into words with `describeError` in `errorWords.ts`.
- `frontend/src/styles/tokens.css` and `components.css` are copies of `docs/design/`. Change them there and copy them; `scripts/check.sh` compares them.
- Load no font, script or style from another server at runtime.
- `scripts/check.sh frontend` runs the type check, lint, format check, tests, build and the API type check.

## Consequences

- CI has a "Frontend checks" job on Node 24. The backend job runs `scripts/check.sh backend`.
- The pre-commit hook runs only the backend checks when npm or `frontend/node_modules` is missing.
- The mono font of `tokens.css` (IBM Plex Mono) is not shipped: technical detail falls back to the system's mono font.
- How the built app reaches designers (served by FastAPI, or packaged with the app) is still open.
