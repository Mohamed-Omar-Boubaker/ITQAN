import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { RefreshCw, Trash2 } from 'lucide-react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { cancelJob, deleteJobHistory, getJobHistory } from '@/services/jobs.service'

function stateClass(status: string) {
  if (status === 'SUCCEEDED') return 'text-ok'
  if (status === 'FAILED' || status === 'CANCELLED') return 'text-bad'
  return 'text-warn'
}

export default function JobsPage() {
  const client = useQueryClient()
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const jobs = useQuery({ queryKey: ['job-history', page], queryFn: () => getJobHistory(page), refetchInterval: 5000 })
  const pageIds = useMemo(() => (jobs.data?.content ?? []).filter((job) => ['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(job.status)).map((job) => job.id), [jobs.data])
  const pageSelected = pageIds.length > 0 && pageIds.every((id) => selected.has(id))
  const cancel = useMutation({ mutationFn: cancelJob, onSuccess: () => {
    void client.invalidateQueries({ queryKey: ['jobs'] })
    void client.invalidateQueries({ queryKey: ['job-history'] })
  } })
  const remove = useMutation({ mutationFn: deleteJobHistory, onSuccess: (_, ids) => {
    setSelected(new Set())
    const remaining = Math.max(0, (jobs.data?.totalElements ?? 0) - ids.length)
    setPage((current) => Math.min(current, Math.max(0, Math.ceil(remaining / (jobs.data?.size ?? 50)) - 1)))
    void client.invalidateQueries({ queryKey: ['job-history'] })
    void client.invalidateQueries({ queryKey: ['jobs'] })
    ids.forEach((id) => client.removeQueries({ queryKey: ['jobs', id] }))
  } })
  const togglePage = () => setSelected((current) => {
    const next = new Set(current)
    if (pageSelected) pageIds.forEach((id) => next.delete(id))
    else pageIds.forEach((id) => next.add(id))
    return next
  })
  const deleteSelected = () => {
    const ids = [...selected]
    if (ids.length && window.confirm(`Delete ${ids.length} selected job record${ids.length === 1 ? '' : 's'}? Its job logs will also be deleted. Resulting models and evaluation history are kept.`)) remove.mutate(ids)
  }
  return <section className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-sm text-muted">Complete durable processing history</p><h1 className="text-2xl font-semibold">Jobs</h1></div><div className="flex flex-wrap items-center gap-2"><button type="button" onClick={() => void jobs.refetch()} disabled={jobs.isFetching} className="inline-flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm hover:bg-surface"><RefreshCw size={15} className={jobs.isFetching ? 'animate-spin' : ''} />Fetch latest history</button><button type="button" onClick={deleteSelected} disabled={!selected.size || remove.isPending} className="inline-flex items-center gap-2 rounded-md bg-bad px-3 py-2 text-sm font-semibold text-white disabled:opacity-45"><Trash2 size={15} />Delete selected {selected.size ? `(${selected.size})` : ''}</button></div></div>
    {remove.isError && <ErrorState error={remove.error} title="Could not delete selected jobs" />}
    {jobs.isPending && <LoadingState label="Loading jobs…" />}
    {jobs.isError && <ErrorState error={jobs.error} title="Could not load jobs" />}
    {jobs.data?.totalElements === 0 && <EmptyState title="No jobs yet">Optimization jobs will appear here as soon as you start one.</EmptyState>}
    {!!jobs.data?.totalElements && <div className="space-y-3">
      <div className="flex items-center justify-between text-sm text-muted"><span>{jobs.data.totalElements.toLocaleString()} durable job(s)</span><span>Page {jobs.data.page + 1} of {Math.max(1, jobs.data.totalPages)}</span></div>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[680px] text-left text-sm"><thead className="border-b border-line text-xs uppercase text-muted"><tr>
          <th className="w-12 px-4 py-3"><input type="checkbox" aria-label="Select all deletable jobs on this page" checked={pageSelected} disabled={!pageIds.length} onChange={togglePage} /></th><th className="px-4 py-3">Job</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Progress</th><th className="px-4 py-3">Created</th><th className="px-4 py-3">Action</th>
        </tr></thead><tbody className="divide-y divide-line">{jobs.data.content.map((job) => <tr key={job.id}>
          <td className="px-4 py-3"><input type="checkbox" aria-label={`Select ${job.jobType.toLocaleLowerCase()} job ${job.id.slice(0, 8)}`} checked={selected.has(job.id)} disabled={!['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(job.status)} onChange={(event) => setSelected((current) => { const next = new Set(current); event.target.checked ? next.add(job.id) : next.delete(job.id); return next })} /></td>
          <td className="px-4 py-3"><Link className="font-medium text-accent hover:underline" to={`/jobs/${job.id}`}>{job.jobType.toLocaleLowerCase()} · {job.id.slice(0, 8)}</Link><div className="text-xs text-muted">{job.stage}</div>{job.retryOfJobId && <div className="text-xs text-muted">Retry of {job.retryOfJobId.slice(0, 8)}</div>}</td>
          <td className={`px-4 py-3 font-medium ${stateClass(job.status)}`}>{job.status.toLocaleLowerCase()}</td>
          <td className="px-4 py-3">{job.progress == null ? 'In progress' : `${job.progress.toFixed(1)}%`}{job.progress != null && <progress className="ml-2 h-2 w-24 align-middle" max={100} value={job.progress} aria-label={`Progress ${job.progress}%`} />}</td>
          <td className="px-4 py-3">{new Date(job.createdAt).toLocaleString()}</td>
          <td className="px-4 py-3">{['QUEUED', 'VALIDATING', 'RUNNING'].includes(job.status) && <button type="button" onClick={() => cancel.mutate(job.id)} disabled={cancel.isPending} className="text-bad underline">Cancel</button>}</td>
        </tr>)}</tbody></table>
      </div>
      <div className="flex justify-end gap-2"><button type="button" disabled={page === 0 || jobs.isFetching} onClick={() => setPage((value) => Math.max(0, value - 1))} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">Previous</button><button type="button" disabled={!jobs.data || page + 1 >= jobs.data.totalPages || jobs.isFetching} onClick={() => setPage((value) => value + 1)} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">Next</button></div>
    </div>}
  </section>
}
