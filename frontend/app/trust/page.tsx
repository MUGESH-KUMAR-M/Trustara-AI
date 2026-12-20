'use client'

import { useCallback, useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  Activity, ArrowRight, Bell, CheckCircle2, ChevronDown, ChevronUp,
  Info, MessageSquare, Minus, Plus, RefreshCw, Shield, ShieldCheck,
  Star, TrendingDown, TrendingUp, X, Zap,
} from 'lucide-react'
import TrustScoreCard from '@/components/TrustScoreCard'
import TrustDashboard from '@/components/TrustDashboard'
import { dataAPI, modelAPI, trustAPI } from '@/lib/api'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
  PageHeader, Progress, ScoreRing, Select, Stat,
} from '@/components/ui'
import { cn, humanize, relativeTime } from '@/lib/utils'

/** API text occasionally carries box-drawing characters and leading dashes. */
function clean(text: string) {
  return text.replace(/[^\x20-\x7E\n]/g, '').replace(/^[-\s]+/, '').trim()
}

type FeedbackItem = { feature: string; issue: string; suggestion: string }

export default function TrustPage() {
  const router = useRouter()
  const [projectId, setProjectId] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  const [models, setModels] = useState<any[]>([])
  const [files, setFiles] = useState<any[]>([])
  const [trend, setTrend] = useState<any>(null)
  const [alerts, setAlerts] = useState<any[]>([])
  const [unreadOnly, setUnreadOnly] = useState(false)

  const [selectedModel, setSelectedModel] = useState('')
  const [selectedFile, setSelectedFile] = useState('')
  const [userFeedback, setUserFeedback] = useState<FeedbackItem[]>([])
  const [showFeedbackBuilder, setShowFeedbackBuilder] = useState(false)
  const [newFb, setNewFb] = useState<FeedbackItem>({ feature: '', issue: '', suggestion: '' })

  const [calculating, setCalculating] = useState(false)
  const [calcResult, setCalcResult] = useState<any>(null)
  const [calcError, setCalcError] = useState<string | null>(null)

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

      const savedFileId = localStorage.getItem('currentFileId')
      const preferred = savedFileId ? fArr.find((f: any) => f.file_id === savedFileId) : null
      setSelectedFile(preferred?.file_id ?? fArr[0]?.file_id ?? '')
    } catch {
      /* interceptor handles auth failures */
    }
  }, [])

  const fetchAlerts = useCallback(async (pid: string, unread = false) => {
    try {
      const data = await trustAPI.getAlerts(pid, unread)
      setAlerts(data.alerts ?? [])
    } catch {
      /* non-fatal */
    }
  }, [])

  useEffect(() => {
    const pid = localStorage.getItem('active_project_id')
    if (!pid) { router.push('/projects'); return }
    setProjectId(pid)
    void loadAssets(pid)
    void fetchAlerts(pid)
  }, [loadAssets, fetchAlerts, router])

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
      setRefreshKey((k) => k + 1)
      void fetchAlerts(projectId)
      trustAPI.getTrend(projectId).then(setTrend).catch(() => {})
    } catch (err: any) {
      setCalcError(err.response?.data?.detail || err.message || 'Calculation failed.')
    } finally {
      setCalculating(false)
    }
  }

  const addFeedbackItem = () => {
    if (!newFb.feature.trim()) return
    setUserFeedback((prev) => [...prev, { ...newFb }])
    setNewFb({ feature: '', issue: '', suggestion: '' })
  }

  const markAlertRead = async (alertId: string) => {
    if (!projectId) return
    try {
      await trustAPI.markAlertRead(projectId, alertId)
      void fetchAlerts(projectId, unreadOnly)
    } catch { /* non-fatal */ }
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
    } catch {
      setCalcError('Could not record the feedback.')
    } finally {
      setSubmittingFeedback(false)
    }
  }

  const TrendIcon = trend?.trend === 'improving' ? TrendingUp
    : trend?.trend === 'declining' ? TrendingDown : Minus
  const trendTone = trend?.trend === 'improving' ? 'text-green-600'
    : trend?.trend === 'declining' ? 'text-red-600' : 'text-gray-400'

  const perf = calcResult?.detailed_breakdown?.model_performance

  return (
    <div>
      <PageHeader
        icon={Shield}
        eyebrow="Step 8"
        title="Trust monitor"
        description="The Continuous Trust Score aggregates data quality, model performance, explanation consistency, fairness and expert confidence into one 0–100 number."
        actions={
          <Button
            variant="secondary" size="sm" icon={RefreshCw}
            onClick={() => { if (projectId) { void loadAssets(projectId); void fetchAlerts(projectId, unreadOnly) } }}
          >
            Refresh
          </Button>
        }
      />

      {/* ── Run an audit ───────────────────────────────────── */}
      <Card className="mb-5">
        <CardHeader
          icon={Zap}
          title="Run a trust audit"
          subtitle="Scores the selected model against the selected validation set"
        />

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end">
          <Field label="Model">
            <Select value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)}>
              {models.length === 0 && <option value="">No models found</option>}
              {models.map((m) => (
                <option key={m.model_id} value={m.model_id}>
                  {m.model_type} — {m.model_id.slice(0, 8)}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Validation set">
            <Select value={selectedFile} onChange={(e) => setSelectedFile(e.target.value)}>
              {files.length === 0 && <option value="">No datasets found</option>}
              {files.map((f) => (
                <option key={f.file_id} value={f.file_id}>
                  {f.filename || f.file_id.slice(0, 8)}
                </option>
              ))}
            </Select>
          </Field>

          <Button
            variant="secondary"
            icon={Plus}
            iconRight={showFeedbackBuilder ? ChevronUp : ChevronDown}
            onClick={() => setShowFeedbackBuilder((v) => !v)}
          >
            Expert notes
            {userFeedback.length > 0 && (
              <span className="ml-0.5 px-1.5 py-px rounded-full bg-brand-100 text-brand-700 text-[10px] font-bold">
                {userFeedback.length}
              </span>
            )}
          </Button>

          <Button
            icon={ShieldCheck}
            onClick={handleCalculate}
            loading={calculating}
            disabled={!selectedModel || !selectedFile}
          >
            {calculating ? 'Auditing…' : 'Run audit'}
          </Button>
        </div>

        {showFeedbackBuilder && (
          <div className="mt-5 p-4 rounded-xl border border-gray-200 bg-gray-100/50 space-y-3 scale-in">
            <p className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400">
              Known issues — these feed the fairness and confidence pillars
            </p>

            {userFeedback.map((fb, i) => (
              <div
                key={i}
                className="flex items-start gap-3 p-3 rounded-lg bg-white border border-gray-200"
              >
                <div className="grid sm:grid-cols-3 gap-2 flex-1 text-[12.5px] min-w-0">
                  <span className="truncate"><strong className="text-gray-500">Feature:</strong> {fb.feature}</span>
                  <span className="truncate"><strong className="text-gray-500">Issue:</strong> {fb.issue || '—'}</span>
                  <span className="truncate"><strong className="text-gray-500">Fix:</strong> {fb.suggestion || '—'}</span>
                </div>
                <button
                  onClick={() => setUserFeedback((prev) => prev.filter((_, idx) => idx !== i))}
                  aria-label="Remove"
                  className="shrink-0 text-gray-400 hover:text-red-600 transition-colors"
                >
                  <X size={15} />
                </button>
              </div>
            ))}

            <div className="grid sm:grid-cols-3 gap-2">
              <input
                className="input-custom" placeholder="Feature (e.g. gender)"
                value={newFb.feature}
                onChange={(e) => setNewFb((p) => ({ ...p, feature: e.target.value }))}
              />
              <input
                className="input-custom" placeholder="What is wrong"
                value={newFb.issue}
                onChange={(e) => setNewFb((p) => ({ ...p, issue: e.target.value }))}
              />
              <div className="flex gap-2">
                <input
                  className="input-custom flex-1" placeholder="Suggested fix"
                  value={newFb.suggestion}
                  onChange={(e) => setNewFb((p) => ({ ...p, suggestion: e.target.value }))}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addFeedbackItem() } }}
                />
                <Button size="sm" icon={Plus} onClick={addFeedbackItem} disabled={!newFb.feature.trim()}>
                  Add
                </Button>
              </div>
            </div>
          </div>
        )}

        {calcError && <Alert tone="error" className="mt-4">{calcError}</Alert>}

        {calcResult && (
          <div className="mt-5 pt-5 border-t border-gray-200 scale-in">
            <div className="flex items-center gap-2.5 mb-5">
              <CheckCircle2 size={17} className="text-green-600" strokeWidth={2.3} />
              <h3 className="text-[15px] font-bold text-gray-900">Audit complete</h3>
              <span className="ml-auto text-[11.5px] text-gray-400">
                {relativeTime(calcResult.timestamp)}
              </span>
            </div>

            <div className="flex flex-col lg:flex-row gap-7">
              <div className="shrink-0 flex flex-col items-center">
                <ScoreRing score={calcResult.overall_score} size={148} label="out of 100" />
                {calcResult.grade && (
                  <Badge tone="info" className="mt-3">{calcResult.grade}</Badge>
                )}
              </div>

              <div className="flex-1 space-y-3.5 min-w-0">
                {Object.entries(calcResult.breakdown ?? {}).map(([key, val]: [string, any]) => (
                  <Progress
                    key={key}
                    label={`${humanize(key)}  ·  ${(val.weight * 100).toFixed(0)}% weight`}
                    value={val.score}
                  />
                ))}
                {typeof calcResult.coverage === 'number' && (
                  <p className="text-[12px] text-gray-500">
                    Evidence coverage: {(calcResult.coverage * 100).toFixed(0)}% of the score&apos;s weight.
                    Dimensions without evidence are excluded, not assumed.
                  </p>
                )}
                {Array.isArray(calcResult.warnings) && calcResult.warnings.length > 0 && (
                  <ul role="status" className="space-y-1 text-[12.5px] text-amber-700">
                    {calcResult.warnings.map((w: string) => (
                      <li key={w}>⚠ {w}</li>
                    ))}
                  </ul>
                )}
              </div>

              {perf && (perf.r2_score != null || perf.rmse != null || perf.mae != null) && (
                <div className="shrink-0 grid grid-cols-3 lg:grid-cols-1 gap-3 lg:min-w-[9rem]">
                  {perf.r2_score != null && <Stat label="R²" value={perf.r2_score.toFixed(3)} />}
                  {perf.rmse != null && <Stat label="RMSE" value={perf.rmse.toFixed(2)} />}
                  {perf.mae != null && <Stat label="MAE" value={perf.mae.toFixed(2)} />}
                </div>
              )}
            </div>

            {calcResult.recommendations?.length > 0 && (
              <div className="mt-5 space-y-2">
                <p className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400">
                  Recommendations
                </p>
                {calcResult.recommendations.map((r: string, i: number) => (
                  <div
                    key={i}
                    className="flex gap-2.5 items-start p-3 rounded-lg bg-brand-50 border border-brand-200 text-[13px] text-gray-700"
                  >
                    <Info size={15} className="shrink-0 mt-0.5 text-brand-600" strokeWidth={2.2} />
                    <span className="text-pretty">{clean(r)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Card>

      {/* ── Score + dashboard ──────────────────────────────── */}
      <div className="grid xl:grid-cols-4 gap-5 items-start">
        <div className="xl:col-span-1 space-y-5">
          {projectId && <TrustScoreCard key={refreshKey} projectId={projectId} showDetails />}

          <Card>
            <CardHeader icon={Activity} title="Trend" subtitle="Last 7 days" />
            {trend && trend.trend !== 'no_data' ? (
              <div className="space-y-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-[13px] text-gray-500">Current</span>
                  <span className="text-xl font-extrabold text-gray-900 tabular">
                    {(trend.current_score ?? 0).toFixed(1)}
                  </span>
                </div>
                <div className="flex items-baseline justify-between">
                  <span className="text-[13px] text-gray-500">7-day average</span>
                  <span className="text-[15px] font-bold text-gray-700 tabular">
                    {(trend.average_score ?? 0).toFixed(1)}
                  </span>
                </div>
                <div className="flex items-baseline justify-between">
                  <span className="text-[13px] text-gray-500">Range</span>
                  <span className="text-[12.5px] font-semibold text-gray-500 tabular">
                    {(trend.min_score ?? 0).toFixed(1)} – {(trend.max_score ?? 0).toFixed(1)}
                  </span>
                </div>
                <div className="flex items-center gap-2 pt-3 border-t border-gray-200">
                  <TrendIcon size={15} className={trendTone} strokeWidth={2.4} />
                  <span className={cn('text-[13px] font-bold capitalize', trendTone)}>
                    {String(trend.trend).replace(/_/g, ' ')}
                  </span>
                  <span className="ml-auto text-[11.5px] text-gray-400">
                    {trend.data_points} point{trend.data_points === 1 ? '' : 's'}
                  </span>
                </div>
              </div>
            ) : (
              <p className="text-[13px] text-gray-400 leading-relaxed">
                No history yet. Run an audit and the trend starts building from there.
              </p>
            )}
          </Card>
        </div>

        <div className="xl:col-span-3">
          {projectId && <TrustDashboard key={refreshKey} projectId={projectId} />}
        </div>
      </div>

      {/* ── Alerts + expert feedback ───────────────────────── */}
      <div className="grid lg:grid-cols-2 gap-5 mt-5">
        <Card>
          <CardHeader
            icon={Bell}
            title="Alerts"
            subtitle={alerts.length > 0 ? `${alerts.length} recorded` : 'Nothing to report'}
            action={
              <button
                onClick={() => {
                  const next = !unreadOnly
                  setUnreadOnly(next)
                  if (projectId) void fetchAlerts(projectId, next)
                }}
                className={cn(
                  'px-2.5 py-1 rounded-lg text-[12px] font-semibold border transition-colors',
                  unreadOnly
                    ? 'bg-brand-50 text-brand-700 border-brand-200'
                    : 'bg-gray-100 text-gray-500 border-gray-200 hover:text-gray-800',
                )}
              >
                {unreadOnly ? 'Unread only' : 'All'}
              </button>
            }
          />

          {alerts.length > 0 ? (
            <ul className="space-y-2.5">
              {alerts.map((alert: any) => (
                <li
                  key={alert.id}
                  className={cn(
                    'p-3.5 rounded-xl border',
                    alert.read
                      ? 'bg-gray-100/50 border-gray-200'
                      : alert.severity === 'high'
                        ? 'bg-red-50 border-red-200'
                        : 'bg-amber-50 border-amber-200',
                  )}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[13px] font-semibold text-gray-800 leading-snug text-pretty">
                        {clean(alert.message ?? '')}
                      </p>
                      <p className="text-[11.5px] text-gray-400 mt-1">
                        {relativeTime(alert.timestamp)}
                        {alert.severity && ` · ${alert.severity} severity`}
                      </p>
                    </div>
                    {!alert.read && (
                      <button
                        onClick={() => markAlertRead(alert.id)}
                        className="shrink-0 text-[12px] font-semibold text-brand-600 hover:text-brand-700 transition-colors"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={ShieldCheck}
              title="No alerts"
              description="Threshold breaches and drift warnings will appear here."
            />
          )}
        </Card>

        <Card>
          <CardHeader
            icon={MessageSquare}
            title="Expert confidence"
            subtitle="Domain-expert ratings feed the user-confidence pillar of the trust score"
          />

          <div className="space-y-5">
            <div>
              <span className="label-custom">How reliable is this model?</span>
              <div className="flex items-center gap-1.5">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    onClick={() => setFeedbackRating(star)}
                    aria-label={`${star} out of 5`}
                    className="transition-transform hover:scale-110 active:scale-95"
                  >
                    <Star
                      size={26}
                      className={cn(
                        'transition-colors',
                        feedbackRating >= star
                          ? 'text-amber-400 fill-amber-400'
                          : 'text-gray-200 fill-gray-200',
                      )}
                    />
                  </button>
                ))}
                <span className="ml-2 text-[13px] font-bold text-gray-500 tabular">
                  {feedbackRating}/5
                </span>
              </div>
            </div>

            <Field label="Notes" hint="Edge cases, surprising behaviour, operational context">
              <textarea
                className="input-custom min-h-[104px] resize-y"
                value={feedbackComment}
                onChange={(e) => setFeedbackComment(e.target.value)}
                placeholder="What did you observe?"
              />
            </Field>

            {feedbackSuccess && (
              <Alert tone="success">Feedback recorded — it will affect the next audit.</Alert>
            )}

            <Button fullWidth onClick={handleFeedback} loading={submittingFeedback}>
              Submit review
            </Button>
          </div>
        </Card>
      </div>

      <Button
        className="mt-6"
        size="lg"
        fullWidth
        variant="secondary"
        iconRight={ArrowRight}
        onClick={() => router.push('/audit')}
      >
        Next: audit trail
      </Button>
    </div>
  )
}
