import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

// Clusters
export const getClusters = () => api.get('/api/clusters').then(r => r.data)
export const getCluster = (id) => api.get(`/api/clusters/${id}`).then(r => r.data)
export const getClusterFactors = (id) => api.get(`/api/clusters/${id}/factors`).then(r => r.data)
export const getClusterInterventions = (id) => api.get(`/api/clusters/${id}/interventions`).then(r => r.data)
export const getClusterSummary = (id) => api.get(`/api/clusters/${id}/summary`).then(r => r.data)
export const reAnalyzeCluster = (id) => api.post(`/api/clusters/${id}/analyze`).then(r => r.data)

// Incidents
export const getIncidents = (params) => api.get('/api/incidents', { params }).then(r => r.data)
export const getIncidentStats = () => api.get('/api/incidents/stats').then(r => r.data)
export const ingestIncident = (data) => api.post('/api/incidents/ingest', data).then(r => r.data)
export const submitComplaint = (data) => api.post('/api/incidents/complaint', data).then(r => r.data)

// Interventions
export const getAllInterventions = (status) =>
  api.get('/api/interventions', { params: status ? { status } : {} }).then(r => r.data)
export const approveIntervention = (id, data) =>
  api.post(`/api/interventions/${id}/approve`, data).then(r => r.data)
export const rejectIntervention = (id, data) =>
  api.post(`/api/interventions/${id}/reject`, data).then(r => r.data)
export const implementIntervention = (id, data) =>
  api.post(`/api/interventions/${id}/implement`, data).then(r => r.data)
export const simulateIntervention = (id) =>
  api.get(`/api/interventions/${id}/simulate`).then(r => r.data)
export const confirmSimulation = (id) =>
  api.post(`/api/interventions/${id}/confirm-simulation`).then(r => r.data)

// Analytics
export const getDashboardSummary = () => api.get('/api/analytics/dashboard').then(r => r.data)
export const getMLMetrics = () => api.get('/api/analytics/ml-metrics').then(r => r.data)
export const getEffectivenessHistory = () => api.get('/api/analytics/effectiveness').then(r => r.data)
export const getRiskDistribution = () => api.get('/api/analytics/risk-distribution').then(r => r.data)

// System status
export const getSystemStatus = () => api.get('/api/status').then(r => r.data)

export default api
