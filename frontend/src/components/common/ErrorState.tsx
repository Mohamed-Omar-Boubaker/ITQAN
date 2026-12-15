import { toApiError } from '@/lib/api-client'

export function ErrorState({ error, title = 'Something went wrong' }: { error: unknown; title?: string }) {
  const e = toApiError(error)
  return (
    <div role="alert" className="rounded-lg border border-bad p-4">
      <h2 className="font-semibold text-bad">{title}</h2>
      <p className="mt-1 text-sm">{e.message}</p>
      <p className="mt-1 text-xs text-muted">Code: {e.code}{e.traceId ? ` · Trace: ${e.traceId}` : ''}</p>
    </div>
  )
}
