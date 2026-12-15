import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { getOllamaStatus, listOllamaModels, pullOllamaModel, showOllamaModel } from '@/services/ollama.service'

function size(bytes: number | undefined) {
  if (bytes == null || !Number.isFinite(bytes)) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']; let value = bytes; let i = 0
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i++ }
  return `${value.toFixed(i ? 1 : 0)} ${units[i]}`
}

export default function OllamaModelsPage() {
  const [name, setName] = useState('')
  const [selected, setSelected] = useState('')
  const navigate = useNavigate()
  const client = useQueryClient()
  const status = useQuery({ queryKey: ['ollama', 'status'], queryFn: getOllamaStatus, refetchInterval: 15_000, retry: false })
  const models = useQuery({ queryKey: ['ollama', 'models'], queryFn: listOllamaModels, enabled: status.data?.available === true, refetchInterval: 30_000, retry: false })
  const detail = useQuery({ queryKey: ['ollama', 'show', selected], queryFn: () => showOllamaModel(selected), enabled: Boolean(selected), retry: false })
  const pull = useMutation({ mutationFn: pullOllamaModel, onSuccess: (job) => {
    void client.invalidateQueries({ queryKey: ['jobs'] }); navigate(`/jobs/${job.id}`)
  } })

  return <section className="space-y-5">
    <div><p className="text-sm text-muted">Optional local inference runtime</p><h1 className="text-2xl font-semibold">Ollama models</h1></div>
    <div className="rounded-lg border border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-3"><h2 className="font-semibold">Connection</h2>
        <button type="button" onClick={() => void status.refetch()} className="text-sm text-accent underline">Check again</button></div>
      {status.isPending && <LoadingState label="Checking Ollama…" />}
      {status.isError && <ErrorState error={status.error} title="Could not check Ollama" />}
      {status.data && <div className="mt-2"><p className={status.data.available ? 'text-ok' : 'text-warn'}>{status.data.available ? `Connected · ${status.data.version ?? 'version unknown'}` : 'Ollama is not reachable'}</p>
        {!status.data.available && <p className="mt-1 text-sm text-muted">{status.data.error} {status.data.hint}</p>}
        <p className="mt-1 text-xs text-muted">Endpoint: {status.data.host}</p></div>}
    </div>

    {status.data?.available && <>
      <div className="rounded-lg border border-line bg-surface p-4">
        <h2 className="font-semibold">Pull a model</h2><p className="mt-1 text-sm text-muted">This downloads from Ollama and requires internet. Progress and cancellation are available on the job page.</p>
        <form className="mt-3 flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); if (name.trim()) pull.mutate(name.trim()) }}>
          <label className="sr-only" htmlFor="ollama-name">Ollama model name and tag</label>
          <input id="ollama-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="llama3.2:1b" className="min-w-64 flex-1 rounded-md border border-line bg-bg px-3 py-2" />
          <button type="submit" disabled={!name.trim() || pull.isPending} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{pull.isPending ? 'Starting…' : 'Pull model'}</button>
        </form>
        {pull.isError && <ErrorState error={pull.error} title="Could not start model pull" />}
      </div>

      {models.isPending && <LoadingState label="Loading installed models…" />}
      {models.isError && <ErrorState error={models.error} title="Could not load Ollama models" />}
      {models.data?.length === 0 && <EmptyState title="No Ollama models installed">Enter a model name above to pull one.</EmptyState>}
      {!!models.data?.length && <div className="overflow-x-auto rounded-lg border border-line bg-surface"><table className="w-full min-w-[600px] text-left text-sm">
        <thead className="border-b border-line text-xs uppercase text-muted"><tr><th className="px-4 py-3">Model</th><th className="px-4 py-3">Size</th><th className="px-4 py-3">Family</th><th className="px-4 py-3">Details</th></tr></thead>
        <tbody className="divide-y divide-line">{models.data.map((model) => <tr key={model.digest ?? model.name}>
          <td className="px-4 py-3 font-medium">{model.name}</td><td className="px-4 py-3">{size(model.size)}</td><td className="px-4 py-3">{String(model.details?.family ?? model.details?.families ?? '—')}</td>
          <td className="px-4 py-3"><button className="text-accent underline" type="button" onClick={() => setSelected(model.name)}>Show</button></td>
        </tr>)}</tbody></table></div>}
      {selected && <div className="rounded-lg border border-line bg-surface p-4"><div className="flex justify-between gap-2"><h2 className="font-semibold">{selected}</h2><button type="button" className="text-muted" onClick={() => setSelected('')} aria-label="Close model details">Close</button></div>
        {detail.isPending && <LoadingState label="Loading model details…" />}{detail.isError && <ErrorState error={detail.error} title="Could not show model" />}
        {detail.data && <pre className="mt-3 max-h-96 overflow-auto rounded bg-bg p-3 text-xs">{JSON.stringify(detail.data.show, null, 2)}</pre>}
        {detail.data?.gguf_source && <p className="mt-3 text-sm text-warn">A potential GGUF source was detected. Verify its signature and metadata before registering it. Ollama’s internal model store is not treated as a universal GGUF export.</p>}
      </div>}
      <p className="text-sm text-muted">Ollama keeps its own model registry. ITQAN will not delete an Ollama model. For optimization, use a local GGUF or import a compatible Hugging Face source. <Link className="text-accent underline" to="/import">Import local source</Link>.</p>
    </>}
  </section>
}
