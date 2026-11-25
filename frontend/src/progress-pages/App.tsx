import { useEffect, useState } from 'react'
import type { RunStatus } from '../progress/types'
import { Logbook } from './Logbook'
import { Route } from './Route'
import { Workbench } from './Workbench'
import { useRun } from './useRun'

const pages = { route: Route, logbook: Logbook, workbench: Workbench }
type Page = keyof typeof pages
const names: Record<Page, string> = {
  route: '1. Route',
  logbook: '2. Logbook',
  workbench: '3. Workbench',
}

// ?run=<id>&page=route|logbook|workbench, and &bare to leave out the switcher (for screenshots).
export function App() {
  const params = new URLSearchParams(location.search)
  const [runId, setRunId] = useState(params.get('run'))
  const [page, setPage] = useState<Page>((params.get('page') as Page) ?? 'route')
  const [runs, setRuns] = useState<RunStatus[]>([])
  const bare = params.has('bare')

  useEffect(() => {
    if (!bare)
      fetch('/api/extractions')
        .then((r) => r.json())
        .then(setRuns)
  }, [bare])

  function choose(id: string | null, p: Page) {
    setRunId(id)
    setPage(p)
    history.replaceState(null, '', `?${new URLSearchParams({ ...(id && { run: id }), page: p })}`)
  }

  return (
    <>
      {!bare && (
        <div className="ig-switch">
          <select value={runId ?? ''} onChange={(e) => choose(e.target.value || null, page)}>
            <option value="">Choose a run</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id} ({r.state})
              </option>
            ))}
          </select>
          {(Object.keys(pages) as Page[]).map((p) => (
            <button key={p} disabled={p === page} onClick={() => choose(runId, p)}>
              {names[p]}
            </button>
          ))}
        </div>
      )}
      {runId ? (
        <Run key={runId} runId={runId} page={page} />
      ) : (
        <p className="ig-muted">Choose a run.</p>
      )}
    </>
  )
}

function Run({ runId, page }: { runId: string; page: Page }) {
  const { data, error, fileUrl } = useRun(runId)
  if (!data) return <p className="ig-muted">{error ?? 'Loading…'}</p>
  const Page = pages[page]
  return <Page {...data} fileUrl={fileUrl} />
}
