import { NavLink } from 'react-router-dom'
import { Activity, Boxes, Bot, ChartNoAxesCombined, FlaskConical, Gauge, HardDriveDownload, LayoutDashboard, ListChecks, SlidersHorizontal } from 'lucide-react'
import { cn } from '@/lib/utils'
import { ThemeToggle } from '@/components/layout/ThemeToggle'

export const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard }, { to: '/models', label: 'Model library', icon: Boxes },
  { to: '/import', label: 'Import model', icon: HardDriveDownload }, { to: '/ollama', label: 'Ollama models', icon: Bot },
  { to: '/optimize', label: 'Optimization studio', icon: SlidersHorizontal }, { to: '/jobs', label: 'Jobs', icon: ListChecks },
  { to: '/evaluation', label: 'Evaluation', icon: Activity }, { to: '/benchmarks', label: 'Benchmarks', icon: Gauge },
  { to: '/experiments', label: 'Experiments', icon: FlaskConical }, { to: '/settings', label: 'Settings', icon: ChartNoAxesCombined },
] as const

export function Sidebar() {
  return (
    <aside className="glass-panel fixed inset-y-0 left-0 z-30 flex w-[72px] flex-col border-y-0 border-l-0 p-2 md:w-[var(--sidebar-width)] md:px-4 md:py-4">
      <NavLink to="/" className="mb-5 flex items-center gap-3 px-1 py-2.5 md:mb-6 md:px-1.5 md:py-2" aria-label="ITQAN home">
        <span className="brand-mark" aria-hidden="true"><i /><i /></span>
        <span className="hidden min-w-0 md:block"><span className="block text-xl font-semibold tracking-[.15em]">ITQAN</span><span className="mt-0.5 block text-[8px] tracking-[.16em] text-muted">LOCAL MODEL STUDIO</span></span>
      </NavLink>
      <p className="mb-1.5 hidden px-2.5 text-[10px] font-semibold uppercase tracking-[.2em] text-muted md:block">Workspace</p>
      <nav aria-label="Main navigation" className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto overscroll-contain">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} title={label}
            className={({ isActive }) => cn('nav-link group relative flex h-10 shrink-0 items-center justify-center gap-2.5 rounded-xl px-2 text-[13px] transition-colors md:h-[clamp(36px,5.2vh,48px)] md:justify-start md:px-3 md:text-sm', isActive ? 'nav-link--active' : 'text-muted hover:bg-white/[.055] hover:text-ink')}>
            <Icon size={17} strokeWidth={1.8} className="shrink-0" aria-hidden="true" />
            <span className="hidden truncate md:inline">{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="mt-2 shrink-0 border-t border-line px-1 pt-2.5 md:px-2 md:pt-3">
        <div className="mb-2 hidden items-center justify-between text-xs text-muted md:flex"><span>Appearance</span><ThemeToggle /></div>
        <div className="flex items-center justify-center gap-2 text-[10px] text-muted md:justify-start md:text-xs"><span className="h-1.5 w-1.5 shrink-0 rounded-full bg-ok shadow-[0_0_10px_var(--ok)]" /><span className="hidden md:inline">Private by default</span></div>
        <p className="mt-1 hidden pl-3.5 text-xs text-muted md:block">Models stay on this device.</p>
      </div>
    </aside>
  )
}
