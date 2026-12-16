import { api } from '@/lib/api-client'

export interface OptionalTool {
  id: string
  name: string
  installed: boolean
  phase: string
  progress: number
  message: string
  version?: string | null
  error?: string | null
  supports_cpu?: boolean
  gpu_available?: boolean
  supports?: string[]
  log?: string[]
}

export interface ToolsStatus { quantization: OptionalTool; exl2: OptionalTool; ollama: OptionalTool }

export const getToolsStatus = async () => (await api.get<ToolsStatus>('/tools')).data
export const installGptqModel = async () => (await api.post<OptionalTool>('/tools/gptqmodel/install')).data
export const installExl2 = async () => (await api.post<OptionalTool>('/tools/exl2/install')).data
export const installOllama = async () => (await api.post<OptionalTool>('/tools/ollama/install')).data
