import { api } from '@/lib/api-client'
import type { CompatibilityMatrix } from '@/types/capabilities'

/** Relays the AI engine's compatibility matrix for an artifact (computed live; not cached on the client). */
export const getCompatibility = async (artifactId: string) =>
  (await api.get<CompatibilityMatrix>(`/models/${artifactId}/compatibility`)).data
