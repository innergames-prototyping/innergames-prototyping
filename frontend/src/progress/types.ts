// The shapes of GET /api/extractions/<id> and GET /api/extractions/<id>/progress
// (backend/app/extraction/runs.py and progress.py).

export type RunState = 'running' | 'done' | 'failed' | 'cancelled' | 'interrupted'

export type RunStatus = {
  id: string
  state: RunState
  files: string[]
  started: string
  finished: string | null
  activity: string
  agent_cost_usd: number
  reads_cost_usd: number
  reply: string
  error: string
  results: string[]
}

export type Stage = {
  id: 'survey' | 'layout' | 'read' | 'resolve' | 'deliver'
  name: string
  state: 'done' | 'active' | 'waiting'
  since: string | null
}

export type Count = { id: string; label: string; done: number; total: number | null }

export type Look = { path: string; label: string }

export type Read = { target: string; image: string | null; summary: string; at: string }

export type Design = {
  id: string
  image: string
  copies: number
  reads: number
  kind: string | null
  title: string | null
  flagged: boolean
}

export type Region = {
  index: number
  image: string | null
  reads: number
  proofreads: number
  text: string
}

export type Progress = {
  stages: Stage[]
  activity: string
  looking_at: Look[]
  counts: Count[]
  recent_reads: Read[]
  designs: Design[]
  regions: Region[]
  finished: boolean
}

// What every view gets: the run, how far it is, and how to turn a path in either into a URL.
export type ProgressViewProps = {
  status: RunStatus
  progress: Progress
  fileUrl: (path: string) => string
}
