import { formatBytes } from '@/lib/format'
import type { ResourceEstimate as Estimate } from '@/types/capabilities'

export function ResourceEstimate({ estimate }: { estimate: Estimate }) {
  return (
    <section aria-label="Resource estimate" className="rounded-md border border-line bg-surface p-3 text-sm">
      <h3 className="font-medium">Resource estimate</h3>
      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1">
        <dt className="text-muted">Disk needed (estimate)</dt><dd>{formatBytes(estimate.disk_bytes)}</dd>
        <dt className="text-muted">Peak RAM (estimate)</dt><dd>{formatBytes(estimate.ram_bytes)}</dd>
      </dl>
      <ul className="mt-2 list-disc pl-5 text-muted">{estimate.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
    </section>
  )
}
