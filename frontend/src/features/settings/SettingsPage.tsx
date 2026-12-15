import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { getCapabilities, getHealth } from '@/services/system.service'
import { defaultPreferences, getUserPreferences, loadUserPreferences, saveUserPreferences, type UserPreferences } from '@/services/settings.service'

export default function SettingsPage() {
  const [preferences, setPreferences] = useState<UserPreferences>(() => getUserPreferences())
  const [savedAt, setSavedAt] = useState<'database' | 'browser' | null>(null)
  const savedPreferences = useQuery({ queryKey: ['workflow-preferences'], queryFn: loadUserPreferences, retry: false })
  const savePreferences = useMutation({ mutationFn: saveUserPreferences, onSuccess: setSavedAt })
  useEffect(() => { if (savedPreferences.data) setPreferences(savedPreferences.data) }, [savedPreferences.data])
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth, refetchInterval: 15_000 })
  const capabilities = useQuery({ queryKey: ['capabilities'], queryFn: getCapabilities, refetchInterval: 60_000 })
  const data = capabilities.data as { hardware?: Record<string, unknown>; engines?: Array<{ status?: { id?: string; name?: string; installed?: boolean; implemented?: boolean; version?: string | null } }> } | undefined
  return <section className="space-y-5">
    <div><p className="text-sm text-muted">Local service diagnostics</p><h1 className="text-2xl font-semibold">Settings</h1></div>
    <div className="rounded-lg border border-line bg-surface p-4"><h2 className="font-semibold">Services</h2>
      {health.isPending && <LoadingState label="Checking local services…" />}{health.isError && <ErrorState error={health.error} title="Could not load service status" />}
      {health.data && <dl className="mt-3 grid gap-2 sm:grid-cols-3">{Object.entries(health.data.components ?? {}).map(([key, value]) => <div key={key} className="rounded border border-line p-3"><dt className="text-sm capitalize">{key.replace(/([A-Z])/g, ' $1')}</dt><dd className={value.status === 'UP' ? 'mt-1 text-sm text-ok' : 'mt-1 text-sm text-warn'}>{value.status} · {value.message ?? ''}</dd></div>)}</dl>}
    </div>
    <div className="rounded-lg border border-line bg-surface p-4"><h2 className="font-semibold">Detected hardware</h2>
      {capabilities.isPending && <LoadingState label="Detecting available hardware and engines…" />}{capabilities.isError && <ErrorState error={capabilities.error} title="Could not load engine capabilities" />}
      {data?.hardware && <dl className="mt-3 grid gap-2 sm:grid-cols-2">{Object.entries(data.hardware).map(([key, value]) => <div key={key} className="rounded border border-line p-3"><dt className="text-xs uppercase text-muted">{key.replaceAll('_', ' ')}</dt><dd className="mt-1 break-words text-sm">{typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl>}
    </div>
    <div className="rounded-lg border border-line bg-surface p-4"><h2 className="font-semibold">Optimization engines</h2>
      {data?.engines && <ul className="mt-3 divide-y divide-line">{data.engines.map((engine, index) => <li key={engine.status?.id ?? index} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span>{engine.status?.name ?? engine.status?.id ?? 'Engine'}</span><span className={engine.status?.installed && engine.status.implemented ? 'text-ok' : 'text-muted'}>{engine.status?.implemented ? (engine.status.installed ? `Ready${engine.status.version ? ` · ${engine.status.version}` : ''}` : 'Not installed') : 'Not implemented'}</span></li>)}</ul>}
    </div>
    <form className="rounded-lg border border-line bg-surface p-4" onSubmit={(event) => { event.preventDefault(); setSavedAt(null); savePreferences.mutate(preferences) }}>
      <h2 className="font-semibold">Workflow defaults</h2><p className="mt-1 text-sm text-muted">Saved in the local application database and cached in this browser. These values prefill new evaluation and benchmark forms; each run still records the settings you actually use.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {([
          ['evaluationContextLength', 'Evaluation context length', 128, 131072],
          ['evaluationMaxNewTokens', 'Evaluation max new tokens', 1, 4096],
          ['evaluationThreads', 'Evaluation CPU threads', 1, 256],
          ['evaluationMaxExamples', 'Evaluation max examples (0 = all)', 0, 2000],
          ['benchmarkContextLength', 'Benchmark context length', 128, 131072],
          ['benchmarkMaxNewTokens', 'Benchmark generated tokens', 1, 4096],
          ['benchmarkRepetitions', 'Benchmark repetitions', 1, 100],
          ['benchmarkWarmups', 'Benchmark warm-up runs', 0, 10],
        ] as const).map(([key, label, min, max]) => <label key={key} className="text-sm">{label}<input type="number" min={min} max={max} value={preferences[key]} onChange={(event) => { setSavedAt(null); setPreferences((current) => ({ ...current, [key]: Number(event.target.value) })) }} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>)}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3"><button type="submit" disabled={savePreferences.isPending} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{savePreferences.isPending ? 'Saving…' : 'Save defaults'}</button><button type="button" onClick={() => { setPreferences(defaultPreferences); setSavedAt(null); savePreferences.mutate(defaultPreferences) }} className="rounded-md border border-line px-4 py-2 text-sm">Reset defaults</button>{savedAt && <span role="status" className="text-sm text-ok">Defaults saved {savedAt === 'database' ? 'in the local database' : 'in this browser (database unavailable)'}.</span>}</div>
    </form>
    <div className="rounded-lg border border-line bg-bg p-4 text-sm"><h2 className="font-semibold">Local configuration and privacy</h2><p className="mt-2 text-muted">Model files, evaluation datasets, job history, result artifacts, and workflow defaults stay local. The browser only caches those non-secret defaults. Data root, PostgreSQL connection, Ollama endpoint, and llama.cpp paths are managed by the local configuration file; restart ITQAN after changing those machine-level settings. Back up the data folder and PostgreSQL database separately before upgrades.</p></div>
  </section>
}
