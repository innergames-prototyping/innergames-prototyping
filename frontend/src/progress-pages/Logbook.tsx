import type { PageProps, RunEvent } from './types'
import { Bar, Card, Shell } from './parts'
import {
  ACTORS,
  STAGES,
  cost,
  count,
  currentStage,
  gameName,
  minutes,
  plain,
  readyAround,
  remaining,
  runState,
  timeOfDay,
} from './words'

type Entry = { kind: RunEvent['kind']; at: string; events: RunEvent[] }

// Consecutive reads become one entry: there are hundreds of them.
function entries(events: RunEvent[]): Entry[] {
  const out: Entry[] = []
  for (const e of events) {
    const prev = out.at(-1)
    if (e.kind === 'reads' && prev?.kind === 'reads') {
      prev.events.push(e)
      prev.at = e.at
    } else out.push({ kind: e.kind, at: e.at, events: [e] })
  }
  return out
}

// Page 2: the run as a logbook, everything the AI and its tools did, in plain words.
export function Logbook({ status, progress, activity, fileUrl }: PageProps) {
  const now = currentStage(progress)
  const done = runState(status, progress)
  const designs = count(progress, 'designs')
  const chapters = STAGES.map((stage, i) => ({
    stage,
    i,
    entries: entries(activity.events.filter((e) => e.stage === i)),
  })).filter((c) => c.i <= now && (c.entries.length || c.i === now))
  return (
    <Shell
      title="What is happening, step by step"
      subtitle={`${gameName(status, activity)}. Everything the AI does, newest on top. Open a line for the technical detail.`}
      aside={<Legend {...{ status, progress, activity, fileUrl }} />}
    >
      <Card className="ig-strip">
        <div className="ig-chips">
          {STAGES.map((s, i) => (
            <span
              key={i}
              className={`ig-chip ${i < now ? 'ig-chip-done' : i === now ? 'ig-chip-now' : ''}`}
            >
              {i + 1}. {s.short}
            </span>
          ))}
        </div>
        <div className="ig-strip-row">
          <Bar
            done={activity.estimate.elapsed}
            total={
              done
                ? activity.estimate.elapsed
                : activity.estimate.elapsed + (activity.estimate.low + activity.estimate.high) / 2
            }
          />
          <span className="ig-num">
            <strong>
              {done
                ? `Done in ${minutes(activity.estimate.elapsed)}`
                : remaining(activity.estimate)}
            </strong>
            <span className="ig-muted">
              {' '}
              · {done ? '' : `${minutes(activity.estimate.elapsed)} so far · `}
              {cost(status)}
              {designs && ` · ${designs.done}/${designs.total} cards read`}
            </span>
          </span>
        </div>
        {!done && (
          <p className="ig-muted ig-small">
            {readyAround(activity.estimate)}. {activity.estimate.basis}.
          </p>
        )}
      </Card>

      {[...chapters].reverse().map(({ stage, i, entries }) => (
        <Card
          key={i}
          className={i === now ? 'ig-chapter ig-chapter-now' : 'ig-chapter'}
          title={
            <>
              <span className="ig-badge">{i + 1}</span> {stage.name}
            </>
          }
          extra={
            <span className="ig-muted ig-num">
              {progress.stages[i].since ? `from ${timeOfDay(progress.stages[i].since!)}` : ''}
              {i === now ? ' · now' : ''}
            </span>
          }
        >
          {i === now && <p className="ig-explain">{stage.explain}</p>}
          <ul className="ig-log">
            {[...entries].reverse().map((entry, j) => (
              <LogLine
                key={entry.at + j}
                entry={entry}
                fileUrl={fileUrl}
                open={i === now && j === entries.length - 1}
              />
            ))}
            {entries.length === 0 && <li className="ig-muted">Starting…</li>}
          </ul>
        </Card>
      ))}
    </Shell>
  )
}

function LogLine({
  entry,
  fileUrl,
}: {
  entry: Entry
  fileUrl: (p: string) => string
  open: boolean
}) {
  const e = entry.events[0]
  if (entry.kind === 'reads') {
    const reads = entry.events
    const cards = reads.filter((r) => !r.target?.startsWith('region'))
    const rules = reads.length - cards.length
    const shown = reads.slice(-8).reverse()
    return (
      <li className="ig-line ig-line-reads">
        <time>{timeOfDay(entry.at)}</time>
        <span className="ig-actor ig-actor-reads">Readers</span>
        <div>
          <p>
            Finished {reads.length} {reads.length === 1 ? 'read' : 'reads'}
            {cards.length > 0 &&
              rules > 0 &&
              ` (${cards.length} of cards, ${rules} of rules blocks)`}
            {rules === 0 ? ' of cards' : cards.length === 0 ? ' of rules blocks' : ''}. The latest:
          </p>
          <div className="ig-reads">
            {shown.map((r, k) => (
              <figure key={k} title={r.detail}>
                {r.images[0] && <img src={fileUrl(r.images[0])} alt="" />}
                <figcaption>
                  <span className="ig-muted">{r.target}</span> {plain(r.text, 60)}
                </figcaption>
              </figure>
            ))}
          </div>
        </div>
      </li>
    )
  }
  const quote = e.kind === 'says'
  return (
    <li className={`ig-line ig-line-${e.kind}`}>
      <time>{timeOfDay(e.at)}</time>
      <span className={`ig-actor ig-actor-${e.kind}`}>{ACTORS[e.kind]}</span>
      <div>
        {quote ? <blockquote>{plain(e.text, 420)}</blockquote> : <p>{e.text}</p>}
        {e.images.length > 0 && (
          <div className="ig-thumbs">
            {e.images.slice(0, 8).map((img) => (
              <img key={img} src={fileUrl(img)} alt="" />
            ))}
            {e.images.length > 8 && <span className="ig-muted">+{e.images.length - 8}</span>}
          </div>
        )}
        {e.detail && (
          <details>
            <summary>Technical detail</summary>
            <pre>{e.detail}</pre>
          </details>
        )}
      </div>
    </li>
  )
}

function Legend({ activity }: PageProps) {
  return (
    <>
      <Card title="Who you see in the log">
        <dl className="ig-legend">
          <dt>
            <span className="ig-actor ig-actor-says">The AI</span>
          </dt>
          <dd>
            One AI ({activity.model ?? 'Claude'}) leads the run: it decides how to cut the pages,
            what kinds of card the game has, and checks the result.
          </dd>
          <dt>
            <span className="ig-actor ig-actor-reads">Readers</span>
          </dt>
          <dd>
            {activity.readers ?? 'Several'} smaller AI calls that work side by side. Each reads one
            card or one block of rules and reports what is printed on it.
          </dd>
          <dt>
            <span className="ig-actor ig-actor-result">The tool</span>
          </dt>
          <dd>
            extract.py, a program the AI runs: it renders pages, cuts out cards and builds the
            result.
          </dd>
        </dl>
      </Card>
      <Card title="Words you will see">
        <dl className="ig-legend">
          <dt>Design</dt>
          <dd>One unique card. Ten identical cards are one design.</dd>
          <dt>Kind</dt>
          <dd>A type of component, such as Kanskaart or Spelbord.</dd>
          <dt>Rules block</dt>
          <dd>A part of a rulebook page that is transcribed on its own.</dd>
          <dt>Things to look at</dt>
          <dd>Places where readers disagreed or the PDF's text differs: start the review there.</dd>
        </dl>
      </Card>
    </>
  )
}
