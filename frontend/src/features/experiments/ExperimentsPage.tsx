import { useMemo, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { ExperimentMetricComparison } from '@/components/benchmark/ExperimentMetricComparison'
import { listJobs } from '@/services/jobs.service'
import { listModels } from '@/services/models.service'
import { createExperiment, deleteExperiment, exportExperimentComparison, listExperimentJobs, listExperiments, updateExperiment, type ExperimentArtifactRole, type SaveExperimentRequest } from '@/services/experiments.service'
import type { JobSummary } from '@/types/jobs'

type Row = { jobId: string; jobType: string; createdAt: string; fingerprint: string | null; config: unknown; metrics: Record<string, unknown>; model: unknown }
type MemberDraft = Record<string, ExperimentArtifactRole>

function downloadBlob(name: string, content: Blob) {
  const url = URL.createObjectURL(content)
  const link = document.createElement('a'); link.href = url; link.download = name; link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function readComparisonMetrics(result: Record<string, unknown> | null): Record<string, unknown> {
  if (!result) return {}
  if (result.metrics && typeof result.metrics === 'object' && !Array.isArray(result.metrics)) return result.metrics as Record<string, unknown>
  const models = result.models && typeof result.models === 'object' && !Array.isArray(result.models) ? result.models as Record<string, unknown> : {}
  const metrics: Record<string, unknown> = {}
  for (const [modelId, modelValue] of Object.entries(models)) {
    const model = modelValue && typeof modelValue === 'object' && !Array.isArray(modelValue) ? modelValue as Record<string, unknown> : {}
    const label = typeof model.display_name === 'string' ? model.display_name : modelId.slice(0, 8)
    for (const [task, taskValue] of Object.entries(model.tasks && typeof model.tasks === 'object' ? model.tasks as Record<string, unknown> : {})) {
      const score = taskValue && typeof taskValue === 'object' ? (taskValue as Record<string, unknown>).score : null
      if (score) metrics[`${label}.${task}.score`] = score
    }
    for (const [name, value] of Object.entries(model.performance && typeof model.performance === 'object' ? model.performance as Record<string, unknown> : {})) metrics[`${label}.${name}`] = value
    if (typeof model.file_size_bytes === 'number') metrics[`${label}.file_size_bytes`] = model.file_size_bytes
    if (typeof model.peak_rss_bytes === 'number') metrics[`${label}.peak_rss_bytes`] = model.peak_rss_bytes
  }
  return metrics
}

export default function ExperimentsPage() {
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<string[]>([])
  const [name, setName] = useState('')
  const [notes, setNotes] = useState('')
  const [members, setMembers] = useState<MemberDraft>({})
  const [jobIds, setJobIds] = useState<string[]>([])
  const [pinnedJobs, setPinnedJobs] = useState<JobSummary[]>([])
  const [editingId, setEditingId] = useState<string | null>(null)
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: listJobs, retry: false, refetchInterval: 5000 })
  const models = useQuery({ queryKey: ['models'], queryFn: listModels, retry: false })
  const savedExperiments = useQuery({ queryKey: ['experiments'], queryFn: listExperiments, retry: false })
  const save = useMutation({
    mutationFn: (request: SaveExperimentRequest) => editingId ? updateExperiment(editingId, request) : createExperiment(request),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['experiments'] })
      setEditingId(null); setName(''); setNotes(''); setMembers({}); setJobIds([]); setPinnedJobs([])
    },
  })
  const remove = useMutation({
    mutationFn: deleteExperiment,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['experiments'] }),
  })
  const loadExperimentJobs = useMutation({
    mutationFn: listExperimentJobs,
    onSuccess: (linkedJobs) => {
      setPinnedJobs(linkedJobs)
      setSelected(linkedJobs.filter((job) => job.status === 'SUCCEEDED' && job.result).map((job) => job.id))
    },
  })
  const resetForm = () => { setEditingId(null); setName(''); setNotes(''); setMembers({}); setJobIds([]); setPinnedJobs([]); save.reset() }

  const runs = useMemo(() => [...(jobs.data ?? []), ...pinnedJobs].filter((job, index, all) => all.findIndex((other) => other.id === job.id) === index).filter((job) => ['EVALUATE', 'BENCHMARK'].includes(job.jobType) && job.status === 'SUCCEEDED' && job.result).map((job): Row => ({
    jobId: job.id, jobType: job.jobType, createdAt: job.finishedAt ?? job.createdAt,
    fingerprint: typeof job.result?.config_fingerprint === 'string' ? job.result.config_fingerprint : null,
    config: job.result?.config ?? job.result?.comparability ?? {},
    metrics: readComparisonMetrics(job.result),
    model: job.result?.model ?? {},
  })), [jobs.data, pinnedJobs])
  const chosen = runs.filter((run) => selected.includes(run.jobId))
  const exportReport = useMutation({
    mutationFn: (format: 'CSV' | 'JSON') => exportExperimentComparison(chosen.map((run) => run.jobId), format),
    onSuccess: (blob, format) => downloadBlob(`llmforge-comparison.${format.toLowerCase()}`, blob),
  })
  const toggle = (id: string) => setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id])
  const edit = (experiment: NonNullable<typeof savedExperiments.data>[number]) => {
    setEditingId(experiment.id)
    setName(experiment.name)
    setNotes(experiment.notes ?? '')
    setMembers(Object.fromEntries(experiment.artifacts.map((member) => [member.artifactId, member.role])))
    setJobIds(experiment.jobIds ?? [])
    loadExperimentJobs.mutate(experiment.id)
    save.reset()
  }
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    save.mutate({ name: name.trim(), notes: notes.trim(), artifacts: Object.entries(members).map(([artifactId, role]) => ({ artifactId, role })), jobIds })
  }

  return <section className="space-y-5">
    <header><p className="text-sm text-muted">Save model groups and compare real completed analysis runs</p><h1 className="text-2xl font-semibold">Experiments</h1></header>

    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <form onSubmit={submit} className="space-y-3 rounded-lg border border-line bg-surface p-4">
        <div><h2 className="font-semibold">{editingId ? 'Edit saved experiment' : 'Create an experiment'}</h2><p className="text-sm text-muted">Name a model comparison, record what you are investigating, and assign baseline/candidate roles. This saves metadata only; model files are never copied.</p></div>
        <label className="block text-sm">Experiment name<input required maxLength={255} value={name} onChange={(event) => setName(event.target.value)} className="mt-1 w-full rounded border border-line bg-bg px-3 py-2" placeholder="For example: Q4 quality and speed trade-off" /></label>
        <label className="block text-sm">Notes<textarea maxLength={10000} value={notes} onChange={(event) => setNotes(event.target.value)} className="mt-1 min-h-20 w-full rounded border border-line bg-bg px-3 py-2" placeholder="Purpose, hypotheses, hardware, or interpretation" /></label>
        <fieldset className="space-y-2"><legend className="text-sm font-medium">Model artifacts</legend>
          {models.isPending && <LoadingState label="Loading registered models…" />}
          {models.isError && <ErrorState error={models.error} title="Could not load model artifacts" />}
          {models.data?.filter((model) => model.status === 'READY').map((model) => <div key={model.id} className="flex flex-wrap items-center gap-2 rounded border border-line p-2 text-sm">
            <label className="flex min-w-0 flex-1 items-center gap-2"><input type="checkbox" checked={Boolean(members[model.id])} onChange={(event) => setMembers((current) => {
              const next = { ...current }
              if (event.target.checked) next[model.id] = 'CANDIDATE'
              else delete next[model.id]
              return next
            })} /><span className="truncate">{model.displayName}<span className="ml-2 text-xs text-muted">{model.format} · {model.kind}</span></span></label>
            {members[model.id] && <select aria-label={`Role for ${model.displayName}`} value={members[model.id]} onChange={(event) => setMembers((current) => ({ ...current, [model.id]: event.target.value as ExperimentArtifactRole }))} className="rounded border border-line bg-bg px-2 py-1 text-xs">
              <option value="BASELINE">Baseline</option><option value="CANDIDATE">Candidate</option><option value="REFERENCE">Reference</option>
            </select>}
          </div>)}
          {models.data?.filter((model) => model.status === 'READY').length === 0 && <p className="text-sm text-muted">No ready model artifacts are registered yet. You can save notes now and add models later.</p>}
        </fieldset>
        <fieldset className="space-y-2"><legend className="text-sm font-medium">Completed runs in this experiment</legend><p className="text-xs text-muted">Link successful evaluation or benchmark jobs so this experiment can reopen the same comparison later. Jobs and result files remain independently stored.</p>
          {runs.length === 0 && <p className="text-sm text-muted">No successful analysis jobs are available to link yet.</p>}
          <div className="max-h-48 space-y-1 overflow-y-auto">{runs.map((run) => <label key={run.jobId} className="flex items-center gap-2 rounded border border-line p-2 text-xs"><input type="checkbox" checked={jobIds.includes(run.jobId)} onChange={(event) => setJobIds((current) => event.target.checked ? [...current, run.jobId] : current.filter((id) => id !== run.jobId))} /><span className="font-mono">{run.jobId.slice(0, 8)}</span><span>{run.jobType}</span><span className="ml-auto text-muted">{new Date(run.createdAt).toLocaleString()}</span></label>)}</div>
        </fieldset>
        {save.isError && <ErrorState error={save.error} title="Could not save experiment" />}
        <div className="flex gap-2"><button type="submit" disabled={save.isPending} className="rounded-md bg-accent px-3 py-2 text-sm text-white disabled:opacity-50">{save.isPending ? 'Saving…' : editingId ? 'Save changes' : 'Save experiment'}</button>{editingId && <button type="button" onClick={resetForm} className="rounded-md border border-line px-3 py-2 text-sm">Cancel edit</button>}</div>
      </form>

      <div className="space-y-3 rounded-lg border border-line bg-surface p-4">
        <div><h2 className="font-semibold">Saved experiments</h2><p className="text-sm text-muted">These names, notes, artifact memberships, and roles are stored in the application database.</p></div>
        {savedExperiments.isPending && <LoadingState label="Loading saved experiments…" />}
        {savedExperiments.isError && <ErrorState error={savedExperiments.error} title="Could not load saved experiments" />}{loadExperimentJobs.isError && <ErrorState error={loadExperimentJobs.error} title="Could not load linked runs" />}
        {savedExperiments.data?.length === 0 && <EmptyState title="No saved experiments yet">Create one here to keep a reusable model group and its notes.</EmptyState>}
        <div className="space-y-2">{savedExperiments.data?.map((experiment) => <article key={experiment.id} className="rounded border border-line p-3">
          <div className="flex items-start justify-between gap-2"><div><h3 className="font-medium">{experiment.name}</h3><p className="text-xs text-muted">Created {new Date(experiment.createdAt).toLocaleString()} · {experiment.artifacts.length} model(s) · {experiment.jobIds?.length ?? 0} linked run(s)</p></div><div className="flex flex-wrap gap-2"><button type="button" disabled={!experiment.jobIds?.length || loadExperimentJobs.isPending} onClick={() => loadExperimentJobs.mutate(experiment.id)} className="rounded border border-line px-2 py-1 text-xs disabled:opacity-50">{loadExperimentJobs.isPending ? 'Loading runs…' : 'Compare linked runs'}</button><button type="button" onClick={() => edit(experiment)} className="rounded border border-line px-2 py-1 text-xs">Edit</button><button type="button" disabled={remove.isPending} onClick={() => { if (window.confirm(`Delete experiment “${experiment.name}”? Model files and completed jobs will not be deleted.`)) remove.mutate(experiment.id) }} className="rounded border border-line px-2 py-1 text-xs disabled:opacity-50">Delete</button></div></div>
          {experiment.notes && <p className="mt-2 whitespace-pre-wrap text-sm text-muted">{experiment.notes}</p>}
          {experiment.artifacts.length > 0 && <ul className="mt-2 space-y-1 text-xs">{experiment.artifacts.map((member) => <li key={member.artifactId}><span className="rounded bg-bg px-1.5 py-0.5">{member.role}</span><span className="ml-2">{member.displayName}</span><span className="ml-2 text-muted">{member.format} · {member.kind}</span></li>)}</ul>}
        </article>)}</div>
      </div>
    </div>

    <div className="rounded-lg border border-line bg-surface p-4">
      <h2 className="font-semibold">Compare completed analysis runs</h2><p className="text-sm text-muted">Select two or more finished runs. Their stored fingerprints and raw metric structures remain visible so unlike measurements are not silently combined.</p>
      {jobs.isPending && <LoadingState label="Loading saved jobs…" />}{jobs.isError && <ErrorState error={jobs.error} title="Could not load jobs" />}
      {jobs.data && runs.length === 0 && <EmptyState title="No completed analysis runs">Run an evaluation or benchmark first. Failed and incomplete jobs are not included.</EmptyState>}
      {!!runs.length && <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead className="border-b border-line text-xs uppercase text-muted"><tr><th className="px-3 py-2">Use</th><th className="px-3 py-2">Run</th><th className="px-3 py-2">Type</th><th className="px-3 py-2">Completed</th><th className="px-3 py-2">Config fingerprint</th></tr></thead><tbody className="divide-y divide-line">{runs.map((run) => <tr key={run.jobId}><td className="px-3 py-2"><input type="checkbox" aria-label={`Compare ${run.jobId}`} checked={selected.includes(run.jobId)} onChange={() => toggle(run.jobId)} /></td><td className="px-3 py-2 font-mono text-xs">{run.jobId.slice(0, 8)}</td><td className="px-3 py-2">{run.jobType}</td><td className="px-3 py-2">{new Date(run.createdAt).toLocaleString()}</td><td className="max-w-64 truncate px-3 py-2 font-mono text-xs" title={run.fingerprint ?? 'Not supplied'}>{run.fingerprint ?? 'Not supplied'}</td></tr>)}</tbody></table></div>}
    </div>
    {chosen.length > 0 && <div className="space-y-3 rounded-lg border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">Selected results ({chosen.length})</h2><div className="flex gap-2"><button type="button" disabled={chosen.length < 2 || exportReport.isPending} onClick={() => exportReport.mutate('JSON')} className="rounded-md border border-line px-3 py-2 text-sm disabled:opacity-50">Export JSON</button><button type="button" disabled={chosen.length < 2 || exportReport.isPending} onClick={() => exportReport.mutate('CSV')} className="rounded-md border border-line px-3 py-2 text-sm disabled:opacity-50">Export CSV</button></div></div>
      {exportReport.isError && <ErrorState error={exportReport.error} title="Could not export comparison" />}
      <ExperimentMetricComparison runs={chosen.map((run) => ({ jobId: run.jobId, jobType: run.jobType, fingerprint: run.fingerprint, metrics: run.metrics }))} />
      <details><summary className="cursor-pointer text-sm text-accent">Inspect configs and model details</summary><pre className="mt-2 max-h-96 overflow-auto rounded bg-bg p-3 text-xs">{JSON.stringify(chosen.map(({ jobId, config, model }) => ({ jobId, config, model })), null, 2)}</pre></details>
      <p className="text-xs text-muted">The export preserves each run’s own metric shape. Comparing results across different fingerprints, model/runtime, or hardware may be invalid.</p>
    </div>}
  </section>
}
