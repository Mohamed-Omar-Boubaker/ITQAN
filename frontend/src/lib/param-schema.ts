import { z } from 'zod'
import type { ParamSpec } from '@/types/capabilities'

/** True when a spec's `visible_when` conditions hold for the current values. */
export function isVisible(spec: ParamSpec, values: Record<string, unknown>): boolean {
  return !spec.visible_when || Object.entries(spec.visible_when).every(([k, v]) => values[k] === v)
}

/** Build a strict Zod schema from the engine-provided specs. Unknown keys are rejected, matching server validation. */
export function buildParamSchema(specs: ParamSpec[]) {
  const shape: Record<string, z.ZodType> = {}
  for (const s of specs) {
    let t: z.ZodType
    switch (s.type) {
      case 'integer':
      case 'number': {
        let n = z.number({ error: s.required ? 'Required' : 'Enter a number' })
        if (s.type === 'integer') n = n.int('Must be a whole number')
        if (s.minimum != null) n = n.min(s.minimum, `Must be at least ${s.minimum}`)
        if (s.maximum != null) n = n.max(s.maximum, `Must be at most ${s.maximum}`)
        t = n
        break
      }
      case 'boolean':
        t = z.boolean()
        break
      case 'enum': {
        const allowed = s.options.map((o) => o.value)
        t = z.string({ error: 'Required' }).refine((v) => allowed.includes(v), {
          message: allowed.length ? 'Choose one of the available options' : 'No options are available for this engine',
        })
        break
      }
      default:
        t = z.string({ error: 'Required' }).max(4096, 'Too long')
    }
    shape[s.key] = s.required ? t : t.optional()
  }
  return z.object(shape).strict()
}

export function defaultValues(specs: ParamSpec[]): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const s of specs) if (s.default !== undefined && s.default !== null) out[s.key] = s.default
  return out
}
