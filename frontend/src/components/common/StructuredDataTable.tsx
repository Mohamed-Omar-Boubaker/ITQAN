type Entry = { key: string; value: string }

function flatten(value: unknown, key = '', output: Entry[] = [], depth = 0): Entry[] {
  if (output.length >= 120) return output
  if (value === null || value === undefined) { output.push({ key: key || 'Value', value: 'Not reported' }); return output }
  if (Array.isArray(value)) {
    if (!value.length) output.push({ key: key || 'Value', value: 'None' })
    else if (value.every((item) => item === null || ['string', 'number', 'boolean'].includes(typeof item))) output.push({ key: key || 'Value', value: value.map(String).join(', ') })
    else value.forEach((item, index) => flatten(item, `${key || 'Item'} ${index + 1}`, output, depth + 1))
    return output
  }
  if (typeof value === 'object') {
    const fields = Object.entries(value as Record<string, unknown>)
    if (!fields.length) output.push({ key: key || 'Value', value: 'None' })
    else if (depth >= 5) output.push({ key: key || 'Value', value: 'Additional nested details omitted' })
    else fields.forEach(([name, child]) => flatten(child, key ? `${key} · ${name.replaceAll('_', ' ')}` : name.replaceAll('_', ' '), output, depth + 1))
    return output
  }
  output.push({ key: key || 'Value', value: String(value) })
  return output
}

export function StructuredDataTable({ value, label = 'Property', maxRows = 80 }: { value: unknown; label?: string; maxRows?: number }) {
  const rows = flatten(value)
  const visible = rows.slice(0, maxRows)
  return <div className="overflow-hidden rounded-lg border border-line">
    <div className="max-h-[28rem] overflow-auto"><table className="w-full text-left text-sm"><thead className="sticky top-0 bg-surface text-xs uppercase text-muted"><tr><th className="w-[38%] px-3 py-2 font-medium">{label}</th><th className="px-3 py-2 font-medium">Value</th></tr></thead><tbody className="divide-y divide-line">{visible.map((row, index) => <tr key={`${row.key}-${index}`}><th className="px-3 py-2 font-medium capitalize text-muted">{row.key}</th><td className="break-all px-3 py-2 text-ink">{row.value}</td></tr>)}</tbody></table></div>
    {rows.length > visible.length && <p className="border-t border-line px-3 py-2 text-xs text-muted">Showing the first {visible.length} properties.</p>}
  </div>
}
