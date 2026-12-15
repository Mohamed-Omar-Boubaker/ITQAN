import type { CompatibilityEntry, CompatibilityMatrix, OperationDescriptor } from '@/types/capabilities'

export const quantizeOp: OperationDescriptor = {
  id: 'quantize_gguf', kind: 'QUANTIZE', engine_id: 'llamacpp', label: 'Quantize GGUF', description: 'Re-encode tensors.',
  input_formats: ['GGUF'], output_format: 'GGUF',
  params: [
    { key: 'quant_type', label: 'Quantization type', type: 'enum', required: true, advanced: false, group: 'quantization',
      options: [{ value: 'Q8_0', label: 'Q8_0' }, { value: 'Q4_K_M', label: 'Q4_K_M' }] },
    { key: 'threads', label: 'CPU threads', type: 'integer', required: false, minimum: 1, maximum: 8, advanced: false, group: 'runtime', options: [] },
    { key: 'allow_requantize', label: 'Allow requantizing', type: 'boolean', required: false, default: false, advanced: false, group: 'source', options: [] },
    { key: 'pure', label: 'Pure quantization', type: 'boolean', required: false, default: false, advanced: true, group: 'advanced', options: [] },
    { key: 'imatrix_path', label: 'Importance matrix file', type: 'path', required: false, advanced: true, group: 'advanced', options: [],
      visible_when: { allow_requantize: true } },
  ],
  presets: [{ id: 'balanced', label: 'Balanced', description: 'Good trade-off', values: { quant_type: 'Q4_K_M' } }],
}

const gptq: CompatibilityEntry = {
  engine_id: 'gptq', engine_name: 'GPTQ (GPTQModel)', status: 'UNAVAILABLE', warnings: [],
  reasons: ['No CUDA-capable GPU detected.', 'Adapter scaffolded, but its execution workflow is not implemented in this release.'],
  operation: { ...quantizeOp, id: 'quantize_gptq', engine_id: 'gptq', label: 'Quantize to GPTQ', output_format: 'GPTQ', params: [], presets: [] },
}

export const matrix: CompatibilityMatrix = {
  model_format: 'GGUF', architecture: 'llama', generated_at: '2026-12-10T00:00:00Z', reachable_formats: ['GGUF'],
  entries: [
    { engine_id: 'llamacpp', engine_name: 'llama.cpp', engine_version: '1.1.1-dev (build 13141)', operation: quantizeOp,
      status: 'AVAILABLE_WITH_WARNINGS', reasons: [], warnings: ['Architecture support is decided by the installed llama.cpp build.'] },
    gptq,
  ],
}
