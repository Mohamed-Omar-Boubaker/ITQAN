import { api } from '@/lib/api-client'

const storageKey = 'llmforge.user-preferences.v1'

export interface UserPreferences {
  evaluationContextLength: number
  evaluationMaxNewTokens: number
  evaluationThreads: number
  evaluationMaxExamples: number
  benchmarkContextLength: number
  benchmarkMaxNewTokens: number
  benchmarkRepetitions: number
  benchmarkWarmups: number
}

export const defaultPreferences: UserPreferences = {
  evaluationContextLength: 2048,
  evaluationMaxNewTokens: 128,
  evaluationThreads: 4,
  evaluationMaxExamples: 0,
  benchmarkContextLength: 2048,
  benchmarkMaxNewTokens: 128,
  benchmarkRepetitions: 5,
  benchmarkWarmups: 1,
}

export function getUserPreferences(): UserPreferences {
  try {
    const value = localStorage.getItem(storageKey)
    if (!value) return defaultPreferences
    const parsed = JSON.parse(value) as Partial<UserPreferences>
    return Object.fromEntries(Object.entries(defaultPreferences).map(([key, fallback]) => {
      const stored = parsed[key as keyof UserPreferences]
      return [key, typeof stored === 'number' && Number.isFinite(stored) ? stored : fallback]
    })) as UserPreferences
  } catch { return defaultPreferences }
}

export async function loadUserPreferences(): Promise<UserPreferences> {
  try {
    const preferences = (await api.get<UserPreferences>('/settings/preferences')).data
    localStorage.setItem(storageKey, JSON.stringify(preferences))
    return preferences
  } catch { return getUserPreferences() }
}

export async function saveUserPreferences(preferences: UserPreferences): Promise<'database' | 'browser'> {
  localStorage.setItem(storageKey, JSON.stringify(preferences))
  window.dispatchEvent(new Event('llmforge-preferences-updated'))
  try {
    await api.put('/settings/preferences', preferences)
    return 'database'
  } catch { return 'browser' }
}
