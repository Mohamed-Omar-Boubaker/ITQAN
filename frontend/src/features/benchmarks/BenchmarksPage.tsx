import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { startBenchmark } from '@/services/benchmark.service'
import { listModels } from '@/services/models.service'
import { getUserPreferences, loadUserPreferences } from '@/services/settings.service'

export default function BenchmarksPage() {
  const preferences = getUserPreferences()
  const [runtime, setRuntime] = useState<'llamacpp' | 'ollama'>('llamacpp')
  const [artifactId, setArtifactId] = useState('')
  const [ollamaModel, setOllamaModel] = useState('')
  const [prompt, setPrompt] = useState('Explain how a hash table works in three sentences.')
  const [promptTokens, setPromptTokens] = useState(512)
  const [generationTokens, setGenerationTokens] = useState(preferences.benchmarkMaxNewTokens)
  const [threads, setThreads] = useState('')
  const [contextLength, setContextLength] = useState(preferences.benchmarkContextLength)
  const [seed, setSeed] = useState(42)
  const [repetitions, setRepetitions] = useState(preferences.benchmarkRepetitions)
  const [warmups, setWarmups] = useState(preferences.benchmarkWarmups)
  const navigate = useNavigate()
  const models = useQuery({ queryKey: ['models'], queryFn: listModels, retry: false })
  const savedPreferences = useQuery({ queryKey: ['workflow-preferences'], queryFn: loadUserPreferences, retry: false })
  const start = useMutation({ mutationFn: startBenchmark, onSuccess: (job) => navigate(`/jobs/${job.id}`) })
  const gguf = models.data?.filter((model) => model.format === 'GGUF' && model.status === 'READY') ?? []
  useEffect(() => {
    if (!savedPreferences.data) return
    setGenerationTokens(savedPreferences.data.benchmarkMaxNewTokens)
    setContextLength(savedPreferences.data.benchmarkContextLength)
    setRepetitions(savedPreferences.data.benchmarkRepetitions)
    setWarmups(savedPreferences.data.benchmarkWarmups)
  }, [savedPreferences.data])
  return <section className="mx-auto max-w-3xl space-y-5">
    <header><p className="text-sm text-muted">Repeatable inference and resource measurements</p><h1 className="text-2xl font-semibold">Benchmark</h1></header>
    <div className="rounded-lg border border-line bg-surface p-5">
      <p className="text-sm text-muted">Metrics depend on the runtime. Unavailable metrics are recorded as unavailable; they are never estimated as measured values.</p>
      <form className="mt-4 grid gap-4 sm:grid-cols-2" onSubmit={(event) => {
        event.preventDefault(); if (start.isPending) return
        if (runtime === 'llamacpp' && !artifactId) return
        if (runtime === 'ollama' && !ollamaModel.trim()) return
        const config = runtime === 'llamacpp'
          ? { prompt_tokens: promptTokens, gen_tokens: generationTokens, repetitions, ...(threads ? { threads: Number(threads) } : {}) }
          : { model: ollamaModel.trim(), prompt: prompt.trim(), num_predict: generationTokens, num_ctx: contextLength, seed, warmup_runs: warmups, repetitions }
        start.mutate({ runtime, ...(runtime === 'llamacpp' ? { artifactId } : {}), config })
      }}>
        <label className="text-sm font-medium sm:col-span-2">Runtime<select value={runtime} onChange={(event) => setRuntime(event.target.value as 'llamacpp' | 'ollama')} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2"><option value="llamacpp">llama.cpp · local GGUF</option><option value="ollama">Ollama · installed model</option></select></label>
        {runtime === 'llamacpp' ? <label className="text-sm font-medium sm:col-span-2">GGUF model<select required value={artifactId} onChange={(event) => setArtifactId(event.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2"><option value="">Select registered model</option>{gguf.map((model) => <option key={model.id} value={model.id}>{model.displayName} · {model.architecture ?? 'architecture unknown'}</option>)}</select></label> : <>
          <label className="text-sm font-medium sm:col-span-2">Installed Ollama model tag<input required value={ollamaModel} onChange={(event) => setOllamaModel(event.target.value)} placeholder="llama3.2:1b" className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
          <label className="text-sm font-medium sm:col-span-2">Same prompt for every run<textarea required value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={3} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        </>}
        {runtime === 'llamacpp' && <label className="text-sm font-medium">Prompt tokens<input type="number" min={1} max={32768} value={promptTokens} onChange={(event) => setPromptTokens(Number(event.target.value))} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>}
        {runtime === 'llamacpp' ? <label className="text-sm font-medium">CPU threads <span className="font-normal text-muted">(engine default)</span><input type="number" min={1} value={threads} onChange={(event) => setThreads(event.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label> : <>
          <label className="text-sm font-medium">Context length<input type="number" min={128} max={131072} value={contextLength} onChange={(event) => setContextLength(Number(event.target.value))} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
          <label className="text-sm font-medium">Random seed<input type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        </>}
        <label className="text-sm font-medium">Generated tokens<input type="number" min={runtime === 'ollama' ? 1 : 0} max={4096} value={generationTokens} onChange={(event) => setGenerationTokens(Number(event.target.value))} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        <label className="text-sm font-medium">Warm-up runs<input type="number" min={0} max={10} value={warmups} onChange={(event) => setWarmups(Number(event.target.value))} disabled={runtime === 'llamacpp'} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2 disabled:opacity-50" /></label>
        <label className="text-sm font-medium">Measured repetitions<input type="number" min={1} max={100} value={repetitions} onChange={(event) => setRepetitions(Number(event.target.value))} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2" /></label>
        <div className="sm:col-span-2">{models.isPending && <LoadingState label="Loading registered models…" />}{models.isError && <ErrorState error={models.error} title="Could not load models" />}{start.isError && <ErrorState error={start.error} title="Could not start benchmark" />}<button disabled={start.isPending || (runtime === 'llamacpp' && !artifactId) || (runtime === 'ollama' && !ollamaModel.trim())} type="submit" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{start.isPending ? 'Starting…' : 'Run benchmark'}</button></div>
      </form>
    </div>
  </section>
}
