import { formatBytes } from '@/lib/format'
import { StructuredDataTable } from './StructuredDataTable'

function record(value: unknown): Record<string, unknown> { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : {} }
function text(value: unknown, fallback = 'Not reported'): string { return value == null || value === '' ? fallback : String(value) }

function Card({ label, value }: { label: string; value: string }) {
  return <article className="rounded-xl border border-line bg-bg/55 p-3"><p className="text-xs text-muted">{label}</p><p className="mt-1 break-all text-sm font-semibold text-ink">{value}</p></article>
}

export function DownloadResultsDashboard({ result }: { result: Record<string, unknown> }) {
  const kind = result.kind
  if (kind === 'ollama_pull') {
    const downloaded = typeof result.bytes_downloaded === 'number' ? result.bytes_downloaded : null
    const total = typeof result.bytes_total === 'number' ? result.bytes_total : null
    const percent = downloaded != null && total != null && total > 0 ? Math.min(100, downloaded / total * 100) : null
    return <section className="space-y-4 rounded-xl border border-line bg-surface p-4" aria-label="Ollama model download result">
      <div><p className="text-xs font-semibold uppercase tracking-[.16em] text-accent">Download complete</p><h2 className="mt-1 text-lg font-semibold">Ollama model pull</h2><p className="mt-1 text-sm text-muted">Model files were downloaded to Ollama’s local model store.</p></div>
      <div className="grid gap-3 sm:grid-cols-2"><Card label="Model tag" value={text(result.name)} /><Card label="Downloaded size" value={downloaded == null ? 'Not reported' : formatBytes(downloaded)} /></div>
      {percent != null && <div className="rounded-lg border border-line bg-bg/55 p-4"><div className="flex justify-between gap-3 text-sm"><span>Download size</span><span className="tabular-nums text-muted">{formatBytes(downloaded)} / {formatBytes(total)}</span></div><progress className="mt-2 h-2.5 w-full accent-accent" max={100} value={percent} aria-label={`Downloaded ${percent.toFixed(0)} percent`} /></div>}
      <p className="text-xs text-muted">This Ollama model remains in Ollama’s model store. To use it in Optimization Studio, use the separate “Add to Optimization Studio” action if a verified GGUF source is available.</p>
    </section>
  }
  if (kind !== 'hf_download') return null
  const info = record(result.info)
  const files = Array.isArray(result.files) ? result.files.map(record) : []
  return <section className="space-y-4 rounded-xl border border-line bg-surface p-4 sm:p-5" aria-label="Hugging Face download result">
    <div><p className="text-xs font-semibold uppercase tracking-[.16em] text-accent">Download complete</p><h2 className="mt-1 text-lg font-semibold">Hugging Face model imported</h2><p className="mt-1 text-sm text-muted">The downloaded files were validated and registered in ITQAN’s local model library.</p></div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><Card label="Repository" value={text(result.repo_id)} /><Card label="Detected format" value={text(info.format)} /><Card label="Architecture" value={text(info.architecture)} /><Card label="Downloaded size" value={formatBytes(typeof result.total_bytes === 'number' ? result.total_bytes : null)} /><Card label="Verified files" value={files.length.toLocaleString()} /><Card label="License" value={text(result.license)} /><Card label="Commit" value={text(result.commit_sha).slice(0, 12)} /><Card label="Quantization" value={text(info.quantization, 'Unquantized / unspecified')} /></div>
    {files.length > 0 && <section className="overflow-hidden rounded-xl border border-line"><div className="border-b border-line bg-bg/55 px-4 py-3"><h3 className="font-medium">Downloaded files</h3><p className="text-xs text-muted">Each file’s checksum was verified before registration.</p></div><div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-sm"><thead className="text-xs uppercase text-muted"><tr><th className="px-3 py-2">File</th><th className="px-3 py-2">Size</th><th className="px-3 py-2">SHA-256 verified</th></tr></thead><tbody className="divide-y divide-line">{files.map((file, index) => <tr key={`${String(file.name)}-${index}`}><th className="max-w-[28rem] break-all px-3 py-2 font-medium">{text(file.name)}</th><td className="px-3 py-2 tabular-nums text-muted">{formatBytes(typeof file.size === 'number' ? file.size : null)}</td><td className="px-3 py-2 font-mono text-xs text-muted">{text(file.sha256_verified).slice(0, 16)}…</td></tr>)}</tbody></table></div></section>}
    {Object.keys(info).length > 0 && <details className="rounded-lg border border-line px-4 py-3"><summary className="cursor-pointer text-sm font-medium">Model inspection metadata</summary><div className="mt-3"><StructuredDataTable value={info} label="Model property" maxRows={48} /></div></details>}
  </section>
}
