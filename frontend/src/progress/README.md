# Progress views of an extraction run

Three ways to show how the extraction of a run is going: which round of the skill the session is
in, what it and its readers look at, and how much of the reading is done. They all show the same
data and take the same props, so one can replace another.

| View             | Shows                                                                                                                                                 | Fits                                                             |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `StageSteps`     | The five rounds as steps, how long the current one has run, what the session is doing, and a bar for every count (designs read, rules regions read). | A compact status line, beside other content.                     |
| `OverTheShoulder` | The images the session opened last, large, and a live list of the readers' last reads with the item or region each read and what it found.          | Watching the run as it happens: what the models are looking at. |
| `Mosaic`         | Every design and rules region the run found as a tile, grey until read and in colour once read, flagged designs outlined in red; one overall bar.     | Seeing at a glance how much is left, and where the problems are. |

The round comes from the last `extract.py` command the session ran, and never lags what the script
has written: once `check.json` exists the run is at least in Resolve. Designs and rules regions
appear once `group` and `preview` have made them; before that, the views show the pages rendered
and items cut out. A read shows up when it has finished, so reads in flight aren't visible.

## Use

```tsx
import { StageSteps, useRunProgress } from './progress'

function RunProgress({ runId }: { runId: string }) {
  const { status, progress, error, fileUrl } = useRunProgress(runId)
  if (!status || !progress) return <p>{error ?? 'Loading…'}</p>
  return <StageSteps status={status} progress={progress} fileUrl={fileUrl} />
}
```

- `useRunProgress(runId, intervalMs = 2000)` polls `GET /api/extractions/<id>` and
  `GET /api/extractions/<id>/progress` while the run runs, and once more when it has ended. It keeps
  the last good data when a poll fails and returns the error beside it.
- Every view takes `{ status, progress, fileUrl }` (`ProgressViewProps` in `types.ts`). `fileUrl`
  turns a path in the progress into a URL of the run's files endpoint.
- Importing `./progress` loads `progress.css`. Its classes start with `pg-` and use the same
  system colours as `src/index.css`, so the views follow light and dark mode.
- In `App.tsx`, the view goes where the page now shows the state and activity of a running run.

The data comes from `backend/app/extraction/progress.py`; `types.ts` mirrors its models.

## Try them

The demo page and the replay are scaffolding, to be removed once a view is chosen:
`frontend/progress-demo.html`, `frontend/src/progress-demo/`,
`backend/app/extraction/replay.py`, and the two lines that mention it in `backend/app/main.py`.

A replay plays a finished skill folder into a new run at its own pace, so the views can be tried
without paying for a run. From `backend/`, with a finished run's skill folder:

```sh
INNERGAMES_REPLAY=~/.innergames/runs/<id>/work/skill INNERGAMES_REPLAY_SPEED=20 \
  INNERGAMES_DATA_DIR=/tmp/replays uv run uvicorn app.main:app
```

Then run `npm run dev` in `frontend/`, open http://localhost:5173/progress-demo.html and click
**Start a replay**. Without `INNERGAMES_REPLAY` that button would start a real run on an empty PDF,
so on a real backend, pick a run from the list instead: `?run=<id>&view=mosaic` opens one
directly.
