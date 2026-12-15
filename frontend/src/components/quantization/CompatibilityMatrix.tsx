import { StatusBadge } from '@/components/common/StatusBadge'
import type { CompatibilityEntry, CompatibilityMatrix as Matrix } from '@/types/capabilities'

interface Props {
  matrix: Matrix
  selected: { engineId: string; operationId: string } | null
  onSelect: (entry: CompatibilityEntry) => void
}

/** Compatibility matrix shown before execution. Only operations the engine reports as available can be chosen;
 *  unavailable ones stay visible with the concrete reasons so users know what to install or change. */
export function CompatibilityMatrix({ matrix, selected, onSelect }: Props) {
  return (
    <section aria-labelledby="matrix-title" className="rounded-lg border border-line bg-surface">
      <header className="border-b border-line p-4">
        <h2 id="matrix-title" className="text-base font-semibold">Compatibility matrix</h2>
        <p className="mt-1 text-sm text-muted">
          Source: {matrix.model_format}
          {matrix.architecture ? ` · ${matrix.architecture}` : ''}. Detected on this machine; nothing is assumed.
        </p>
      </header>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Optimization operations by engine for the selected model</caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className="p-3 font-medium"><span className="sr-only">Select</span></th>
              <th scope="col" className="p-3 font-medium">Operation</th>
              <th scope="col" className="p-3 font-medium">Engine</th>
              <th scope="col" className="p-3 font-medium">Output</th>
              <th scope="col" className="p-3 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {matrix.entries.map((e) => {
              const id = `${e.engine_id}:${e.operation.id}`
              const usable = e.status !== 'UNAVAILABLE'
              const isSel = selected?.engineId === e.engine_id && selected.operationId === e.operation.id
              return (
                <tr key={id} className={`border-t border-line align-top ${usable ? '' : 'opacity-90'}`}>
                  <td className="p-3">
                    <input
                      type="radio" name="operation" id={id} checked={isSel} disabled={!usable}
                      aria-label={`Choose ${e.operation.label} with ${e.engine_name}`}
                      onChange={() => onSelect(e)}
                    />
                  </td>
                  <td className="p-3">
                    <label htmlFor={id} className="font-medium">{e.operation.label}</label>
                    <p className="text-muted">{e.operation.description}</p>
                  </td>
                  <td className="p-3">
                    {e.engine_name}
                    {e.engine_version ? <span className="block text-muted">{e.engine_version}</span> : null}
                  </td>
                  <td className="p-3">{e.operation.output_format}</td>
                  <td className="p-3">
                    <StatusBadge status={e.status} />
                    {e.reasons.length > 0 && (
                      <ul className="mt-1 list-disc pl-5 text-muted">{e.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                    )}
                    {e.warnings.length > 0 && (
                      <ul className="mt-1 list-disc pl-5 text-muted">{e.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <footer className="border-t border-line p-3 text-sm text-muted">
        {matrix.reachable_formats.length
          ? `Formats reachable from this model: ${matrix.reachable_formats.join(', ')}.`
          : 'No conversion or optimization path is currently available for this model.'}
      </footer>
    </section>
  )
}
