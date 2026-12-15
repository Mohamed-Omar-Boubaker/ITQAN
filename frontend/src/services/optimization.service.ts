import { api } from '@/lib/api-client'
import type { ValidationResult } from '@/types/capabilities'

export interface OptimizationProfile { id: string; name: string; engine: string; operation: string; config: Record<string, unknown>; createdAt: string }

export interface OperationRequest {
  artifactId: string; engineId: string; operationId: string; config: Record<string, unknown>
  output: { filename: string; overwrite: boolean }
}
export const validateOperation = async (req: OperationRequest) => (await api.post<ValidationResult>('/optimizations/validate', req)).data
export const listOptimizationProfiles = async () => (await api.get<OptimizationProfile[]>('/optimization-profiles')).data
export const saveOptimizationProfile = async (profile: Omit<OptimizationProfile, 'id' | 'createdAt'>) =>
  (await api.post<OptimizationProfile>('/optimization-profiles', profile)).data
export const duplicateOptimizationProfile = async (id: string, name: string) =>
  (await api.post<OptimizationProfile>(`/optimization-profiles/${encodeURIComponent(id)}/duplicate`, { name })).data
export const deleteOptimizationProfile = async (id: string) =>
  (await api.delete(`/optimization-profiles/${encodeURIComponent(id)}`)).data
