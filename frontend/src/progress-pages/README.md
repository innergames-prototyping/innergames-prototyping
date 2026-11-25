# Progress pages (scaffolding)

Three full pages that follow one extraction run, to choose from:

- **Route** (`Route.tsx`): where the run is and how long it takes, as stops on a route.
- **Logbook** (`Logbook.tsx`): everything the AI and its tools did, in plain words, newest first.
- **Workbench** (`Workbench.tsx`): the game's files, the cards cut out of them, what was understood.

They read `GET /api/extractions/<id>`, `/progress` and `/activity` (`backend/app/extraction/activity.py`:
the feed and the estimate of the time left). The look follows the wireframes in design.png.

Run the backend and `npm run dev`, then open
http://localhost:5173/progress-pages.html?run=<id>&page=route (or `logbook`, `workbench`).
Add `&bare` to leave out the switcher, as the screenshots do. With `INNERGAMES_REPLAY` set on the
backend (see `../progress/README.md`) a run can be replayed instead of paid for.

Remove `frontend/progress-pages.html` and this folder once a page is chosen and built into the app.
