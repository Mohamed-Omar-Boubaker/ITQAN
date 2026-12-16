import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { CompatibilityMatrix } from '@/components/quantization/CompatibilityMatrix'
import { matrix } from './fixtures'

describe('CompatibilityMatrix', () => {
  it('shows every operation but only lets available ones be chosen', async () => {
    const onSelect = vi.fn()
    render(<CompatibilityMatrix matrix={matrix} selected={null} onSelect={onSelect} />)
    const llama = screen.getByRole('radio', { name: /Quantize GGUF with llama\.cpp/ })
    const gptq = screen.getByRole('radio', { name: /Quantize to GPTQ/ })
    expect(llama).toBeEnabled()
    expect(gptq).toBeDisabled()
    await userEvent.click(llama)
    expect(onSelect).toHaveBeenCalledWith(matrix.entries[0])
  })

  it('explains why an operation is unavailable, with text rather than colour alone', () => {
    render(<CompatibilityMatrix matrix={matrix} selected={null} onSelect={() => {}} />)
    expect(screen.getByText('GPTQModel CPU runtime is not installed. Install it from Settings.')).toBeInTheDocument()
    expect(screen.getByText('Unavailable')).toBeInTheDocument()
    expect(screen.getByText('Available with caveats')).toBeInTheDocument()
    expect(screen.getByText(/Formats reachable from this model: GGUF/)).toBeInTheDocument()
  })

  it('states clearly when no path exists', () => {
    render(<CompatibilityMatrix matrix={{ ...matrix, entries: [matrix.entries[1]!], reachable_formats: [] }} selected={null} onSelect={() => {}} />)
    expect(screen.getByText(/No conversion or optimization path is currently available/)).toBeInTheDocument()
  })
})
