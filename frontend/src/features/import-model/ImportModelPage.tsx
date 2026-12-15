import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { toApiError } from '@/lib/api-client'
import { formatBytes } from '@/lib/format'
import { downloadHubModel, previewHubDownload } from '@/services/huggingface.service'
import { importLocalModel } from '@/services/models.service'

export default function ImportModelPage() {
  const [mode, setMode] = useState<'local' | 'hub'>('local')
  const [path, setPath] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [repoId, setRepoId] = useState('')
  const [revision, setRevision] = useState('main')
  const [selectedFiles, setSelectedFiles] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const navigate = useNavigate()
  const local = useMutation({ mutationFn: importLocalModel, onSuccess: (model) => navigate(`/models/${model.id}`) })
  const preview = useMutation({ mutationFn: previewHubDownload, onSuccess: () => setConfirmed(false) })
  const download = useMutation({ mutationFn: downloadHubModel, onSuccess: ({ job }) => navigate(`/jobs/${job.id}`) })
  const localError = local.error ? toApiError(local.error) : null
  const previewError = preview.error ? toApiError(preview.error) : null
  const downloadError = download.error ? toApiError(download.error) : null

  return <section className="mx-auto max-w-3xl space-y-5">
    <div><p className="text-sm text-muted">Register a local model or download a pinned Hugging Face revision</p><h1 className="text-2xl font-semibold">Import model</h1></div>
    <div className="flex gap-2 border-b border-line" role="tablist" aria-label="Import source">
      <button role="tab" aria-selected={mode === 'local'} onClick={() => setMode('local')} className={`px-3 py-2 text-sm ${mode === 'local' ? 'border-b-2 border-accent text-ink' : 'text-muted'}`}>Local files</button>
      <button role="tab" aria-selected={mode === 'hub'} onClick={() => setMode('hub')} className={`px-3 py-2 text-sm ${mode === 'hub' ? 'border-b-2 border-accent text-ink' : 'text-muted'}`}>Hugging Face</button>
    </div>

    {mode === 'local' ? <div className="space-y-4">
      <div className="rounded-lg border border-accent/40 bg-accent/5 p-4"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="font-medium">Fast quantization test</p><p className="mt-1 text-sm text-muted">Preview one small, full-precision GGUF from the ggml-org Qwen3-0.6B repository, then approve its exact download size.</p></div><button type="button" onClick={() => { const repo = 'ggml-org/Qwen3-0.6B-GGUF'; const file = 'Qwen3-0.6B-f16.gguf'; setMode('hub'); setRepoId(repo); setRevision('main'); setSelectedFiles(file); setConfirmed(false); preview.mutate({ repoId: repo, revision: 'main', files: [file] }) }} disabled={preview.isPending} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{preview.isPending ? 'Checking model…' : 'Preview small test model'}</button></div><p className="mt-2 text-xs text-muted">This is a workflow smoke test; it does not represent a scientifically meaningful benchmark.</p></div>
      <div className="rounded-lg border border-line bg-surface p-5">
      <p className="text-sm text-muted">Enter a file or folder path relative to the configured ITQAN data directory. The AI engine inspects model headers and shards before registering it; model weights stay on disk.</p>
      <form className="mt-5 space-y-4" onSubmit={(event) => { event.preventDefault(); if (path.trim() && !local.isPending) local.mutate({ path: path.trim(), ...(displayName.trim() ? { displayName: displayName.trim() } : {}) }) }}>
        <label className="block text-sm font-medium">Model path<input autoComplete="off" required value={path} onChange={(event) => setPath(event.target.value)} placeholder="models/my-model.gguf or models/my-hf-checkpoint" className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2 text-ink placeholder:text-muted" /></label>
        <label className="block text-sm font-medium">Display name <span className="font-normal text-muted">(optional)</span><input autoComplete="off" value={displayName} onChange={(event) => setDisplayName(event.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2 text-ink" /></label>
        {localError && <div role="alert" className="rounded-md border border-bad/40 bg-bad/10 p-3 text-sm text-bad">{localError.message}</div>}
        <button disabled={!path.trim() || local.isPending} type="submit" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{local.isPending ? 'Inspecting and registering…' : 'Inspect and register'}</button>
      </form>
      </div></div> : <div className="space-y-4 rounded-lg border border-line bg-surface p-5">
      <p className="text-sm text-muted">Preview contacts Hugging Face to inspect repository files and exact revision size. Download begins only after you review and confirm the exact byte count. Gated repositories need a token configured in local settings.</p>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(event) => { event.preventDefault(); if (repoId.trim()) preview.mutate({ repoId: repoId.trim(), revision: revision.trim() || 'main', files: selectedFiles.split(/\r?\n/).map((file) => file.trim()).filter(Boolean) }) }}>
        <label className="block text-sm font-medium">Repository<input required value={repoId} onChange={(event) => { setRepoId(event.target.value); setConfirmed(false) }} placeholder="owner/model" className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        <label className="block text-sm font-medium">Revision / branch<input value={revision} onChange={(event) => { setRevision(event.target.value); setConfirmed(false) }} placeholder="main" className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        <label className="block text-sm font-medium sm:col-span-2">Optional exact file names <span className="font-normal text-muted">(one per line; needed for repositories containing multiple GGUF variants)</span><textarea rows={2} value={selectedFiles} onChange={(event) => { setSelectedFiles(event.target.value); setConfirmed(false) }} placeholder="Qwen3-0.6B-f16.gguf" className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        <div className="sm:col-span-2"><button type="submit" disabled={!repoId.trim() || preview.isPending} className="rounded-md border border-line px-4 py-2 text-sm disabled:opacity-50">{preview.isPending ? 'Checking repository…' : 'Preview download'}</button></div>
      </form>
      {previewError && <div role="alert" className="rounded-md border border-bad/40 bg-bad/10 p-3 text-sm text-bad">{previewError.message}</div>}
      {preview.data && <div className="space-y-3 rounded-md border border-line bg-bg p-4">
        <div className="flex flex-wrap justify-between gap-2"><h2 className="font-semibold">Download review</h2><span className="text-sm text-muted">Pinned commit {preview.data.commit_sha}</span></div>
        <dl className="grid gap-2 text-sm sm:grid-cols-2"><div><dt className="text-muted">Files selected</dt><dd>{preview.data.files.length} · {preview.data.kind}</dd></div><div><dt className="text-muted">Download size</dt><dd>{formatBytes(preview.data.total_bytes)}</dd></div><div><dt className="text-muted">Free on data drive</dt><dd>{formatBytes(preview.data.free_bytes)}</dd></div><div><dt className="text-muted">License</dt><dd>{preview.data.license ?? 'Not provided'}</dd></div></dl>
        {preview.data.warnings.map((warning) => <p key={warning} className="text-sm text-warn">{warning}</p>)}
        <details><summary className="cursor-pointer text-sm text-accent">Review selected files</summary><ul className="mt-2 max-h-48 space-y-1 overflow-auto text-xs text-muted">{preview.data.files.map((file) => <li key={file.name} className="flex justify-between gap-3"><span className="break-all">{file.name}</span><span className="shrink-0">{formatBytes(file.size)}</span></li>)}</ul></details>
        {!preview.data.fits_on_disk && <p className="text-sm text-bad">There is not enough free space for the download safety margin.</p>}
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} disabled={!preview.data.fits_on_disk} /><span>I approve downloading {formatBytes(preview.data.total_bytes)} from the internet at commit {preview.data.commit_sha.slice(0, 12)}. The original repository contents will be retained.</span></label>
        {downloadError && <div role="alert" className="rounded-md border border-bad/40 bg-bad/10 p-3 text-sm text-bad">{downloadError.message}</div>}
        <button type="button" disabled={!confirmed || download.isPending || !preview.data.fits_on_disk} onClick={() => download.mutate({ repoId: preview.data!.repo_id, revision: preview.data!.commit_sha, confirmedTotalBytes: preview.data!.total_bytes, files: preview.data!.files.map((file) => file.name) })} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{download.isPending ? 'Starting download…' : 'Download and validate'}</button>
      </div>}
    </div>}
    <p className="text-sm text-muted">Ollama has its own dedicated screen. <Link className="text-accent underline" to="/ollama">Open Ollama models</Link> · <Link className="text-accent underline" to="/models">View the model library</Link>.</p>
  </section>
}
