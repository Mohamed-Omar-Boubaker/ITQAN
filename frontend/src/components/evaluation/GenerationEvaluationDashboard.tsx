import { useEffect, useMemo, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import type { EChartsCoreOption } from 'echarts/core'
import { BarChart, LineChart, ScatterChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { JobLogPage } from '@/types/jobs'

interface EvaluationPoint {
  model_id: string; display_name?: string; sample_id: string; repetition: number; task_type: string
  score: number | null; latency_s: number | null; ttft_s: number | null
  prompt_tokens_per_s?: number | null; generation_tokens_per_s?: number | null
}
interface Summary { n?: number; mean?: number | null; median?: number | null; stdev?: number | null; p95?: number | null; min?: number | null; max?: number | null; ci95?: [number, number] | null }
interface TaskResult { score?: Summary; definition?: string; n_generations?: number }
interface ModelResult {
  display_name?: string; architecture?: string | null; quantization?: string | null; checksum_sha256?: string
  file_size_bytes?: number; peak_rss_bytes?: number | null; n_samples?: number; repetitions?: number
  tasks?: Record<string, TaskResult>; performance?: Record<string, Summary & { n_generations?: number }>
  paired_deltas?: Record<string, { n_paired?: number; direction?: string; vs_baseline?: Summary }>
}
type View = 'overview' | 'quality' | 'performance' | 'footprint' | 'tradeoff' | 'robustness'
type PerformanceMetric = 'latency_s' | 'ttft_s' | 'generation_tokens_per_s' | 'prompt_tokens_per_s'
type TradeoffMetric = 'size' | 'latency' | 'memory'

echarts.use([BarChart, LineChart, ScatterChart, GridComponent, LegendComponent, TooltipComponent, DataZoomComponent, CanvasRenderer])

function asRecord(value: unknown): Record<string, unknown> { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : {} }
function finite(value: unknown): number | null { return typeof value === 'number' && Number.isFinite(value) ? value : null }
function percent(value: number | null | undefined, digits = 1): string { return value == null ? '—' : `${(value * 100).toFixed(digits)}%` }
function seconds(value: number | null | undefined): string { return value == null ? '—' : `${value.toFixed(2)} s` }
function rate(value: number | null | undefined): string { return value == null ? '—' : `${value.toFixed(1)} tok/s` }
function gib(value: number | null | undefined): string { return value == null ? '—' : `${(value / 1024 ** 3).toFixed(2)} GB` }
function ci(summary: Summary | undefined, scale = 1, suffix = scale === 1 ? ' s' : ' pp'): string {
  const bounds = summary?.ci95
  return Array.isArray(bounds) && bounds.length === 2 && finite(bounds[0]) != null && finite(bounds[1]) != null
    ? `${(bounds[0] * scale).toFixed(1)} to ${(bounds[1] * scale).toFixed(1)}${suffix}` : 'not available'
}
function downloadCsv(rows: string[][], filename: string) {
  const quote = (value: string) => `"${value.replaceAll('"', '""')}"`
  const blob = new Blob([rows.map((row) => row.map(quote).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click()
  URL.revokeObjectURL(url)
}

export function GenerationEvaluationDashboard({ logs, finalResult }: { logs?: JobLogPage; finalResult?: Record<string, unknown> | null }) {
  const [task, setTask] = useState('')
  const [view, setView] = useState<View>('overview')
  const [performanceMetric, setPerformanceMetric] = useState<PerformanceMetric>('latency_s')
  const [tradeoffMetric, setTradeoffMetric] = useState<TradeoffMetric>('size')
  const chartElement = useRef<HTMLDivElement>(null)
  const points = useMemo(() => (logs?.entries ?? []).flatMap((entry): EvaluationPoint[] => {
    if (!entry.message.startsWith('EVAL_SAMPLE ')) return []
    try {
      const point = JSON.parse(entry.message.slice('EVAL_SAMPLE '.length)) as EvaluationPoint
      return point && typeof point.model_id === 'string' && typeof point.task_type === 'string' ? [point] : []
    } catch { return [] }
  }), [logs?.entries])
  const resultModels = asRecord(finalResult?.models) as Record<string, ModelResult>
  const baselineId = typeof finalResult?.baseline_model_id === 'string' ? finalResult.baseline_model_id : ''
  const modelIds = useMemo(() => {
    const ids = [...new Set([...Object.keys(resultModels), ...points.map((point) => point.model_id)])]
    return ids.sort((a, b) => a === baselineId ? -1 : b === baselineId ? 1 : 0)
  }, [resultModels, points, baselineId])
  const displayNames = Object.fromEntries(modelIds.map((id) => [id, resultModels[id]?.display_name ?? points.find((p) => p.model_id === id)?.display_name ?? id.slice(0, 8)]))
  const taskTypes = [...new Set([...points.map((point) => point.task_type), ...modelIds.flatMap((id) => Object.keys(resultModels[id]?.tasks ?? {}))].filter((type) => type !== 'human_review'))]
  const activeTask = taskTypes.includes(task) ? task : taskTypes[0] ?? ''
  const scored = points.filter((point) => point.task_type === activeTask && typeof point.score === 'number')
  const sampleKeys = [...new Set(scored.map((point) => `${point.sample_id} · r${point.repetition + 1}`))]
  const liveMeans = modelIds.map((modelId) => {
    const values = scored.filter((point) => point.model_id === modelId).map((point) => point.score as number)
    return { modelId, n: values.length, mean: values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null }
  })
  const firstModelId = modelIds[0]
  const baseline = resultModels[baselineId] ?? (firstModelId ? resultModels[firstModelId] : undefined)
  const baselineTask = baseline?.tasks?.[activeTask]
  const result = finalResult ?? {}
  const config = asRecord(result.config)
  const dataset = asRecord(result.dataset)
  const hardware = asRecord(result.hardware)
  const metricNames: Record<PerformanceMetric, string> = {
    latency_s: 'End-to-end latency', ttft_s: 'Time to first token',
    generation_tokens_per_s: 'Generation throughput', prompt_tokens_per_s: 'Prompt processing throughput',
  }
  const allRows = useMemo(() => {
    const header = ['Model', 'Task', 'Accuracy', 'Accuracy CI95', 'Latency mean (s)', 'Latency median (s)', 'TTFT mean (s)', 'Generation tok/s', 'Prompt tok/s', 'Model size (bytes)', 'Peak RSS (bytes)', 'SHA-256']
    const rows = modelIds.map((id) => {
      const model = resultModels[id] ?? {}
      const taskResult = model.tasks?.[activeTask]
      return [displayNames[id] ?? id, activeTask, String(taskResult?.score?.mean ?? ''), ci(taskResult?.score, 100, '%'),
        String(model.performance?.latency_s?.mean ?? ''), String(model.performance?.latency_s?.median ?? ''),
        String(model.performance?.ttft_s?.mean ?? ''), String(model.performance?.generation_tokens_per_s?.mean ?? ''),
        String(model.performance?.prompt_tokens_per_s?.mean ?? ''), String(model.file_size_bytes ?? ''),
        String(model.peak_rss_bytes ?? ''), model.checksum_sha256 ?? '']
    })
    return [header, ...rows]
  }, [modelIds, resultModels, activeTask, displayNames])

  const scoreSeries = useMemo(() => modelIds.map((id) => ({ name: displayNames[id] ?? id, type: 'line' as const, connectNulls: false,
    showSymbol: true, symbolSize: 7, data: sampleKeys.map((key) => scored.find((point) => point.model_id === id && `${point.sample_id} · r${point.repetition + 1}` === key)?.score ?? null) })), [modelIds, displayNames, sampleKeys, scored])

  useEffect(() => {
    const element = chartElement.current
    if (!element || view === 'overview' || view === 'robustness') return
    const chart = echarts.init(element)
    const common = { animation: false, tooltip: { trigger: 'axis' as const }, legend: { type: 'scroll' as const, textStyle: { color: '#a4aab7' } },
      grid: { left: 60, right: 26, top: 48, bottom: 76, containLabel: true },
      dataZoom: [{ type: 'inside' as const }, { type: 'slider' as const, height: 18, bottom: 12 }],
      xAxis: { type: 'category' as const, axisLabel: { color: '#a4aab7', rotate: 24, interval: 'auto' as const }, axisLine: { lineStyle: { color: '#687386' } } } }
    let option: EChartsCoreOption
    if (view === 'quality') {
      option = { ...common, tooltip: { trigger: 'axis', formatter: (items: unknown) => {
        const rows = Array.isArray(items) ? items as Array<{ seriesName: string; dataIndex: number; value: unknown }> : []
        const sample = sampleKeys[rows[0]?.dataIndex ?? 0] ?? ''
        return [sample, ...rows.map((row) => `${row.seriesName}: ${typeof row.value === 'number' ? percent(row.value) : 'not scored'}`)].join('<br/>')
      } }, xAxis: { ...common.xAxis, data: sampleKeys.map((_key, index) => String(index + 1)), name: 'Question number' },
        yAxis: { type: 'value', min: 0, max: 1, interval: 0.25, name: 'Accuracy', axisLabel: { formatter: (value: number) => `${Math.round(value * 100)}%`, color: '#a4aab7' } }, series: scoreSeries }
    } else if (view === 'performance') {
      const metric = performanceMetric
      const metricKeys: Record<PerformanceMetric, keyof EvaluationPoint> = { latency_s: 'latency_s', ttft_s: 'ttft_s', generation_tokens_per_s: 'generation_tokens_per_s', prompt_tokens_per_s: 'prompt_tokens_per_s' }
      const timedPoints = points.filter((point) => finite(point[metricKeys[metric]]) != null)
      const keys = [...new Set(timedPoints.map((point) => `${point.sample_id} · r${point.repetition + 1}`))]
      option = { ...common, tooltip: { trigger: 'axis', formatter: (items: unknown) => {
        const rows = Array.isArray(items) ? items as Array<{ seriesName: string; dataIndex: number; value: unknown }> : []
        const sample = keys[rows[0]?.dataIndex ?? 0] ?? ''
        const suffix = metric.includes('tokens_per_s') ? ' tok/s' : ' s'
        return [sample, ...rows.map((row) => `${row.seriesName}: ${typeof row.value === 'number' ? `${row.value.toFixed(2)}${suffix}` : 'not measured'}`)].join('<br/>')
      } }, xAxis: { ...common.xAxis, data: keys.map((_key, index) => String(index + 1)), name: 'Generation number' },
        yAxis: { type: 'value', name: metric.includes('tokens_per_s') ? 'tokens / second' : 'seconds', axisLabel: { color: '#a4aab7' } },
        series: modelIds.map((id) => ({ name: displayNames[id] ?? id, type: 'line' as const, showSymbol: false, connectNulls: false,
          data: keys.map((key) => timedPoints.find((point) => point.model_id === id && `${point.sample_id} · r${point.repetition + 1}` === key)?.[metricKeys[metric]] ?? null) })) }
    } else if (view === 'tradeoff') {
      const field = tradeoffMetric === 'size' ? 'file_size_bytes' : tradeoffMetric === 'latency' ? 'latency_s' : 'peak_rss_bytes'
      const divisor = tradeoffMetric === 'size' || tradeoffMetric === 'memory' ? 1024 ** 3 : 1
      const axisName = tradeoffMetric === 'size' ? 'Model file size (GB)' : tradeoffMetric === 'latency' ? 'Mean latency (s)' : 'Peak process RSS (GB)'
      option = { ...common, tooltip: { trigger: 'item', formatter: (item: unknown) => {
        const point = item as { seriesName?: string; value?: [number, number] }
        const xSuffix = tradeoffMetric === 'latency' ? ' s' : ' GB'
        return `${point.seriesName ?? 'Model'}<br/>${axisName}: ${point.value?.[0].toFixed(2)}${xSuffix}<br/>Accuracy: ${percent(point.value?.[1])}`
      } }, xAxis: { type: 'value', name: axisName, axisLabel: { color: '#a4aab7' }, scale: true },
        yAxis: { type: 'value', name: 'Accuracy', min: 0, max: 1, interval: 0.25, axisLabel: { formatter: (value: number) => `${Math.round(value * 100)}%`, color: '#a4aab7' } },
        series: modelIds.map((id) => {
          const model = resultModels[id] ?? {}
          const x = tradeoffMetric === 'latency' ? finite(model.performance?.[field as PerformanceMetric]?.mean) : finite(model[field as 'file_size_bytes' | 'peak_rss_bytes'])
          const y = finite(model.tasks?.[activeTask]?.score?.mean)
          return { name: displayNames[id] ?? id, type: 'scatter' as const, symbolSize: 18,
            data: x == null || y == null ? [] : [{ value: [x / divisor, y] }] }
        }) }
    } else {
      const chartModels = modelIds.map((id) => resultModels[id] ?? {})
      option = { ...common, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items: unknown) => {
        const rows = Array.isArray(items) ? items as Array<{ seriesName: string; axisValue: string | number; value: unknown }> : []
        return [String(rows[0]?.axisValue ?? ''), ...rows.map((row) => `${row.seriesName}: ${typeof row.value === 'number' ? `${row.value.toFixed(2)} GB` : 'not measured'}`)].join('<br/>')
      } }, xAxis: { type: 'category', data: modelIds.map((id) => displayNames[id] ?? id), axisLabel: { color: '#a4aab7', rotate: 12 } },
        yAxis: { type: 'value', name: 'GB', axisLabel: { formatter: (value: number) => value.toFixed(1), color: '#a4aab7' } },
        series: [{ name: 'Model file', type: 'bar', data: chartModels.map((model) => finite(model.file_size_bytes) == null ? null : (model.file_size_bytes as number) / 1024 ** 3) },
          { name: 'Peak process memory', type: 'bar', data: chartModels.map((model) => finite(model.peak_rss_bytes) == null ? null : (model.peak_rss_bytes as number) / 1024 ** 3) }] }
    }
    chart.setOption(option, true)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element)
    return () => { observer.disconnect(); chart.dispose() }
  }, [view, performanceMetric, tradeoffMetric, points, scoreSeries, sampleKeys, modelIds, displayNames, resultModels, activeTask])

  const views: Array<{ id: View; label: string }> = [
    { id: 'overview', label: 'Overview' }, { id: 'quality', label: 'Quality' },
    { id: 'performance', label: 'Performance' }, { id: 'footprint', label: 'Memory & size' },
    { id: 'tradeoff', label: 'Efficiency trade-off' }, { id: 'robustness', label: 'Robustness & limits' },
  ]
  const total = finite(dataset.total_examples)
  const selected = finite(dataset.n_samples)
  const candidate = resultModels[modelIds.find((id) => id !== baselineId) ?? '']
  const candidateDelta = candidate?.paired_deltas?.[activeTask]?.vs_baseline
  const baselineSize = finite(baseline?.file_size_bytes)
  const candidateSize = finite(candidate?.file_size_bytes)
  const sizeReduction = baselineSize && candidateSize ? 1 - candidateSize / baselineSize : null
  const baselineRss = finite(baseline?.peak_rss_bytes)
  const candidateRss = finite(candidate?.peak_rss_bytes)
  const memoryReduction = baselineRss != null && candidateRss != null && baselineRss > 0 ? 1 - candidateRss / baselineRss : null
  const comparison = asRecord(result.comparability)
  const taskDefinition = baselineTask?.definition

  return <section className="space-y-4 rounded-lg border border-line bg-surface p-4" aria-label="Interactive scientific evaluation dashboard">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><h2 className="font-semibold">Interactive evaluation dashboard</h2><p className="text-sm text-muted">Measured results from completed local generations. Unmeasured metrics are labeled.</p></div>
      <div className="flex flex-wrap gap-2">{finalResult && <button type="button" onClick={() => downloadCsv(allRows, 'llmforge-evaluation-summary.csv')} className="rounded border border-line px-3 py-1.5 text-sm hover:bg-bg">Export summary CSV</button>}
        {taskTypes.length > 0 && <label className="text-sm">Quality metric<select value={activeTask} onChange={(event) => setTask(event.target.value)} className="ml-2 rounded border border-line bg-bg px-2 py-1">{taskTypes.map((item) => <option key={item}>{item}</option>)}</select></label>}</div>
    </div>
    <div role="tablist" aria-label="Evaluation result views" className="flex flex-wrap gap-2 border-b border-line pb-2">{views.map((item) => <button key={item.id} role="tab" aria-selected={view === item.id} type="button" onClick={() => setView(item.id)} className={`rounded px-3 py-1.5 text-sm ${view === item.id ? 'bg-accent text-accent-ink' : 'border border-line hover:bg-bg'}`}>{item.label}</button>)}</div>

    {view === 'overview' && <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{modelIds.map((id, index) => {
        const model = resultModels[id] ?? {}
        const live = liveMeans.find((item) => item.modelId === id)
        const metric = model.tasks?.[activeTask]?.score
        const score = finite(metric?.mean) ?? live?.mean ?? null
        const latency = finite(model.performance?.latency_s?.mean)
        const throughput = finite(model.performance?.generation_tokens_per_s?.mean)
        return <article key={id} className="rounded-lg border border-line bg-bg p-3"><p className="truncate text-xs text-muted">{index === 0 ? 'Baseline' : `Candidate ${index}`} · {displayNames[id]}</p><p className="mt-1 text-2xl font-semibold">{percent(score, 1)}</p><p className="text-xs text-muted">{metric?.n ?? live?.n ?? 0} scored · 95% CI {metric ? ci(metric, 100, '%') : 'pending'}</p><div className="mt-3 grid grid-cols-2 gap-2 border-t border-line pt-2 text-xs"><div><span className="text-muted">Mean latency</span><p className="font-medium">{seconds(latency)}</p></div><div><span className="text-muted">Generation rate</span><p className="font-medium">{rate(throughput)}</p></div></div></article>
      })}</div>
      <div className="overflow-x-auto rounded-lg border border-line"><table className="w-full min-w-[680px] text-left text-sm"><thead className="bg-bg text-xs text-muted"><tr><th className="p-3">Model</th><th className="p-3">Accuracy</th><th className="p-3">Mean latency</th><th className="p-3">TTFT</th><th className="p-3">Generation speed</th><th className="p-3">File size</th><th className="p-3">Peak RAM</th></tr></thead><tbody>{modelIds.map((id) => { const model = resultModels[id] ?? {}; const summary = model.tasks?.[activeTask]?.score; return <tr key={id} className="border-t border-line"><td className="p-3 font-medium">{displayNames[id]}</td><td className="p-3">{percent(finite(summary?.mean), 1)} <span className="text-xs text-muted">{summary ? `CI ${ci(summary, 100, '%')}` : ''}</span></td><td className="p-3">{seconds(finite(model.performance?.latency_s?.mean))}</td><td className="p-3">{seconds(finite(model.performance?.ttft_s?.mean))}</td><td className="p-3">{rate(finite(model.performance?.generation_tokens_per_s?.mean))}</td><td className="p-3">{gib(finite(model.file_size_bytes))}</td><td className="p-3">{gib(finite(model.peak_rss_bytes))}</td></tr> })}</tbody></table></div>
      <div className="grid gap-3 sm:grid-cols-3"><InfoCard label="Model size reduction" value={percent(sizeReduction)} note={candidateSize && baselineSize ? `${(baselineSize / candidateSize).toFixed(2)}× smaller file` : 'Requires two measured artifacts'} /><InfoCard label="Peak memory reduction" value={percent(memoryReduction)} note="Measured process-tree RSS during inference" /><InfoCard label="Paired quality difference" value={candidateDelta ? `${(finite(candidateDelta.mean) ?? 0) >= 0 ? '+' : ''}${((finite(candidateDelta.mean) ?? 0) * 100).toFixed(1)} pp` : '—'} note={candidateDelta ? `95% CI ${ci(candidateDelta, 100)} · ${candidate?.paired_deltas?.[activeTask]?.n_paired ?? 0} paired samples` : 'Final paired score interval unavailable'} /></div>
    </div>}

    {view === 'quality' && <div className="space-y-3"><div className="grid gap-3 sm:grid-cols-2">{modelIds.map((id) => { const summary = resultModels[id]?.tasks?.[activeTask]?.score; const live = liveMeans.find((item) => item.modelId === id); return <div key={id} className="rounded border border-line p-3"><p className="text-xs text-muted">{displayNames[id]}</p><p className="text-xl font-semibold">{percent(finite(summary?.mean) ?? live?.mean, 1)}</p><p className="text-xs text-muted">95% CI {summary ? ci(summary, 100, '%') : 'available after completion'} · n={summary?.n ?? live?.n ?? 0}</p></div> })}</div><div className="rounded border border-line bg-bg px-3 py-2 text-sm"><strong>Paired candidate − baseline:</strong> {candidateDelta ? `${((finite(candidateDelta.mean) ?? 0) * 100).toFixed(1)} percentage points; 95% CI ${ci(candidateDelta, 100)}. ${candidateDelta.ci95 && candidateDelta.ci95[0] <= 0 && candidateDelta.ci95[1] >= 0 ? 'The interval includes zero; this run does not resolve a quality difference.' : 'The interval excludes zero for this sample.'}` : 'Waiting for final paired results.'}</div><div ref={chartElement} className="h-[26rem] w-full" role="img" aria-label={`Per-question ${activeTask} result by model`} />{taskDefinition && <p className="text-xs text-muted">Metric definition: {taskDefinition}</p>}</div>}

    {view === 'performance' && <div className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">Explore per-generation timings and throughput. Zoom and hover for sample details.</p><label className="text-sm">Metric<select value={performanceMetric} onChange={(event) => setPerformanceMetric(event.target.value as PerformanceMetric)} className="ml-2 rounded border border-line bg-bg px-2 py-1">{Object.entries(metricNames).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label></div><div ref={chartElement} className="h-[26rem] w-full" role="img" aria-label={`Per-generation ${metricNames[performanceMetric]} by model`} /><div className="grid gap-2 sm:grid-cols-2">{modelIds.map((id) => { const summary = resultModels[id]?.performance?.[performanceMetric]; const isRate = performanceMetric.includes('tokens_per_s'); return <div key={id} className="rounded border border-line p-3"><p className="text-xs text-muted">{displayNames[id]} · mean / median / p95</p><p className="font-medium">{summary ? isRate ? `${rate(summary.mean)} / ${rate(summary.median)} / ${rate(summary.p95)}` : `${seconds(summary.mean)} / ${seconds(summary.median)} / ${seconds(summary.p95)}` : 'Not measured'}</p><p className="text-xs text-muted">95% CI for mean: {summary ? ci(summary, 1) : 'not available'}</p></div> })}</div></div>}

    {view === 'footprint' && <div className="space-y-4"><div ref={chartElement} className="h-[24rem] w-full" role="img" aria-label="Model file size and peak process memory by model" /><div className="grid gap-3 sm:grid-cols-2">{modelIds.map((id) => { const model = resultModels[id] ?? {}; return <article key={id} className="rounded border border-line p-3"><h3 className="font-medium">{displayNames[id]}</h3><dl className="mt-2 grid grid-cols-2 gap-2 text-sm"><dt className="text-muted">Actual model file</dt><dd>{gib(finite(model.file_size_bytes))}</dd><dt className="text-muted">Peak process RSS</dt><dd>{gib(finite(model.peak_rss_bytes))}</dd><dt className="text-muted">Quantization</dt><dd>{model.quantization ?? 'Baseline / unspecified'}</dd></dl></article> })}</div><p className="text-xs text-muted">Peak RSS is runtime process memory, not isolated weight memory. VRAM, energy, and KV-cache-per-token were not measured in this run.</p></div>}

    {view === 'tradeoff' && <div className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">Each point is a measured model. Higher accuracy and lower resource use are preferable; no composite score is invented.</p><label className="text-sm">Compare quality against<select value={tradeoffMetric} onChange={(event) => setTradeoffMetric(event.target.value as TradeoffMetric)} className="ml-2 rounded border border-line bg-bg px-2 py-1"><option value="size">Model size</option><option value="latency">Mean latency</option><option value="memory">Peak process memory</option></select></label></div><div ref={chartElement} className="h-[26rem] w-full" role="img" aria-label={`Accuracy versus ${tradeoffMetric} by model`} /><p className="text-xs text-muted">Only models with both a final task score and the selected measured resource value appear. Bootstrap uncertainty is shown in the Quality view.</p></div>}

    {view === 'robustness' && <div className="space-y-3"><div className="rounded border border-line bg-bg p-3"><h3 className="font-medium">What this run covered</h3><dl className="mt-2 grid gap-2 text-sm sm:grid-cols-2"><dt className="text-muted">Dataset</dt><dd>{String(dataset.path ?? 'Not recorded')}</dd><dt className="text-muted">Selected questions</dt><dd>{selected ?? points.length ? `${selected ?? points.length}${total ? ` of ${total}` : ''}` : 'Not recorded'}</dd><dt className="text-muted">Task types</dt><dd>{taskTypes.join(', ') || 'Not recorded'}</dd><dt className="text-muted">Context length</dt><dd>{String(config.context_length ?? comparison.context_length ?? 'Not recorded')} tokens</dd><dt className="text-muted">Repetitions</dt><dd>{String(config.repetitions ?? comparison.repetitions ?? 'Not recorded')}</dd><dt className="text-muted">Temperature / seed</dt><dd>{String(config.temperature ?? comparison.temperature ?? '—')} / {String(config.seed ?? comparison.seed ?? '—')}</dd><dt className="text-muted">Hardware</dt><dd>{`${String(hardware.cpu_physical ?? 'unknown')} physical CPU cores · ${gib(finite(hardware.ram_total_bytes))} RAM · ${Array.isArray(hardware.gpus) ? hardware.gpus.length : 0} GPUs detected`}</dd></dl></div><div className="rounded border border-warn/40 p-3 text-sm"><h3 className="font-medium">Not measured in this run</h3><p className="mt-1 text-muted">Long-context degradation across multiple context lengths, repeated-run behavioral consistency, multilingual robustness, coding/math task scores, energy per token, VRAM, and KV-cache memory per token. These stay unavailable until a workflow collects them; they are not inferred from MMLU accuracy or RSS.</p></div><div className="rounded border border-line p-3 text-sm"><h3 className="font-medium">Interpretation limits</h3><p className="mt-1 text-muted">The sample is drawn from public MMLU test data and may overlap model training data. A single seed and one repetition do not test output consistency. The result supports a paired comparison on these selected questions only.</p></div></div>}

    {view !== 'overview' && view !== 'robustness' && !finalResult && !points.length && <p className="text-sm text-muted">Waiting for real evaluation samples.</p>}
    {finalResult && <details className="rounded border border-line p-3"><summary className="cursor-pointer text-sm font-medium text-accent">Scientific details and raw metrics</summary><pre className="mt-2 max-h-96 overflow-auto rounded bg-bg p-3 text-xs">{JSON.stringify(finalResult, null, 2)}</pre></details>}
    <p className="text-xs text-muted">Per-question scores update as generations complete. Final intervals use sample-level bootstrap resampling; candidate quality deltas are paired by sample. Results describe only this dataset and setup.</p>
  </section>
}

function InfoCard({ label, value, note }: { label: string; value: string; note: string }) {
  return <article className="rounded border border-line p-3"><p className="text-xs text-muted">{label}</p><p className="mt-1 text-lg font-semibold">{value}</p><p className="text-xs text-muted">{note}</p></article>
}

