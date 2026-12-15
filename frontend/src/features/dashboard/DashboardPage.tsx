import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, Boxes, Cpu, FlaskConical, Gauge, Play, Sparkles, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AmbientOrb } from '@/components/layout/AmbientOrb'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { listModels } from '@/services/models.service'
import { listJobs } from '@/services/jobs.service'
import type { JobSummary } from '@/types/jobs'

const workflows = [
  { to: '/optimize', label: 'Quantization', detail: 'Any model. Any config.', icon: Cpu, tint: 'blue' },
  { to: '/evaluation', label: 'Evaluation', detail: 'Measure model quality.', icon: Gauge, tint: 'cyan' },
  { to: '/benchmarks', label: 'Benchmark', detail: 'Compare real performance.', icon: Trophy, tint: 'blue' },
  { to: '/experiments', label: 'Experiment', detail: 'Track your research.', icon: FlaskConical, tint: 'violet' },
] as const

function objectValue(value: unknown): Record<string, unknown> | undefined {
  return value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : undefined
}

function metricValue(metrics: Record<string, unknown> | undefined, key: string): number | undefined {
  const value = metrics?.[key]
  if (typeof value === 'number') return value
  const mean = objectValue(value)?.mean
  return typeof mean === 'number' ? mean : undefined
}

function formatMetric(value: number | undefined, digits = 1) {
  return value === undefined || !Number.isFinite(value) ? '—' : value.toLocaleString(undefined, { maximumFractionDigits: digits })
}

function jobLabel(job: JobSummary) {
  return `${job.jobType.toLocaleLowerCase().replaceAll('_', ' ')} · ${job.id.slice(0, 8)}`
}

