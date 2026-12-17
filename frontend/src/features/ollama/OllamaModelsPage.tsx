import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { StructuredDataTable } from '@/components/common/StructuredDataTable'
import { getOllamaStatus, listOllamaModels, previewOllamaModel, pullOllamaModel, showOllamaModel } from '@/services/ollama.service'
import { registerOllamaModel } from '@/services/models.service'
import { getToolsStatus, installOllama } from '@/services/tools.service'

function size(bytes: number | undefined) {
  if (bytes == null || !Number.isFinite(bytes)) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']; let value = bytes; let i = 0
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i++ }
  return `${value.toFixed(i ? 1 : 0)} ${units[i]}`
}

export default function OllamaModelsPage() {
  const [name, setName] = useState('')
  const [selected, setSelected] = useState('')
  const [selectedPullModel, setSelectedPullModel] = useState('')
  const [registeredModel, setRegisteredModel] = useState<{ id: string; name: string } | null>(null)
  const navigate = useNavigate()
  const client = useQueryClient()
  const status = useQuery({ queryKey: ['ollama', 'status'], queryFn: getOllamaStatus, refetchInterval: 15_000, retry: false })
  const ollamaInstaller = useQuery({ queryKey: ['optional-tools'], queryFn: getToolsStatus, refetchInterval: (query) => query.state.data?.ollama.phase === 'downloading' || query.state.data?.ollama.phase === 'launching' ? 1500 : 15_000, retry: false })
  const ollamaTool = ollamaInstaller.data?.ollama
  const installOllamaMutation = useMutation({ mutationFn: installOllama, onSuccess: () => { void ollamaInstaller.refetch(); window.setTimeout(() => void status.refetch(), 2500) } })
  const models = useQuery({ queryKey: ['ollama', 'models'], queryFn: listOllamaModels, enabled: status.data?.available === true, refetchInterval: 30_000, retry: false })
  const detail = useQuery({ queryKey: ['ollama', 'show', selected], queryFn: () => showOllamaModel(selected), enabled: Boolean(selected), retry: false })
  const preview = useMutation({ mutationFn: previewOllamaModel, onSuccess: (data) => setSelectedPullModel(data.search_only ? '' : data.name) })
  const pull = useMutation({ mutationFn: pullOllamaModel, onSuccess: (job) => {
    void client.invalidateQueries({ queryKey: ['jobs'] }); navigate(`/jobs/${job.id}`)
  } })
  const register = useMutation({ mutationFn: registerOllamaModel, onSuccess: (model) => {
    void client.invalidateQueries({ queryKey: ['models'] }); setRegisteredModel({ id: model.id, name: model.displayName })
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
        <p className="mt-1 text-xs text-muted">Endpoint: {status.data.host}</p>
        {!status.data.available && <div className="mt-3 rounded-md border border-line bg-bg p-3">
          <p className="text-sm">Ollama is optional. ITQAN can download and open its official Windows installer after you confirm. Finish the one-time Windows setup; the ITQAN launcher starts Ollama automatically afterward.</p>
          {ollamaTool && <div className="mt-2 flex flex-wrap items-center gap-3">
            {ollamaTool.phase === 'downloading' || ollamaTool.phase === 'launching' ? <span role="status" className="text-sm text-accent">{ollamaTool.progress}% · {ollamaTool.message}</span>
              : <button type="button" disabled={ollamaTool.installed || installOllamaMutation.isPending} onClick={() => {
                const accepted = window.confirm('Download and open the official Ollama for Windows installer? The installer is provided by ollama.com and will ask you to complete Windows setup.');
                if (accepted) installOllamaMutation.mutate();
              }} className="inline-flex rounded-md bg-accent px-3 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">
                {ollamaTool.installed ? 'Ollama installed' : installOllamaMutation.isPending ? 'Starting…' : ollamaTool.phase === 'installer-open' ? 'Open Ollama installer' : 'Download and install Ollama'}
              </button>}
            <span className="text-xs text-muted">{ollamaTool.message}</span>
          </div>}
          {ollamaTool?.phase === 'downloading' && <div className="mt-2 h-2 overflow-hidden rounded bg-surface"><div className="h-full bg-accent transition-all" style={{ width: `${ollamaTool.progress}%` }} /></div>}
          {ollamaTool?.error && <p role="alert" className="mt-2 text-sm text-bad">{ollamaTool.error}</p>}
          {ollamaInstaller.isError && <ErrorState error={ollamaInstaller.error} title="Could not prepare Ollama installer" />}
          {installOllamaMutation.isError && <ErrorState error={installOllamaMutation.error} title="Could not download Ollama" />}
        </div>}
      </div>}
    </div>

    {status.data?.available && <>
      <div className="rounded-lg border border-line bg-surface p-4">
        <h2 className="font-semibold">Pull a model</h2><p className="mt-1 text-sm text-muted">Preview Ollama’s description, tags, and estimated size first. Nothing downloads until you confirm.</p>
        <form className="mt-3 flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); if (name.trim()) preview.mutate(name.trim()) }}>
          <label className="sr-only" htmlFor="ollama-name">Ollama model name and tag</label>
          <input id="ollama-name" value={name} onChange={(event) => { setName(event.target.value); preview.reset(); pull.reset(); setSelectedPullModel('') }} placeholder="qwen3 or qwen3:0.6b" className="min-w-64 flex-1 rounded-md border border-line bg-bg px-3 py-2" />
          <button type="submit" disabled={!name.trim() || preview.isPending || pull.isPending} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{preview.isPending ? 'Looking up…' : 'Preview model'}</button>
        </form>
        {preview.isError && <ErrorState error={preview.error} title="Could not find model information" />}
        {preview.data?.search_only && <div className="mt-4 rounded-lg border border-line bg-bg/70 p-4" aria-live="polite">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs uppercase tracking-wide text-muted">Choose the official model name</p><h3 className="mt-1 text-lg font-semibold">{preview.data.title}</h3><p className="mt-1 text-sm text-muted">Ollama uses exact model IDs. Select a result to inspect its description, tags, and sizes before downloading.</p></div><a href={preview.data.library_url} target="_blank" rel="noreferrer" className="text-sm text-accent underline">Open search results</a></div>
          <ul className="mt-3 divide-y divide-line overflow-hidden rounded-lg border border-line">{(preview.data.suggestions ?? []).map((item) => <li key={item.name} className="flex flex-wrap items-center justify-between gap-3 p-3"><div className="min-w-0"><p className="font-medium">{item.name}</p><p className="text-xs text-muted">{item.label}</p></div><button type="button" disabled={preview.isPending} onClick={() => { setName(item.name); setSelectedPullModel(''); preview.mutate(item.name) }} className="shrink-0 rounded-md border border-line px-3 py-2 text-sm text-accent hover:bg-surface">Preview</button></li>)}</ul>
        </div>}
        {preview.data && !preview.data.search_only && <div className="mt-4 rounded-lg border border-line bg-bg/70 p-4" aria-live="polite">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div><p className="text-xs uppercase tracking-wide text-muted">Ollama Library preview</p><h3 className="mt-1 text-lg font-semibold">{preview.data.title}</h3><p className="text-sm text-muted">Selected tag: <code>{preview.data.name}</code></p></div>
            <a href={preview.data.library_url} target="_blank" rel="noreferrer" className="text-sm text-accent underline">Open Ollama Library</a>
          </div>
          <p className="mt-3 text-sm leading-relaxed">{preview.data.description}</p>
          {!!preview.data.variants.length && <div className="mt-4"><label htmlFor="ollama-tag" className="text-sm font-medium">Choose a model tag and size</label><select id="ollama-tag" value={selectedPullModel || preview.data.name} onChange={(event) => setSelectedPullModel(event.target.value)} className="mt-2 w-full rounded-md border border-line bg-surface px-3 py-2 text-sm">{preview.data.variants.slice(0, 60).map((variant) => {
            const tag = variant.trim().split(/\s+/, 1)[0]
            return <option key={tag} value={tag}>{variant}</option>
          })}</select>{preview.data.variants.length > 60 && <p className="mt-1 text-xs text-muted">Showing the first 60 tags. Open Ollama Library to see all {preview.data.variants.length}.</p>}</div>}
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
            <p className="mr-auto text-sm text-muted">Confirm download of <code>{selectedPullModel || preview.data.name}</code>? Ollama will download its model files to its local store.</p>
            <button type="button" onClick={() => { preview.reset(); setName('') }} disabled={pull.isPending} className="rounded-md border border-line px-3 py-2 text-sm">Cancel</button>
            <button type="button" onClick={() => pull.mutate(selectedPullModel || preview.data!.name)} disabled={pull.isPending} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{pull.isPending ? 'Starting…' : 'Confirm and download'}</button>
          </div>
        </div>}
        {pull.isError && <ErrorState error={pull.error} title="Could not start model pull" />}
      </div>

      {models.isPending && <LoadingState label="Loading installed models…" />}
      {models.isError && <ErrorState error={models.error} title="Could not load Ollama models" />}
      {models.data?.length === 0 && <EmptyState title="No Ollama models installed">Enter a model name above to pull one.</EmptyState>}
      {!!models.data?.length && <div className="overflow-x-auto rounded-lg border border-line bg-surface"><table className="w-full min-w-[600px] text-left text-sm">
        <thead className="border-b border-line text-xs uppercase text-muted"><tr><th className="px-4 py-3">Model</th><th className="px-4 py-3">Size</th><th className="px-4 py-3">Family</th><th className="px-4 py-3">Details</th></tr></thead>
        <tbody className="divide-y divide-line">{models.data.map((model) => <tr key={model.digest ?? model.name}>
          <td className="px-4 py-3 font-medium">{model.name}</td><td className="px-4 py-3">{size(model.size)}</td><td className="px-4 py-3">{String(model.details?.family ?? model.details?.families ?? '—')}</td>
          <td className="px-4 py-3"><button className="text-accent underline" type="button" onClick={() => { setRegisteredModel(null); setSelected(model.name) }}>Show</button></td>
        </tr>)}</tbody></table></div>}
      {selected && <div className="rounded-lg border border-line bg-surface p-4"><div className="flex justify-between gap-2"><h2 className="font-semibold">{selected}</h2><button type="button" className="text-muted" onClick={() => setSelected('')} aria-label="Close model details">Close</button></div>
        {detail.isPending && <LoadingState label="Loading model details…" />}{detail.isError && <ErrorState error={detail.error} title="Could not show model" />}
        {detail.data && <div className="mt-3"><StructuredDataTable value={detail.data.show} label="Model detail" /></div>}
        {detail.data?.gguf_source?.available && <div className="mt-3 rounded-md border border-line bg-bg p-3">
          <p className="text-sm">This Ollama model has a verified {detail.data.gguf_source.format ?? 'GGUF'} source{detail.data.gguf_source.quantization ? ` · ${detail.data.gguf_source.quantization}` : ''}{detail.data.gguf_source.architecture ? ` · ${detail.data.gguf_source.architecture}` : ''} ({size(detail.data.gguf_source.size_bytes)}).</p>
          <p className="mt-1 text-xs text-muted">Copy it into ITQAN’s model storage to make it available in Optimization Studio. The Ollama original will stay in Ollama.</p>
          <button type="button" disabled={register.isPending} onClick={() => {
            if (window.confirm(`Copy ${selected} (${size(detail.data?.gguf_source?.size_bytes)}) into ITQAN’s model storage? This uses additional disk space; the Ollama original will remain untouched.`)) register.mutate(selected)
          }} className="mt-3 rounded-md bg-accent px-3 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{register.isPending ? 'Copying into ITQAN…' : 'Add to Optimization Studio'}</button>
          {register.isError && <ErrorState error={register.error} title="Could not add the Ollama model" />}
          {registeredModel && <p role="status" className="mt-3 text-sm text-ok">{registeredModel.name} is now in ITQAN’s model library. <Link to="/optimize" className="underline">Open Optimization Studio</Link></p>}
        </div>}
        {detail.data?.gguf_source && !detail.data.gguf_source.available && <p className="mt-3 text-sm text-warn">This Ollama model cannot be copied into Optimization Studio: {detail.data.gguf_source.reason ?? 'Ollama did not expose a verifiable local GGUF source.'}</p>}
      </div>}
      <p className="text-sm text-muted">Ollama keeps its own model registry. ITQAN will not delete an Ollama model. For optimization, use a local GGUF or import a compatible Hugging Face source. <Link className="text-accent underline" to="/import">Import local source</Link>.</p>
    </>}
  </section>
}
