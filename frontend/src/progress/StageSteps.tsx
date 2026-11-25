import { CountRow } from './parts'
import { cost, minutes } from './format'
import type { ProgressViewProps } from './types'

// View 1: the five rounds of the skill as steps, with a bar for everything that can be counted.
// Text first and small; fits above or beside other content.
export function StageSteps({ status, progress }: ProgressViewProps) {
  const active = progress.stages.find((s) => s.state === 'active')
  return (
    <section className="pg-steps">
      <ol>
        {progress.stages.map((s, i) => (
          <li key={s.id} className={`pg-step pg-step-${s.state}`}>
            <span className="pg-step-dot">{s.state === 'done' ? '✓' : i + 1}</span>
            <span>{s.name}</span>
          </li>
        ))}
      </ol>
      <p className="pg-meta">
        {status.state === 'running' && active ? (
          <>
            <strong>{active.name}</strong>
            {active.since && <> for {minutes(active.since)}</>} · {minutes(status.started)} in total
            · {cost(status)} so far
          </>
        ) : (
          <>
            <strong>{status.state}</strong> after {minutes(status.started, status.finished)} ·{' '}
            {cost(status)}
          </>
        )}
      </p>
      {status.state === 'running' && progress.activity && (
        <p className="pg-activity">{progress.activity}</p>
      )}
      <div className="pg-counts">
        {progress.counts.map((c) => (
          <CountRow key={c.id} count={c} />
        ))}
      </div>
    </section>
  )
}
