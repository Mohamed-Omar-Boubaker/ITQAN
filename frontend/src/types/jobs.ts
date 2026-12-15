export type JobStatus = 'QUEUED' | 'VALIDATING' | 'RUNNING' | 'CANCELLING' | 'CANCELLED' | 'SUCCEEDED' | 'FAILED'

export interface JobSummary {
  id: string; jobType: string; status: JobStatus; progress: number | null; stage: string | null
  engineId: string | null; operationId: string | null; inputArtifactId: string | null; outputArtifactId: string | null
  retryOfJobId?: string | null
  createdAt: string; startedAt: string | null; finishedAt: string | null
  errorCode: string | null; errorMessage: string | null; result: Record<string, unknown> | null
}

export interface JobLogPage {
  entries: Array<{ ts?: string; timestamp?: string; level: string; message: string }>
  next: number
}
