import { useEffect, useMemo, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import type { EChartsCoreOption } from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

type MetricSummary = { n?: number; mean?: number | null; median?: number | null; stdev?: number | null; p95?: number | null; min?: number | null; max?: number | null; value?: number | null; derived?: boolean }
type ChartMetric = 'generation_tokens_per_s' | 'prompt_tokens_per_s' | 'time_to_first_token_s'
type Sample = { run: number; value: number }

echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

function asRecord(value: unknown): Record<string, unknown> { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : {} }
function finite(value: unknown): number | null { return typeof value === 'number' && Number.isFinite(value) ? value : null }
function bytes(value: number | null): string {
  if (value == null) return 'Not measured'
  const unit = value >= 1024 ** 3 ? 'GB' : 'MB'
  return `${(value / (unit === 'GB' ? 1024 ** 3 : 1024 ** 2)).toFixed(2)} ${unit}`
}
function metricSummary(value: unknown): MetricSummary | null {
  if (typeof value === 'number') return { value }
  const item = asRecord(value)
  return ['mean', 'median', 'value', 'min', 'max', 'p95'].some((key) => key in item) ? item as MetricSummary : null
}
function statValue(value: unknown, field: 'mean' | 'median' | 'value'): number | null {
  const summary = metricSummary(value)
  return finite(summary?.[field])
}
function numberText(value: number | null, digits = 2): string { return value == null ? 'Not measured' : value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits }) }

function metricSamples(raw: unknown, metric: ChartMetric): Sample[] {
  if (!Array.isArray(raw)) return []
  const samples: Sample[] = []
  for (const rowValue of raw) {
    const row = asRecord(rowValue)
    if (row.warmup === true) continue
    let values: number[] = []
    if (Array.isArray(row.samples_ts) || finite(row.avg_ts) != null) {
      const promptTest = finite(row.n_prompt) != null && (finite(row.n_prompt) ?? 0) > 0 && (finite(row.n_gen) ?? 0) === 0
      const generationTest = finite(row.n_gen) != null && (finite(row.n_gen) ?? 0) > 0 && (finite(row.n_prompt) ?? 0) === 0
      if ((metric === 'prompt_tokens_per_s' && promptTest) || (metric === 'generation_tokens_per_s' && generationTest)) {
        values = Array.isArray(row.samples_ts) ? row.samples_ts.map(finite).filter((value): value is number => value != null) : [finite(row.avg_ts)].filter((value): value is number => value != null)
      }
    } else if (metric === 'time_to_first_token_s') {
      values = [finite(row.ttft_s)].filter((value): value is number => value != null)
    } else {
      const countField = metric === 'prompt_tokens_per_s' ? 'prompt_eval_count' : 'eval_count'
      const durationField = metric === 'prompt_tokens_per_s' ? 'prompt_eval_duration_ns' : 'eval_duration_ns'
      const count = finite(row[countField]); const duration = finite(row[durationField])
      if (count != null && duration != null && count > 0 && duration > 0) values = [count / (duration / 1e9)]
    }
    for (const value of values) if (Number.isFinite(value) && value >= 0) samples.push({ run: samples.length + 1, value })
  }
  return samples
}

function MetricCard({ label, value, detail, accent = 'blue' }: { label: string; value: string; detail?: string; accent?: 'blue' | 'cyan' | 'violet' }) {
  const colors = accent === 'cyan' ? 'border-cyan-300/25 from-cyan-400/10' : accent === 'violet' ? 'border-violet-300/25 from-violet-400/10' : 'border-blue-300/25 from-blue-400/10'
  return <article className={`rounded-xl border bg-gradient-to-br ${colors} to-surface p-4`}><p className="text-xs font-medium text-muted">{label}</p><p className="mt-2 break-words text-xl font-semibold tracking-tight text-ink">{value}</p>{detail && <p className="mt-1 text-[11px] text-muted">{detail}</p>}</article>
}

