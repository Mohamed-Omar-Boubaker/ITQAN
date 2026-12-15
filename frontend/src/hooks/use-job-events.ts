import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { openJobEvents } from '@/lib/sse'

/** Invalidate job queries whenever the backend pushes a job event. */
export function useJobEvents() {
  const qc = useQueryClient()
  useEffect(() => openJobEvents(() => void qc.invalidateQueries({ queryKey: ['jobs'] })), [qc])
}
