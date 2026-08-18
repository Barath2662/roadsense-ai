import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  getClusterFactors, getClusterInterventions, getClusterSummary,
  approveIntervention, rejectIntervention, simulateIntervention
} from '../api/client'
import { getRiskTier, formatINR, formatPct } from '../utils/risk'
import {
  X, Loader2, Brain, Zap, CheckCircle2, XCircle,
  AlertTriangle, Bot, RefreshCw, TrendingDown, Clock, DollarSign
} from 'lucide-react'

export default function ClusterPanel({ cluster, onClose }) {
  const [activeTab, setActiveTab] = useState('factors')
  const [simulationResult, setSimulationResult] = useState(null)
  const qc = useQueryClient()
  const tier = getRiskTier(cluster.ml_risk_score)

  const { data: factorData, isLoading: factorsLoading } = useQuery({
    queryKey: ['factors', cluster.id],
    queryFn: () => getClusterFactors(cluster.id),
    enabled: !!cluster.id,
  })

  const { data: intvsData, isLoading: intvLoading } = useQuery({
    queryKey: ['interventions', cluster.id],
    queryFn: () => getClusterInterventions(cluster.id),
    enabled: !!cluster.id,
  })

  const { data: summaryData, isLoading: summaryLoading } = useQuery({
    queryKey: ['summary', cluster.id],
    queryFn: () => getClusterSummary(cluster.id),
    enabled: activeTab === 'summary',
  })

  const approveMutation = useMutation({
    mutationFn: (id) => approveIntervention(id, { approver_name: 'Coordinator', notes: 'Approved via dashboard' }),
    onSuccess: () => {
      qc.invalidateQueries(['interventions', cluster.id])
      qc.invalidateQueries(['all-interventions'])
    },
  })

  const rejectMutation = useMutation({
    mutationFn: (id) => rejectIntervention(id, { approver_name: 'Coordinator' }),
    onSuccess: () => qc.invalidateQueries(['interventions', cluster.id]),
  })

  const handleSimulate = async (id) => {
    const result = await simulateIntervention(id)
    setSimulationResult(result)
  }

  const TABS = [
    { id: 'factors', label: 'Factors' },
    { id: 'interventions', label: 'Interventions' },
    { id: 'summary', label: 'AI Summary' },
  ]

  return (
    <div className="h-full flex flex-col bg-surface-800/90 backdrop-blur-sm">
      {/* Header */}
      <div className="p-5 border-b border-surface-600/50 flex-shrink-0">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className={`badge ${tier.badge}`}>
                ● {tier.label} Risk
              </span>
              <span className="text-xs text-slate-500">{cluster.status}</span>
            </div>
            <h2 className="font-semibold text-white text-sm leading-tight truncate">
              {cluster.location_name}
            </h2>
          </div>
          <button onClick={onClose} className="p-1.5 hover:bg-surface-600 rounded-lg transition-colors flex-shrink-0">
            <X size={16} className="text-slate-400" />
          </button>
        </div>

        {/* Risk Score Bar */}
        <div className="mt-3">
          <div className="flex justify-between text-xs mb-1.5">
            <span className="text-slate-400">ML Risk Score</span>
            <span className="font-bold" style={{ color: tier.color }}>
              {cluster.ml_risk_score?.toFixed(1)} / 100
            </span>
          </div>
          <div className="progress-bar">
            <div
              className="progress-fill"
              style={{
                width: `${cluster.ml_risk_score}%`,
                background: `linear-gradient(90deg, ${tier.color}88, ${tier.color})`,
              }}
            />
          </div>
        </div>

        {/* Quick Stats */}
        <div className="grid grid-cols-3 gap-2 mt-3">
          {[
            { label: 'Incidents', value: cluster.incident_count },
            { label: 'Severity', value: cluster.severity_score?.toFixed(0) },
            { label: 'Status', value: cluster.status },
          ].map(({ label, value }) => (
            <div key={label} className="bg-surface-700/50 rounded-lg px-2 py-1.5 text-center">
              <div className="text-xs text-slate-400">{label}</div>
              <div className="text-sm font-semibold text-white capitalize">{value}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-600/50 flex-shrink-0">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex-1 py-2.5 text-xs font-medium transition-all ${
              activeTab === tab.id
                ? 'text-brand-400 border-b-2 border-brand-500 bg-brand-500/5'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {/* FACTORS TAB */}
        {activeTab === 'factors' && (
          <>
            {factorsLoading ? (
              <LoadingState />
            ) : (
              <>
                <p className="text-xs text-slate-400">
                  <Brain size={12} className="inline mr-1" />
                  Rule-based explainability layer — explains why the ML model scored this cluster {cluster.ml_risk_score?.toFixed(0)}/100
                </p>
                {factorData?.factors?.map((factor, i) => (
                  <div key={factor.id} className="glass-card p-3 border border-surface-600/30">
                    <div className="flex items-start gap-3">
                      <span className="text-xl">{factor.icon}</span>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-sm text-white">{factor.label}</span>
                          <span className="text-xs font-bold text-brand-400 flex-shrink-0">
                            {factor.confidence_pct?.toFixed(0)}%
                          </span>
                        </div>
                        <div className="progress-bar mt-1.5">
                          <div
                            className="progress-fill bg-gradient-to-r from-brand-700 to-brand-400"
                            style={{ width: `${factor.confidence_pct}%` }}
                          />
                        </div>
                        <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">{factor.description}</p>
                        {/* Evidence */}
                        {factor.evidence && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {Object.entries(factor.evidence)
                              .filter(([k]) => !['label', 'icon', 'description', 'morth_reference'].includes(k))
                              .slice(0, 3)
                              .map(([k, v]) => (
                                <span key={k} className="px-1.5 py-0.5 bg-surface-700 rounded text-xs text-slate-300 font-mono">
                                  {k}: {typeof v === 'boolean' ? (v ? '✓' : '✗') : String(v)?.slice(0, 15)}
                                </span>
                              ))}
                          </div>
                        )}
                        <p className="text-xs text-slate-600 mt-1.5 italic">{factor.morth_reference}</p>
                      </div>
                    </div>
                  </div>
                ))}
              </>
            )}
          </>
        )}

        {/* INTERVENTIONS TAB */}
        {activeTab === 'interventions' && (
          <>
            {intvLoading ? (
              <LoadingState />
            ) : (
              <>
                <p className="text-xs text-slate-400">
                  <Zap size={12} className="inline mr-1" />
                  Ranked by cost-effectiveness (lower cost-per-impact = better value)
                </p>
                {intvsData?.interventions?.map(intv => (
                  <div key={intv.id} className="glass-card p-3 border border-surface-600/30">
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div>
                        <div className="flex items-center gap-1.5">
                          <span className="text-xs font-bold text-brand-400">#{intv.priority_rank}</span>
                          <span className="font-medium text-sm text-white">
                            {intv.description?.split(' — ')[0] || intv.type}
                          </span>
                        </div>
                        <p className="text-xs text-slate-400 mt-0.5">{intv.description?.split(' — ')[1]}</p>
                      </div>
                      <span className={`badge ${
                        intv.status === 'approved' ? 'badge-approved' :
                        intv.status === 'rejected' ? 'badge-rejected' :
                        intv.status === 'implemented' ? 'badge-implemented' :
                        'badge-proposed'
                      }`}>
                        {intv.status}
                      </span>
                    </div>

                    {/* Stats Row */}
                    <div className="grid grid-cols-3 gap-2 text-xs mb-2">
                      <div className="text-center">
                        <div className="text-slate-400">Cost</div>
                        <div className="font-semibold text-white">{formatINR(intv.estimated_cost)}</div>
                      </div>
                      <div className="text-center">
                        <div className="text-slate-400">Impact</div>
                        <div className="font-semibold text-success-400">{intv.estimated_impact_pct}% ↓</div>
                      </div>
                      <div className="text-center">
                        <div className="text-slate-400">Feasibility</div>
                        <div className="font-semibold text-white">{(intv.feasibility_score * 100).toFixed(0)}%</div>
                      </div>
                    </div>

                    {/* Actions */}
                    {intv.status === 'proposed' && (
                      <div className="flex gap-2 mt-2">
                        <button
                          onClick={() => approveMutation.mutate(intv.id)}
                          disabled={approveMutation.isPending}
                          className="flex-1 btn-success py-1 text-xs justify-center"
                        >
                          <CheckCircle2 size={12} />
                          Approve
                        </button>
                        <button
                          onClick={() => rejectMutation.mutate(intv.id)}
                          disabled={rejectMutation.isPending}
                          className="flex-1 btn-danger py-1 text-xs justify-center"
                        >
                          <XCircle size={12} />
                          Reject
                        </button>
                        <button
                          onClick={() => handleSimulate(intv.id)}
                          className="flex-1 btn-ghost py-1 text-xs justify-center border border-surface-500"
                        >
                          <TrendingDown size={12} />
                          Simulate
                        </button>
                      </div>
                    )}
                  </div>
                ))}

                {/* Simulation Result */}
                {simulationResult && (
                  <div className="glass-card p-4 border border-brand-500/30 bg-brand-500/5">
                    <h4 className="font-medium text-brand-400 text-sm mb-3 flex items-center gap-2">
                      <TrendingDown size={14} />
                      Effectiveness Simulation
                    </h4>
                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div>
                        <div className="text-slate-400">Before</div>
                        <div className="text-2xl font-bold text-red-400">{simulationResult.severity_before?.toFixed(1)}</div>
                      </div>
                      <div>
                        <div className="text-slate-400">After</div>
                        <div className="text-2xl font-bold text-green-400">{simulationResult.severity_after?.toFixed(1)}</div>
                      </div>
                      <div>
                        <div className="text-slate-400">Reduction</div>
                        <div className="font-bold text-success-400 text-lg">{simulationResult.reduction_pct?.toFixed(1)}%</div>
                      </div>
                      <div>
                        <div className="text-slate-400">Cost per life saved</div>
                        <div className="font-bold text-white">{simulationResult.cost_per_life_saved_inr ? formatINR(simulationResult.cost_per_life_saved_inr) : 'N/A'}</div>
                      </div>
                    </div>
                    <button onClick={() => setSimulationResult(null)} className="mt-3 text-xs text-slate-500 hover:text-slate-300">
                      Dismiss
                    </button>
                  </div>
                )}
              </>
            )}
          </>
        )}

        {/* AI SUMMARY TAB */}
        {activeTab === 'summary' && (
          <>
            {summaryLoading ? (
              <div className="flex items-center gap-2 text-brand-400 py-4">
                <Loader2 size={16} className="animate-spin" />
                <span className="text-sm">Generating AI summary via Ollama...</span>
              </div>
            ) : (
              <div className="glass-card p-4 border border-brand-500/20">
                <div className="flex items-center gap-2 mb-3">
                  <Bot size={16} className="text-brand-400" />
                  <span className="text-sm font-medium text-brand-400">Ollama LLM Coordinator Brief</span>
                </div>
                <p className="text-sm text-slate-200 leading-relaxed">
                  {summaryData?.summary || 'No summary available.'}
                </p>
                <p className="text-xs text-slate-600 mt-3 border-t border-surface-600/50 pt-3">
                  Generated by local Ollama LLM (llama3.1:8b). 
                  The LLM only rephrases structured data — all risk scores and decisions come from the ML model + rule engine.
                </p>
              </div>
            )}

            {/* Enrichment Data */}
            {cluster.enrichment_data && (
              <div className="glass-card p-3 border border-surface-600/30">
                <p className="text-xs font-medium text-slate-400 mb-2 uppercase tracking-wider">
                  Live Enrichment Data
                </p>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div><span className="text-slate-400">Road Type:</span> <span className="text-white capitalize">{cluster.enrichment_data.road_type}</span></div>
                  <div><span className="text-slate-400">Speed Limit:</span> <span className="text-white">{cluster.enrichment_data.speed_limit} km/h</span></div>
                  <div><span className="text-slate-400">Street Lights:</span> <span className={cluster.enrichment_data.has_streetlight ? 'text-green-400' : 'text-red-400'}>{cluster.enrichment_data.has_streetlight ? '✓ Yes' : '✗ No'}</span></div>
                  <div><span className="text-slate-400">Signage:</span> <span className={cluster.enrichment_data.has_signage ? 'text-green-400' : 'text-red-400'}>{cluster.enrichment_data.has_signage ? '✓ Yes' : '✗ No'}</span></div>
                  <div><span className="text-slate-400">Weather:</span> <span className="text-white">{cluster.enrichment_data.weather_description}</span></div>
                  <div><span className="text-slate-400">Rain Ratio:</span> <span className="text-white">{(cluster.enrichment_data.rain_incident_ratio * 100)?.toFixed(0)}%</span></div>
                  <div><span className="text-slate-400">School Dist:</span> <span className="text-white">{cluster.enrichment_data.nearby_school_distance_m}m</span></div>
                  <div><span className="text-slate-400">Hospital Dist:</span> <span className="text-white">{cluster.enrichment_data.nearby_hospital_distance_m}m</span></div>
                </div>
                <p className="text-xs text-slate-600 mt-2">Source: Open-Meteo + OSM Overpass (live)</p>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function LoadingState() {
  return (
    <div className="flex items-center gap-2 text-slate-400 py-6 justify-center">
      <Loader2 size={18} className="animate-spin text-brand-500" />
      <span className="text-sm">Loading...</span>
    </div>
  )
}
