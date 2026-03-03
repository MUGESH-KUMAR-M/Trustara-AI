'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import TrustScoreCard from '@/components/TrustScoreCard'
import TrustDashboard from '@/components/TrustDashboard'
import { modelAPI, dataAPI, trustAPI } from '@/lib/api'
import {
  Bell, TrendingUp, TrendingDown, Minus, AlertTriangle, RefreshCw,
  Zap, ShieldCheck, Loader2, MessageSquare, Star, CheckCircle2,
  Plus, X, BarChart3, Target, Activity, ArrowRight, ChevronDown, ChevronUp, Info
} from 'lucide-react'

/* ─── helpers ─────────────────────────────────────────── */
function clean(text: string) {
  return text.replace(/[^\x20-\x7E\n]/g, '').replace(/^[-\s]+/, '').trim()
}

function gradeColor(grade: string) {
  const g = grade?.toLowerCase() ?? ''
  if (g === 'excellent') return 'text-green-600 bg-green-50 border-green-200'
  if (g === 'good')      return 'text-blue-600 bg-blue-50 border-blue-100'
  if (g === 'fair')      return 'text-yellow-600 bg-yellow-50 border-yellow-200'
  return 'text-red-600 bg-red-50 border-red-200'
}

function scoreColor(s: number) {
  if (s >= 80) return 'bg-green-500'
  if (s >= 60) return 'bg-blue-500'
  if (s >= 40) return 'bg-yellow-500'
  return 'bg-red-500'
}

function DimBar({ label, score, weight }: { label: string; score: number; weight: number }) {
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span className="font-semibold capitalize">{label.replace(/_/g, ' ')}</span>
        <span className="text-gray-500 text-xs">{score.toFixed(1)} · {(weight * 100).toFixed(0)}% wt</span>
      </div>
      <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
        <div className={`h-2 rounded-full transition-all duration-700 ${scoreColor(score)}`} style={{ width: `${score}%` }} />
      </div>
    </div>
  )
}

function ScoreRing({ score, grade }: { score: number; grade: string }) {
  const r = 54, c = 2 * Math.PI * r
  const dash = (score / 100) * c
  const ringColor = score >= 80 ? '#22c55e' : score >= 60 ? '#3b82f6' : score >= 40 ? '#eab308' : '#ef4444'
  return (
    <div className="flex flex-col items-center">
      <svg width="140" height="140" viewBox="0 0 140 140">
        <circle cx="70" cy="70" r={r} fill="none" stroke="#f3f4f6" strokeWidth="12" />
        <circle cx="70" cy="70" r={r} fill="none" stroke={ringColor} strokeWidth="12"
          strokeDasharray={`${dash} ${c}`} strokeDashoffset={c * 0.25} strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 1s ease' }} />
        <text x="70" y="64" textAnchor="middle" dominantBaseline="middle" fontSize="26" fontWeight="900" fill={ringColor}>{score.toFixed(1)}</text>
        <text x="70" y="84" textAnchor="middle" dominantBaseline="middle" fontSize="11" fill="#6b7280">{grade}</text>
      </svg>
    </div>
  )
}

