import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { listEvaluationDatasets, registerEvaluationDataset, startGenerationEvaluation, startPerplexity, uploadEvaluationDataset, validateGeneration, type GenerationEvaluationRequest } from '@/services/evaluation.service'
import { listModels } from '@/services/models.service'
import { getUserPreferences, loadUserPreferences } from '@/services/settings.service'

export default function EvaluationPage() {
  const preferences = getUserPreferences()
  const [artifactId, setArtifactId] = useState('')
  const [datasetPath, setDatasetPath] = useState('')
  const [datasetToRegister, setDatasetToRegister] = useState('')
  const [uploadProgress, setUploadProgress] = useState(0)
  const uploadInput = useRef<HTMLInputElement>(null)
  const [contextLength, setContextLength] = useState(512)
  const [maxChunks, setMaxChunks] = useState('')
  const [threads, setThreads] = useState('')

  const [baselineId, setBaselineId] = useState('')
  const [candidateIds, setCandidateIds] = useState<string[]>([])
  const [jsonlPath, setJsonlPath] = useState('')
  const [evalContext, setEvalContext] = useState(preferences.evaluationContextLength)
  const [maxNewTokens, setMaxNewTokens] = useState(preferences.evaluationMaxNewTokens)
  const [repetitions, setRepetitions] = useState(1)
  const [seed, setSeed] = useState(42)
  const [temperature, setTemperature] = useState(0)
  const [topP, setTopP] = useState(0.95)
  const [topK, setTopK] = useState(40)
  const [evalThreads, setEvalThreads] = useState(preferences.evaluationThreads)
  const [maxExamples, setMaxExamples] = useState(preferences.evaluationMaxExamples ? String(preferences.evaluationMaxExamples) : '')
  const [saveSamples, setSaveSamples] = useState(false)
  const [planKey, setPlanKey] = useState('')

  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const models = useQuery({ queryKey: ['models'], queryFn: listModels, retry: false })
  const savedPreferences = useQuery({ queryKey: ['workflow-preferences'], queryFn: loadUserPreferences, retry: false })
  const datasets = useQuery({ queryKey: ['evaluation-datasets'], queryFn: listEvaluationDatasets, retry: false })
  const registerDataset = useMutation({
    mutationFn: registerEvaluationDataset,
    onSuccess: async (dataset) => {
      await queryClient.invalidateQueries({ queryKey: ['evaluation-datasets'] })
      if (dataset.format === 'JSONL') setJsonlPath(dataset.path)
      else setDatasetPath(dataset.path)
      setDatasetToRegister('')
    },
  })
  const uploadDataset = useMutation({
    mutationFn: (file: File) => uploadEvaluationDataset(file, setUploadProgress),
    onSuccess: async (dataset) => {
      await queryClient.invalidateQueries({ queryKey: ['evaluation-datasets'] })
      if (dataset.format === 'JSONL') setJsonlPath(dataset.path)
      else setDatasetPath(dataset.path)
      setUploadProgress(0)
    },
    onError: () => setUploadProgress(0),
  })
  const pplStart = useMutation({ mutationFn: startPerplexity, onSuccess: (job) => navigate(`/jobs/${job.id}`) })
  const genValidate = useMutation({ mutationFn: validateGeneration, onSuccess: (_plan, variables) => setPlanKey(JSON.stringify(variables)) })
  const genStart = useMutation({ mutationFn: startGenerationEvaluation, onSuccess: (job) => navigate(`/jobs/${job.id}`) })
  const gguf = models.data?.filter((model) => model.format === 'GGUF' && model.status === 'READY') ?? []
  useEffect(() => {
    if (!savedPreferences.data) return
    setEvalContext(savedPreferences.data.evaluationContextLength)
    setMaxNewTokens(savedPreferences.data.evaluationMaxNewTokens)
    setEvalThreads(savedPreferences.data.evaluationThreads)
    setMaxExamples(savedPreferences.data.evaluationMaxExamples ? String(savedPreferences.data.evaluationMaxExamples) : '')
  }, [savedPreferences.data])
  const request = useMemo<GenerationEvaluationRequest>(() => ({
    artifactIds: [baselineId, ...candidateIds].filter(Boolean), datasetPath: jsonlPath.trim(),
    config: { context_length: evalContext, max_new_tokens: maxNewTokens, repetitions, seed, temperature,
      top_p: topP, top_k: topK, threads: evalThreads, save_samples: saveSamples,
      ...(maxExamples ? { max_examples: Number(maxExamples) } : {}) },
  }), [baselineId, candidateIds, jsonlPath, evalContext, maxNewTokens, repetitions, seed, temperature, topP, topK, evalThreads, saveSamples, maxExamples])
  const requestKey = JSON.stringify(request)
  const planIsCurrent = Boolean(genValidate.data?.valid && planKey === requestKey)
  const validatedPlan = planIsCurrent ? genValidate.data : undefined

  return <section className="mx-auto max-w-4xl space-y-6">
    <header><p className="text-sm text-muted">Same held-out prompts, decoding settings, and hardware for baseline and quantized models</p><h1 className="text-2xl font-semibold">Scientific evaluation</h1></header>

    <div className="space-y-4 rounded-lg border border-line bg-surface p-5">
      <div><h2 className="font-semibold">Paired generation comparison</h2><p className="mt-1 text-sm text-muted">Runs each sample against a baseline and 1–3 candidate GGUFs using the installed llama-server. The JSONL file determines which task metric applies to each sample. The same prompts and per-sample seeds are used for every model.</p></div>
      {models.isPending && <LoadingState label="Loading model registry…" />}
      {models.isError && <ErrorState error={models.error} title="Could not load models" />}
      {models.data && <>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-medium">Baseline model<select value={baselineId} onChange={(e) => { setBaselineId(e.target.value); setCandidateIds((ids) => ids.filter((id) => id !== e.target.value)) }} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2"><option value="">Select original or baseline GGUF</option>{gguf.map((m) => <option key={m.id} value={m.id}>{m.displayName} · {m.quantization ?? m.format}</option>)}</select></label>
          <label className="text-sm font-medium">JSONL evaluation dataset
            <select value={jsonlPath} onChange={(e) => setJsonlPath(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2">
              <option value="">Choose a discovered dataset…</option>{datasets.data?.filter((dataset) => dataset.format === 'JSONL').map((dataset) => <option key={dataset.id} value={dataset.path}>{dataset.name} · {dataset.examples.toLocaleString()} examples</option>)}
            </select>
            <span className="mt-1 block font-normal text-muted">Place JSONL files in the configured data folder under <code>datasets</code>; ITQAN discovers them automatically. Or register an existing data-root path below.</span>
          </label>
        </div>
        <div className="rounded-md border border-line bg-bg p-3">
          <label className="block text-sm font-medium">Register a dataset already inside the data folder<input value={datasetToRegister} onChange={(e) => setDatasetToRegister(e.target.value)} placeholder="datasets/my-evaluation.jsonl" className="mt-1 w-full rounded-md border border-line bg-surface px-3 py-2" /><span className="mt-1 block font-normal text-muted">Use a path relative to the configured data folder. ITQAN checks the file and records its checksum.</span></label>
          <div className="mt-2 flex flex-wrap items-center gap-3"><button type="button" disabled={!datasetToRegister.trim() || registerDataset.isPending} onClick={() => registerDataset.mutate(datasetToRegister.trim())} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">{registerDataset.isPending ? 'Checking dataset…' : 'Register and select dataset'}</button><button type="button" onClick={() => void datasets.refetch()} disabled={datasets.isFetching} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">{datasets.isFetching ? 'Refreshing…' : 'Refresh dataset list'}</button>{registerDataset.isError && <ErrorState error={registerDataset.error} title="Could not register dataset" />}{datasets.isError && <ErrorState error={datasets.error} title="Could not discover datasets" />}</div>
          <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line pt-3"><input ref={uploadInput} type="file" accept=".jsonl,.txt,application/json,text/plain" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; event.target.value = ''; if (file) { setUploadProgress(0); uploadDataset.mutate(file) } }} /><button type="button" disabled={uploadDataset.isPending} onClick={() => uploadInput.current?.click()} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">{uploadDataset.isPending ? `Uploading dataset… ${uploadProgress}%` : 'Choose dataset from this computer'}</button><span className="text-xs text-muted">Saved locally under the data folder · JSONL/TXT · max 256 MiB</span>{uploadDataset.isError && <ErrorState error={uploadDataset.error} title="Could not upload dataset" />}</div>
        </div>
        <fieldset className="rounded-md border border-line p-3"><legend className="px-1 text-sm font-medium">Candidate models to compare</legend><div className="grid gap-2 sm:grid-cols-2">{gguf.filter((m) => m.id !== baselineId).map((m) => <label key={m.id} className="flex items-start gap-2 text-sm"><input type="checkbox" checked={candidateIds.includes(m.id)} onChange={(e) => setCandidateIds((ids) => e.target.checked ? [...ids, m.id].slice(0, 3) : ids.filter((id) => id !== m.id))} disabled={candidateIds.length >= 3 && !candidateIds.includes(m.id)} /><span>{m.displayName} <span className="text-muted">· {m.quantization ?? m.format}</span></span></label>)}</div></fieldset>
        <div className="grid gap-3 sm:grid-cols-4">
          <label className="text-sm">Context length<input type="number" min={128} max={131072} value={evalContext} onChange={(e) => setEvalContext(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Max new tokens<input type="number" min={1} max={4096} value={maxNewTokens} onChange={(e) => setMaxNewTokens(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Repetitions<input type="number" min={1} max={10} value={repetitions} onChange={(e) => setRepetitions(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Random seed<input type="number" min={0} value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Temperature<input type="number" min={0} max={2} step={0.05} value={temperature} onChange={(e) => setTemperature(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Top-p<input type="number" min={0.01} max={1} step={0.01} value={topP} onChange={(e) => setTopP(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">Top-k<input type="number" min={0} max={1000} value={topK} onChange={(e) => setTopK(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm">CPU threads<input type="number" min={1} max={256} value={evalThreads} onChange={(e) => setEvalThreads(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="text-sm sm:col-span-2">Maximum examples <span className="text-muted">(blank = all, random sample if capped)</span><input type="number" min={1} max={2000} value={maxExamples} onChange={(e) => setMaxExamples(e.target.value)} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
          <label className="flex items-start gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={saveSamples} onChange={(e) => setSaveSamples(e.target.checked)} /><span>Save prompts, references, and generated outputs to a local JSONL report. Off by default because it may contain sensitive text.</span></label>
        </div>
        <details className="rounded border border-line p-3 text-sm"><summary className="cursor-pointer font-medium">Dataset format and scientific cautions</summary><p className="mt-2 text-muted">Each JSONL line needs <code>id</code>, <code>prompt</code>, and <code>task_type</code>. Supported task types: <code>exact_match</code> and <code>token_f1</code> need a string <code>reference</code>; <code>choice_accuracy</code> scores A/B/C/D answers and ignores explanation after the selected letter; <code>json_valid</code> can include <code>required_keys</code>; <code>human_review</code> has no automated score. Use representative, held-out data. Exact match and token F1 are lexical metrics, not semantic judgments. Bootstrap intervals quantify sample variation for this dataset; they do not guarantee generalization.</p></details>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" disabled={gguf.length < 2 || !baselineId || candidateIds.length === 0 || !jsonlPath.trim() || genValidate.isPending} onClick={() => { setPlanKey(''); genValidate.mutate(request) }} className="rounded-md border border-line px-4 py-2 text-sm disabled:opacity-50">{genValidate.isPending ? 'Checking tools and dataset…' : 'Validate evaluation plan'}</button>
          {validatedPlan && <button type="button" disabled={genStart.isPending} onClick={() => genStart.mutate(request)} className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{genStart.isPending ? 'Starting…' : `Run ${validatedPlan.generation_count} real generations`}</button>}
        </div>
        {genValidate.isError && <ErrorState error={genValidate.error} title="Evaluation preflight failed" />}
        {genStart.isError && <ErrorState error={genStart.error} title="Could not start evaluation" />}
        {validatedPlan && <div className="rounded-md border border-line bg-bg p-3 text-sm"><p className="font-medium">Validated against {validatedPlan.tool} {validatedPlan.tool_version ?? '(version unknown)'}</p><p className="mt-1 text-muted">{validatedPlan.dataset.examples} examples · SHA-256 {validatedPlan.dataset.sha256} · {validatedPlan.generation_count} generations</p><p className="mt-1 text-warn">{validatedPlan.warning}</p><ul className="mt-2 space-y-1">{validatedPlan.models.map((model) => <li key={model.artifact_id}>{model.display_name}: {model.architecture ?? 'architecture unknown'} {model.quantization ? `· ${model.quantization}` : ''} · {model.file_size_bytes.toLocaleString()} bytes</li>)}</ul></div>}
      </>}
    </div>

    <div className="rounded-lg border border-line bg-surface p-5">
      <h2 className="font-semibold">Perplexity (llama.cpp)</h2>
      <p className="mt-1 text-sm text-muted">For base-style text models, use a plain-text held-out dataset and <code>llama-perplexity</code>. This token-level likelihood measure is separate from generated-answer task metrics.</p>
      {models.data && <form className="mt-4 grid gap-4 sm:grid-cols-2" onSubmit={(event) => { event.preventDefault(); if (artifactId && datasetPath.trim()) pplStart.mutate({ artifactId, config: { dataset_path: datasetPath.trim(), context_length: contextLength, ...(maxChunks ? { max_chunks: Number(maxChunks) } : {}), ...(threads ? { threads: Number(threads) } : {}) } }) }}>
        <label className="text-sm font-medium sm:col-span-2">GGUF model<select required value={artifactId} onChange={(e) => setArtifactId(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2"><option value="">Select registered model</option>{gguf.map((m) => <option key={m.id} value={m.id}>{m.displayName}</option>)}</select></label>
        <label className="text-sm font-medium sm:col-span-2">Plain-text dataset<select value={datasetPath} onChange={(e) => setDatasetPath(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-bg px-3 py-2"><option value="">Choose a discovered text dataset…</option>{datasets.data?.filter((dataset) => dataset.format === 'TEXT').map((dataset) => <option key={dataset.id} value={dataset.path}>{dataset.name} · {dataset.examples.toLocaleString()} lines</option>)}</select><span className="mt-1 block font-normal text-muted">Text files in the configured data folder under <code>datasets</code> are discovered automatically.</span></label>
        <label className="text-sm">Context length<input type="number" min={8} max={131072} value={contextLength} onChange={(e) => setContextLength(Number(e.target.value))} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
        <label className="text-sm">Maximum chunks<input type="number" min={1} value={maxChunks} onChange={(e) => setMaxChunks(e.target.value)} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
        <label className="text-sm">CPU threads<input type="number" min={1} value={threads} onChange={(e) => setThreads(e.target.value)} className="mt-1 w-full rounded border border-line bg-bg px-2 py-1.5" /></label>
        <div className="sm:col-span-2">{pplStart.isError && <ErrorState error={pplStart.error} title="Could not start perplexity evaluation" />}<button disabled={!artifactId || !datasetPath.trim() || pplStart.isPending} type="submit" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink disabled:opacity-50">{pplStart.isPending ? 'Starting…' : 'Run perplexity'}</button></div>
      </form>}
    </div>
  </section>
}
