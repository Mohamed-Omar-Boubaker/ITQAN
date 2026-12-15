import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { getModel, getModelLineage } from '@/services/models.service'
import { LineageGraph } from '@/components/models/LineageGraph'

function bytes(value: number): string {
  if (!Number.isFinite(value) || value < 0) return 'Unknown'
  if (value < 1024) return `${value} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let size = value / 1024
  let index = 0
  while (size >= 1024 && index < units.length - 1) { size /= 1024; index += 1 }
  return `${size.toFixed(1)} ${units[index]}`
}

export default function ModelDetailsPage() {
  const { id = '' } = useParams()
  const query = useQuery({ queryKey: ['models', id], queryFn: () => getModel(id), enabled: Boolean(id) })
  const lineage = useQuery({ queryKey: ['models', id, 'lineage'], queryFn: () => getModelLineage(id), enabled: Boolean(id) })
  if (query.isPending) return <LoadingState label="Loading model details…" />
  if (query.isError) return <ErrorState error={query.error} title="Could not load model details" />
  const model = query.data

  return <section className="space-y-5">
    <Link className="text-sm text-accent hover:underline" to="/models">← Back to model library</Link>
    <div><p className="text-sm text-muted">{model.kind.toLocaleLowerCase()} artifact · {model.status.toLocaleLowerCase()}</p>
      <h1 className="text-2xl font-semibold">{model.displayName}</h1></div>
    <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {[
        ['Format', model.format], ['Architecture', model.architecture ?? 'Unknown'], ['Quantization', model.quantization ?? '—'],
        ['File size', bytes(model.fileSizeBytes)], ['Parameters', model.parameterCount?.toLocaleString() ?? 'Unknown'],
        ['Source', model.sourceType.toLocaleLowerCase()], ['Created', new Date(model.createdAt).toLocaleString()],
      ].map(([label, value]) => <div key={label} className="rounded-lg border border-line bg-surface p-4">
        <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt><dd className="mt-1 break-words font-medium">{value}</dd>
      </div>)}
    </dl>
    <div className="rounded-lg border border-line bg-surface p-4">
      <h2 className="font-semibold">Files and shards</h2>
      {model.files.length === 0 ? <p className="mt-2 text-sm text-muted">No per-file records are available.</p> :
        <ul className="mt-2 divide-y divide-line">{model.files.map((file) => <li key={file.relativePath} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
          <span className="break-all">{file.relativePath}</span><span className="text-muted">{bytes(file.fileSize)}{file.shardCount ? ` · shard ${file.shardIndex ?? '?'} of ${file.shardCount}` : ''}</span>
        </li>)}</ul>}
    </div>
    <div className="rounded-lg border border-line bg-surface p-4 text-sm">
      <h2 className="font-semibold">Artifact identity</h2>
      <p className="mt-2 break-all text-muted">ID: {model.id}</p>
      <p className="mt-1 break-all text-muted">SHA-256: {model.checksum ?? 'Not recorded'}</p>
      {model.parentArtifactId && <p className="mt-1 break-all text-muted">Parent artifact: {model.parentArtifactId}</p>}
    </div>
    {lineage.isError && <ErrorState error={lineage.error} title="Could not load artifact lineage" />}
    {lineage.data && <LineageGraph nodes={lineage.data} selectedId={model.id} />}
  </section>
}
