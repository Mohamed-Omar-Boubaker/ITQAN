import { api } from '@/lib/api-client'
import type { JobSummary } from '@/types/jobs'

export type ExperimentArtifactRole = 'BASELINE' | 'CANDIDATE' | 'REFERENCE'

export interface ExperimentArtifactMember {
  artifactId: string
  displayName: string
  format: string
  kind: string
  role: ExperimentArtifactRole
}

export interface SavedExperiment {
  id: string
  name: string
  notes: string | null
  createdAt: string
  version: number
  artifacts: ExperimentArtifactMember[]
  jobIds: string[]
}

export interface SaveExperimentRequest {
  name: string
  notes: string
  artifacts: Array<{ artifactId: string; role: ExperimentArtifactRole }>
  jobIds: string[]
}

export const listExperiments = async () => (await api.get<SavedExperiment[]>('/experiments')).data
export const listExperimentJobs = async (id: string) =>
  (await api.get<JobSummary[]>(`/experiments/${encodeURIComponent(id)}/jobs`)).data
export const createExperiment = async (request: SaveExperimentRequest) =>
  (await api.post<SavedExperiment>('/experiments', request)).data
export const updateExperiment = async (id: string, request: SaveExperimentRequest) =>
  (await api.put<SavedExperiment>(`/experiments/${encodeURIComponent(id)}`, request)).data
export const deleteExperiment = async (id: string) => api.delete(`/experiments/${encodeURIComponent(id)}`)
export const exportExperimentComparison = async (jobIds: string[], format: 'CSV' | 'JSON') =>
  (await api.post<Blob>('/experiments/compare/export', { jobIds, format }, { responseType: 'blob', timeout: 120_000 })).data
