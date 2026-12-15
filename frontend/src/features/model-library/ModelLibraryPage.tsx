import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { deleteModels, listModels } from '@/services/models.service'

type KindFilter = 'ALL' | 'ORIGINAL' | 'CONVERTED' | 'OPTIMIZED'

export default function ModelLibraryPage() {
  const client = useQueryClient()
  const [kind, setKind] = useState<KindFilter>('ALL')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const models = useQuery({ queryKey: ['models'], queryFn: listModels })
  const rows = useMemo(() => (models.data ?? []).filter((model) => {
    const matchesKind = kind === 'ALL' || model.kind.toUpperCase() === kind
    const query = search.trim().toLocaleLowerCase()
    const matchesSearch = !query || [model.displayName, model.format, model.architecture ?? '', model.quantization ?? '']
      .some((value) => value.toLocaleLowerCase().includes(query))
    return matchesKind && matchesSearch
  }), [kind, models.data, search])
  const allVisibleSelected = rows.length > 0 && rows.every((model) => selected.has(model.id))
  const remove = useMutation({ mutationFn: deleteModels, onSuccess: () => {
    setSelected(new Set())
    void client.invalidateQueries({ queryKey: ['models'] })
    void client.invalidateQueries({ queryKey: ['jobs'] })
    void client.invalidateQueries({ queryKey: ['job-history'] })
    void client.invalidateQueries({ queryKey: ['experiments'] })
  } })
  const toggleAll = () => setSelected((current) => {
    const next = new Set(current)
    if (allVisibleSelected) rows.forEach((model) => next.delete(model.id))
    else rows.forEach((model) => next.add(model.id))
    return next
  })
  const deleteSelected = () => {
    const ids = [...selected]
    if (ids.length && window.confirm(`Permanently delete ${ids.length} selected model record${ids.length === 1 ? '' : 's'} and its files from this device? Linked evaluation and benchmark history will also be deleted, and experiment model links will be removed. Models still used by jobs or unselected derived models must be deleted from those first.`)) remove.mutate(ids)
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><p className="text-sm text-muted">Your local registry</p><h1 className="text-2xl font-semibold">Model library</h1></div>
        <div className="flex flex-wrap gap-2"><button type="button" onClick={deleteSelected} disabled={!selected.size || remove.isPending} className="inline-flex items-center gap-2 rounded-md bg-bad px-4 py-2 text-sm font-semibold text-white disabled:opacity-45"><Trash2 size={15} />Delete selected {selected.size ? `(${selected.size})` : ''}</button><Link className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-ink" to="/import">Import model</Link></div>
      </div>
      {remove.isError && <ErrorState error={remove.error} title="Could not delete selected models" />}

      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter model type">
        {(['ALL', 'ORIGINAL', 'CONVERTED', 'OPTIMIZED'] as const).map((filter) => (
          <button key={filter} type="button" onClick={() => setKind(filter)} aria-pressed={kind === filter}
            className={`rounded-full border px-3 py-1.5 text-sm ${kind === filter ? 'border-accent bg-accent text-accent-ink' : 'border-line hover:bg-surface'}`}>
            {filter === 'ALL' ? 'All models' : filter[0] + filter.slice(1).toLocaleLowerCase()}
          </button>
        ))}
      </div>

      <label className="block max-w-md text-sm">Search models
        <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name, format, architecture…"
          className="mt-1 w-full rounded-md border border-line bg-surface px-3 py-2 text-ink placeholder:text-muted" />
      </label>

      {models.isPending && <LoadingState label="Loading registered models…" />}
      {models.isError && <ErrorState error={models.error} title="Could not load the model library" />}
      {models.data && rows.length === 0 && <EmptyState title={search || kind !== 'ALL' ? 'No matching models' : 'No models imported yet'}>
        {search || kind !== 'ALL' ? 'Change the search or filter to see more models.' : <>Import a local model to add it to your registry. <Link className="text-accent underline" to="/import">Start an import</Link>.</>}
      </EmptyState>}
      {rows.length > 0 && <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[660px] text-left text-sm">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted"><tr>
            <th className="w-12 px-4 py-3 font-medium"><input type="checkbox" aria-label="Select all matching models" checked={allVisibleSelected} onChange={toggleAll} /></th><th className="px-4 py-3 font-medium">Model</th><th className="px-4 py-3 font-medium">Format</th>
            <th className="px-4 py-3 font-medium">Architecture</th><th className="px-4 py-3 font-medium">Quantization</th>
            <th className="px-4 py-3 font-medium">Artifact</th><th className="px-4 py-3 font-medium">Status</th>
          </tr></thead>
          <tbody className="divide-y divide-line">{rows.map((model) => <tr key={model.id} className="hover:bg-bg">
            <td className="px-4 py-3"><input type="checkbox" aria-label={`Select ${model.displayName}`} checked={selected.has(model.id)} onChange={(event) => setSelected((current) => { const next = new Set(current); event.target.checked ? next.add(model.id) : next.delete(model.id); return next })} /></td>
            <td className="px-4 py-3 font-medium"><Link className="text-accent hover:underline" to={`/models/${model.id}`}>{model.displayName}</Link></td><td className="px-4 py-3">{model.format}</td>
            <td className="px-4 py-3">{model.architecture ?? 'Unknown'}</td><td className="px-4 py-3">{model.quantization ?? '—'}</td>
            <td className="px-4 py-3">{model.kind.toLocaleLowerCase()}</td><td className="px-4 py-3">{model.status.toLocaleLowerCase()}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    </section>
  )
}
