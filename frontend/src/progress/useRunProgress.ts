import { useEffect, useState } from 'react'
import type { Progress, RunStatus } from './types'

const api = '/api/extractions'

export function fileUrl(runId: string, path: string) {
  return `${api}/${runId}/files/${path.split('/').map(encodeURIComponent).join('/')}`
}

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status} ${await res.text()}`)
  return res.json()
}

// Polls the run and its progress every `intervalMs` while it runs, and once more when it ends.
export function useRunProgress(runId: string, intervalMs = 2000) {
  const [status, setStatus] = useState<RunStatus | null>(null)
  const [progress, setProgress] = useState<Progress | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const [s, p] = await Promise.all([
          getJson<RunStatus>(`${api}/${runId}`),
          getJson<Progress>(`${api}/${runId}/progress`),
        ])
        if (stopped) return
        setStatus(s)
        setProgress(p)
        setError(null)
        if (s.state === 'running') timer = setTimeout(poll, intervalMs)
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

  return { status, progress, error, fileUrl: (path: string) => fileUrl(runId, path) }
}
