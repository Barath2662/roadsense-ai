import { NavLink, useLocation } from 'react-router-dom'
import {
  Map, LayoutDashboard, Activity, BarChart3, AlertTriangle,
  Brain, Wifi, WifiOff, ChevronRight
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { getSystemStatus } from '../api/client'

const NAV_ITEMS = [
  { to: '/', icon: Map, label: 'Risk Map', exact: true },
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/effectiveness', icon: Activity, label: 'Simulator' },
  { to: '/analytics', icon: BarChart3, label: 'Analytics & ML' },
]

export default function Sidebar() {
  const location = useLocation()

  const { data: status } = useQuery({
    queryKey: ['system-status'],
    queryFn: getSystemStatus,
    refetchInterval: 30000,
    retry: false,
  })

  const ollamaReady = status?.ollama?.model_ready
  const dbOk = status?.database === 'connected'

  return (
    <aside className="w-64 flex-shrink-0 h-screen flex flex-col glass-card rounded-none border-r border-surface-600/50 border-t-0 border-b-0 border-l-0">
      {/* Logo */}
      <div className="p-6 border-b border-surface-600/50">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 flex items-center justify-center shadow-lg glow-brand">
            <AlertTriangle size={20} className="text-white" />
          </div>
          <div>
            <h1 className="font-bold text-white text-lg leading-none">RoadSense</h1>
            <p className="text-xs text-brand-400 font-medium">AI v2.0</p>
          </div>
        </div>
        <p className="text-xs text-slate-500 mt-3 leading-relaxed">
          Road safety AI platform · Chennai metro area
        </p>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-4 space-y-1">
        {NAV_ITEMS.map(({ to, icon: Icon, label, exact }) => (
          <NavLink
            key={to}
            to={to}
            end={exact}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200 group ${
                isActive
                  ? 'bg-brand-600/20 text-brand-300 border border-brand-500/30'
                  : 'text-slate-400 hover:text-white hover:bg-surface-700'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon size={18} className={isActive ? 'text-brand-400' : 'text-slate-500 group-hover:text-slate-300'} />
                <span className="font-medium text-sm">{label}</span>
                {isActive && <ChevronRight size={14} className="ml-auto text-brand-400" />}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* System Status */}
      <div className="p-4 border-t border-surface-600/50 space-y-2">
        <p className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-3">System Status</p>

        <div className="flex items-center gap-2 text-xs">
          {dbOk ? (
            <span className="w-2 h-2 bg-success-500 rounded-full animate-pulse" />
          ) : (
            <span className="w-2 h-2 bg-danger-500 rounded-full" />
          )}
          <span className={dbOk ? 'text-success-400' : 'text-danger-400'}>
            PostgreSQL {dbOk ? 'Connected' : 'Error'}
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs">
          {ollamaReady ? (
            <Wifi size={12} className="text-success-400" />
          ) : (
            <WifiOff size={12} className="text-slate-500" />
          )}
          <span className={ollamaReady ? 'text-success-400' : 'text-slate-500'}>
            Ollama LLM {ollamaReady ? 'Ready' : 'Offline (fallback active)'}
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <Brain size={12} className="text-brand-400" />
          <span className="text-brand-400">ML Model Active</span>
        </div>

        <div className="mt-3 text-xs text-slate-600">
          Data: Open-Meteo + OSM Overpass
        </div>
      </div>
    </aside>
  )
}
