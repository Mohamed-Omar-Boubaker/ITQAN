import { api } from '@/lib/api-client'

export interface Health { status: string; components?: Record<string, { status: string; message?: string }> }
export const getHealth = async () => (await api.get<Health>('/system/health')).data
export const getCapabilities = async () => (await api.get<Record<string, unknown>>('/system/capabilities')).data
