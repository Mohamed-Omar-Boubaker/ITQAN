import { Outlet, useLocation } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { useJobEvents } from '@/hooks/use-job-events'

export function AppShell() {
  useJobEvents()
  const location = useLocation()
  return (
    <div className="relative min-h-screen overflow-x-clip">
      <div className="workspace-atmosphere" aria-hidden="true">
        <img className="workspace-atmosphere__photo" src="/mountain-landscape.jpg" alt="" />
        <div className="workspace-atmosphere__photo-grade" />
        <div className="workspace-atmosphere__light" />
        <div className="workspace-atmosphere__veil" />
        <div className="workspace-atmosphere__horizon" />
      </div>
      <Sidebar />
      <div className="relative z-10 min-h-screen min-w-0 pl-[72px] md:pl-[var(--sidebar-width)]">
        <main className="mx-auto min-h-screen w-full max-w-[1800px] px-4 pb-7 pt-0 sm:px-6 lg:px-14">
          <div key={location.pathname} className="page-enter"><Outlet /></div>
        </main>
      </div>
    </div>
  )
}
