import { api } from '@/lib/api-client'
import type { JobSummary } from '@/types/jobs'

export interface OllamaStatus { available: boolean; host: string; version: string | null; error?: string; hint?: string }
export interface OllamaModel { name: string; model?: string; modified_at?: string; size?: number; digest?: string; details?: Record<string, unknown> }
export interface OllamaGgufSource { available: boolean; path?: string; format?: string; architecture?: string; quantization?: string; size_bytes?: number; note?: string; reason?: string }
export interface OllamaShow { show: Record<string, unknown>; gguf_source: OllamaGgufSource | null }
export interface OllamaCatalogPreview {
  name: string
  title: string
  description: string
  library_url: string
  variants: string[]
  search_only?: boolean
  suggestions?: Array<{ name: string; label: string; library_url: string }>
}

export const getOllamaStatus = async () => (await api.get<OllamaStatus>('/ollama/status')).data
export const listOllamaModels = async () => (await api.get<OllamaModel[]>('/ollama/models')).data
export const showOllamaModel = async (name: string) => (await api.post<OllamaShow>('/ollama/show', { name })).data
export const previewOllamaModel = async (name: string) => (await api.post<OllamaCatalogPreview>('/ollama/preview', { name })).data
export const pullOllamaModel = async (name: string) => (await api.post<JobSummary>('/ollama/pull', { name, confirmed: true })).data