/* ─── page ────────────────────────────────────────────── */
export default function TrustPage() {
  const router = useRouter()
  const [projectId, setProjectId] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  // assets
  const [models, setModels] = useState<any[]>([])
  const [files, setFiles] = useState<any[]>([])
  const [trend, setTrend] = useState<any>(null)
  const [alerts, setAlerts] = useState<any[]>([])
  const [unreadOnly, setUnreadOnly] = useState(false)

  // calculate form
  const [selectedModel, setSelectedModel] = useState('')
  const [selectedFile, setSelectedFile] = useState('')
  const [userFeedback, setUserFeedback] = useState<Array<{ feature: string; issue: string; suggestion: string }>>([])
  const [showFeedbackBuilder, setShowFeedbackBuilder] = useState(false)
  const [newFb, setNewFb] = useState({ feature: '', issue: '', suggestion: '' })

  // calculate result
  const [calculating, setCalculating] = useState(false)
  const [calcResult, setCalcResult] = useState<any>(null)
  const [calcError, setCalcError] = useState<string | null>(null)

  // user feedback form
  const [feedbackRating, setFeedbackRating] = useState(5)
  const [feedbackComment, setFeedbackComment] = useState('')
  const [submittingFeedback, setSubmittingFeedback] = useState(false)
  const [feedbackSuccess, setFeedbackSuccess] = useState(false)

  const loadAssets = useCallback(async (pid: string) => {
    try {
      const [modelsData, filesData, trendData] = await Promise.all([
        modelAPI.listModels(),
        dataAPI.listDatasets(pid),
        trustAPI.getTrend(pid),
      ])
      const mArr = modelsData ?? []
      const fArr = filesData ?? []
      setModels(mArr)
      setFiles(fArr)
      setTrend(trendData)
      if (mArr.length > 0) setSelectedModel(mArr[0].model_id)
      const savedFileId = typeof window !== 'undefined' ? localStorage.getItem('currentFileId') : null
      const preferred = savedFileId ? fArr.find((f: any) => f.file_id === savedFileId) : null
      if (preferred) setSelectedFile(preferred.file_id)
      else if (fArr.length > 0) setSelectedFile(fArr[0].file_id)
    } catch { /* silent */ }
  }, [])

  const fetchAlerts = useCallback(async (pid: string, unread = false) => {
    try {
      const data = await trustAPI.getAlerts(pid, unread)
      setAlerts(data.alerts ?? [])
    } catch { /* silent */ }
  }, [])

  useEffect(() => {
    const pid = localStorage.getItem('active_project_id')
    if (!pid) { router.push('/projects'); return }
    setProjectId(pid)
    loadAssets(pid)
    fetchAlerts(pid)
  }, [])

  const handleCalculate = async () => {
    if (!projectId || !selectedModel || !selectedFile) return
    setCalculating(true)
    setCalcError(null)
    setCalcResult(null)
    try {
      const res = await trustAPI.calculate({
        project_id: projectId,
        model_id: selectedModel,
        file_id: selectedFile,
        user_feedback: userFeedback.length > 0 ? userFeedback : undefined,
      })
      setCalcResult(res)
      setRefreshKey(k => k + 1)
      fetchAlerts(projectId)
      trustAPI.getTrend(projectId).then(setTrend).catch(() => {})
    } catch (err: any) {
      setCalcError(err.response?.data?.detail || err.message || 'Calculation failed')
    } finally {
      setCalculating(false)
    }
  }

  const addFeedbackItem = () => {
    if (!newFb.feature.trim()) return
    setUserFeedback(prev => [...prev, { ...newFb }])
    setNewFb({ feature: '', issue: '', suggestion: '' })
  }

  const removeFeedbackItem = (i: number) => setUserFeedback(prev => prev.filter((_, idx) => idx !== i))

  const markAlertRead = async (alertId: string) => {
    if (!projectId) return
    try {
      await trustAPI.markAlertRead(projectId, alertId)
      fetchAlerts(projectId, unreadOnly)
    } catch { /* silent */ }
  }

  const handleFeedback = async () => {
    if (!projectId) return
    setSubmittingFeedback(true)
    setFeedbackSuccess(false)
    try {
      await trustAPI.submitFeedback(projectId, {
        prediction_id: `manual_${Date.now()}`,
        rating: feedbackRating,
        comment: feedbackComment,
      })
      setFeedbackComment('')
      setFeedbackSuccess(true)
      setTimeout(() => setFeedbackSuccess(false), 4000)
    } catch { /* silent */ }
    finally { setSubmittingFeedback(false) }
  }

  const trendIcon = (t: string) => {
    if (t === 'improving') return <TrendingUp className="w-4 h-4 text-green-600" />
    if (t === 'declining') return <TrendingDown className="w-4 h-4 text-red-600" />
    return <Minus className="w-4 h-4 text-blue-600" />
  }

  return (
    <div className="container-custom py-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-black italic">Neural Trust Monitor</h1>
          <p className="text-gray-500 font-medium">Continuous verification of model integrity and ethical alignment</p>
        </div>
        <button onClick={() => { if (projectId) { loadAssets(projectId); fetchAlerts(projectId, unreadOnly) } }}
          className="btn-secondary flex items-center gap-2 self-start">
          <RefreshCw className="w-4 h-4" /> Refresh
        </button>
      </div>

      {/* ── Calculate Card ─────────────────────────────────── */}
      <div className="card-custom p-8 bg-gradient-to-r from-blue-50 to-indigo-50 border-blue-100">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2 bg-blue-600 rounded-xl">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <h2 className="text-xl font-bold">Active Monitoring Configuration</h2>
        </div>

        <div className="flex flex-wrap gap-4 items-end">
          <div className="space-y-1">
            <label className="text-[10px] font-bold text-blue-600 uppercase tracking-wider">Target Model</label>
            <select className="input-custom w-52"
              value={selectedModel} onChange={e => setSelectedModel(e.target.value)}>
              {models.length === 0 && <option value="">No models found</option>}
              {models.map(m => <option key={m.model_id} value={m.model_id}>{m.model_id.slice(0, 8)} – {m.model_type}</option>)}
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-[10px] font-bold text-blue-600 uppercase tracking-wider">Validation Set</label>
            <select className="input-custom w-52"
              value={selectedFile} onChange={e => setSelectedFile(e.target.value)}>
              {files.length === 0 && <option value="">No datasets found</option>}
              {files.map(f => <option key={f.file_id} value={f.file_id}>{f.filename || f.file_id.slice(0, 8)}</option>)}
            </select>
          </div>
          <button onClick={() => setShowFeedbackBuilder(v => !v)}
            className="btn-secondary flex items-center gap-2 h-[42px]">
            <Plus className="w-4 h-4" /> User Feedback
            {userFeedback.length > 0 && <span className="ml-1 px-1.5 py-0.5 bg-blue-600 text-white text-xs rounded-full">{userFeedback.length}</span>}
            {showFeedbackBuilder ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
          <button onClick={handleCalculate} disabled={calculating || !selectedModel || !selectedFile}
            className="btn-primary flex items-center gap-2 h-[42px] px-6 disabled:opacity-50">
            {calculating ? <><Loader2 className="animate-spin w-4 h-4" /> Calculating...</> : <><ShieldCheck className="w-4 h-4" /> Run Audit</>}
          </button>
        </div>

        {/* Optional feedback builder */}
        {showFeedbackBuilder && (
          <div className="mt-6 p-5 bg-white border border-blue-100 rounded-xl space-y-4 animate-in fade-in">
            <p className="text-xs font-bold text-gray-500 uppercase tracking-wide">User Feedback Items (optional — influences trust calculation)</p>
            {userFeedback.map((fb, i) => (
              <div key={i} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg border text-sm">
                <div className="flex-1 grid grid-cols-3 gap-2 text-xs">
                  <div><span className="font-bold">Feature:</span> {fb.feature}</div>
                  <div><span className="font-bold">Issue:</span> {fb.issue}</div>
                  <div><span className="font-bold">Suggestion:</span> {fb.suggestion}</div>
                </div>
                <button onClick={() => removeFeedbackItem(i)}><X className="w-4 h-4 text-gray-400 hover:text-red-500" /></button>
              </div>
            ))}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <input className="input-custom text-sm" placeholder="Feature (e.g. Gender)"
                value={newFb.feature} onChange={e => setNewFb(p => ({ ...p, feature: e.target.value }))} />
              <input className="input-custom text-sm" placeholder="Issue description"
                value={newFb.issue} onChange={e => setNewFb(p => ({ ...p, issue: e.target.value }))} />
              <div className="flex gap-2">
                <input className="input-custom text-sm flex-1" placeholder="Suggestion"
                  value={newFb.suggestion} onChange={e => setNewFb(p => ({ ...p, suggestion: e.target.value }))} />
                <button onClick={addFeedbackItem} className="btn-primary px-3 py-2"><Plus className="w-4 h-4" /></button>
              </div>
            </div>
          </div>
        )}

        {/* Calculate Error */}
        {calcError && (
          <div className="mt-4 flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">
            <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />{calcError}
          </div>
        )}

        {/* ── Inline Calc Result ─────────── */}
        {calcResult && (
          <div className="mt-6 p-6 bg-white border border-blue-100 rounded-2xl shadow-sm animate-in fade-in">
            <div className="flex items-center gap-3 mb-5">
              <CheckCircle2 className="w-5 h-5 text-green-600" />
              <h3 className="font-bold text-lg">Audit Complete</h3>
              <span className="ml-auto text-xs text-gray-400">{new Date(calcResult.timestamp).toLocaleString()}</span>
            </div>
            <div className="flex flex-col md:flex-row gap-6">
              {/* Score ring */}
              <div className="flex flex-col items-center shrink-0">
                <ScoreRing score={calcResult.overall_score} grade={calcResult.grade} />
                <span className={`mt-2 px-3 py-1 rounded-full border text-sm font-bold ${gradeColor(calcResult.grade)}`}>
                  {calcResult.grade}
                </span>
              </div>

              {/* Breakdown bars */}
              <div className="flex-1 space-y-3 min-w-0">
                {Object.entries(calcResult.breakdown ?? {}).map(([key, val]: [string, any]) => (
                  <DimBar key={key} label={key} score={val.score} weight={val.weight} />
                ))}
              </div>

              {/* Detailed model metrics */}
              {calcResult.detailed_breakdown?.model_performance?.r2_score != null && (
                <div className="space-y-3 shrink-0 min-w-[140px]">
                  <p className="text-xs font-bold text-gray-400 uppercase">Model Metrics</p>
                  {calcResult.detailed_breakdown.model_performance.r2_score != null && (
                    <div className="text-center p-3 bg-blue-50 rounded-xl border border-blue-100">
                      <div className="text-xs text-blue-500 font-bold">R2</div>
                      <div className="text-lg font-black text-blue-700">{calcResult.detailed_breakdown.model_performance.r2_score.toFixed(3)}</div>
                    </div>
                  )}
                  {calcResult.detailed_breakdown.model_performance.rmse != null && (
                    <div className="text-center p-3 bg-orange-50 rounded-xl border border-orange-100">
                      <div className="text-xs text-orange-500 font-bold">RMSE</div>
                      <div className="text-lg font-black text-orange-700">{calcResult.detailed_breakdown.model_performance.rmse.toFixed(2)}</div>
                    </div>
                  )}
                  {calcResult.detailed_breakdown.model_performance.mae != null && (
                    <div className="text-center p-3 bg-yellow-50 rounded-xl border border-yellow-100">
                      <div className="text-xs text-yellow-600 font-bold">MAE</div>
                      <div className="text-lg font-black text-yellow-700">{calcResult.detailed_breakdown.model_performance.mae.toFixed(2)}</div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Recommendations */}
            {calcResult.recommendations?.length > 0 && (
              <div className="mt-5 space-y-2">
                <p className="text-xs font-bold text-gray-400 uppercase">Recommendations</p>
                {calcResult.recommendations.map((r: string, i: number) => (
                  <div key={i} className="flex items-start gap-2 p-3 bg-yellow-50 border border-yellow-100 rounded-xl text-sm text-yellow-800">
                    <Info className="w-4 h-4 mt-0.5 shrink-0 text-yellow-500" />{clean(r)}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* ── Main: Score + Dashboard ──────────────────────── */}
      <div className="grid grid-cols-1 xl:grid-cols-4 gap-8">
        {/* Left column */}
        <div className="xl:col-span-1 space-y-6">
          {projectId && <TrustScoreCard key={refreshKey} projectId={projectId} showDetails={true} />}

          <div className="card-custom p-6 bg-black text-white">
            <h4 className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-500 mb-4">Monitor Status</h4>
            <div className="flex items-center gap-3">
              <div className="w-3 h-3 bg-green-500 rounded-full animate-pulse" />
              <span className="font-bold">Active Engine</span>
            </div>
          </div>

          {/* Trend card */}
          <div className="card-custom p-6">
            <h4 className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-400 mb-4 flex items-center gap-2">
              <Activity className="w-4 h-4" /> Trend Intelligence
            </h4>
            {trend && trend.trend !== 'no_data' ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">Current</span>
                  <span className="text-lg font-black">{(trend.current_score ?? 0).toFixed(1)}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">7-day avg</span>
                  <span className="font-bold">{(trend.average_score ?? 0).toFixed(1)}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">Range</span>
                  <span className="text-xs font-bold text-gray-500">{(trend.min_score ?? 0).toFixed(1)} – {(trend.max_score ?? 0).toFixed(1)}</span>
                </div>
                <div className="flex items-center gap-2 mt-1">
                  {trendIcon(trend.trend)}
                  <span className="text-sm font-bold capitalize">{trend.trend?.replace('_', ' ')}</span>
                  <span className="ml-auto text-xs text-gray-400">{trend.data_points} pts</span>
                </div>
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">No historical data yet. Run an audit to start tracking.</p>
            )}
          </div>
        </div>

        {/* Right: Plotly Dashboard */}
        <div className="xl:col-span-3">
          {projectId && <TrustDashboard key={refreshKey} projectId={projectId} />}
        </div>
      </div>

      {/* ── Alerts + Feedback ───────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Alerts */}
        <div className="card-custom p-6">
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-3">
              <Bell className="w-5 h-5" />
              <h2 className="text-xl font-bold">Trust Alerts</h2>
              {alerts.length > 0 && (
                <span className="w-5 h-5 bg-red-500 text-white rounded-full text-xs flex items-center justify-center font-bold">{alerts.length}</span>
              )}
            </div>
            <button onClick={() => { const n = !unreadOnly; setUnreadOnly(n); if (projectId) fetchAlerts(projectId, n) }}
              className={`text-xs font-bold px-3 py-1.5 rounded-full border transition-all ${unreadOnly ? 'bg-blue-100 text-blue-700 border-blue-200' : 'bg-gray-50 text-gray-500 border-gray-200 hover:bg-gray-100'}`}>
              {unreadOnly ? 'Unread' : 'All'}
            </button>
          </div>
          {alerts.length > 0 ? (
            <div className="space-y-3">
              {alerts.map((alert: any) => (
                <div key={alert.id} className={`p-4 rounded-xl border-2 ${alert.read ? 'bg-gray-50 border-gray-200' : alert.severity === 'high' ? 'bg-red-50 border-red-200' : 'bg-yellow-50 border-yellow-200'}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <AlertTriangle className={`w-4 h-4 ${alert.severity === 'high' ? 'text-red-500' : 'text-yellow-500'}`} />
                        <span className="text-sm font-semibold">{clean(alert.message ?? '')}</span>
                      </div>
                      <div className="text-xs text-gray-400">{alert.timestamp ? new Date(alert.timestamp).toLocaleString() : ''}</div>
                    </div>
                    {!alert.read && (
                      <button onClick={() => markAlertRead(alert.id)} className="text-xs text-blue-600 hover:text-blue-800 font-bold shrink-0">Mark Read</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-12 text-gray-400 border-2 border-dashed border-gray-100 rounded-xl">
              <ShieldCheck className="w-10 h-10 mb-2 opacity-20" />
              <p className="text-sm font-medium">No alerts at this time</p>
            </div>
          )}
        </div>

        {/* Expert Feedback */}
        <div className="card-custom p-6">
          <div className="flex items-center gap-3 mb-6">
            <MessageSquare className="w-5 h-5 text-purple-600" />
            <h2 className="text-xl font-bold">Expert Confidence Feedback</h2>
          </div>
          <p className="text-sm text-gray-500 mb-5 italic">
            Domain expert ratings directly influence the User Confidence dimension of the trust score.
          </p>

          <div className="space-y-5">
            <div>
              <label className="block text-sm font-bold text-gray-700 mb-3">Model Reliability Rating</label>
              <div className="flex gap-2">
                {[1, 2, 3, 4, 5].map(star => (
                  <button key={star} onClick={() => setFeedbackRating(star)} className="transition-transform hover:scale-110">
                    <Star className={`w-8 h-8 ${feedbackRating >= star ? 'text-yellow-400 fill-yellow-400' : 'text-gray-200'}`} />
                  </button>
                ))}
                <span className="ml-2 text-sm font-bold text-gray-600 self-center">{feedbackRating}/5</span>
              </div>
            </div>

            <div>
              <label className="block text-sm font-bold text-gray-700 mb-2">Operational Context</label>
              <textarea value={feedbackComment} onChange={e => setFeedbackComment(e.target.value)}
                placeholder="Qualitative observations about model behavior in edge cases..."
                className="input-custom w-full min-h-[100px] text-sm" />
            </div>

            {feedbackSuccess && (
              <div className="flex items-center gap-2 p-3 bg-green-50 border border-green-200 rounded-xl text-green-700 text-sm font-medium">
                <CheckCircle2 className="w-4 h-4 shrink-0" /> Feedback recorded successfully.
              </div>
            )}

            <button onClick={handleFeedback} disabled={submittingFeedback}
              className="w-full py-3 rounded-xl flex items-center justify-center gap-2 font-bold transition-all bg-purple-600 hover:bg-purple-700 text-white shadow-lg shadow-purple-100 disabled:opacity-50">
              {submittingFeedback ? <><Loader2 className="animate-spin w-4 h-4" /> Submitting...</> : 'Submit Expert Review'}
            </button>
          </div>
        </div>
      </div>

      {/* Next step */}
      <button onClick={() => router.push('/audit')} className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-2">
        Next: View Audit Trail <ArrowRight className="w-5 h-5" />
      </button>
    </div>
  )
}
