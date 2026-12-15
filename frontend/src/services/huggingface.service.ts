import { api } from '@/lib/api-client'
import type { JobSummary } from '@/types/jobs'

export interface HubFile { name: string; size: number; kind?: string }
export interface HubPreview {
  repo_id: string; requested_revision: string; commit_sha: string; license: string | null
  gated: boolean; private: boolean; kind: string; files: HubFile[]; total_bytes: number
  free_bytes: number; fits_on_disk: boolean; requires_internet: boolean; warnings: string[]
}
export const previewHubDownload = async (request: { repoId: string; revision?: string; files?: string[] }) =>
  (await api.post<HubPreview>('/huggingface/preview', { repoId: request.repoId, revision: request.revision || 'main', ...(request.files?.length ? { files: request.files } : {}) })).data
export const downloadHubModel = async (request: { repoId: string; revision: string; confirmedTotalBytes: number; destinationName?: string; files?: string[] }) =>
  (await api.post<{ job: JobSummary; totalBytes: number; commitSha: string }>('/huggingface/download', {
    repoId: request.repoId, revision: request.revision, confirmedTotalBytes: request.confirmedTotalBytes,
    ...(request.files?.length ? { files: request.files } : {}),
    ...(request.destinationName ? { destinationName: request.destinationName } : {}),
  })).data
