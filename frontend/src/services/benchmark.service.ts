import { api } from '@/lib/api-client'
import type { JobSummary } from '@/types/jobs'

export interface BenchmarkRequest {
  runtime: 'llamacpp' | 'ollama'
  artifactId?: string
  config: Record<string, unknown>
}

export const startBenchmark = async (request: BenchmarkRequest) =>
  (await api.post<JobSummary>('/benchmarks', request)).data