export function BenchmarkResultsDashboard({ result }: { result: Record<string, unknown> }) {
  const chartRef = useRef<HTMLDivElement>(null)
  const metrics = asRecord(result.metrics)
  const model = asRecord(result.model)
  const config = asRecord(result.config)
  const hardware = asRecord(result.hardware)
  const unavailable = asRecord(result.unavailable_metrics)
  const tool = typeof result.tool === 'string' ? result.tool : 'Local benchmark runtime'
  const [selectedMetric, setSelectedMetric] = useState<ChartMetric>('generation_tokens_per_s')
  const availableMetrics = useMemo(() => ([
    { key: 'generation_tokens_per_s' as const, label: 'Generation speed', unit: 'tokens / second' },
    { key: 'prompt_tokens_per_s' as const, label: 'Prompt processing', unit: 'tokens / second' },
    { key: 'time_to_first_token_s' as const, label: 'Time to first token', unit: 'seconds' },
  ]).filter((metric) => metricSamples(result.raw, metric.key).length > 0 || metricSummary(asRecord(result.metrics)[metric.key]) != null), [result.raw, result.metrics])
  const activeMetric = availableMetrics.find((metric) => metric.key === selectedMetric) ?? availableMetrics[0]
  const chartData = activeMetric ? metricSamples(result.raw, activeMetric.key) : []

  useEffect(() => {
    const element = chartRef.current
    if (!element) return
    const chart = echarts.init(element)
    const option: EChartsCoreOption = chartData.length > 1
      ? { animation: false, color: ['#4ca7ff'], tooltip: { trigger: 'axis' }, grid: { left: 52, right: 20, top: 20, bottom: 42 }, xAxis: { type: 'category', name: 'Measured run', data: chartData.map((point) => String(point.run)), axisLabel: { color: '#aab8d7' }, axisLine: { lineStyle: { color: '#52627b' } } }, yAxis: { type: 'value', name: activeMetric?.unit, axisLabel: { color: '#aab8d7' }, splitLine: { lineStyle: { color: 'rgba(148,163,184,.14)' } } }, series: [{ name: activeMetric?.label, type: 'line', smooth: true, showSymbol: true, symbolSize: 7, data: chartData.map((point) => point.value), lineStyle: { width: 3 }, areaStyle: { opacity: .12 } }] }
      : { animation: false, color: ['#4ca7ff'], tooltip: { trigger: 'axis' }, grid: { left: 52, right: 20, top: 20, bottom: 42 }, xAxis: { type: 'category', data: ['Mean', 'Median', 'P95'], axisLabel: { color: '#aab8d7' }, axisLine: { lineStyle: { color: '#52627b' } } }, yAxis: { type: 'value', name: activeMetric?.unit ?? '', axisLabel: { color: '#aab8d7' }, splitLine: { lineStyle: { color: 'rgba(148,163,184,.14)' } } }, series: [{ type: 'bar', barMaxWidth: 44, data: activeMetric ? [statValue(metrics[activeMetric.key], 'mean'), statValue(metrics[activeMetric.key], 'median'), statValue(metrics[activeMetric.key], 'value')] : [] }] }
    chart.setOption(option, true)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element)
    return () => { observer.disconnect(); chart.dispose() }
  }, [chartData, activeMetric, metrics])

  const values = [
    { key: 'generation_tokens_per_s', label: 'Generation throughput', unit: 'tok/s', color: 'blue' as const },
    { key: 'prompt_tokens_per_s', label: 'Prompt processing', unit: 'tok/s', color: 'cyan' as const },
    { key: 'time_to_first_token_s', label: 'Time to first token', unit: 's', color: 'violet' as const },
    { key: 'load_time_s', label: 'Model load time', unit: 's', color: 'blue' as const },
  ]
  const peakMemory = finite(metrics.peak_rss_bytes)
  const fileSize = finite(model.file_size_bytes)
  const totalTokens = asRecord(metrics.total_tokens_per_s)
  const totalValue = finite(totalTokens.value)
  const wallTime = finite(metrics.wall_time_s)
  const repetitions = finite(config.repetitions)
  const cpu = asRecord(hardware.host)
  const metadata = [
    ['Runtime tool', tool], ['Model', String(model.tag ?? model.path ?? 'Not recorded')],
    ['Quantization', String(model.quantization ?? 'Not reported')], ['Model size', bytes(fileSize)],
    ['Prompt tokens', config.prompt_tokens ?? config.num_ctx ?? 'Not recorded'], ['Generated tokens', config.gen_tokens ?? config.num_predict ?? 'Not recorded'],
    ['Measured repetitions', repetitions ?? 'Not recorded'], ['CPU threads', hardware.n_threads ?? 'Runtime default'],
    ['CPU', cpu.cpu_model ?? cpu.cpu_brand ?? 'Not reported'], ['GPU', hardware.gpu_info ?? 'Not reported by runtime'],
  ]
  const emptyMetrics = Object.keys(metrics).length === 0

  return <section className="space-y-4 rounded-xl border border-line bg-surface p-4 sm:p-5" aria-label="Benchmark results dashboard">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-[.16em] text-accent">Measured results</p><h2 className="mt-1 text-lg font-semibold">Benchmark dashboard</h2><p className="mt-1 text-sm text-muted">Actual measurements from {tool}. Missing metrics stay marked as unavailable.</p></div><span className="rounded-full border border-ok/30 bg-ok/10 px-3 py-1 text-xs font-medium text-ok">Real run data</span></div>
    {emptyMetrics ? <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">This completed job did not return benchmark metrics.</p> : <>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {values.map(({ key, label, unit, color }) => {
          const summary = metricSummary(metrics[key])
          const primary = statValue(metrics[key], key === 'load_time_s' ? 'value' : 'mean') ?? statValue(metrics[key], 'value')
          const sampleCount = finite(summary?.n)
          const unavailableReason = unavailable[key] ?? unavailable[key.replace(/_s$/, '')]
          return <MetricCard key={key} label={label} value={primary == null ? 'Not measured' : `${numberText(primary, 2)} ${unit}`} detail={sampleCount == null ? unavailableReason ? String(unavailableReason) : 'Recorded by runtime' : `${sampleCount} measured sample${sampleCount === 1 ? '' : 's'}${summary?.median != null ? ` · median ${numberText(summary.median)} ${unit}` : ''}`} accent={color} />
        })}
        {totalValue != null && <MetricCard label="Combined workload throughput" value={`${numberText(totalValue)} tok/s`} detail={totalTokens.derived === true ? 'Calculated from measured prompt and generation means' : 'Reported by runtime'} accent="cyan" />}
        <MetricCard label="Peak process memory" value={bytes(peakMemory)} detail={peakMemory == null ? String(unavailable.peak_rss_bytes ?? 'Not reported by runtime') : 'Peak resident memory during this run'} accent="violet" />
        {wallTime != null && <MetricCard label="Benchmark duration" value={`${numberText(wallTime)} s`} detail="Elapsed process time" />}
        {fileSize != null && <MetricCard label="Model file size" value={bytes(fileSize)} detail={String(model.quantization ?? 'Model artifact')} />}
      </div>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.3fr)_minmax(260px,.7fr)]">
        <section className="min-w-0 rounded-xl border border-line bg-bg/55 p-3 sm:p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-medium">Run-to-run performance</h3><p className="text-xs text-muted">Hover a point to inspect each measured repetition.</p></div>{availableMetrics.length > 1 && <label className="text-xs text-muted">Metric <select value={activeMetric?.key ?? ''} onChange={(event) => setSelectedMetric(event.target.value as ChartMetric)} className="ml-1 rounded border border-line bg-surface px-2 py-1 text-ink">{availableMetrics.map((metric) => <option key={metric.key} value={metric.key}>{metric.label}</option>)}</select></label>}</div><div ref={chartRef} className="mt-2 h-64 w-full" role="img" aria-label={`${activeMetric?.label ?? 'Benchmark metric'} across measured repetitions`} />{chartData.length === 0 ? <p className="text-center text-xs text-muted">No per-run samples were returned; the chart shows available aggregate statistics.</p> : chartData.length === 1 && <p className="text-center text-xs text-muted">Only one measured sample was returned for this metric.</p>}</section>
        <section className="rounded-xl border border-line bg-bg/55 p-3 sm:p-4"><h3 className="font-medium">Run setup</h3><dl className="mt-3 grid grid-cols-[minmax(90px,.55fr)_minmax(0,1fr)] gap-x-3 gap-y-2 text-xs">{metadata.map(([label, value]) => <div key={String(label)} className="contents"><dt className="text-muted">{String(label)}</dt><dd className="min-w-0 break-words text-ink">{String(value)}</dd></div>)}</dl></section>
      </div>

      <section className="overflow-hidden rounded-xl border border-line"><div className="border-b border-line bg-bg/55 px-4 py-3"><h3 className="font-medium">Metric statistics</h3><p className="text-xs text-muted">Summary values reported by the benchmark runtime.</p></div><div className="overflow-x-auto"><table className="w-full min-w-[720px] text-left text-sm"><thead className="text-xs uppercase text-muted"><tr>{['Metric', 'Mean / value', 'Median', 'Min', 'Max', 'P95', 'Samples'].map((title) => <th key={title} className="px-3 py-2.5 font-medium">{title}</th>)}</tr></thead><tbody className="divide-y divide-line">{values.filter(({ key }) => metricSummary(metrics[key])).map(({ key, label, unit }) => { const summary = metricSummary(metrics[key]); const numeric = ['mean', 'median', 'value', 'min', 'max', 'p95'].some((field) => finite(summary?.[field as keyof MetricSummary]) != null); return <tr key={key}><th className="px-3 py-2.5 font-medium">{label}</th>{(['mean', 'median', 'min', 'max', 'p95'] as const).map((field) => <td key={field} className="px-3 py-2.5 tabular-nums text-muted">{finite(summary?.[field]) == null && field === 'mean' && finite(summary?.value) != null ? `${numberText(finite(summary?.value))} ${unit}` : finite(summary?.[field]) == null ? '—' : `${numberText(finite(summary?.[field]))} ${unit}`}</td>)}<td className="px-3 py-2.5 tabular-nums text-muted">{finite(summary?.n) ?? (numeric ? '1' : '—')}</td></tr> })}</tbody></table></div><p className="px-4 pb-3 text-[11px] text-muted">P95 is shown only when the run collected enough repetitions to calculate it. “—” means not reported.</p></section>
      {Object.keys(unavailable).length > 0 && <details className="rounded-lg border border-line px-4 py-3"><summary className="cursor-pointer text-sm font-medium">Metrics this runtime cannot report</summary><dl className="mt-3 grid gap-2 sm:grid-cols-2">{Object.entries(unavailable).map(([key, reason]) => <div key={key} className="rounded-lg bg-bg/55 p-3"><dt className="text-sm font-medium">{key.replaceAll('_', ' ')}</dt><dd className="mt-1 text-xs text-muted">{String(reason)}</dd></div>)}</dl></details>}
    </>}
  </section>
}
