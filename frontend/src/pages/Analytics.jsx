import { useQuery } from '@tanstack/react-query'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend,
  RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis
} from 'recharts'
import { getMLMetrics, getRiskDistribution, getEffectivenessHistory } from '../api/client'
import { Brain, BarChart3, TrendingUp, AlertTriangle, Loader2 } from 'lucide-react'

const TIER_COLORS = { critical: '#ef4444', high: '#f97316', medium: '#eab308', low: '#22c55e' }

const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length) {
    return (
      <div className="glass-card p-3 text-xs shadow-xl">
        {payload.map(p => (
          <p key={p.name} style={{ color: p.fill || p.stroke || '#fff' }}>
            {p.name}: <strong>{typeof p.value === 'number' ? p.value.toFixed(2) : p.value}</strong>
          </p>
        ))}
      </div>
    )
  }
  return null
}

export default function Analytics() {
  const { data: mlData, isLoading: mlLoading } = useQuery({
    queryKey: ['ml-metrics'],
    queryFn: getMLMetrics,
  })

  const { data: riskDist, isLoading: riskLoading } = useQuery({
    queryKey: ['risk-distribution'],
    queryFn: getRiskDistribution,
  })

  const { data: effectHistory } = useQuery({
    queryKey: ['effectiveness-history'],
    queryFn: getEffectivenessHistory,
  })

  const featureImportanceData = mlData?.feature_importances?.slice(0, 10).map(f => ({
    name: f.label?.split('(')[0].trim().slice(0, 25),
    importance: f.importance_pct,
  })) || []

  const tierPieData = riskDist ? Object.entries(riskDist.distribution).map(([k, v]) => ({
    name: k.charAt(0).toUpperCase() + k.slice(1),
    value: v,
    color: TIER_COLORS[k],
  })) : []

  const effectChartData = effectHistory?.slice(0, 8).map(e => ({
    name: e.location_name?.split(' ').slice(0, 2).join(' '),
    before: parseFloat(e.severity_before?.toFixed(1)),
    after: parseFloat(e.severity_after?.toFixed(1)),
    reduction: parseFloat(e.reduction_pct?.toFixed(1)),
  })) || []

  return (
    <div className="p-6 space-y-6 overflow-y-auto h-full">
      <div>
        <h1 className="text-2xl font-bold text-white">Analytics & ML Transparency</h1>
        <p className="text-slate-400 text-sm mt-1">
          Model metrics · Feature importances · Risk distribution · Effectiveness history
        </p>
      </div>

      {/* ML Model Card */}
      <div className="glass-card p-5 border border-brand-500/20">
        <h2 className="section-title mb-4">
          <Brain size={18} className="text-brand-400" />
          ML Risk Model — GradientBoostingRegressor
        </h2>

        {mlLoading ? (
          <div className="flex justify-center py-6"><Loader2 size={24} className="animate-spin text-brand-500" /></div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Metrics */}
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                {[
                  { label: 'MAE', value: mlData?.metrics?.mae, desc: 'Mean Absolute Error', color: 'text-success-400' },
                  { label: 'R²', value: mlData?.metrics?.r2, desc: 'Coefficient of Determination', color: 'text-brand-400' },
                  { label: 'Train Samples', value: mlData?.metrics?.train_samples, desc: 'Training set size', color: 'text-white' },
                  { label: 'Test Samples', value: mlData?.metrics?.test_samples, desc: 'Held-out test set', color: 'text-white' },
                ].map(({ label, value, desc, color }) => (
                  <div key={label} className="bg-surface-700/50 rounded-xl p-3">
                    <div className="text-xs text-slate-400">{label}</div>
                    <div className={`text-2xl font-bold ${color}`}>{value}</div>
                    <div className="text-xs text-slate-600">{desc}</div>
                  </div>
                ))}
              </div>
              <div className="bg-brand-500/10 rounded-xl p-3 border border-brand-500/20 text-xs text-slate-300 leading-relaxed">
                <strong className="text-brand-400 block mb-1">Model Description</strong>
                {mlData?.model_description}
              </div>
            </div>

            {/* Feature Importances Chart */}
            <div className="lg:col-span-2">
              <p className="text-xs text-slate-400 mb-3 uppercase tracking-wider font-medium">Feature Importances (Top 10)</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={featureImportanceData}
                    layout="vertical"
                    margin={{ left: 10, right: 30 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" horizontal={false} />
                    <XAxis type="number" unit="%" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={false} />
                    <YAxis
                      type="category" dataKey="name"
                      tick={{ fill: '#94a3b8', fontSize: 10 }}
                      width={160} axisLine={false} tickLine={false}
                    />
                    <Tooltip content={<CustomTooltip />} />
                    <Bar dataKey="importance" name="Importance %" radius={[0, 4, 4, 0]} fill="#6366f1">
                      {featureImportanceData.map((_, i) => (
                        <Cell key={i} fill={`hsl(${240 - i * 20}, 80%, ${65 - i * 3}%)`} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Risk Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card p-5">
          <h2 className="section-title mb-4">
            <BarChart3 size={18} className="text-orange-400" />
            Risk Tier Distribution
          </h2>
          {riskLoading ? (
            <div className="flex justify-center py-8"><Loader2 size={20} className="animate-spin text-brand-500" /></div>
          ) : (
            <div className="flex items-center gap-6">
              <div className="h-48 flex-1">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={tierPieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} innerRadius={40}>
                      {tierPieData.map((entry, i) => (
                        <Cell key={i} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2">
                {tierPieData.map(({ name, value, color }) => (
                  <div key={name} className="flex items-center gap-2 text-sm">
                    <span className="w-3 h-3 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                    <span className="text-slate-300">{name}</span>
                    <span className="ml-auto font-bold text-white">{value}</span>
                  </div>
                ))}
                <div className="pt-2 border-t border-surface-600 text-xs text-slate-400">
                  Total: {riskDist?.total || 0} clusters
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Risk Score Rankings */}
        <div className="glass-card p-5">
          <h2 className="section-title mb-4">
            <AlertTriangle size={18} className="text-red-400" />
            Top Risk Clusters
          </h2>
          <div className="space-y-2">
            {riskDist?.scores?.slice(0, 6).map((item, i) => {
              const tier = item.score >= 70 ? TIER_COLORS.critical :
                           item.score >= 50 ? TIER_COLORS.high :
                           item.score >= 30 ? TIER_COLORS.medium : TIER_COLORS.low
              return (
                <div key={item.cluster_id} className="flex items-center gap-3">
                  <span className="text-xs font-bold text-slate-500 w-4">#{i + 1}</span>
                  <div className="flex-1 min-w-0">
                    <div className="flex justify-between items-center mb-1">
                      <span className="text-xs text-slate-300 truncate">{item.location}</span>
                      <span className="text-xs font-bold ml-2 flex-shrink-0" style={{ color: tier }}>{item.score.toFixed(1)}</span>
                    </div>
                    <div className="progress-bar h-1.5">
                      <div className="h-full rounded-full transition-all" style={{ width: `${item.score}%`, backgroundColor: tier }} />
                    </div>
                  </div>
                  <span className="text-xs text-slate-500 flex-shrink-0">{item.incident_count}inc</span>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Effectiveness History */}
      {effectChartData.length > 0 && (
        <div className="glass-card p-5">
          <h2 className="section-title mb-4">
            <TrendingUp size={18} className="text-success-400" />
            Confirmed Effectiveness Records
          </h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={effectChartData} barCategoryGap="20%">
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={false} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip content={<CustomTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="before" name="Before" fill="#ef4444" radius={[4, 4, 0, 0]} />
                <Bar dataKey="after" name="After" fill="#22c55e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Technical Explainability Note */}
      <div className="glass-card p-4 border border-slate-600/30">
        <h3 className="text-sm font-semibold text-slate-300 mb-2">Technical Transparency Statement</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-slate-400">
          <div>
            <strong className="text-white block mb-1">What ML decides</strong>
            GradientBoostingRegressor predicts a continuous risk score (0–100) per cluster from 14 features derived from real incident data.
          </div>
          <div>
            <strong className="text-white block mb-1">What rules explain</strong>
            The factor engine maps the ML score to human-readable, evidence-linked factors. No black box — every factor shows the exact data that triggered it.
          </div>
          <div>
            <strong className="text-white block mb-1">What LLM does</strong>
            Ollama (llama3.1:8b, local, offline) only rephrases structured output and extracts complaint fields. It never decides risk scores or intervention priorities.
          </div>
        </div>
      </div>
    </div>
  )
}
