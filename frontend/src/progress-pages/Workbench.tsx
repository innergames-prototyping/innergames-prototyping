import type { Design } from '../progress/types'
import type { PageProps } from './types'
import { Bar, Card, Shell } from './parts'
import {
  STAGES,
  count,
  cost,
  currentStage,
  gameName,
  latest,
  minutes,
  plain,
  remaining,
  runState,
  timeOfDay,
  readyAround,
} from './words'

function designState(d: Design, rereading: boolean) {
  if (d.flagged) return 'flagged'
  if (d.reads >= 2) return rereading ? 'reread' : 'read'
  if (d.reads === 1) return 'reading'
  return 'waiting'
}

// Page 3: the game's own material on a workbench: your files, what was cut out, what it understood.
export function Workbench({ status, progress, activity, fileUrl }: PageProps) {
  const now = currentStage(progress)
  const done = runState(status, progress)
  const looking = new Set(progress.looking_at.map((l) => l.path))
  const designs = count(progress, 'designs')
  const regions = count(progress, 'regions')
  const cutOut = activity.events
    .filter((e) => e.kind === 'files' && e.text.includes('cut out'))
    .at(-1)
  const rereading = now >= 3 && activity.events.some((e) => e.stage >= 3 && e.kind === 'reads')
  const flagLines = activity.events.filter((e) => e.kind === 'check').at(-1)
  const stageText = now < STAGES.length ? STAGES[now].name : 'Finished'
  return (
    <Shell
      title={gameName(status, activity)}
      subtitle="Your files on the workbench: what the AI cut out of them and what it understood so far."
    >
      <Card className="ig-bench-top">
        <div className="ig-bench-status">
          <div>
            <span className="ig-badge">{Math.min(now + 1, 5)}</span> <strong>{stageText}</strong>
            <span className="ig-muted"> · step {Math.min(now + 1, 5)} of 5</span>
          </div>
          <div className="ig-num">
            <strong>
              {done
                ? `Done in ${minutes(activity.estimate.elapsed)}`
                : remaining(activity.estimate)}
            </strong>
            <span className="ig-muted">
              {' '}
              · {done ? '' : `${minutes(activity.estimate.elapsed)} so far · `}
              {cost(status)}
            </span>
          </div>
        </div>
        <div className="ig-five">
          {STAGES.map((s, i) => (
            <div key={i} className={i < now ? 'ig-five-done' : i === now ? 'ig-five-now' : ''}>
              <div className="ig-five-bar" />
              <span>{s.short}</span>
            </div>
          ))}
        </div>
        {!done && (
          <p className="ig-muted ig-small">
            {readyAround(activity.estimate)}. {activity.estimate.basis}.
          </p>
        )}
      </Card>

      <div className="ig-bench">
        <Card
          title="1. Your files"
          extra={
            <span className="ig-muted">
              {activity.sources.reduce((a, s) => a + s.pages, 0) || '…'} pages
            </span>
          }
        >
          {activity.sources.length === 0 && (
            <p className="ig-muted">Turning the PDF pages into images…</p>
          )}
          {activity.sources.map((s) => (
            <figure
              key={s.name}
              className={`ig-source ${s.image && looking.has(s.image) ? 'ig-looking' : ''}`}
            >
              {s.image && <img src={fileUrl(s.image)} alt="" />}
              <figcaption>
                <strong>{s.name}</strong>
                <span className="ig-muted"> {s.pages} pages</span>
              </figcaption>
            </figure>
          ))}
          {progress.looking_at.length > 0 && (
            <div className="ig-eye">
              <strong>The AI is looking at</strong>
              <div className="ig-thumbs">
                {progress.looking_at.slice(0, 6).map((l) => (
                  <img key={l.path} src={fileUrl(l.path)} alt={l.label} title={l.label} />
                ))}
              </div>
            </div>
          )}
        </Card>

        <Card
          title="2. Cut out"
          extra={
            <span className="ig-muted">
              {progress.designs.length
                ? `${progress.designs.length} designs`
                : cutOut
                  ? cutOut.text.split(' ')[0] + ' pieces'
                  : ''}
            </span>
          }
        >
          {progress.designs.length === 0 && !cutOut && (
            <p className="ig-muted">Nothing cut out yet.</p>
          )}
          {progress.designs.length === 0 && cutOut && (
            <div className="ig-grid">
              {cutOut.images.map((img) => (
                <img key={img} src={fileUrl(img)} alt="" className="ig-piece ig-piece-waiting" />
              ))}
            </div>
          )}
          {progress.designs.length > 0 && (
            <>
              <div className="ig-grid">
                {progress.designs.map((d) => {
                  const state = designState(d, rereading)
                  return (
                    <div
                      key={d.id}
                      className={`ig-piece ig-piece-${state}`}
                      title={`${d.id}: ${d.title ?? ''}`}
                    >
                      <img src={fileUrl(d.image)} alt="" />
                      {d.copies > 1 && <span className="ig-copies">×{d.copies}</span>}
                    </div>
                  )
                })}
              </div>
              <div className="ig-key">
                <span className="ig-piece-waiting">not read yet</span>
                <span className="ig-piece-reading">read once</span>
                <span className="ig-piece-read">read twice</span>
                <span className="ig-piece-flagged">to look at</span>
              </div>
              {designs && (
                <div className="ig-mini-bars">
                  <div>
                    <span>Read twice</span>
                    <Bar done={designs.done} total={designs.total} />
                    <span className="ig-num">
                      {designs.done} / {designs.total}
                    </span>
                  </div>
                </div>
              )}
            </>
          )}
        </Card>

        <Card title="3. What it understood">
          {activity.kinds.length === 0 && (
            <p className="ig-muted">No kinds of component decided yet.</p>
          )}
          <ul className="ig-kinds">
            {activity.kinds.map((k) => (
              <li key={k.id}>
                <div className="ig-kind-head">
                  <strong>{k.name}</strong>
                  <span className="ig-muted ig-num">
                    {k.copies
                      ? `${k.copies} found`
                      : k.in_rules
                        ? `${k.in_rules} in the rules`
                        : ''}
                  </span>
                </div>
                <div className="ig-muted ig-small">
                  {k.examples.length
                    ? k.examples.map((t) => `“${plain(t, 40)}”`).join(', ')
                    : plain(k.description, 90)}
                </div>
              </li>
            ))}
          </ul>
          {regions && (
            <div className="ig-rules">
              <div className="ig-kind-head">
                <strong>Rulebook</strong>
                <span className="ig-muted ig-num">
                  {regions.done} / {regions.total} blocks
                </span>
              </div>
              <Bar done={regions.done} total={regions.total} tone="yellow" />
              {progress.regions
                .filter((r) => r.text)
                .slice(-2)
                .map((r) => (
                  <p key={r.index} className="ig-rule-text">
                    {plain(r.text, 140)}
                  </p>
                ))}
            </div>
          )}
          {flagLines && (
            <div className="ig-sure">
              <strong>To look at afterwards</strong>
              <p>{flagLines.text.replace(/^\d+ things to look at: /, '')}</p>
            </div>
          )}
        </Card>
      </div>

      <Card title="Latest">
        <ul className="ig-ticker">
          {latest(activity, 4).map((e, i) => (
            <li key={i}>
              <time>{timeOfDay(e.at)}</time>{' '}
              {e.kind === 'says' ? `The AI: “${plain(e.text, 200)}”` : e.text}
            </li>
          ))}
        </ul>
      </Card>
    </Shell>
  )
}
