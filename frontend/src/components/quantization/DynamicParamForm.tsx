import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useMemo } from 'react'
import { useForm, type FieldValues } from 'react-hook-form'
import { buildParamSchema, defaultValues, isVisible } from '@/lib/param-schema'
import type { OperationDescriptor, ParamSpec } from '@/types/capabilities'

interface Props {
  operation: OperationDescriptor
  onChange: (values: Record<string, unknown>, valid: boolean) => void
  initialValues?: Record<string, unknown>
}

const inputCls = 'w-full rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm'

/** Renders exactly the parameters the selected operation/engine declares — nothing else can be entered. */
export function DynamicParamForm({ operation, onChange, initialValues = {} }: Props) {
  const specs = operation.params
  const schema = useMemo(() => buildParamSchema(specs), [specs])
  const form = useForm<FieldValues>({
    resolver: zodResolver(schema) as never,
    defaultValues: { ...defaultValues(specs), ...initialValues },
    mode: 'onChange',
  })
  const { register, watch, setValue, formState } = form
  const values = watch()

  useEffect(() => {
    const clean = Object.fromEntries(
      Object.entries(values).filter(([k, v]) => v !== undefined && v !== '' && !(typeof v === 'number' && Number.isNaN(v))
        && specs.some((s) => s.key === k && isVisible(s, values))),
    )
    onChange(clean, formState.isValid)
  }, [JSON.stringify(values), formState.isValid])

  const visible = specs.filter((s) => isVisible(s, values))
  const basic = visible.filter((s) => !s.advanced)
  const advanced = visible.filter((s) => s.advanced)

  const field = (s: ParamSpec) => {
    const err = formState.errors[s.key]?.message as string | undefined
    const id = `param-${s.key}`
    const common = { id, 'aria-invalid': !!err, 'aria-describedby': err ? `${id}-err` : undefined }
    let control
    if (s.type === 'boolean') {
      control = <input type="checkbox" {...common} {...register(s.key)} className="size-4" />
    } else if (s.type === 'enum') {
      control = (
        <select {...common} {...register(s.key, { setValueAs: (v) => (v === '' ? undefined : v) })} className={inputCls}>
          <option value="">{s.required ? 'Choose…' : 'Default'}</option>
          {s.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      )
    } else if (s.type === 'integer' || s.type === 'number') {
      control = (
        <input type="number" inputMode="numeric" {...common} className={inputCls}
          {...register(s.key, { setValueAs: (v) => (v === '' || v == null ? undefined : Number(v)) })} />
      )
    } else {
      control = <input type="text" {...common} {...register(s.key, { setValueAs: (v) => (v === '' ? undefined : v) })} className={inputCls} />
    }
    return (
      <div key={s.key} className={s.type === 'boolean' ? 'flex items-start gap-2' : 'space-y-1'}>
        {s.type === 'boolean' && control}
        <div className="flex-1 space-y-1">
          <label htmlFor={id} className="text-sm font-medium">{s.label}{s.required ? ' *' : ''}</label>
          {s.type !== 'boolean' && control}
          {s.description && <p className="text-sm text-muted">{s.description}</p>}
          {err && <p id={`${id}-err`} role="alert" className="text-sm text-bad">{err}</p>}
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={(e) => e.preventDefault()} className="space-y-5" aria-label={`${operation.label} settings`}>
      {operation.presets.length > 0 && (
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Presets</legend>
          <div className="flex flex-wrap gap-2">
            {operation.presets.map((p) => (
              <button key={p.id} type="button" title={p.description}
                className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm hover:border-accent"
                onClick={() => Object.entries(p.values).forEach(([k, v]) => setValue(k, v, { shouldValidate: true, shouldDirty: true }))}>
                {p.label}
              </button>
            ))}
          </div>
        </fieldset>
      )}
      <div className="grid gap-4 sm:grid-cols-2">{basic.map(field)}</div>
      {advanced.length > 0 && (
        <details className="rounded-md border border-line p-3">
          <summary className="cursor-pointer text-sm font-medium">Advanced settings ({advanced.length})</summary>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">{advanced.map(field)}</div>
        </details>
      )}
    </form>
  )
}
