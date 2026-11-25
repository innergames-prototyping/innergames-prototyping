import type { Count, Stage } from './types'

export function ProgressBar({
  done,
  total,
  label,
}: {
  done: number
  total: number | null
  label?: string
}) {
  const known = total !== null && total > 0
  return (
    <div
      className="pg-bar"
      role="progressbar"
      aria-label={label}
      aria-valuenow={done}
      aria-valuemax={total ?? undefined}
    >
      <div
        className={known ? 'pg-bar-fill' : 'pg-bar-fill pg-bar-unknown'}
        style={known ? { width: `${(100 * done) / total}%` } : undefined}
      />
    </div>
  )
}

export function CountRow({ count }: { count: Count }) {
  return (
    <div className="pg-count">
      <span>{count.label}</span>
      {count.total !== null ? (
        <ProgressBar done={count.done} total={count.total} label={count.label} />
      ) : (
        <span />
      )}
      <span className="pg-num">
        {count.done}
        {count.total !== null && <> / {count.total}</>}
      </span>
    </div>
  )
}

export function StageStrip({ stages }: { stages: Stage[] }) {
  return (
    <ol className="pg-strip">
      {stages.map((s) => (
        <li key={s.id} className={`pg-strip-${s.state}`}>
          {s.name}
        </li>
      ))}
    </ol>
  )
}
