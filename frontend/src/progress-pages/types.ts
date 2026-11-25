// GET /api/extractions/<id>/activity (backend/app/extraction/activity.py).
import type { Progress, RunStatus } from '../progress/types'

export type EventKind =
  'says' | 'runs' | 'result' | 'looks' | 'notes' | 'files' | 'reads' | 'check' | 'delivered'

export type RunEvent = {
  at: string
  stage: number
  kind: EventKind
  text: string
  detail: string
  images: string[]
  target: string | null
}

export type Kind = {
  id: string
  name: string
  description: string
  designs: number
  copies: number
  examples: string[]
  in_rules: number | null
}

export type StageTime = { low: number; mid: number; high: number; took: number | null }

export type Estimate = {
  elapsed: number
  low: number
  high: number
  basis: string
  stages: StageTime[]
  over: boolean
}

export type Source = { name: string; pages: number; image: string | null }

export type Activity = {
  title: string | null
  sources: Source[]
  events: RunEvent[]
  kinds: Kind[]
  estimate: Estimate
  readers: number | null
  model: string | null
}

export type PageProps = {
  status: RunStatus
  progress: Progress
  activity: Activity
  fileUrl: (path: string) => string
}
