import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet'
import { getClusters } from '../api/client'
import { getRiskTier, getRiskRadius, formatINR } from '../utils/risk'
import ClusterPanel from '../components/ClusterPanel'
import { Loader2, RefreshCw, Filter, X } from 'lucide-react'
import 'leaflet/dist/leaflet.css'

const CHENNAI_CENTER = [13.0827, 80.2707]

function FitBounds({ clusters }) {
  const map = useMap()
  useEffect(() => {
    if (clusters && clusters.length > 0) {
      const bounds = clusters.map(c => [c.centroid_lat, c.centroid_lng])
      if (bounds.length > 0) {
        map.fitBounds(bounds, { padding: [60, 60] })
      }
    }
  }, [clusters, map])
  return null
}

export default function MapView() {
  const [selectedCluster, setSelectedCluster] = useState(null)
  const [filterTier, setFilterTier] = useState('all')

  const { data: clusters, isLoading, refetch } = useQuery({
    queryKey: ['clusters'],
    queryFn: getClusters,
    refetchInterval: 60000,
  })

  const filtered = clusters?.filter(c => {
    if (filterTier === 'all') return true
    const tier = getRiskTier(c.ml_risk_score)
    return tier.label.toLowerCase() === filterTier
  }) ?? []

  return (
    <div className="flex h-full">
      {/* Map Area */}
      <div className="flex-1 relative">
        {/* Top Controls */}
        <div className="absolute top-4 left-4 z-[1000] flex items-center gap-2">
          <div className="glass-card px-4 py-2 flex items-center gap-2">
            <span className="text-xs text-slate-400">Filter:</span>
            {['all', 'critical', 'high', 'medium', 'low'].map(tier => (
              <button
                key={tier}
                onClick={() => setFilterTier(tier)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-all capitalize ${
                  filterTier === tier
                    ? 'bg-brand-600 text-white'
                    : 'text-slate-400 hover:text-white hover:bg-surface-600'
                }`}
              >
                {tier}
              </button>
            ))}
          </div>

          <button
            onClick={() => refetch()}
            className="glass-card p-2 hover:bg-surface-600 transition-all"
            title="Refresh"
          >
            <RefreshCw size={14} className="text-slate-400" />
          </button>
        </div>

        {/* Stats Bar */}
        <div className="absolute top-4 right-4 z-[1000]">
          <div className="glass-card px-4 py-2 flex items-center gap-4 text-xs">
            <span className="text-slate-400">
              <span className="text-white font-semibold">{filtered.length}</span> clusters
            </span>
            <span className="text-red-400 font-medium">
              ● {filtered.filter(c => c.ml_risk_score >= 70).length} Critical
            </span>
            <span className="text-orange-400 font-medium">
              ● {filtered.filter(c => c.ml_risk_score >= 50 && c.ml_risk_score < 70).length} High
            </span>
          </div>
        </div>

        {isLoading && (
          <div className="absolute inset-0 z-[999] flex items-center justify-center bg-surface-900/80 backdrop-blur-sm">
            <div className="flex items-center gap-3 text-brand-400">
              <Loader2 size={24} className="animate-spin" />
              <span className="font-medium">Loading clusters...</span>
            </div>
          </div>
        )}

        <MapContainer
          center={CHENNAI_CENTER}
          zoom={12}
          className="h-full w-full"
          zoomControl={false}
        >
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='© OpenStreetMap contributors'
          />

          {clusters && <FitBounds clusters={clusters} />}

          {filtered.map(cluster => {
            const tier = getRiskTier(cluster.ml_risk_score)
            const radius = getRiskRadius(cluster.ml_risk_score, cluster.incident_count)
            const isSelected = selectedCluster?.id === cluster.id

            return (
              <CircleMarker
                key={cluster.id}
                center={[cluster.centroid_lat, cluster.centroid_lng]}
                radius={isSelected ? radius * 1.4 : radius}
                pathOptions={{
                  color: tier.color,
                  fillColor: tier.color,
                  fillOpacity: isSelected ? 0.85 : 0.6,
                  weight: isSelected ? 3 : 1.5,
                  opacity: 1,
                }}
                eventHandlers={{
                  click: () => setSelectedCluster(cluster),
                }}
              >
                <Popup>
                  <div className="min-w-[200px]">
                    <div className="font-semibold text-sm mb-1">{cluster.location_name}</div>
                    <div className="text-xs space-y-1">
                      <div>🎯 ML Risk: <strong style={{ color: tier.color }}>{cluster.ml_risk_score?.toFixed(1)}/100</strong></div>
                      <div>📍 {cluster.incident_count} incidents</div>
                      <div>⚡ Status: {cluster.status}</div>
                    </div>
                    <button
                      className="mt-2 w-full text-xs py-1 px-2 bg-brand-600 text-white rounded hover:bg-brand-500 transition-colors"
                      onClick={() => setSelectedCluster(cluster)}
                    >
                      View Full Analysis →
                    </button>
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}
        </MapContainer>

        {/* Legend */}
        <div className="absolute bottom-8 left-4 z-[1000]">
          <div className="glass-card px-4 py-3 space-y-1.5">
            <p className="text-xs font-medium text-slate-400 mb-2 uppercase tracking-wider">ML Risk Score</p>
            {[
              { label: 'Critical (70–100)', color: '#ef4444' },
              { label: 'High (50–69)', color: '#f97316' },
              { label: 'Medium (30–49)', color: '#eab308' },
              { label: 'Low (0–29)', color: '#22c55e' },
            ].map(({ label, color }) => (
              <div key={label} className="flex items-center gap-2 text-xs text-slate-300">
                <span className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
                {label}
              </div>
            ))}
            <p className="text-xs text-slate-600 mt-2 pt-2 border-t border-surface-600">
              Circle size = incident count
            </p>
          </div>
        </div>
      </div>

      {/* Cluster Detail Panel */}
      {selectedCluster && (
        <div className="w-[480px] flex-shrink-0 h-full overflow-y-auto border-l border-surface-600/50 animate-slide-up">
          <ClusterPanel
            cluster={selectedCluster}
            onClose={() => setSelectedCluster(null)}
          />
        </div>
      )}
    </div>
  )
}
