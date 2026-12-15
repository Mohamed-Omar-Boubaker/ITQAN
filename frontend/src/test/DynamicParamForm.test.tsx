import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DynamicParamForm } from '@/components/quantization/DynamicParamForm'
import { buildParamSchema } from '@/lib/param-schema'
import { quantizeOp } from './fixtures'

describe('DynamicParamForm', () => {
  it('renders only the parameters declared by the operation, with advanced ones collapsed', () => {
    render(<DynamicParamForm operation={quantizeOp} onChange={() => {}} />)
    expect(screen.getByLabelText(/Quantization type/)).toBeInTheDocument()
    expect(screen.getByLabelText('CPU threads')).toBeInTheDocument()
    expect(screen.queryByLabelText(/command|arguments|extra/i)).not.toBeInTheDocument() // no free-form command field
    const details = screen.getByText(/Advanced settings \(1\)/).closest('details')!
    expect(details).not.toHaveAttribute('open')
    expect(screen.getByLabelText('Pure quantization')).toBeInTheDocument()
  })

  it('offers only engine-reported options', () => {
    render(<DynamicParamForm operation={quantizeOp} onChange={() => {}} />)
    const opts = Array.from((screen.getByLabelText(/Quantization type/) as HTMLSelectElement).options).map((o) => o.value)
    expect(opts).toEqual(['', 'Q8_0', 'Q4_K_M'])
  })

  it('applies presets and reports a valid config', async () => {
    const onChange = vi.fn()
    render(<DynamicParamForm operation={quantizeOp} onChange={onChange} />)
    await userEvent.click(screen.getByRole('button', { name: 'Balanced' }))
    await waitFor(() => expect(onChange).toHaveBeenLastCalledWith(expect.objectContaining({ quant_type: 'Q4_K_M' }), true))
  })

  it('shows actionable validation errors and marks the form invalid', async () => {
    const onChange = vi.fn()
    render(<DynamicParamForm operation={quantizeOp} onChange={onChange} />)
    await userEvent.type(screen.getByLabelText('CPU threads'), '99')
    expect(await screen.findByText('Must be at most 8')).toBeInTheDocument()
    expect(onChange).toHaveBeenLastCalledWith(expect.anything(), false)
  })

  it('shows conditional fields only when their condition holds', async () => {
    render(<DynamicParamForm operation={quantizeOp} onChange={() => {}} />)
    expect(screen.queryByLabelText('Importance matrix file')).not.toBeInTheDocument()
    await userEvent.click(screen.getByLabelText('Allow requantizing'))
    expect(await screen.findByLabelText('Importance matrix file')).toBeInTheDocument()
  })
})

describe('buildParamSchema', () => {
  it('rejects unknown keys like the server does', () => {
    const schema = buildParamSchema(quantizeOp.params)
    expect(schema.safeParse({ quant_type: 'Q8_0', extra_args: '; rm -rf /' }).success).toBe(false)
    expect(schema.safeParse({ quant_type: 'Q8_0' }).success).toBe(true)
    expect(schema.safeParse({ quant_type: 'Q99' }).success).toBe(false)
  })
})
