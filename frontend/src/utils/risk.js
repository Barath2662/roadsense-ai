export function getRiskTier(score) {
  if (score >= 70) return { label: 'Critical', color: '#ef4444', bg: 'bg-red-500/20', text: 'text-red-400', border: 'border-red-500/30', badge: 'badge-critical', glow: 'glow-red' }
  if (score >= 50) return { label: 'High', color: '#f97316', bg: 'bg-orange-500/20', text: 'text-orange-400', border: 'border-orange-500/30', badge: 'badge-high', glow: 'glow-orange' }
  if (score >= 30) return { label: 'Medium', color: '#eab308', bg: 'bg-yellow-500/20', text: 'text-yellow-400', border: 'border-yellow-500/30', badge: 'badge-medium', glow: 'glow-yellow' }
  return { label: 'Low', color: '#22c55e', bg: 'bg-green-500/20', text: 'text-green-400', border: 'border-green-500/30', badge: 'badge-low', glow: 'glow-green' }
}

export function getRiskRadius(score, incidentCount) {
  return Math.max(12, Math.min(40, (score / 100) * 30 + incidentCount * 0.5))
}

export function formatINR(amount) {
  if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(1)}Cr`
  if (amount >= 100000) return `₹${(amount / 100000).toFixed(1)}L`
  if (amount >= 1000) return `₹${(amount / 1000).toFixed(0)}K`
  return `₹${amount}`
}

export function formatPct(val) {
  return `${(val * 100).toFixed(1)}%`
}
