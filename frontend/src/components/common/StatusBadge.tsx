import { Check, TriangleAlert, X } from 'lucide-react'
import type { CompatibilityStatus } from '@/types/capabilities'

const MAP = {
  AVAILABLE: { label: 'Available', cls: 'text-ok', Icon: Check },
  AVAILABLE_WITH_WARNINGS: { label: 'Available with caveats', cls: 'text-warn', Icon: TriangleAlert },
  UNAVAILABLE: { label: 'Unavailable', cls: 'text-bad', Icon: X },
} as const

/** Status is conveyed by icon + text, never by colour alone. */
export function StatusBadge({ status }: { status: CompatibilityStatus }) {
  const { label, cls, Icon } = MAP[status]
  return (
    <span className={`inline-flex items-center gap-1.5 font-medium ${cls}`}>
      <Icon aria-hidden className="size-4" />
      {label}
    </span>
  )
}
