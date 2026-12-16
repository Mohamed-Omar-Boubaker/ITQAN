import { formatBytes } from '@/lib/format'

type ValueMap = Record<string, unknown>
function record(value: unknown): ValueMap { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as ValueMap : {} }
function number(value: unknown): number | null { return typeof value === 'number' && Number.isFinite(value) ? value : null }

function ResultCard({ label, value, note }: { label: string; value: string; note?: string }) {
  return <article className="rounded-xl border border-line bg-bg/55 p-4"><p className="text-xs font-medium text-muted">{label}</p><p className="mt-2 break-words text-xl font-semibold text-ink">{value}</p>{note && <p className="mt-1 text-xs text-muted">{note}</p>}</article>
}

export function OptimizationResultsDashboard({ result }: { result: Record<string, unknown> }) {
  const stats = record(result.stats)
  const output = record(result.output_info)
  const sizeBefore = number(stats.source_size_bytes)
  const sizeAfter = number(stats.output_size_bytes) ?? number(output.total_size_bytes)
  const elapsed = number(result.elapsed_s)
  const peakMemory = number(result.peak_rss_bytes)
  const reduction = sizeBefore != null && sizeAfter != null && sizeBefore > 0 ? (1 - sizeAfter / sizeBefore) * 100 : null
  const largest = Math.max(sizeBefore ?? 0, sizeAfter ?? 0)
  const findings = Array.isArray(output.findings) ? output.findings.map(record) : []
  const format = String(output.format ?? 'Not recorded')

  return <section className="space-y-4 rounded-xl border border-line bg-surface p-4 sm:p-5" aria-label="Optimization results summary">
    <div><p className="text-xs font-semibold uppercase tracking-[.16em] text-accent">Completed optimization</p><h2 className="mt-1 text-lg font-semibold">Output model summary</h2><p className="mt-1 text-sm text-muted">A readable summary of the generated artifact and measured resource use.</p></div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <ResultCard label="Output format" value={format} note={String(output.quantization ?? output.precision ?? 'Encoding not specified')} />
      <ResultCard label="Model size" value={formatBytes(sizeAfter)} note={reduction == null ? 'Original size not recorded' : reduction >= 0 ? `${reduction.toFixed(1)}% smaller than source` : `${Math.abs(reduction).toFixed(1)}% larger than source`} />
      {elapsed != null && <ResultCard label="Processing time" value={`${elapsed.toFixed(1)} s`} note="Measured job duration" />}
      <ResultCard label="Peak process memory" value={formatBytes(peakMemory)} note={peakMemory == null ? 'Not measured' : 'Measured peak resident memory'} />
    </div>
    {sizeBefore != null && sizeAfter != null && largest > 0 && <section className="rounded-xl border border-line bg-bg/55 p-4"><h3 className="font-medium">Model size comparison</h3><p className="mt-1 text-xs text-muted">Measured source and output file sizes</p><div className="mt-4 space-y-3"><div><div className="mb-1 flex justify-between gap-3 text-sm"><span>Original</span><span className="tabular-nums text-muted">{formatBytes(sizeBefore)}</span></div><div className="h-3 overflow-hidden rounded-full bg-line/50"><div className="h-full rounded-full bg-slate-400/80" style={{ width: `${Math.max(1, sizeBefore / largest * 100)}%` }} /></div></div><div><div className="mb-1 flex justify-between gap-3 text-sm"><span>Optimized</span><span className="tabular-nums text-muted">{formatBytes(sizeAfter)}</span></div><div className="h-3 overflow-hidden rounded-full bg-line/50"><div className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400" style={{ width: `${Math.max(1, sizeAfter / largest * 100)}%` }} /></div></div></div></section>}
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3"><Info label="Architecture" value={output.architecture} /><Info label="Parameter count" value={output.parameter_count} /><Info label="Quantization" value={output.quantization} /><Info label="Output shards" value={output.shard_count} /><Info label="Checksum (SHA-256)" value={result.checksum_sha256} mono /><Info label="Engine version" value={result.engine_version} /></div>
    {findings.length > 0 && <section className="rounded-lg border border-line p-3"><h3 className="text-sm font-medium">Output inspection notes</h3><ul className="mt-2 space-y-1 text-xs text-muted">{findings.map((finding, index) => <li key={`${String(finding.code)}-${index}`}><span className="mr-2 font-medium text-ink">{String(finding.level ?? 'info').toUpperCase()}</span>{String(finding.message ?? finding.code ?? 'Model inspection finding')}</li>)}</ul></section>}
  </section>
}

function Info({ label, value, mono = false }: { label: string; value: unknown; mono?: boolean }) {
  const text = value == null || value === '' ? 'Not recorded' : typeof value === 'number' ? value.toLocaleString() : String(value)
  return <div className="min-w-0 rounded-lg border border-line px-3 py-2.5"><p className="text-[11px] text-muted">{label}</p><p className={`mt-1 break-all text-sm ${mono ? 'font-mono text-xs' : 'font-medium'}`} title={text}>{text}</p></div>
}
