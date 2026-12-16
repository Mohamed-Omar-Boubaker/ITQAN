import { useEffect, useMemo, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import type { EChartsCoreOption } from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

export type ComparisonRun = { jobId: string; jobType: string; fingerprint?: string | null; metrics: Record<string, unknown>; model?: unknown }
type Summary = { mean?: number | null; median?: number | null; min?: number | null; max?: number | null; p95?: number | null; n?: number }
echarts.use([BarChart, GridComponent, TooltipComponent, CanvasRenderer])

function record(value: unknown): Record<string, unknown> { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : {} }
function finite(value: unknown): number | null { return typeof value === 'number' && Number.isFinite(value) ? value : null }
function readSummary(value: unknown): Summary | null {
  if (typeof value === 'number') return { mean: value, n: 1 }
  const item = record(value)
  return ['mean', 'median', 'value', 'min', 'max', 'p95'].some((key) => key in item)
    ? { mean: finite(item.mean) ?? finite(item.value), median: finite(item.median), min: finite(item.min), max: finite(item.max), p95: finite(item.p95), n: finite(item.n) ?? undefined }
    : null
}
function allMetricKeys(runs: ComparisonRun[]): string[] { return [...new Set(runs.flatMap((run) => Object.keys(run.metrics)))].sort((a, b) => a.localeCompare(b)) }
function unitFor(key: string): string { return key.endsWith('.score') ? 'percent' : key.endsWith('_tokens_per_s') ? 'tokens/s' : key.endsWith('_bytes') ? 'bytes' : key.endsWith('_s') ? 'seconds' : '' }
function labelFor(key: string): string { return key.split('.').map((part) => part.replaceAll('_', ' ')).join(' · ') }
function format(value: number | null, key: string): string {
  if (value == null) return '—'
  if (key.endsWith('.score')) return `${(value * 100).toFixed(1)}%`
  const shown = key.endsWith('_bytes') ? value >= 1024 ** 3 ? `${(value / 1024 ** 3).toFixed(2)} GB` : `${(value / 1024 ** 2).toFixed(1)} MB` : value.toLocaleString(undefined, { maximumFractionDigits: 2 })
  return unitFor(key) && !key.endsWith('_bytes') ? `${shown} ${unitFor(key)}` : shown
}

export function ExperimentMetricComparison({ runs }: { runs: ComparisonRun[] }) {
  const element = useRef<HTMLDivElement>(null)
  const keys = useMemo(() => allMetricKeys(runs), [runs])
  const [selectedMetric, setSelectedMetric] = useState('')
  const active = keys.includes(selectedMetric) ? selectedMetric : keys.find((key) => runs.some((run) => readSummary(run.metrics[key])?.mean != null)) ?? keys[0] ?? ''
  const chartRows = runs.map((run) => ({ name: `${run.jobType} · ${run.jobId.slice(0, 8)}`, value: readSummary(run.metrics[active])?.mean ?? null }))
  const hasChartData = chartRows.some((row) => row.value != null)
  const firstFingerprint = runs[0]?.fingerprint
  const comparable = runs.length < 2 || Boolean(firstFingerprint && runs.every((run) => run.fingerprint === firstFingerprint))

  useEffect(() => {
    const target = element.current
    if (!target || !hasChartData) return
    const chart = echarts.init(target)
    const option: EChartsCoreOption = { animation: false, color: ['#4ba5ff'], tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items: unknown) => {
      const row = Array.isArray(items) ? (items[0] as { axisValue?: string; value?: unknown } | undefined) : undefined
      return `${row?.axisValue ?? ''}<br/>${labelFor(active)}: ${format(finite(row?.value), active)}`
    } }, grid: { left: 54, right: 18, top: 16, bottom: 58, containLabel: true }, xAxis: { type: 'category', data: chartRows.map((row) => row.name), axisLabel: { color: '#aab8d7', rotate: chartRows.length > 3 ? 18 : 0 }, axisLine: { lineStyle: { color: '#52627b' } } }, yAxis: { type: 'value', name: unitFor(active), axisLabel: { color: '#aab8d7', formatter: active.endsWith('.score') ? (value: number) => `${(value * 100).toFixed(0)}%` : undefined }, splitLine: { lineStyle: { color: 'rgba(148,163,184,.14)' } } }, series: [{ name: labelFor(active), type: 'bar', barMaxWidth: 48, itemStyle: { borderRadius: [6, 6, 0, 0] }, data: chartRows.map((row) => row.value) }] }
    chart.setOption(option, true)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(target)
    return () => { observer.disconnect(); chart.dispose() }
  }, [active, chartRows, hasChartData])

  if (!keys.length) return <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">These runs do not contain comparable numeric metrics. Open a run to view its detailed dashboard.</p>

  return <section className="space-y-3 rounded-xl border border-line bg-bg/35 p-3 sm:p-4" aria-label="Visual comparison of selected run metrics">
    <div className="flex flex-wrap items-end justify-between gap-2"><div><h3 className="font-medium">Measured metrics at a glance</h3><p className="text-xs text-muted">Charts use each run’s recorded means. No values are estimated.</p></div><label className="text-xs text-muted">Chart metric<select value={active} onChange={(event) => setSelectedMetric(event.target.value)} className="ml-2 max-w-64 rounded border border-line bg-surface px-2 py-1 text-ink">{keys.map((key) => <option key={key} value={key}>{labelFor(key)}</option>)}</select></label></div>
    {!comparable ? <p className="rounded-lg border border-warn/30 bg-warn/5 p-3 text-xs text-muted">The selected runs have different or missing configuration fingerprints. Their measurements are shown in the table, but the chart is hidden to avoid implying an apples-to-apples comparison.</p> : hasChartData ? <div ref={element} className="h-56 w-full" role="img" aria-label={`${labelFor(active)} comparison chart`} /> : <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">This metric has no numeric measurements to chart.</p>}
    <div className="overflow-x-auto rounded-lg border border-line"><table className="w-full min-w-[640px] text-left text-sm"><thead className="bg-bg/70 text-xs uppercase text-muted"><tr><th className="px-3 py-2">Metric</th>{runs.map((run) => <th key={run.jobId} className="px-3 py-2">{run.jobType} · {run.jobId.slice(0, 8)}</th>)}</tr></thead><tbody className="divide-y divide-line">{keys.map((key) => <tr key={key}><th className="px-3 py-2.5 font-medium">{labelFor(key)}<span className="mt-0.5 block text-[10px] font-normal text-muted">Mean · median · P95</span></th>{runs.map((run) => { const summary = readSummary(run.metrics[key]); return <td key={run.jobId} className="px-3 py-2.5 tabular-nums"><span className="font-medium">{format(summary?.mean ?? null, key)}</span><span className="mt-0.5 block text-[10px] text-muted">{summary ? `${format(summary.median ?? null, key)} median · ${format(summary.p95 ?? null, key)} P95 · n=${summary.n ?? '—'}` : 'Not reported'}</span></td> })}</tr>)}</tbody></table></div>
  </section>
}
