import axios, { AxiosError } from 'axios'
import type { ApiError } from '@/types/api'

export const api = axios.create({ baseURL: '/api/v1', timeout: 30_000 })

/** Normalise any failure into the backend's error envelope so screens can show actionable messages. */
export function toApiError(e: unknown): ApiError {
  if (e instanceof AxiosError) {
    const data = e.response?.data as Partial<ApiError> | undefined
    if (data?.code && data.message) return { code: data.code, message: data.message, details: data.details ?? {}, traceId: data.traceId ?? '' }
    if (!e.response) return { code: 'BACKEND_UNREACHABLE', message: 'Cannot reach the ITQAN service. Is it running on 127.0.0.1:8080?', details: {}, traceId: '' }
    return { code: `HTTP_${e.response.status}`, message: e.message, details: {}, traceId: '' }
  }
  return { code: 'UNKNOWN', message: e instanceof Error ? e.message : 'Unexpected error', details: {}, traceId: '' }
}
