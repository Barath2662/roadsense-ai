import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine, Cell
} from 'recharts'
import {
  getClusters, simulateIntervention, getClusterInterventions,
  confirmSimulation
} from '../api/client'
import { getRiskTier, formatINR } from '../utils/risk'
import { Activity, TrendingDown, CheckCircle2, Loader2, Zap } from 'lucide-react'

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="glass-card p-3 text-xs">
        <p className="font-medium text-white mb-1">{label}</p>
        {payload.map(p => (
          <p key={p.dataKey} style={{ color: p.fill }}>
            {p.name}: {p.value?.toFixed(2)}
          </p>
        ))}
      </div>
    )
  }
  return null
}

export default function Effectiveness() {
  const [selectedClusterId, setSelectedClusterId] = useState('')
  const [selectedInterventionId, setSelectedInterventionId] = useState('')
  const [simulation, setSimulation] = useState(null)
  const [confirmed, setConfirmed] = useState(false)

  const { data: clusters } = useQuery({ queryKey: ['clusters'], queryFn: getClusters })

  const { data: interventions, isLoading: intvsLoading } = useQuery({
    queryKey: ['interventions', selectedClusterId],
    queryFn: () => getClusterInterventions(selectedClusterId),
    enabled: !!selectedClusterId,
  })

  const simulateMutation = useMutation({
    mutationFn: simulateIntervention,
    onSuccess: (data) => {
      setSimulation(data)
      setConfirmed(false)
    },
  })

  const confirmMutation = useMutation({
    mutationFn: confirmSimulation,
    onSuccess: () => setConfirmed(true),
  })

  const handleSimulate = () => {
    if (selectedInterventionId) {
      simulateMutation.mutate(selectedInterventionId)
    }
  }

  const selectedCluster = clusters?.find(c => c.id === selectedClusterId)
  const selectedIntervention = interventions?.interventions?.find(i => i.id === selectedInterventionId)

  // Chart data
  const chartData = simulation ? [
    {
      name: 'Before Intervention',
      severity: simulation.severity_before,
      ml_risk: simulation.ml_risk_score,
    },
    {
      name: 'After Intervention',
      severity: simulation.severity_after,
      ml_risk: simulation.ml_risk_score * (1 - (selectedIntervention?.estimated_impact || 0.2)),
    },
  ] : []

  // All clusters chart data
  const clusterBarData = clusters?.slice(0, 10).map(c => ({
    name: c.location_name?.split(' ').slice(0, 2).join(' ') || 'Unknown',
    risk: parseFloat(c.ml_risk_score?.toFixed(1) || 0),
    incidents: c.incident_count,
  })) || []

  return (
    <div className="p-6 space-y-6 overflow-y-auto h-full">
      <div>
        <h1 className="text-2xl font-bold text-white">Effectiveness Simulator</h1>
        <p className="text-slate-400 text-sm mt-1">
          Before/after severity simulation · Projected lives and cost saved
        </p>
      </div>

      {/* Simulator Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Controls */}
        <div className="glass-card p-5 space-y-4">
          <h2 className="section-title">
            <Zap size={18} className="text-brand-400" />
            Configure Simulation
          </h2>

          {/* Cluster Select */}
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Select Blackspot Cluster</label>
            <select
              value={selectedClusterId}
              onChange={e => { setSelectedClusterId(e.target.value); setSelectedInterventionId(''); setSimulation(null) }}
              className="w-full bg-surface-700 border border-surface-500 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
            >
              <option value="">— Choose a cluster —</option>
              {clusters?.map(c => {
                const tier = getRiskTier(c.ml_risk_score)
                return (
                  <option key={c.id} value={c.id}>
                    [{tier.label}] {c.location_name} · {c.ml_risk_score?.toFixed(0)}/100
                  </option>
                )
              })}
            </select>
          </div>

          {/* Cluster Info */}
          {selectedCluster && (
            <div className="grid grid-cols-3 gap-2">
              {[
                { label: 'ML Risk', value: `${selectedCluster.ml_risk_score?.toFixed(1)}/100`, color: getRiskTier(selectedCluster.ml_risk_score).text },
                { label: 'Incidents', value: selectedCluster.incident_count },
                { label: 'Severity Score', value: selectedCluster.severity_score?.toFixed(0) },
              ].map(({ label, value, color }) => (
                <div key={label} className="bg-surface-700/50 rounded-lg p-2 text-center">
                  <div className="text-xs text-slate-400">{label}</div>
                  <div className={`font-semibold text-sm ${color || 'text-white'}`}>{value}</div>
                </div>
              ))}
            </div>
          )}

          {/* Intervention Select */}
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Select Intervention</label>
            <select
              value={selectedInterventionId}
              onChange={e => { setSelectedInterventionId(e.target.value); setSimulation(null) }}
              disabled={!selectedClusterId || intvsLoading}
              className="w-full bg-surface-700 border border-surface-500 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500 disabled:opacity-50"
            >
              <option value="">— Choose an intervention —</option>
              {interventions?.interventions?.map(i => (
                <option key={i.id} value={i.id}>
                  #{i.priority_rank} {i.description?.split(' — ')[0]} · {formatINR(i.estimated_cost)} · {i.estimated_impact_pct}% impact
                </option>
              ))}
            </select>
          </div>

          {/* Intervention Details */}
          {selectedIntervention && (
            <div className="bg-surface-700/50 rounded-lg p-3 text-xs space-y-1.5">
              <div className="flex justify-between">
                <span className="text-slate-400">Cost</span>
                <span className="text-white font-medium">{formatINR(selectedIntervention.estimated_cost)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Projected Impact</span>
                <span className="text-success-400 font-medium">{selectedIntervention.estimated_impact_pct}% reduction</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Feasibility</span>
                <span className="text-white font-medium">{(selectedIntervention.feasibility_score * 100).toFixed(0)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Status</span>
                <span className={`font-medium ${selectedIntervention.status === 'approved' ? 'text-green-400' : 'text-yellow-400'}`}>
                  {selectedIntervention.status}
                </span>
              </div>
            </div>
          )}

          <button
            onClick={handleSimulate}
            disabled={!selectedInterventionId || simulateMutation.isPending}
            className="btn-primary w-full justify-center"
          >
            {simulateMutation.isPending ? (
              <><Loader2 size={16} className="animate-spin" /> Simulating...</>
            ) : (
              <><Activity size={16} /> Run Simulation</>
            )}
          </button>
        </div>

        {/* Results */}
        <div className="glass-card p-5 space-y-4">
          <h2 className="section-title">
            <TrendingDown size={18} className="text-success-400" />
            Simulation Results
          </h2>

          {!simulation && (
            <div className="flex flex-col items-center justify-center h-48 text-slate-500 text-sm">
              <Activity size={40} className="mb-3 opacity-30" />
              Select a cluster and intervention to run simulation
            </div>
          )}

          {simulation && (
            <>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { label: 'Severity Before', value: simulation.severity_before?.toFixed(2), color: 'text-red-400' },
                  { label: 'Severity After', value: simulation.severity_after?.toFixed(2), color: 'text-green-400' },
                  { label: 'Reduction', value: `${simulation.reduction_pct?.toFixed(1)}%`, color: 'text-success-400' },
                  { label: 'Projected Lives Saved/yr', value: simulation.projected_lives_saved_per_year?.toFixed(2), color: 'text-brand-400' },
                  { label: 'Cost', value: formatINR(simulation.estimated_cost), color: 'text-white' },
                  { label: 'Cost/Life Saved', value: simulation.cost_per_life_saved_inr ? formatINR(simulation.cost_per_life_saved_inr) : 'N/A', color: 'text-yellow-400' },
                ].map(({ label, value, color }) => (
                  <div key={label} className="bg-surface-700/50 rounded-lg p-3">
                    <div className="text-xs text-slate-400">{label}</div>
                    <div className={`text-xl font-bold mt-0.5 ${color}`}>{value}</div>
                  </div>
                ))}
              </div>

              {/* Before/After Chart */}
              <div className="h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} barCategoryGap="30%">
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip content={<CustomTooltip />} />
                    <Bar dataKey="severity" name="Severity Score" radius={[4, 4, 0, 0]}>
                      <Cell fill="#ef4444" />
                      <Cell fill="#22c55e" />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {!confirmed && (
                <button
                  onClick={() => confirmMutation.mutate(simulation.intervention_id)}
                  disabled={confirmMutation.isPending}
                  className="btn-success w-full justify-center"
                >
                  <CheckCircle2 size={16} />
                  Confirm & Log to Effectiveness Record
                </button>
              )}
              {confirmed && (
                <div className="flex items-center gap-2 text-success-400 text-sm">
                  <CheckCircle2 size={16} />
                  Logged to effectiveness database
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* All Clusters Risk Chart */}
      <div className="glass-card p-5">
        <h2 className="section-title mb-4">
          <Activity size={18} className="text-brand-400" />
          ML Risk Score — All Clusters
        </h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={clusterBarData} margin={{ left: 0, right: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={false} />
              <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip content={<CustomTooltip />} />
              <ReferenceLine y={70} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'Critical', fill: '#ef4444', fontSize: 10 }} />
              <ReferenceLine y={50} stroke="#f97316" strokeDasharray="4 4" label={{ value: 'High', fill: '#f97316', fontSize: 10 }} />
              <Bar dataKey="risk" name="ML Risk Score" radius={[4, 4, 0, 0]}>
                {clusterBarData.map((entry, index) => (
                  <Cell key={index} fill={getRiskTier(entry.risk).color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
