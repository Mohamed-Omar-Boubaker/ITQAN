import { api } from '@/lib/api-client'
import type { JobLogPage, JobSummary } from '@/types/jobs'

export interface StartOptimizationRequest {
  artifactId: string; engineId: string; operationId: string; config: Record<string, unknown>
  filename: string; keepIntermediates: boolean
}

export const listJobs = async () => (await api.get<JobSummary[]>('/jobs')).data
export interface JobHistoryPage { content: JobSummary[]; totalElements: number; totalPages: number; page: number; size: number }
export const getJobHistory = async (page = 0, size = 50) =>
  (await api.get<JobHistoryPage>('/jobs/history', { params: { page, size } })).data
export const deleteJobHistory = async (ids: string[]) =>
  api.delete('/jobs/history', { data: ids })
export const getJob = async (id: string) => (await api.get<JobSummary>(`/jobs/${encodeURIComponent(id)}`)).data
export const getJobLogs = async (id: string, after = 0) => (await api.get<JobLogPage>(`/jobs/${encodeURIComponent(id)}/logs`, { params: { after, limit: 500 } })).data
export const cancelJob = async (id: string) => (await api.post<JobSummary>(`/jobs/${encodeURIComponent(id)}/cancel`)).data
export const retryJob = async (id: string) => (await api.post<JobSummary>(`/jobs/${encodeURIComponent(id)}/retry`)).data
export const startOptimization = async (request: StartOptimizationRequest) =>
  (await api.post<JobSummary>('/jobs/optimizations', request)).data
