/** Job progress uses Server-Sent Events (one-way, auto-reconnect, native in browsers, simple in Spring via SseEmitter). */
export function openJobEvents(onEvent: (e: MessageEvent<string>) => void, onError?: () => void): () => void {
  const es = new EventSource('/api/v1/jobs/events')
  es.addEventListener('job', onEvent as EventListener)
  es.onerror = () => onError?.()
  return () => es.close()
}
