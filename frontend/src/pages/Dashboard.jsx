import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  getAllInterventions, approveIntervention, rejectIntervention,
  implementIntervention, getDashboardSummary, getIncidentStats
} from '../api/client'
import { getRiskTier, formatINR } from '../utils/risk'
import {
  CheckCircle2, XCircle, Zap, AlertTriangle, Activity,
  DollarSign, TrendingDown, Clock, MapPin, Filter, Loader2,
  MessageSquarePlus
} from 'lucide-react'
import { submitComplaint } from '../api/client'

export default function Dashboard() {
  const [statusFilter, setStatusFilter] = useState('proposed')
  const [showComplaint, setShowComplaint] = useState(false)
  const [complaintText, setComplaintText] = useState('')
  const [complaintResult, setComplaintResult] = useState(null)
  const qc = useQueryClient()

  const { data: summary } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: getDashboardSummary,
    refetchInterval: 30000,
  })

  const { data: incStats } = useQuery({
    queryKey: ['incident-stats'],
    queryFn: getIncidentStats,
  })

  const { data: interventions, isLoading } = useQuery({
    queryKey: ['all-interventions', statusFilter],
    queryFn: () => getAllInterventions(statusFilter === 'all' ? null : statusFilter),
    refetchInterval: 15000,
  })

  const approveMutation = useMutation({
    mutationFn: (id) => approveIntervention(id, { approver_name: 'Coordinator' }),
    onSuccess: () => qc.invalidateQueries(['all-interventions']),
  })

  const rejectMutation = useMutation({
    mutationFn: (id) => rejectIntervention(id, { approver_name: 'Coordinator' }),
    onSuccess: () => qc.invalidateQueries(['all-interventions']),
  })

  const implementMutation = useMutation({
    mutationFn: (id) => implementIntervention(id, { approver_name: 'Coordinator' }),
    onSuccess: () => qc.invalidateQueries(['all-interventions']),
  })

  const complaintMutation = useMutation({
    mutationFn: (data) => submitComplaint(data),
    onSuccess: (data) => {
      setComplaintResult(data)
      setComplaintText('')
    },
  })

  const STAT_CARDS = summary ? [
    { label: 'Total Incidents', value: summary.total_incidents, icon: AlertTriangle, color: 'text-red-400', sub: `${summary.india_daily_deaths} deaths/day in India` },
    { label: 'Blackspot Clusters', value: summary.total_clusters, icon: MapPin, color: 'text-orange-400', sub: `${summary.critical_clusters} critical` },
    { label: 'Approved Actions', value: summary.interventions?.approved || 0, icon: CheckCircle2, color: 'text-green-400', sub: `${summary.interventions?.implemented || 0} implemented` },
    { label: 'Avg Risk Score', value: `${summary.avg_ml_risk_score}/100`, icon: Activity, color: 'text-brand-400', sub: 'ML model (GradientBoosting)' },
    { label: 'Approved Budget', value: formatINR(summary.approved_intervention_cost_inr || 0), icon: DollarSign, color: 'text-yellow-400', sub: `${summary.avg_projected_impact_pct}% avg severity reduction` },
    { label: 'Projected Reduction', value: `${summary.avg_severity_reduction_pct}%`, icon: TrendingDown, color: 'text-success-400', sub: 'Via confirmed simulations' },
  ] : []

  return (
    <div className="p-6 space-y-6 overflow-y-auto h-full">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Coordinator Dashboard</h1>
          <p className="text-slate-400 text-sm mt-1">Human-in-the-loop approval workflow · Chennai Road Safety</p>
        </div>
        <button
          onClick={() => setShowComplaint(!showComplaint)}
          className="btn-primary"
        >
          <MessageSquarePlus size={16} />
          Submit Complaint
        </button>
      </div>

      {/* Citizen Complaint Panel */}
      {showComplaint && (
        <div className="glass-card p-5 border border-brand-500/30 animate-slide-up">
          <h3 className="font-semibold text-white mb-3 flex items-center gap-2">
            <MessageSquarePlus size={16} className="text-brand-400" />
            Citizen Complaint → Ollama LLM Extraction
          </h3>
          <textarea
            value={complaintText}
            onChange={e => setComplaintText(e.target.value)}
            placeholder="e.g. 'Cars keep speeding past the school on MG Road near the junction, especially in the evening, and there's no streetlight there.'"
            className="w-full h-24 bg-surface-700 border border-surface-500 rounded-lg p-3 text-sm text-slate-200 placeholder-slate-500 resize-none focus:outline-none focus:border-brand-500"
          />
          <div className="flex gap-2 mt-2">
            <button
              onClick={() => complaintMutation.mutate({ complaint_text: complaintText })}
              disabled={!complaintText.trim() || complaintMutation.isPending}
              className="btn-primary"
            >
              {complaintMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
              Process with LLM
            </button>
            <button onClick={() => setShowComplaint(false)} className="btn-ghost">Cancel</button>
          </div>
          {complaintResult && (
            <div className="mt-3 p-3 bg-surface-700/50 rounded-lg">
              <p className="text-xs font-medium text-green-400 mb-2">
                ✓ Ingested · Extraction via: {complaintResult.llm_used ? 'Ollama LLM' : 'Rule-based fallback'}
              </p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {Object.entries(complaintResult.extracted_fields || {})
                  .filter(([k]) => !k.startsWith('_') && k !== 'summary')
                  .map(([k, v]) => (
                    <div key={k}>
                      <span className="text-slate-400">{k}: </span>
                      <span className="text-white font-medium">{String(v)}</span>
                    </div>
                  ))}
              </div>
              <p className="text-xs text-slate-400 mt-2">"{complaintResult.extracted_fields?.summary}"</p>
            </div>
          )}
        </div>
      )}

      {/* Stat Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        {STAT_CARDS.map(({ label, value, icon: Icon, color, sub }) => (
          <div key={label} className="stat-card">
            <div className="flex items-center justify-between">
              <span className="stat-label">{label}</span>
              <Icon size={18} className={color} />
            </div>
            <div className="stat-value">{value}</div>
            <p className="text-xs text-slate-500 mt-1">{sub}</p>
          </div>
        ))}
      </div>

      {/* MoRTH Impact Banner */}
      <div className="glass-card p-4 border border-orange-500/20 bg-orange-500/5">
        <div className="flex items-start gap-3">
          <AlertTriangle size={20} className="text-orange-400 flex-shrink-0 mt-0.5" />
          <div className="text-sm text-slate-300">
            <strong className="text-orange-300">India Road Safety Context (MoRTH 2024):</strong>{' '}
            4,87,707 road accidents · 1,77,175 deaths · 485 deaths/day ·
            Crash severity: 36.3 deaths per 100 accidents (up from 21.6 in 2005).
            <strong> Predicting hotspots is not enough — choosing the right fix matters most.</strong>
          </div>
        </div>
      </div>

      {/* Intervention Queue */}
      <div className="glass-card p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="section-title">
            <Zap size={18} className="text-brand-400" />
            Intervention Queue
          </h2>
          <div className="flex items-center gap-1">
            {['all', 'proposed', 'approved', 'rejected', 'implemented'].map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-all capitalize ${
                  statusFilter === s ? 'bg-brand-600 text-white' : 'text-slate-400 hover:text-white hover:bg-surface-600'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-8">
            <Loader2 size={24} className="animate-spin text-brand-500" />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-600/50">
                  <th className="table-header pb-2 text-left">Location</th>
                  <th className="table-header pb-2 text-left">Intervention</th>
                  <th className="table-header pb-2 text-right">Risk</th>
                  <th className="table-header pb-2 text-right">Cost</th>
                  <th className="table-header pb-2 text-right">Impact</th>
                  <th className="table-header pb-2 text-center">Status</th>
                  <th className="table-header pb-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-700/50">
                {interventions?.map(intv => {
                  const tier = getRiskTier(intv.ml_risk_score)
                  return (
                    <tr key={intv.id} className="hover:bg-surface-700/30 transition-colors">
                      <td className="py-3 pr-3">
                        <div className="font-medium text-white text-xs leading-tight">{intv.location_name}</div>
                        <div className="text-xs text-slate-500 mt-0.5 flex items-center gap-1">
                          <span style={{ color: tier.color }}>●</span>
                          {tier.label} · {intv.ml_risk_score?.toFixed(0)}/100
                        </div>
                      </td>
                      <td className="py-3 pr-3">
                        <div className="text-xs text-slate-200 max-w-[200px] truncate">
                          {intv.description?.split(' — ')[0]}
                        </div>
                        <div className="text-xs text-slate-500">{intv.type}</div>
                      </td>
                      <td className="py-3 text-right">
                        <span className="font-mono text-xs" style={{ color: tier.color }}>
                          {intv.ml_risk_score?.toFixed(1)}
                        </span>
                      </td>
                      <td className="py-3 text-right text-xs font-medium text-white">
                        {formatINR(intv.estimated_cost)}
                      </td>
                      <td className="py-3 text-right text-xs text-success-400 font-medium">
                        {intv.estimated_impact_pct}%↓
                      </td>
                      <td className="py-3 text-center">
                        <span className={`badge ${
                          intv.status === 'approved' ? 'badge-approved' :
                          intv.status === 'rejected' ? 'badge-rejected' :
                          intv.status === 'implemented' ? 'badge-implemented' :
                          'badge-proposed'
                        }`}>
                          {intv.status}
                        </span>
                      </td>
                      <td className="py-3 text-right">
                        {intv.status === 'proposed' && (
                          <div className="flex gap-1 justify-end">
                            <button
                              onClick={() => approveMutation.mutate(intv.id)}
                              className="p-1.5 hover:bg-green-500/20 rounded transition-colors group"
                              title="Approve"
                            >
                              <CheckCircle2 size={14} className="text-green-500 group-hover:text-green-400" />
                            </button>
                            <button
                              onClick={() => rejectMutation.mutate(intv.id)}
                              className="p-1.5 hover:bg-red-500/20 rounded transition-colors group"
                              title="Reject"
                            >
                              <XCircle size={14} className="text-red-500 group-hover:text-red-400" />
                            </button>
                          </div>
                        )}
                        {intv.status === 'approved' && (
                          <button
                            onClick={() => implementMutation.mutate(intv.id)}
                            className="text-xs px-2 py-1 bg-purple-500/20 text-purple-400 rounded hover:bg-purple-500/30 transition-colors"
                          >
                            Mark Done
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            {!interventions?.length && (
              <p className="text-center text-slate-500 py-8 text-sm">No interventions with status "{statusFilter}"</p>
            )}
          </div>
        )}
      </div>

      {/* Source Distribution */}
      {incStats && (
        <div className="grid grid-cols-2 gap-4">
          <div className="glass-card p-4">
            <h3 className="section-title text-sm mb-3">Incidents by Source</h3>
            <div className="space-y-2">
              {Object.entries(incStats.by_source || {}).map(([source, count]) => (
                <div key={source} className="flex items-center justify-between text-sm">
                  <span className="text-slate-300 capitalize">{source.replace(/_/g, ' ')}</span>
                  <span className="font-medium text-white">{count}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="glass-card p-4">
            <h3 className="section-title text-sm mb-3">Incidents by Severity</h3>
            <div className="space-y-2">
              {Object.entries(incStats.by_severity || {}).map(([sev, count]) => (
                <div key={sev} className="flex items-center justify-between text-sm">
                  <span className={`capitalize ${
                    sev === 'fatal' ? 'text-red-400' :
                    sev === 'grievous' ? 'text-orange-400' :
                    sev === 'minor' ? 'text-yellow-400' : 'text-slate-400'
                  }`}>{sev}</span>
                  <span className="font-medium text-white">{count}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
