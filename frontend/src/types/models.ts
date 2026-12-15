import type { ModelFormat } from '@/types/capabilities'

export interface ModelLineageNode {
  id: string
  displayName: string
  parentArtifactId: string | null
  kind: string
  format: ModelFormat
  quantization: string | null
  createdAt: string
}
