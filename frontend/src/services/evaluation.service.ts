import { api } from '@/lib/api-client'
import type { JobSummary } from '@/types/jobs'

export interface EvaluationDataset {
  id: string; name: string; format: 'JSONL' | 'TEXT'; path: string; checksum: string
  taskType: string; sizeBytes: number; examples: number; modifiedAt: string
}

export interface GenerationEvaluationRequest { artifactIds: string[]; datasetPath: string; config: Record<string, unknown> }

export interface GenerationEvaluationPreview {
  valid: boolean; tool: string; tool_version: string | null; dataset: { path: string; sha256: string; examples: number }
  generation_count: number; save_samples: boolean; warning: string
  models: Array<{ artifact_id: string; display_name: string; format: string; architecture: string | null; quantization: string | null; checksum_sha256: string; file_size_bytes: number }>
}

export const listEvaluationDatasets = async () =>
  (await api.get<EvaluationDataset[]>('/evaluations/datasets')).data

export const registerEvaluationDataset = async (path: string) =>
  (await api.post<EvaluationDataset>('/evaluations/datasets', { path })).data

export const uploadEvaluationDataset = async (file: File, onProgress?: (percent: number) => void) => {
  const body = new FormData()
  body.append('file', file)
  return (await api.post<EvaluationDataset>('/evaluations/datasets/upload', body, {
    timeout: 10 * 60 * 1000,
    onUploadProgress: (event) => { if (event.total) onProgress?.(Math.round(100 * event.loaded / event.total)) },
  })).data
}

export const startPerplexity = async (request: { artifactId: string; config: Record<string, unknown> }) =>
  (await api.post<JobSummary>('/evaluations/perplexity', request)).data

export const validateGeneration = async (request: GenerationEvaluationRequest) =>
  (await api.post<GenerationEvaluationPreview>('/evaluations/generation/validate', request)).data

export const startGenerationEvaluation = async (request: GenerationEvaluationRequest) =>
  (await api.post<JobSummary>('/evaluations/generation', request)).data
