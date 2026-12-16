import { api } from '@/lib/api-client'
import type { ModelFormat } from '@/types/capabilities'
import type { ModelLineageNode } from '@/types/models'

export interface ModelSummary { id: string; displayName: string; format: ModelFormat; architecture: string | null; quantization: string | null; kind: string; status: string }
export interface ModelDetails extends ModelSummary {
  parameterCount: number | null; fileSizeBytes: number; checksum: string | null; sourceType: string
  sourceIdentifier: string | null; storagePath: string; parentArtifactId: string | null
  createdAt: string; metadata: Record<string, unknown>; files: Array<{
    relativePath: string; fileSize: number; checksum: string | null; shardIndex: number | null; shardCount: number | null
  }>
}
export const listModels = async () => (await api.get<ModelSummary[]>('/models')).data
export const deleteModels = async (ids: string[]) => api.delete('/models', { data: ids })
export const getModel = async (id: string) => (await api.get<ModelDetails>(`/models/${encodeURIComponent(id)}`)).data
export const getModelLineage = async (id: string) => (await api.get<ModelLineageNode[]>(`/models/${encodeURIComponent(id)}/lineage`)).data
export const importLocalModel = async (request: { path: string; displayName?: string }) =>
  (await api.post<ModelDetails>('/models/import', request)).data
export const registerOllamaModel = async (name: string) =>
  (await api.post<ModelDetails>('/models/import-ollama', { name })).data
