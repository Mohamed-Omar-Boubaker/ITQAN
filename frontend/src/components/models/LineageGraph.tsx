import { Link } from 'react-router-dom'
import type { ModelLineageNode } from '@/types/models'

interface Props { nodes: ModelLineageNode[]; selectedId: string }

export function LineageGraph({ nodes, selectedId }: Props) {
  const byParent = new Map<string | null, ModelLineageNode[]>()
  for (const node of nodes) {
    const parent = node.parentArtifactId && nodes.some((item) => item.id === node.parentArtifactId)
      ? node.parentArtifactId : null
    byParent.set(parent, [...(byParent.get(parent) ?? []), node])
  }
  const render = (node: ModelLineageNode, depth: number, path: Set<string>): React.ReactNode => {
    if (path.has(node.id)) return null
    const nextPath = new Set(path).add(node.id)
    const children = (byParent.get(node.id) ?? []).filter((child) => !nextPath.has(child.id))
    return <li key={node.id} className="space-y-2">
      <div className={`rounded-md border p-3 ${node.id === selectedId ? 'border-accent bg-accent/5' : 'border-line bg-bg'}`} style={{ marginLeft: `${Math.min(depth, 6) * 1.25}rem` }}>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <span aria-hidden="true" className="text-muted">{node.parentArtifactId ? '↳' : '●'}</span>
          <Link to={`/models/${node.id}`} aria-current={node.id === selectedId ? 'page' : undefined} className="font-medium text-accent hover:underline">{node.displayName}</Link>
          {node.id === selectedId && <span className="rounded bg-accent/10 px-1.5 py-0.5 text-xs text-accent">Selected</span>}
          <span className="text-xs text-muted">{node.kind} · {node.format}{node.quantization ? ` · ${node.quantization}` : ''}</span>
        </div>
        <p className="mt-1 break-all font-mono text-[11px] text-muted">{node.id}</p>
      </div>
      {children.length > 0 && <ul className="space-y-2 border-l border-dashed border-line pl-3">{children.map((child) => render(child, depth + 1, nextPath))}</ul>}
    </li>
  }
  const roots = byParent.get(null) ?? []
  return <div className="rounded-lg border border-line bg-surface p-4">
    <div><h2 className="font-semibold">Artifact lineage</h2><p className="mt-1 text-sm text-muted">Each arrow means the derived artifact was created from its parent. Model files are separate artifacts; lineage links describe provenance only.</p></div>
    <ul className="mt-3 space-y-2">{roots.map((root) => render(root, 0, new Set()))}</ul>
    {nodes.length <= 1 && <p className="mt-3 text-sm text-muted">No other registered artifact shares this model’s lineage.</p>}
  </div>
}
