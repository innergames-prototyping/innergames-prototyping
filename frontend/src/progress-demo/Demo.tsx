import { useEffect, useState } from 'react'
import { Mosaic, OverTheShoulder, StageSteps, useRunProgress } from '../progress'
import type { RunStatus } from '../progress'

const views = { steps: StageSteps, shoulder: OverTheShoulder, mosaic: Mosaic }
type View = keyof typeof views | 'all'
const names: Record<View, string> = {
  steps: '1. Steps',
  shoulder: '2. Over the shoulder',
  mosaic: '3. Mosaic',
  all: 'All three',
}

// A real run needs real PDFs; a backend started with INNERGAMES_REPLAY replays whatever it gets.
const dummyPdf = new Blob(['%PDF-1.4\n'], { type: 'application/pdf' })

export function Demo() {
  const params = new URLSearchParams(location.search)
  const [runId, setRunId] = useState(params.get('run'))
  const [view, setView] = useState<View>((params.get('view') as View) ?? 'all')
  const [runs, setRuns] = useState<RunStatus[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/extractions')
      .then((r) => r.json())
      .then(setRuns, (e) => setError(String(e)))
  }, [runId])

  function choose(id: string | null, v: View = view) {
    setRunId(id)
    setView(v)
    history.replaceState(null, '', `?${new URLSearchParams({ ...(id && { run: id }), view: v })}`)
  }

  async function startReplay() {
    const body = new FormData()
    body.append('files', dummyPdf, 'replay.pdf')
    const res = await fetch('/api/extractions', { method: 'POST', body })
    const data = await res.json()
    if (res.ok) choose(data.id)
    else setError(data.detail)
  }

  return (
    <main>
      <h1>Progress views</h1>
      {error && <p className="error">{error}</p>}
      <p>
        <select value={runId ?? ''} onChange={(e) => choose(e.target.value || null)}>
          <option value="">Choose a run</option>
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.id} ({r.state}) {r.files.join(', ')}
            </option>
          ))}
        </select>{' '}
        <button
          onClick={startReplay}
          title="Only with INNERGAMES_REPLAY set: a real backend refuses it, or runs it"
        >
          Start a replay
        </button>
      </p>
      <p>
        {(Object.keys(names) as View[]).map((v) => (
          <button key={v} onClick={() => choose(runId, v)} disabled={v === view}>
            {names[v]}
          </button>
        ))}
      </p>
      {runId && <Views key={runId} runId={runId} view={view} />}
    </main>
  )
}

function Views({ runId, view }: { runId: string; view: View }) {
  const { status, progress, error, fileUrl } = useRunProgress(runId)
  if (!status || !progress)
    return <p className={error ? 'error' : 'pg-meta'}>{error ?? 'Loading…'}</p>
  const shown = view === 'all' ? (Object.keys(views) as (keyof typeof views)[]) : [view]
  return (
    <>
      {error && <p className="error">{error}</p>}
      {shown.map((v) => {
        const Component = views[v]
        return (
          <div key={v}>
            {view === 'all' && <h2>{names[v]}</h2>}
            <Component status={status} progress={progress} fileUrl={fileUrl} />
          </div>
        )
      })}
    </>
  )
}
