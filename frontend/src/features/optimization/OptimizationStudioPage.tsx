import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { CompatibilityMatrix } from '@/components/quantization/CompatibilityMatrix'
import { DynamicParamForm } from '@/components/quantization/DynamicParamForm'
import { ExecutionPlan } from '@/components/quantization/ExecutionPlan'
import { ResourceEstimate } from '@/components/quantization/ResourceEstimate'
import { ProfileManager } from '@/components/quantization/ProfileManager'
import { getCompatibility } from '@/services/engines.service'
import { listModels } from '@/services/models.service'
import { validateOperation } from '@/services/optimization.service'
import type { CompatibilityEntry } from '@/types/capabilities'
import { startOptimization } from '@/services/jobs.service'

export default function OptimizationStudioPage() {
  const [artifactId, setArtifactId] = useState('')
  const [entry, setEntry] = useState<CompatibilityEntry | null>(null)
  const [config, setConfig] = useState<Record<string, unknown>>({})
  const [valid, setValid] = useState(false)
  const [filename, setFilename] = useState('')
  const [paramRevision, setParamRevision] = useState(0)
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const models = useQuery({ queryKey: ['models'], queryFn: listModels })
  const matrix = useQuery({ queryKey: ['compat', artifactId], queryFn: () => getCompatibility(artifactId), enabled: !!artifactId })
  const validation = useMutation({
    mutationFn: () => validateOperation({ artifactId, engineId: entry!.engine_id, operationId: entry!.operation.id, config, output: { filename, overwrite: false } }),
  })
  const start = useMutation({
    mutationFn: () => startOptimization({ artifactId, engineId: entry!.engine_id, operationId: entry!.operation.id,
      config: validation.data?.clean_config ?? config, filename, keepIntermediates: false }),
    onSuccess: (job) => { void queryClient.invalidateQueries({ queryKey: ['jobs'] }); navigate(`/jobs/${job.id}`) },
  })

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Optimization studio</h1>
      {models.isPending && <LoadingState />}
      {models.isError && <ErrorState error={models.error} title="Could not load models" />}
      {models.data?.length === 0 && <EmptyState title="No models yet">Import a model first, then return here to see what can be done with it.</EmptyState>}
      {!!models.data?.length && (
        <div className="space-y-1">
          <label htmlFor="source" className="text-sm font-medium">Source model</label>
          <select id="source" value={artifactId} className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm"
            onChange={(e) => { setArtifactId(e.target.value); setEntry(null); validation.reset() }}>
            <option value="">Choose a model…</option>
            {models.data.map((m) => <option key={m.id} value={m.id}>{m.displayName} — {m.format}{m.quantization ? ` ${m.quantization}` : ''}</option>)}
          </select>
        </div>
      )}
      {matrix.isFetching && <LoadingState label="Checking what this machine can do with this model…" />}
      {matrix.isError && <ErrorState error={matrix.error} title="Could not build the compatibility matrix" />}
      {matrix.data && (
        <CompatibilityMatrix matrix={matrix.data} selected={entry ? { engineId: entry.engine_id, operationId: entry.operation.id } : null}
          onSelect={(e) => { setEntry(e); validation.reset() }} />
      )}
      {entry && (
        <section className="space-y-4 rounded-lg border border-line bg-surface p-4">
          <h2 className="font-semibold">{entry.operation.label}</h2>
          <DynamicParamForm key={`${entry.engine_id}:${entry.operation.id}:${paramRevision}`} operation={entry.operation} initialValues={config}
            onChange={(v, ok) => { setConfig(v); setValid(ok) }} />
          <ProfileManager engine={entry.engine_id} operation={entry.operation.id} config={config} onLoad={(values) => {
            setConfig(values); setParamRevision((revision) => revision + 1); validation.reset()
          }} />
          <div className="space-y-1">
            <label htmlFor="outname" className="text-sm font-medium">Output file name</label>
            <input id="outname" value={filename} onChange={(e) => setFilename(e.target.value)} className="w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm" />
            <p className="text-sm text-muted">Existing files are never overwritten.</p>
          </div>
          <button type="button" disabled={!valid || !filename || validation.isPending} onClick={() => validation.mutate()}
            className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">Check plan</button>
          {validation.isError && <ErrorState error={validation.error} title="Validation failed" />}
          {validation.data && (
            <div className="space-y-3">
              {validation.data.errors.length > 0 && <ul role="alert" className="list-disc pl-5 text-bad">{validation.data.errors.map((e) => <li key={e}>{e}</li>)}</ul>}
              {validation.data.warnings.length > 0 && <ul className="list-disc pl-5 text-warn">{validation.data.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
              {validation.data.estimate && <ResourceEstimate estimate={validation.data.estimate} />}
              {validation.data.plan && <ExecutionPlan steps={validation.data.plan.steps} />}
              {validation.data.valid && <button type="button" disabled={start.isPending || !filename} onClick={() => {
                const required = validation.data?.estimate?.disk_bytes
                if (required != null && required >= 5 * 1024 ** 3 && !window.confirm(`This operation estimates ${Math.ceil(required / 1024 ** 3)} GB of disk space. Continue?`)) return
                start.mutate()
              }} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">
                {start.isPending ? 'Starting job…' : 'Start optimization job'}
              </button>}
              {start.isError && <ErrorState error={start.error} title="Could not start optimization" />}
            </div>
          )}
        </section>
      )}
    </div>
  )
}
