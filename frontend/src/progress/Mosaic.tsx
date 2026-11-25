import { ProgressBar, StageStrip } from './parts'
import { cost, minutes } from './format'
import type { Design, ProgressViewProps, Region } from './types'

const SETTLED = 2

// View 3: every design and every rules region the run found, coming into colour as the readers
// read it. One bar for the reading as a whole; flagged designs get a red outline.
export function Mosaic({ status, progress, fileUrl }: ProgressViewProps) {
  const { designs, regions } = progress
  const total = designs.length + regions.length
  const done =
    designs.filter((d) => d.reads >= SETTLED).length + regions.filter((r) => r.reads > 0).length
  return (
    <section className="pg-mosaic">
      <header>
        <StageStrip stages={progress.stages} />
        <span className="pg-meta">
          {minutes(status.started, status.finished)} · {cost(status)}
        </span>
      </header>
      {total > 0 ? (
        <>
          <div className="pg-mosaic-total">
            <ProgressBar done={done} total={total} label="read" />
            <span className="pg-num">
              {done} / {total} read
            </span>
          </div>
          <div className="pg-mosaic-body">
            <div className="pg-tiles">
              {designs.map((d) => (
                <DesignTile key={d.id} design={d} src={fileUrl(d.image)} />
              ))}
            </div>
            {regions.length > 0 && (
              <div className="pg-regions">
                {regions.map((r) => (
                  <RegionStrip key={r.index} region={r} src={r.image && fileUrl(r.image)} />
                ))}
              </div>
            )}
          </div>
        </>
      ) : (
        <p className="pg-empty">
          {progress.counts.map((c) => `${c.done} ${c.label}`).join(' · ') || 'Starting'}. The
          designs and rules regions appear here once the session has laid out the pages.
        </p>
      )}
    </section>
  )
}

function fill(reads: number, settled: number) {
  return reads >= settled ? 'pg-read' : reads > 0 ? 'pg-reading' : 'pg-unread'
}

function DesignTile({ design: d, src }: { design: Design; src: string }) {
  const label = [d.id, d.kind, d.title].filter(Boolean).join(' · ')
  return (
    <figure
      className={`pg-tile ${fill(d.reads, SETTLED)}${d.flagged ? ' pg-flagged' : ''}`}
      title={`${label} (${d.reads} reads)`}
    >
      <img src={src} alt={label} loading="lazy" />
      {d.copies > 1 && <span className="pg-copies">×{d.copies}</span>}
    </figure>
  )
}

function RegionStrip({ region: r, src }: { region: Region; src: string | null }) {
  return (
    <figure className={`pg-region ${fill(r.reads, 1)}`} title={r.text || `region ${r.index}`}>
      {src ? (
        <img src={src} alt={`rules region ${r.index}`} loading="lazy" />
      ) : (
        <span>region {r.index}</span>
      )}
    </figure>
  )
}
