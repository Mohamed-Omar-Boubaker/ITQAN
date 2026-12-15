import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { deleteOptimizationProfile, duplicateOptimizationProfile, listOptimizationProfiles, saveOptimizationProfile } from '@/services/optimization.service'

interface Props { engine: string; operation: string; config: Record<string, unknown>; onLoad: (config: Record<string, unknown>) => void }

export function ProfileManager({ engine, operation, config, onLoad }: Props) {
  const [name, setName] = useState('')
  const [selectedId, setSelectedId] = useState('')
  const [importError, setImportError] = useState('')
  const fileInput = useRef<HTMLInputElement>(null)
  const queryClient = useQueryClient()
  const profiles = useQuery({ queryKey: ['optimization-profiles'], queryFn: listOptimizationProfiles })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['optimization-profiles'] })
  const save = useMutation({ mutationFn: () => saveOptimizationProfile({ name, engine, operation, config }), onSuccess: (item) => { setSelectedId(item.id); setName(''); void refresh() } })
  const duplicate = useMutation({ mutationFn: () => duplicateOptimizationProfile(selectedId, name), onSuccess: (item) => { setSelectedId(item.id); setName(''); void refresh() } })
  const remove = useMutation({ mutationFn: () => deleteOptimizationProfile(selectedId), onSuccess: () => { setSelectedId(''); void refresh() } })
  const importProfile = useMutation({
    mutationFn: async (file: File) => {
      if (file.size > 1024 * 1024) throw new Error('Profile files must be smaller than 1 MiB.')
      const value = JSON.parse(await file.text()) as Record<string, unknown>
      if (value.format !== 'llmforge-optimization-profile' || value.version !== 1
          || typeof value.name !== 'string' || typeof value.engine !== 'string'
          || typeof value.operation !== 'string' || !value.config || typeof value.config !== 'object'
          || Array.isArray(value.config)) throw new Error('This is not a supported ITQAN profile file.')
      return saveOptimizationProfile({ name: value.name.trim(), engine: value.engine, operation: value.operation, config: value.config as Record<string, unknown> })
    },
    onSuccess: (item) => { setSelectedId(item.id); setImportError(''); void refresh() },
    onError: (error) => setImportError(error instanceof Error ? error.message : 'Profile import failed.'),
  })
  const chosen = profiles.data?.find((profile) => profile.id === selectedId)
  const downloadProfile = () => {
    if (!chosen) return
    const payload = JSON.stringify({ format: 'llmforge-optimization-profile', version: 1, name: chosen.name, engine: chosen.engine, operation: chosen.operation, config: chosen.config }, null, 2)
    const url = URL.createObjectURL(new Blob([payload], { type: 'application/json' }))
    const link = document.createElement('a'); link.href = url; link.download = `${chosen.name.replace(/[^a-zA-Z0-9._-]+/g, '-')}.llmforge-profile.json`; link.click(); URL.revokeObjectURL(url)
  }

  return <section className="space-y-3 rounded-md border border-line p-3" aria-label="Optimization profiles">
    <div><h3 className="text-sm font-semibold">Profiles</h3><p className="text-xs text-muted">Save and reuse settings for this operation.</p></div>
    <div className="flex flex-wrap gap-2">
      <label className="sr-only" htmlFor="profile-select">Saved profile</label>
      <select id="profile-select" value={selectedId} onChange={(event) => {
        const id = event.target.value; setSelectedId(id)
        const profile = profiles.data?.find((item) => item.id === id)
        if (profile && profile.engine === engine && profile.operation === operation) onLoad(profile.config)
      }} className="min-w-48 rounded-md border border-line bg-bg px-2 py-1.5 text-sm">
        <option value="">Choose saved profile…</option>{profiles.data?.filter((profile) => profile.engine === engine && profile.operation === operation).map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
      </select>
      {chosen && <>
        <button type="button" onClick={() => onLoad(chosen.config)} className="rounded border border-line px-3 py-1.5 text-sm">Load</button>
        <button type="button" onClick={downloadProfile} className="rounded border border-line px-3 py-1.5 text-sm">Export JSON</button>
        <button type="button" onClick={() => remove.mutate()} className="rounded border border-bad px-3 py-1.5 text-sm text-bad">Delete</button>
      </>}
      <button type="button" onClick={() => { setSelectedId(''); onLoad({}) }} className="rounded border border-line px-3 py-1.5 text-sm">Reset operation values</button>
      <input ref={fileInput} type="file" accept="application/json,.json" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; event.target.value = ''; if (file) importProfile.mutate(file) }} />
      <button type="button" disabled={importProfile.isPending} onClick={() => fileInput.current?.click()} className="rounded border border-line px-3 py-1.5 text-sm disabled:opacity-50">{importProfile.isPending ? 'Importing…' : 'Import JSON'}</button>
    </div>
    <form className="flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); if (name.trim()) (selectedId ? duplicate : save).mutate() }}>
      <label className="sr-only" htmlFor="profile-name">Profile name</label>
      <input id="profile-name" value={name} onChange={(event) => setName(event.target.value)} placeholder={selectedId ? 'Name for a copy' : 'New profile name'} className="min-w-48 flex-1 rounded-md border border-line bg-bg px-3 py-1.5 text-sm" />
      <button type="submit" disabled={!name.trim() || save.isPending || duplicate.isPending} className="rounded-md bg-accent px-3 py-1.5 text-sm text-accent-ink disabled:opacity-50">{selectedId ? 'Duplicate' : 'Save profile'}</button>
    </form>
    {(profiles.isError || save.isError || duplicate.isError || remove.isError) && <p role="alert" className="text-sm text-bad">Profile changes could not be saved. Check the backend and profile name.</p>}{importError && <p role="alert" className="text-sm text-bad">{importError}</p>}
  </section>
}