export default function DashboardPage() {
  const models = useQuery({ queryKey: ['models'], queryFn: listModels, refetchInterval: 30_000 })
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: listJobs, refetchInterval: 5_000 })
  const latestBenchmark = jobs.data?.find((job) => job.jobType === 'BENCHMARK' && job.status === 'SUCCEEDED')
  const metrics = objectValue(latestBenchmark?.result?.metrics)
  const activeJobs = jobs.data?.filter((job) => !['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(job.status)) ?? []

  return (
    <section className="space-y-[clamp(1rem,2.55vh,1.5rem)]">
      <div className="dashboard-hero relative isolate -mx-4 min-h-[clamp(360px,49.5vh,466px)] overflow-visible bg-transparent sm:-mx-6 sm:min-h-[clamp(360px,49.5vh,466px)] lg:-mx-14 lg:min-h-[clamp(360px,49.5vh,466px)]">
        <AmbientOrb />
        <div className="relative z-[2] flex min-h-[clamp(360px,49.5vh,466px)] max-w-[830px] flex-col items-start justify-center px-6 py-6 sm:min-h-[clamp(360px,49.5vh,466px)] sm:px-9 lg:min-h-[clamp(360px,49.5vh,466px)] lg:translate-y-8 lg:px-14">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/15 bg-slate-950/20 px-3 py-1.5 text-xs font-medium text-slate-100/95 backdrop-blur-md">
            <Sparkles size={14} className="text-sky-300" aria-hidden="true" /> The all-in-one platform
          </div>
          <h1 className="max-w-[820px] text-[clamp(2.15rem,2.55vw,2.85rem)] font-semibold leading-[1.08] tracking-[-.04em] text-white drop-shadow-[0_2px_24px_rgba(4,14,34,.52)]">Quantize. Evaluate. Benchmark.</h1>
          <p className="mt-3 max-w-[600px] text-[15px] leading-[1.55] text-blue-50/85">Turn local models into lightweight, efficient versions—and measure how they really perform on your machine.</p>
          <div className="mt-6 flex flex-wrap gap-4">
            <Link to="/optimize" className="inline-flex items-center gap-2 rounded-full bg-gradient-to-r from-blue-500 to-sky-400 px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_32px_rgba(40,129,255,.34)] transition hover:brightness-110">
              <Play size={16} fill="currentColor" aria-hidden="true" /> Start quantization <ArrowRight size={15} aria-hidden="true" />
            </Link>
            <Link to="/models" className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/[.065] px-5 py-3 text-sm font-semibold text-white/95 backdrop-blur-md transition hover:bg-white/[.12]"><Boxes size={17} aria-hidden="true" /> Explore models</Link>
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {workflows.map(({ to, label, detail, icon: Icon, tint }) => <Link key={to} to={to} className="glass-panel workflow-card group flex min-h-[clamp(72px,9.8vh,92px)] items-center gap-4 rounded-xl px-4 py-3 transition duration-200 hover:-translate-y-0.5 hover:border-sky-300/30 sm:px-4">
          <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-lg border ${tint === 'cyan' ? 'border-cyan-200/35 bg-cyan-300/[.16] text-cyan-100 shadow-[0_0_22px_rgba(103,232,249,.1)]' : tint === 'violet' ? 'border-violet-200/35 bg-violet-300/[.16] text-violet-100 shadow-[0_0_22px_rgba(196,181,253,.1)]' : 'border-blue-200/35 bg-blue-300/[.16] text-blue-100 shadow-[0_0_22px_rgba(96,165,250,.1)]'}`}><Icon size={23} strokeWidth={1.8} aria-hidden="true" /></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-ink">{label}</span><span className="mt-1 block truncate text-xs text-muted">{detail}</span></span>
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-white/[.055] text-slate-200 transition group-hover:bg-blue-400/15 group-hover:text-sky-100"><ArrowRight size={17} aria-hidden="true" /></span>
        </Link>)}
      </div>

      <div className="dashboard-widgets grid gap-4 xl:grid-cols-[1.08fr_1.18fr_.92fr]">
        <section className="glass-panel min-w-0 rounded-xl p-3.5">
          <div className="flex items-center justify-between gap-3"><div className="flex items-center gap-2.5"><Activity size={19} className="text-sky-300" aria-hidden="true" /><h2 className="text-sm font-semibold">Recent jobs</h2></div><Link className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-sky-300" to="/jobs">View all <ArrowRight size={14} aria-hidden="true" /></Link></div>
          {jobs.isError && <div className="mt-4"><ErrorState error={jobs.error} title="Could not load recent jobs" /></div>}
          {jobs.isPending && <div className="mt-4"><LoadingState label="Loading recent jobs…" /></div>}
          {jobs.data?.length === 0 && <p className="mt-5 rounded-xl border border-dashed border-line px-3 py-8 text-center text-sm text-muted">Jobs will appear here when you start a workflow.</p>}
          {!!jobs.data?.length && <ul className="mt-3 divide-y divide-white/[.055]">
            {jobs.data.slice(0, 4).map((job) => <li key={job.id} className="flex items-center gap-3 py-3 first:pt-2 last:pb-0">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-white/[.07] bg-white/[.035] text-sky-200"><Activity size={16} aria-hidden="true" /></span>
              <Link to={`/jobs/${job.id}`} className="min-w-0 flex-1"><span className="block truncate text-xs font-semibold capitalize text-ink">{jobLabel(job)}</span><span className="mt-1 block truncate text-[11px] text-muted">{job.stage ?? job.status.toLocaleLowerCase()}</span></Link>
              <span className={`shrink-0 rounded-full border px-2 py-1 text-[10px] font-semibold ${job.status === 'SUCCEEDED' ? 'border-emerald-200/45 bg-emerald-400/[.2] text-emerald-100 shadow-[0_0_16px_rgba(52,211,153,.12)]' : job.status === 'FAILED' || job.status === 'CANCELLED' ? 'border-rose-200/45 bg-rose-500/[.2] text-rose-100 shadow-[0_0_16px_rgba(251,113,133,.12)]' : 'border-sky-200/40 bg-sky-400/[.18] text-sky-100'}`}>{job.status.toLocaleLowerCase()}</span>
            </li>)}
          </ul>}
        </section>

        <section className="glass-panel min-w-0 rounded-xl p-3.5">
          <div className="flex items-center justify-between gap-3"><div className="flex items-center gap-2.5"><Gauge size={19} className="text-sky-300" aria-hidden="true" /><h2 className="text-sm font-semibold">Latest benchmark</h2></div><Link className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-sky-300" to="/benchmarks">View benchmarks <ArrowRight size={14} aria-hidden="true" /></Link></div>
          {jobs.isError && !latestBenchmark && <p className="mt-5 text-sm text-muted">Benchmark results are unavailable.</p>}
          {jobs.isPending && <div className="mt-4"><LoadingState label="Loading benchmark results…" /></div>}
          {!jobs.isPending && !jobs.isError && !latestBenchmark && <div className="mt-4 flex min-h-[150px] flex-col items-center justify-center rounded-xl border border-dashed border-line px-4 text-center"><Gauge size={22} className="text-muted" aria-hidden="true" /><p className="mt-3 text-sm font-medium">No completed benchmark yet</p><p className="mt-1 text-xs text-muted">Run one to see measured speed and memory here.</p></div>}
          {latestBenchmark && <>
            <Link to={`/jobs/${latestBenchmark.id}`} className="mt-4 block truncate text-xs font-medium text-muted hover:text-sky-300">{latestBenchmark.engineId ?? 'Local engine'} · {latestBenchmark.id.slice(0, 8)}</Link>
            <div className="mt-4 grid grid-cols-3 gap-2 border-t border-white/[.06] pt-4">
              <div><p className="text-xl font-semibold tracking-tight text-ink">{formatMetric(metricValue(metrics, 'generation_tokens_per_s'))}</p><p className="mt-1 text-[11px] text-muted">Generation tok/s</p></div>
              <div><p className="text-xl font-semibold tracking-tight text-ink">{formatMetric(metricValue(metrics, 'prompt_tokens_per_s'))}</p><p className="mt-1 text-[11px] text-muted">Prompt tok/s</p></div>
              <div><p className="text-xl font-semibold tracking-tight text-ink">{formatMetric(metricValue(metrics, 'peak_rss_bytes') ? (metricValue(metrics, 'peak_rss_bytes') as number) / (1024 ** 3) : undefined, 2)}<span className="ml-1 text-xs font-medium text-muted">GB</span></p><p className="mt-1 text-[11px] text-muted">Peak memory</p></div>
            </div>
            <p className="mt-4 text-[10px] text-muted">Measured on this device · {latestBenchmark.finishedAt ? new Date(latestBenchmark.finishedAt).toLocaleString() : 'completed run'}</p>
          </>}
        </section>

        <section className="glass-panel min-w-0 rounded-xl p-3.5">
          <div className="flex items-center justify-between gap-3"><div className="flex items-center gap-2.5"><Boxes size={19} className="text-amber-300" aria-hidden="true" /><h2 className="text-sm font-semibold">Model library</h2></div><Link className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-sky-300" to="/models">View all <ArrowRight size={14} aria-hidden="true" /></Link></div>
          {models.isError && <div className="mt-4"><ErrorState error={models.error} title="Could not load models" /></div>}
          {models.isPending && <div className="mt-4"><LoadingState label="Loading models…" /></div>}
          {models.data && <>
            <div className="mt-4 flex items-end justify-between border-b border-white/[.06] pb-3"><div><p className="text-3xl font-semibold tracking-tight">{models.data.length}</p><p className="mt-1 text-xs text-muted">Registered local models</p></div><span className="grid h-10 w-10 place-items-center rounded-xl border border-blue-300/15 bg-blue-300/[.07] text-blue-200"><Boxes size={19} aria-hidden="true" /></span></div>
            {models.data.length > 0 ? <ul className="divide-y divide-white/[.055]">{models.data.slice(0, 4).map((model) => <li key={model.id}><Link to={`/models/${model.id}`} className="flex items-center gap-3 py-3 last:pb-0"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white/[.04] text-sky-300"><Cpu size={16} aria-hidden="true" /></span><span className="min-w-0 flex-1"><span className="block truncate text-xs font-medium">{model.displayName}</span><span className="mt-1 block text-[10px] text-muted">{model.quantization ?? model.format}</span></span><span className="text-[10px] text-muted">{model.kind.toLocaleLowerCase()}</span></Link></li>)}</ul> : <p className="mt-4 text-xs text-muted">Import a model to begin.</p>}
          </>}
          <Link to="/jobs" className="mt-4 flex items-center justify-between border-t border-white/[.06] pt-3 text-[11px] text-muted hover:text-sky-300"><span>{activeJobs.length} active {activeJobs.length === 1 ? 'job' : 'jobs'}</span><ArrowRight size={14} aria-hidden="true" /></Link>
        </section>
      </div>
    </section>
  )
}
