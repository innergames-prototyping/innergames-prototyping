import { useEffect, useState } from 'react'
import type { Progress, RunStatus } from '../progress/types'
import { fileUrl } from '../progress/useRunProgress'
import type { Activity } from './types'

const api = '/api/extractions'

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status}`)
  return res.json()
}

// Polls the run, its progress and its activity while it runs, and once more when it ends.
export function useRun(runId: string, intervalMs = 2000) {
  const [data, setData] = useState<{ status: RunStatus; progress: Progress; activity: Activity }>()
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const [status, progress, activity] = await Promise.all([
          getJson<RunStatus>(`${api}/${runId}`),
          getJson<Progress>(`${api}/${runId}/progress`),
          getJson<Activity>(`${api}/${runId}/activity`),
        ])
        if (stopped) return
        setData({ status, progress, activity })
        setError(null)
        if (status.state === 'running') timer = setTimeout(poll, intervalMs)
      } catch (e) {
        if (stopped) return
        setError((e as Error).message)
        timer = setTimeout(poll, intervalMs * 2)
      }
    }
    poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [runId, intervalMs])

  return { data, error, fileUrl: (path: string) => fileUrl(runId, path) }
}
