import { useState } from 'react'
import { StageStrip } from './parts'
import { ago, cost, minutes } from './format'
import type { ProgressViewProps } from './types'

// View 2: what the models look at. On the left the image(s) the session opened last, on the right
// the items and rules regions the readers read last, with what they read.
export function OverTheShoulder({ status, progress, fileUrl }: ProgressViewProps) {
  const [picked, setPicked] = useState<string | null>(null)
  const looks = progress.looking_at
  const shown = looks.find((l) => l.path === picked) ?? looks[0]
  return (
    <section className="pg-shoulder">
      <header>
        <StageStrip stages={progress.stages} />
        <span className="pg-meta">
          {minutes(status.started, status.finished)} · {cost(status)}
        </span>
      </header>
      <div className="pg-shoulder-body">
        <figure className="pg-look">
          <figcaption>
            <strong>Session</strong>{' '}
            {status.state === 'running' ? progress.activity || 'starting' : status.state}
          </figcaption>
          {shown ? (
            <>
              <img src={fileUrl(shown.path)} alt={shown.label} />
              {looks.length > 1 && (
                <div className="pg-filmstrip">
                  {looks.map((l) => (
                    <button
                      key={l.path}
                      className={l === shown ? 'pg-picked' : ''}
                      onClick={() => setPicked(l.path)}
                      title={l.label}
                    >
                      <img src={fileUrl(l.path)} alt={l.label} loading="lazy" />
                    </button>
                  ))}
                </div>
              )}
              <p className="pg-meta">{shown.label}</p>
            </>
          ) : (
            <p className="pg-empty">Nothing opened yet.</p>
          )}
        </figure>
        <div className="pg-readers">
          <strong>Readers</strong>
          {progress.recent_reads.length === 0 && <p className="pg-empty">No reads yet.</p>}
          <ul>
            {progress.recent_reads.map((r) => (
              <li key={`${r.target}-${r.at}`}>
                {r.image ? <img src={fileUrl(r.image)} alt={r.target} loading="lazy" /> : <span />}
                <span>
                  <span className="pg-meta">
                    {r.target} · {ago(r.at)}
                  </span>
                  <br />
                  {r.summary}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
