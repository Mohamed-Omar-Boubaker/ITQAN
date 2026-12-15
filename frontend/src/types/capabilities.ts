/** Mirrors the AI engine's capability schemas (relayed by the Java backend). */
export type ModelFormat = 'GGUF' | 'SAFETENSORS' | 'PYTORCH_BIN' | 'ONNX' | 'GPTQ' | 'AWQ' | 'EXL2' | 'UNKNOWN'
export type ParamType = 'integer' | 'number' | 'boolean' | 'enum' | 'string' | 'path'

export interface ParamOption { value: string; label: string; description?: string | null }

export interface ParamSpec {
  key: string
  label: string
  type: ParamType
  description?: string | null
  default?: unknown
  required: boolean
  minimum?: number | null
  maximum?: number | null
  options: ParamOption[]
  advanced: boolean
  group: string
  visible_when?: Record<string, unknown> | null
}

export interface Preset { id: string; label: string; description: string; values: Record<string, unknown> }

export interface OperationDescriptor {
  id: string
  kind: 'QUANTIZE' | 'CONVERT' | 'COPY' | 'OPTIMIZE'
  engine_id: string
  label: string
  description: string
  input_formats: ModelFormat[]
  output_format: ModelFormat
  params: ParamSpec[]
  presets: Preset[]
}

export type CompatibilityStatus = 'AVAILABLE' | 'AVAILABLE_WITH_WARNINGS' | 'UNAVAILABLE'

export interface CompatibilityEntry {
  engine_id: string
  engine_name: string
  engine_version?: string | null
  operation: OperationDescriptor
  status: CompatibilityStatus
  reasons: string[]
  warnings: string[]
}

export interface CompatibilityMatrix {
  model_format: ModelFormat
  architecture: string | null
  generated_at: string
  entries: CompatibilityEntry[]
  reachable_formats: ModelFormat[]
}

export interface ExecutionStep { name: string; description: string; args: string[] }
export interface ResourceEstimate { kind: 'estimate'; disk_bytes: number | null; ram_bytes: number | null; assumptions: string[] }
export interface ValidationResult {
  valid: boolean
  errors: string[]
  warnings: string[]
  clean_config: Record<string, unknown>
  plan: { steps: ExecutionStep[]; final_path: string; engine_version: string | null } | null
  estimate: ResourceEstimate | null
}
