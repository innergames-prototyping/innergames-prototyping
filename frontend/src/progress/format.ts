import type { RunStatus } from './types'

export function minutes(from: string, to?: string | null) {
  const seconds = Math.max(
    0,
    Math.round(((to ? Date.parse(to) : Date.now()) - Date.parse(from)) / 1000),
  )
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

export function ago(at: string) {
  const seconds = Math.max(0, Math.round((Date.now() - Date.parse(at)) / 1000))
  return seconds < 60 ? `${seconds}s ago` : `${Math.floor(seconds / 60)} min ago`
}

export function cost(status: RunStatus) {
  return `$${(status.agent_cost_usd + status.reads_cost_usd).toFixed(2)}`
}
