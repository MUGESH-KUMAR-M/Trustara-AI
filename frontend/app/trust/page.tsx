'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import TrustScoreCard from '@/components/TrustScoreCard'
import TrustDashboard from '@/components/TrustDashboard'
import { modelAPI, dataAPI, trustAPI } from '@/lib/api'
import { Bell, TrendingUp, AlertTriangle, RefreshCw, Zap, ShieldCheck, Loader2, MessageSquare, Star } from 'lucide-react'

export default function TrustPage() {
  const router = useRouter()
  const [projectId, setProjectId] = useState<string | null>(null)
  const [alerts, setAlerts] = useState<any[]>([])
  const [models, setModels] = useState<any[]>([])
  const [files, setFiles] = useState<any[]>([])
  const [trend, setTrend] = useState<any>(null)
  const [selectedModel, setSelectedModel] = useState('')
  const [selectedFile, setSelectedFile] = useState('')
  const [calculating, setCalculating] = useState(false)
  const [unreadOnly, setUnreadOnly] = useState(false)

  const [feedbackRating, setFeedbackRating] = useState(5)
  const [feedbackComment, setFeedbackComment] = useState('')
  const [submittingFeedback, setSubmittingFeedback] = useState(false)

  const loadAssets = async (pid: string) => {
    try {
      const [modelsData, filesData, trendData] = await Promise.all([
        modelAPI.listModels(),
        dataAPI.listDatasets(pid),
        trustAPI.getTrend(pid)
      ])
      setModels(modelsData || [])
      setFiles(filesData || [])
      setTrend(trendData)
      if (modelsData && modelsData.length > 0) setSelectedModel(modelsData[0].model_id)
      if (filesData && filesData.length > 0) setSelectedFile(filesData[0].file_id)
    } catch (error) {
      console.error('Error loading assets:', error)
    }
  }

  useEffect(() => {
    const storedProjectId = localStorage.getItem('active_project_id')
    if (!storedProjectId) {
      router.push('/projects')
      return
    }

    setProjectId(storedProjectId)
    fetchAlerts(storedProjectId)
    loadAssets(storedProjectId)
  }, [])

  const handleCalculate = async () => {
    if (!projectId || !selectedModel || !selectedFile) return
    setCalculating(true)
    try {
      await trustAPI.calculate({
        project_id: projectId,
        model_id: selectedModel,
        file_id: selectedFile
      })
      fetchAlerts(projectId)
      window.location.reload()
    } catch (error) {
      console.error('Error calculating trust:', error)
    } finally {
      setCalculating(false)
    }
  }

  const handleFeedback = async () => {
    if (!projectId) return
    setSubmittingFeedback(true)
    try {
      await trustAPI.submitFeedback(projectId, {
        prediction_id: `manual_${Date.now()}`,
        rating: feedbackRating,
        comment: feedbackComment
      })
      setFeedbackComment('')
      alert('Feedback submitted successfully!')
    } catch (error) {
      console.error('Error submitting feedback:', error)
    } finally {
      setSubmittingFeedback(false)
    }
  }

  const fetchAlerts = async (pid: string, unread: boolean = false) => {
    try {
      const data = await trustAPI.getAlerts(pid, unread)
      setAlerts(data.alerts || [])
    } catch (error) {
      console.error('Error fetching alerts:', error)
    }
  }

  const markAlertRead = async (alertId: string) => {
    if (!projectId) return
    try {
      await trustAPI.markAlertRead(projectId, alertId)
      fetchAlerts(projectId)
    } catch (error) {
      console.error('Error marking alert as read:', error)
    }
  }

  return (
    <div className="container-custom py-8">
      <div className="flex justify-between items-start mb-10">
        <div>
          <h1 className="text-3xl font-black text-black italic">Neural Trust Monitor</h1>
          <p className="text-gray-500 font-medium">
            Continuous verification of model integrity and ethical alignment.
          </p>
        </div>
        <div className="flex gap-4">
          {projectId && (
            <button
              onClick={() => fetchAlerts(projectId)}
              className="p-3 bg-white border border-gray-200 rounded-xl shadow-sm hover:shadow-md transition-all text-gray-600"
            >
              <RefreshCw className="w-5 h-5" />
            </button>
          )}
        </div>
      </div>

      {/* NEW: Monitoring Configuration Card */}
      <div className="card-custom mb-8 p-6 bg-gradient-to-r from-blue-50 to-indigo-50 border-blue-100">
        <div className="flex flex-col lg:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-blue-600 rounded-xl shadow-lg shadow-blue-200">
              <Zap className="w-6 h-6 text-white" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-900">Active Monitoring Configuration</h2>
              <p className="text-sm text-gray-600">Select model and dataset to analyze integrity</p>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-4 w-full lg:w-auto">
            <div className="space-y-1">
              <label className="text-[10px] font-bold text-blue-600 uppercase tracking-wider ml-1">Target Model</label>
              <select
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                className="w-full sm:w-48 p-2.5 bg-white border border-blue-200 rounded-lg text-sm font-semibold focus:ring-2 focus:ring-blue-500 outline-none"
              >
                {models.map(m => <option key={m.model_id} value={m.model_id}>{m.model_id.slice(0, 8)} - {m.model_type}</option>)}
                {models.length === 0 && <option value="">No models found</option>}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-[10px] font-bold text-blue-600 uppercase tracking-wider ml-1">Validation Set</label>
              <select
                value={selectedFile}
                onChange={(e) => setSelectedFile(e.target.value)}
                className="w-full sm:w-48 p-2.5 bg-white border border-blue-200 rounded-lg text-sm font-semibold focus:ring-2 focus:ring-blue-500 outline-none"
              >
                {files.map(f => <option key={f.file_id} value={f.file_id}>{f.filename || f.file_id.slice(0, 8)}</option>)}
                {files.length === 0 && <option value="">No datasets found</option>}
              </select>
            </div>

            <button
              onClick={handleCalculate}
              disabled={calculating || !selectedModel || !selectedFile}
              className={`
                mt-auto px-8 py-2.5 rounded-lg flex items-center justify-center gap-2 font-bold transition-all shadow-lg
                ${calculating ? 'bg-gray-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-700 text-white shadow-blue-200 hover:-translate-y-0.5'}
              `}
            >
              {calculating ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <>
                  <ShieldCheck className="w-5 h-5" />
                  Run Audit
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-8">
        {/* Left Column: Traditional Stats */}
        <div className="xl:col-span-1 space-y-6">
          {projectId && <TrustScoreCard projectId={projectId} showDetails={true} />}

          <div className="card-custom p-6 bg-black text-white">
            <h4 className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-500 mb-4">Monitor Status</h4>
            <div className="flex items-center gap-3">
              <div className="w-3 h-3 bg-green-500 rounded-full animate-pulse" />
              <span className="font-bold">Active Engine</span>
            </div>
          </div>

          <div className="card-custom p-6 bg-white border border-gray-100">
            <h4 className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-400 mb-4">Trend Intelligence</h4>
            {trend && trend.trend !== 'no_data' ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-gray-600">7-Day Meta Score</span>
                  <span className="text-lg font-bold">{(trend.average_score || 0).toFixed(1)}</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className={`p-1.5 rounded-lg ${trend.trend === 'improving' ? 'bg-green-50 text-green-600' : trend.trend === 'declining' ? 'bg-red-50 text-red-600' : 'bg-blue-50 text-blue-600'}`}>
                    <TrendingUp className={`w-4 h-4 ${trend.trend === 'declining' ? 'rotate-180' : trend.trend === 'stable' ? 'rotate-90' : ''}`} />
                  </div>
                  <span className="text-sm font-bold capitalize">{trend.trend.replace('_', ' ')}</span>
                </div>
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">Insufficient historical data to generate trend benchmarks.</p>
            )}
          </div>
        </div>

        {/* Right Column: Deep Visualization */}
        <div className="xl:col-span-3">
          {projectId && <TrustDashboard projectId={projectId} />}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mt-12">
        {/* Alerts */}
        <div>
          <div className="card-custom p-6 h-full">
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-3">
                <Bell className="w-6 h-6" />
                <h2 className="text-2xl font-bold">Trust Alerts</h2>
              </div>
              <button
                onClick={() => {
                  const newUnread = !unreadOnly
                  setUnreadOnly(newUnread)
                  if (projectId) fetchAlerts(projectId, newUnread)
                }}
                className={`text-xs font-bold px-3 py-1.5 rounded-full transition-all border ${unreadOnly
                  ? 'bg-blue-100 text-blue-700 border-blue-200'
                  : 'bg-gray-50 text-gray-500 border-gray-200 hover:bg-gray-100'
                  }`}
              >
                {unreadOnly ? 'Unread Only' : 'All Alerts'}
              </button>
            </div>

            {alerts.length > 0 ? (
              <div className="space-y-3">
                {alerts.map((alert) => (
                  <div
                    key={alert.id}
                    className={`p-4 rounded-lg border-2 ${alert.read
                      ? 'bg-gray-50 border-gray-200'
                      : alert.severity === 'high'
                        ? 'bg-red-50 border-red-200'
                        : 'bg-yellow-50 border-yellow-200'
                      }`}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <AlertTriangle
                            className={`w-5 h-5 ${alert.severity === 'high' ? 'text-red-600' : 'text-yellow-600'
                              }`}
                          />
                          <span className="font-semibold">{alert.message}</span>
                        </div>
                        <div className="text-sm text-gray-600">
                          {new Date(alert.timestamp).toLocaleString()}
                        </div>
                      </div>
                      {!alert.read && (
                        <button
                          onClick={() => markAlertRead(alert.id)}
                          className="text-sm text-blue-600 hover:text-blue-800 font-bold"
                        >
                          Mark Read
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-12 text-gray-400 border-2 border-dashed border-gray-100 rounded-xl">
                <ShieldCheck className="w-12 h-12 mb-2 opacity-20" />
                <p className="font-medium">No alerts at this time</p>
              </div>
            )}
          </div>
        </div>

        {/* Feedback Section */}
        <div>
          <div className="card-custom p-6 bg-white border-purple-100">
            <div className="flex items-center gap-3 mb-6">
              <MessageSquare className="w-6 h-6 text-purple-600" />
              <h2 className="text-2xl font-bold">Expert Confidence Feedback</h2>
            </div>

            <div className="space-y-6">
              <div>
                <p className="text-sm text-gray-600 mb-4 italic">
                  "Manual feedback from domain experts directly influences the User Confidence component of the trust score."
                </p>
                <label className="block text-sm font-bold text-gray-700 mb-2">Model Reliability Rating</label>
                <div className="flex gap-2">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      onClick={() => setFeedbackRating(star)}
                      className="transition-transform hover:scale-110"
                    >
                      <Star
                        className={`w-8 h-8 ${feedbackRating >= star ? 'text-yellow-400 fill-yellow-400' : 'text-gray-200'}`}
                      />
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-bold text-gray-700 mb-2">Clinical/Operational Context</label>
                <textarea
                  value={feedbackComment}
                  onChange={(e) => setFeedbackComment(e.target.value)}
                  placeholder="Provide qualitative observations about model behavior in edge cases..."
                  className="w-full p-4 bg-gray-50 border border-gray-200 rounded-xl min-h-[120px] text-sm focus:ring-2 focus:ring-purple-500 outline-none"
                />
              </div>

              <button
                onClick={handleFeedback}
                disabled={submittingFeedback}
                className={`
                  w-full py-3 rounded-xl flex items-center justify-center gap-2 font-bold transition-all
                  ${submittingFeedback ? 'bg-gray-400' : 'bg-purple-600 hover:bg-purple-700 text-white shadow-lg shadow-purple-200'}
                `}
              >
                {submittingFeedback ? <Loader2 className="w-5 h-5 animate-spin" /> : 'Submit Expert Review'}
              </button>
            </div>
          </div>
        </div>




        <button
          onClick={() => router.push('/audit')}
          className="btn-primary w-full py-4 text-lg mt-8 mb-12"
        >
          Next: View Audit Trail →
        </button>
      </div>
    </div>
  )
}