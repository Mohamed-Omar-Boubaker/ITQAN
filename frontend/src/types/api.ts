/** Consistent error envelope returned by Java (and the Python engine). */
export interface ApiError {
  code: string
  message: string
  details: Record<string, unknown>
  traceId: string
}
