import type { ExecutionStep } from '@/types/capabilities'

/** Display-only quoting. LLMForge executes these as an argument array and never through a shell. */
const show = (a: string) => (/[\s"]/.test(a) ? `"${a.replaceAll('"', '\\"')}"` : a)

export function ExecutionPlan({ steps }: { steps: ExecutionStep[] }) {
  return (
    <details className="rounded-md border border-line bg-surface p-3">
      <summary className="cursor-pointer text-sm font-medium">Execution plan (read-only)</summary>
      <p className="mt-2 text-sm text-muted">Run as an argument list — never through a shell. You cannot edit these commands.</p>
      {steps.map((s) => (
        <div key={s.name} className="mt-3">
          <p className="text-sm font-medium">{s.name}</p>
          <pre className="mt-1 overflow-x-auto rounded bg-bg p-2 font-mono text-xs" tabIndex={0}>{s.args.map(show).join(' ')}</pre>
        </div>
      ))}
    </details>
  )
}
