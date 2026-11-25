import type { PageProps } from './types'
import { Bar, Card, HowSure, Shell } from './parts'
import {
  ACTORS,
  STAGES,
  clock,
  cost,
  count,
  currentStage,
  gameName,
  latest,
  minutes,
  plain,
  readyAround,
  remaining,
  runState,
  timeOfDay,
} from './words'

// Page 1: where the run is and how long it takes, as a route with stops.
export function Route({ status, progress, activity, fileUrl }: PageProps) {
  const { estimate } = activity
  const now = currentStage(progress)
  const done = runState(status, progress)
  const total = estimate.stages.reduce((sum, s, i) => sum + (i < now ? (s.took ?? 0) : s.mid), 0)
  const inStage =
    now < STAGES.length
      ? estimate.elapsed - estimate.stages.slice(0, now).reduce((a, s) => a + (s.took ?? 0), 0)
      : 0
  const scale = Math.max(total, estimate.elapsed + (done ? 0 : estimate.high))
  return (
    <Shell
      title={done ? 'Your game is read' : 'Reading your game'}
      subtitle={`${gameName(status, activity)}: ${status.files.length} files. Started at ${timeOfDay(status.started)}.`}
      aside={<Aside {...{ status, progress, activity, fileUrl }} />}
    >
      <Card className="ig-eta">
        <div className="ig-eta-row">
          <div>
            <div className="ig-big">
              {done ? `Done in ${minutes(estimate.elapsed)}` : remaining(estimate)}
            </div>
            <div className="ig-muted">
              {done
                ? `${done} · ${cost(status)}`
                : `${readyAround(estimate)} · ${minutes(estimate.elapsed)} so far · ${cost(status)}`}
            </div>
          </div>
          <div className="ig-step-of">
            {now < STAGES.length ? `Step ${now + 1} of 5` : 'All 5 steps done'}
          </div>
        </div>
        <div className="ig-route-bar">
          {estimate.stages.map((s, i) => {
            const width =
              ((i < now ? (s.took ?? 0) : i === now ? Math.max(s.mid, inStage) : s.mid) / scale) *
              100
            return (
              <div
                key={i}
                className={`ig-seg ${i < now ? 'ig-seg-done' : i === now ? 'ig-seg-now' : ''}`}
                style={{ width: `${width}%` }}
                title={STAGES[i].name}
              >
                {i === now && (
                  <div
                    className="ig-seg-fill"
                    style={{
                      width: `${Math.min(100, (inStage / Math.max(s.mid, inStage)) * 100)}%`,
                    }}
                  />
                )}
                {width > 9 && <span>{STAGES[i].short}</span>}
              </div>
            )
          })}
        </div>
        <HowSure estimate={estimate} />
      </Card>

      <Card title="The route">
        <ol className="ig-route">
          {STAGES.map((stage, i) => {
            const t = estimate.stages[i]
            const state = i < now ? 'done' : i === now ? 'now' : 'next'
            return (
              <li key={i} className={`ig-stop ig-stop-${state}`}>
                <span className="ig-dot">{state === 'done' ? '✓' : i + 1}</span>
                <div className="ig-stop-body">
                  <div className="ig-stop-head">
                    <strong>{stage.name}</strong>
                    <span className="ig-muted ig-num">
                      {state === 'done'
                        ? `took ${clock(t.took ?? 0)}`
                        : state === 'now'
                          ? `${clock(inStage)} so far · usually ${Math.round(t.low)} to ${Math.max(1, Math.round(t.high))} min`
                          : `usually ${Math.round(t.low)} to ${Math.max(1, Math.round(t.high))} min`}
                    </span>
                  </div>
                  {state === 'now' && <NowPanel {...{ status, progress, activity, fileUrl }} />}
                  {state === 'next' && (
                    <p className="ig-muted">{stage.explain.split('. ')[0].replace(/\.$/, '')}.</p>
                  )}
                </div>
              </li>
            )
          })}
        </ol>
      </Card>
    </Shell>
  )
}

function NowPanel({ progress, activity, fileUrl }: PageProps) {
  const now = currentStage(progress)
  const designs = count(progress, 'designs')
  const regions = count(progress, 'regions')
  const said = activity.events.filter((e) => e.kind === 'says').at(-1)
  const last = latest(activity, 1)[0]
  return (
    <div className="ig-now">
      <p>{STAGES[now].explain}</p>
      {said && (
        <blockquote>
          <span className="ig-muted">The AI wrote at {timeOfDay(said.at)}:</span>{' '}
          {plain(said.text, 220)}
        </blockquote>
      )}
      {last && last !== said && (
        <p className="ig-muted">
          <span className={`ig-actor ig-actor-${last.kind}`}>{ACTORS[last.kind]}</span>{' '}
          {timeOfDay(last.at)}: {plain(last.text, 160)}
        </p>
      )}
      {progress.looking_at.length > 0 && now < 2 && (
        <div className="ig-thumbs">
          {progress.looking_at.slice(0, 6).map((l) => (
            <img key={l.path} src={fileUrl(l.path)} alt={l.label} title={l.label} />
          ))}
        </div>
      )}
      {(designs || regions) && (
        <div className="ig-mini-bars">
          {designs && (
            <div>
              <span>Card designs read twice</span>
              <Bar done={designs.done} total={designs.total} />
              <span className="ig-num">
                {designs.done} / {designs.total}
              </span>
            </div>
          )}
          {regions && (
            <div>
              <span>Rules blocks transcribed</span>
              <Bar done={regions.done} total={regions.total} tone="yellow" />
              <span className="ig-num">
                {regions.done} / {regions.total}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function Aside({ status, progress, activity }: PageProps) {
  const pages = activity.sources.reduce((a, s) => a + s.pages, 0)
  const items = count(progress, 'items')?.done ?? 0
  const flags = count(progress, 'flags')
  const tiles: [string, string | number][] = [
    ['pages', pages || '…'],
    ['pieces cut out', items || '…'],
    ['different designs', progress.designs.length || '…'],
    ['kinds of component', activity.kinds.length || '…'],
  ]
  return (
    <>
      <Card title={status.state === 'running' ? 'Found so far' : 'Found'}>
        <div className="ig-tiles">
          {tiles.map(([label, n]) => (
            <div key={label} className="ig-tile">
              <div className="ig-tile-n">{n}</div>
              <div className="ig-muted">{label}</div>
            </div>
          ))}
        </div>
        {flags && (
          <p className="ig-muted">{flags.done} things to look at in the review afterwards.</p>
        )}
      </Card>
      <Card title="Who is working">
        <ul className="ig-who">
          <li>
            <span className="ig-badge">1</span> AI that plans and checks
            <span className="ig-muted"> ({activity.model ?? 'Claude'})</span>
          </li>
          <li>
            <span className="ig-badge ig-badge-y">{activity.readers ?? 'Several'}</span> readers
            side by side, from the Reading step on
          </li>
          <li>
            <span className="ig-badge ig-badge-g">⚙</span> extract.py: renders, cuts and assembles
          </li>
        </ul>
        <p className="ig-muted">
          {status.state === 'running' ? 'Cost so far' : 'Cost'} {cost(status)}, at list price.
        </p>
      </Card>
    </>
  )
}
