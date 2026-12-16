import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { cancelJob, getJob, getJobLogs, retryJob } from '@/services/jobs.service'
import type { JobLogPage } from '@/types/jobs'
import { GenerationEvaluationDashboard } from '@/components/evaluation/GenerationEvaluationDashboard'
import { BenchmarkResultsDashboard } from '@/components/benchmark/BenchmarkResultsDashboard'
import { OptimizationResultsDashboard } from '@/components/quantization/OptimizationResultsDashboard'
import { DownloadResultsDashboard } from '@/components/common/DownloadResultsDashboard'
import { StructuredDataTable } from '@/components/common/StructuredDataTable'

export default function JobDetailsPage() {
  const { id = '' } = useParams()
  const [logCursor, setLogCursor] = useState(0)
  const [logEntries, setLogEntries] = useState<JobLogPage['entries']>([])
  const client = useQueryClient()
  const navigate = useNavigate()
  const job = useQuery({ queryKey: ['jobs', id], queryFn: () => getJob(id), enabled: Boolean(id), refetchInterval: 3000 })
  const logs = useQuery({ queryKey: ['jobs', id, 'logs', logCursor], queryFn: () => getJobLogs(id, logCursor), enabled: Boolean(id), refetchInterval: 3000 })
  const cancel = useMutation({ mutationFn: cancelJob, onSuccess: () => client.invalidateQueries({ queryKey: ['jobs', id] }) })
  const retry = useMutation({ mutationFn: retryJob, onSuccess: (next) => { void client.invalidateQueries({ queryKey: ['jobs'] }); navigate(`/jobs/${next.id}`) } })
  useEffect(() => { setLogCursor(0); setLogEntries([]) }, [id])
  useEffect(() => {
    if (!logs.data) return
    if (logs.data.entries.length) setLogEntries((current) => {
      const known = new Set(current.map((entry) => `${entry.ts ?? entry.timestamp}\u0000${entry.level}\u0000${entry.message}`))
      return [...current, ...logs.data!.entries.filter((entry) => {
        const key = `${entry.ts ?? entry.timestamp}\u0000${entry.level}\u0000${entry.message}`
        if (known.has(key)) return false
        known.add(key)
        return true
      })]
    })
    if (logs.data.next !== logCursor) setLogCursor(logs.data.next)
  }, [logs.data, logCursor])
  if (job.isPending) return <LoadingState label="Loading job…" />
  if (job.isError) return <ErrorState error={job.error} title="Could not load this job" />
  const value = job.data
  return <section className="space-y-5">
    <Link className="text-sm text-accent hover:underline" to="/jobs">← Back to jobs</Link>
    <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-sm text-muted">{value.jobType.toLocaleLowerCase()} job</p><h1 className="break-all text-xl font-semibold">{value.id}</h1></div>
      {(value.status === 'FAILED' || value.status === 'CANCELLED') && ['OPTIMIZE', 'EVALUATE', 'BENCHMARK', 'OLLAMA_PULL', 'HF_DOWNLOAD'].includes(value.jobType) && <button type="button" onClick={() => retry.mutate(value.id)} disabled={retry.isPending} className="rounded-md border border-accent px-3 py-2 text-sm text-accent disabled:opacity-50">{retry.isPending ? 'Preparing retry…' : 'Retry with saved settings'}</button>}
      {!['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(value.status) && <button type="button" onClick={() => cancel.mutate(value.id)} className="rounded-md border border-bad px-3 py-2 text-sm text-bad">Cancel job</button>}
    </div>
    {value.retryOfJobId && <p className="text-sm text-muted">Retry of <Link className="text-accent underline" to={`/jobs/${value.retryOfJobId}`}>{value.retryOfJobId}</Link></p>}
    {retry.isError && <ErrorState error={retry.error} title="Could not safely retry this job" />}
    <div className="rounded-lg border border-line bg-surface p-4"><p>Status: <strong>{value.status}</strong></p><p className="mt-1 text-sm text-muted">Stage: {value.stage ?? '—'}</p>
      {value.progress != null && <div className="mt-3"><progress className="h-3 w-full" max={100} value={value.progress} aria-label={`Progress ${value.progress}%`} /><p className="text-right text-xs text-muted">{value.progress.toFixed(1)}%</p></div>}
      {value.errorMessage && <p role="alert" className="mt-3 text-sm text-bad">{value.errorCode}: {value.errorMessage}</p>}
    </div>
    {value.jobType === 'EVALUATE' && value.result?.kind === 'generation_evaluation' && <GenerationEvaluationDashboard logs={{ entries: logEntries, next: logCursor }} finalResult={value.result} />}
    {value.jobType === 'BENCHMARK' && value.result?.kind === 'benchmark' && <BenchmarkResultsDashboard result={value.result} />}
    {value.jobType === 'OPTIMIZE' && Boolean(value.result?.output_info) && <OptimizationResultsDashboard result={value.result!} />}
    {['HF_DOWNLOAD', 'OLLAMA_PULL'].includes(value.jobType) && value.result && <DownloadResultsDashboard result={value.result} />}
    {value.jobType === 'EVALUATE' && value.result?.kind === 'generation_evaluation' && typeof value.result.samples_file === 'string' && <a className="inline-flex rounded-md border border-line px-3 py-2 text-sm hover:bg-bg" href={`/api/v1/jobs/${value.id}/samples`}>Download saved prompt and generation samples</a>}
    {value.result && <details className="rounded-lg border border-line bg-surface p-4"><summary className="cursor-pointer font-medium">Additional result details</summary><div className="mt-3"><StructuredDataTable value={value.result} label="Result field" maxRows={120} /></div></details>}
    <div className="rounded-lg border border-line bg-surface p-4"><h2 className="font-semibold">Job logs</h2>
      {logs.isError && <ErrorState error={logs.error} title="Could not load job logs" />}
      {logEntries.length === 0 && <p className="mt-2 text-sm text-muted">No log entries yet.</p>}
      <ul className="mt-2 max-h-[28rem] space-y-1 overflow-auto font-mono text-xs">{logEntries.map((entry, index) => <li key={`${entry.ts ?? entry.timestamp}-${index}`}><span className="text-muted">{entry.ts ?? entry.timestamp} [{entry.level}]</span> {entry.message.startsWith('EVAL_SAMPLE ') ? `Evaluation sample · ${entry.message.slice('EVAL_SAMPLE '.length)}` : entry.message}</li>)}</ul>
    </div>
  </section>
}
