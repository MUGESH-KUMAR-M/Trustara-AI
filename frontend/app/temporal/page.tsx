'use client'

import { useState, useEffect } from 'react'
import { temporalAPI, modelAPI } from '@/lib/api'
import {
  Clock, TrendingUp, Zap, Activity, AlertCircle, Loader2,
  Sparkles, History, Play, RefreshCw, ChevronDown, ChevronUp,
  BookOpen, Target, BarChart2, ArrowUpRight, ArrowDownRight, Info
} from 'lucide-react'
import dynamic from 'next/dynamic'
import DatasetSelector from '@/components/DatasetSelector'

const Plot = dynamic(() => import('react-plotly.js'), { ssr: false })

// ── helpers ────────────────────────────────────────────────────────────────────
const COLORS = [
  '#6366f1', '#f59e0b', '#10b981', '#ef4444', '#3b82f6',
  '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#84cc16',
]

function ScoreRing({ score }: { score: number }) {
  const pct = Math.round(score * 100)
  const radius = 42
  const circ = 2 * Math.PI * radius
  const dash = circ * score
  const color = pct >= 80 ? '#10b981' : pct >= 60 ? '#f59e0b' : '#ef4444'
  return (
    <svg viewBox="0 0 100 100" className="w-32 h-32">
      <circle cx="50" cy="50" r={radius} fill="none" stroke="#e5e7eb" strokeWidth="10" />
      <circle
        cx="50" cy="50" r={radius} fill="none"
        stroke={color} strokeWidth="10"
        strokeDasharray={`${dash} ${circ}`}
        strokeLinecap="round"
        transform="rotate(-90 50 50)"
        style={{ transition: 'stroke-dasharray 0.8s ease' }}
      />
      <text x="50" y="55" textAnchor="middle" fontSize="22" fontWeight="800" fill={color}>{pct}%</text>
    </svg>
  )
}

function HBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
  const pct = max > 0 ? Math.min((value / max) * 100, 100) : 0
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs font-semibold text-gray-600 w-36 truncate shrink-0">{label}</span>
      <div className="flex-1 bg-gray-100 rounded-full h-2.5 overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
      <span className="text-xs font-bold text-gray-700 w-14 text-right shrink-0">{value.toFixed(3)}</span>
    </div>
  )
}

// ── main page ──────────────────────────────────────────────────────────────────
export default function TemporalPage() {
  const [models, setModels] = useState<any[]>([])
  const [selectedModel, setSelectedModel] = useState<string>('')
  const [fileId, setFileId] = useState<string>('')
  const [epoch, setEpoch] = useState<number>(1)
  const [sampleSize, setSampleSize] = useState<number>(100)

  // track state
  const [tracking, setTracking] = useState(false)
  const [trackResult, setTrackResult] = useState<any>(null)
  const [trackError, setTrackError] = useState<string | null>(null)

  // evolution state
  const [evolution, setEvolution] = useState<any>(null)
  const [consistency, setConsistency] = useState<any>(null)
  const [criticalMoments, setCriticalMoments] = useState<any[]>([])
  const [loadingEvolution, setLoadingEvolution] = useState(false)
  const [evolutionError, setEvolutionError] = useState<string | null>(null)

  // ui
  const [expandedPrediction, setExpandedPrediction] = useState<number | null>(null)

  useEffect(() => {
    modelAPI.listModels().then((data: any) => {
      const arr = Array.isArray(data) ? data : Object.values(data || {})
      setModels(arr)
    }).catch(() => {})

    const saved = localStorage.getItem('temporalModelId')
    if (saved) setSelectedModel(saved)
    const savedFile = localStorage.getItem('currentFileId')
    if (savedFile) setFileId(savedFile)
  }, [])

  // ── track epoch ──────────────────────────────────────────────────────────────
  const handleTrack = async () => {
    if (!selectedModel || !fileId) return
    setTracking(true)
    setTrackError(null)
    setTrackResult(null)
    try {
      const result = await temporalAPI.trackEpoch(selectedModel, epoch, fileId, sampleSize)
      setTrackResult(result)
      localStorage.setItem('temporalModelId', selectedModel)
      await loadEvolution(selectedModel)
    } catch (err: any) {
      setTrackError(err.response?.data?.detail || err.message || 'Tracking failed')
    } finally {
      setTracking(false)
    }
  }

  // ── load evolution ───────────────────────────────────────────────────────────
  const loadEvolution = async (modelId: string) => {
    setLoadingEvolution(true)
    setEvolutionError(null)
    try {
      const [evolData, consData, critData] = await Promise.all([
        temporalAPI.getEvolution(modelId),
        temporalAPI.getConsistency(modelId),
        temporalAPI.getCriticalMoments(modelId),
      ])
      setEvolution(evolData)
      setConsistency(consData)
      setCriticalMoments(critData.critical_moments || [])
    } catch (err: any) {
      setEvolutionError(err.response?.data?.detail || 'Failed to load evolution data')
    } finally {
      setLoadingEvolution(false)
    }
  }

  const handleAnalyze = async () => {
    if (!selectedModel) return
    await loadEvolution(selectedModel)
  }

  // ── chart data ───────────────────────────────────────────────────────────────
  const evolutionTraces = (() => {
    if (!evolution?.feature_evolution) return []
    const features = Object.keys(evolution.feature_evolution)
    return features.slice(0, 8).map((feat, i) => {
      const series: any[] = evolution.feature_evolution[feat] || []
      return {
        x: series.map((p: any) => p.epoch),
        y: series.map((p: any) => p.importance),
        type: 'scatter',
        mode: 'lines+markers',
        name: feat,
        line: { color: COLORS[i % COLORS.length], width: 2.5 },
        marker: { size: 6 },
      }
    })
  })()

  const shapBarData = (() => {
    if (!trackResult?.feature_importance) return null
    const entries = Object.entries(trackResult.feature_importance as Record<string, number>)
    entries.sort((a, b) => b[1] - a[1])
    return {
      x: entries.map(([, v]) => v),
      y: entries.map(([k]) => k),
      type: 'bar',
      orientation: 'h',
      marker: { color: entries.map((_, i) => COLORS[i % COLORS.length]) },
    }
  })()

  const featureImportanceMax = trackResult?.feature_importance
    ? Math.max(...Object.values(trackResult.feature_importance as Record<string, number>))
    : 1

  return (
    <div className="container-custom py-8 space-y-8">

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div>
        <h1 className="text-3xl font-black text-black italic">Temporal Explainer</h1>
        <p className="text-gray-500 font-medium mt-1">
          Track SHAP value evolution across training epochs — understand how model decisions shift over time.
        </p>
      </div>

      {/* ── Track Epoch Panel ──────────────────────────────────────────────── */}
      <div className="card-custom p-6 shadow-sm border border-gray-200">
        <h2 className="text-lg font-bold text-gray-800 mb-5 flex items-center gap-2">
          <Play className="w-5 h-5 text-indigo-500" /> Track Epoch
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
          {/* Model */}
          <div className="lg:col-span-2">
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-widest mb-2">Model</label>
            <select
              className="input-custom w-full"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
            >
              <option value="">Select a trained model…</option>
              {models.map((m: any) => (
                <option key={m.model_id} value={m.model_id}>
                  {m.model_type ? `${m.model_type} — ` : ''}{m.model_id}
                </option>
              ))}
            </select>
          </div>

          {/* Epoch */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-widest mb-2">Epoch #</label>
            <input
              type="number"
              min={1}
              className="input-custom w-full"
              value={epoch}
              onChange={(e) => setEpoch(Number(e.target.value))}
            />
          </div>

          {/* Sample Size */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-widest mb-2">Sample Size</label>
            <input
              type="number"
              min={10}
              max={500}
              className="input-custom w-full"
              value={sampleSize}
              onChange={(e) => setSampleSize(Number(e.target.value))}
            />
          </div>
        </div>

        {/* Dataset picker */}
        <div className="mb-5">
          <DatasetSelector
            onSelect={(id) => setFileId(id)}
            currentFileId={fileId}
          />
        </div>

        {/* Buttons */}
        <div className="flex items-center gap-4 flex-wrap">
          <button
            onClick={handleTrack}
            disabled={!selectedModel || !fileId || tracking}
            className="btn-primary py-3 px-8 flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {tracking ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
            {tracking ? 'Tracking…' : 'Track Epoch'}
          </button>

          {selectedModel && (
            <button
              onClick={handleAnalyze}
              disabled={loadingEvolution}
              className="btn-secondary py-3 px-6 flex items-center gap-2 disabled:opacity-50"
            >
              {loadingEvolution ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
              Load Evolution
            </button>
          )}
        </div>

        {trackError && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-xl flex items-center gap-2 text-red-700 text-sm font-medium">
            <AlertCircle className="w-4 h-4 shrink-0" /> {trackError}
          </div>
        )}
      </div>

      {/* ── Track Result ───────────────────────────────────────────────────── */}
      {trackResult && !trackResult.error && (
        <div className="space-y-6 animate-in fade-in duration-500">
          <div className="flex items-center gap-3">
            <div className="h-px flex-1 bg-gray-200" />
            <span className="text-sm font-bold text-gray-500 uppercase tracking-widest">
              Epoch {trackResult.epoch} Results
            </span>
            <div className="h-px flex-1 bg-gray-200" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Feature Importance Bar Chart */}
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <BarChart2 className="w-5 h-5 text-indigo-500" />
                Feature Importance — Epoch {trackResult.epoch}
              </h3>
              {shapBarData && (
                <Plot
                  data={[shapBarData as any]}
                  layout={{
                    margin: { l: 130, r: 20, t: 10, b: 40 },
                    paper_bgcolor: 'transparent',
                    plot_bgcolor: 'transparent',
                    height: 300,
                    xaxis: { title: { text: 'Importance' }, tickfont: { size: 11 } },
                    yaxis: { tickfont: { size: 11 } },
                  }}
                  config={{ displayModeBar: false, responsive: true }}
                  className="w-full"
                />
              )}
            </div>

            {/* SHAP Values */}
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <Activity className="w-5 h-5 text-emerald-500" />
                Avg SHAP Values — Epoch {trackResult.epoch}
              </h3>
              <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {trackResult.shap_values && Object.entries(trackResult.shap_values as Record<string, number>)
                  .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
                  .map(([feat, val]) => (
                    <div key={feat} className="flex items-center gap-3">
                      <span className="text-xs font-semibold text-gray-600 w-32 truncate shrink-0">{feat}</span>
                      <div className="flex-1 flex items-center gap-1.5">
                        <div className="flex-1 flex justify-end">
                          {val < 0 && (
                            <div
                              className="h-2.5 rounded-l-full bg-red-400 transition-all duration-700"
                              style={{ width: `${Math.min(Math.abs(val) * 300, 100)}%` }}
                            />
                          )}
                        </div>
                        <div className="w-px h-4 bg-gray-300 shrink-0" />
                        <div className="flex-1">
                          {val >= 0 && (
                            <div
                              className="h-2.5 rounded-r-full bg-indigo-500 transition-all duration-700"
                              style={{ width: `${Math.min(val * 300, 100)}%` }}
                            />
                          )}
                        </div>
                      </div>
                      <span className={`text-xs font-bold w-14 text-right shrink-0 ${val >= 0 ? 'text-indigo-600' : 'text-red-500'}`}>
                        {val >= 0 ? '+' : ''}{val.toFixed(4)}
                      </span>
                    </div>
                  ))}
              </div>
            </div>

            {/* Top Features */}
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <Target className="w-5 h-5 text-amber-500" />
                Top 5 Features
              </h3>
              <div className="space-y-3">
                {(trackResult.top_features || []).map((feat: string, i: number) => (
                  <HBar
                    key={feat}
                    label={`${i + 1}. ${feat}`}
                    value={trackResult.feature_importance?.[feat] || 0}
                    max={featureImportanceMax}
                    color={COLORS[i]}
                  />
                ))}
              </div>
            </div>

            {/* Sample Predictions */}
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-purple-500" />
                Sample Predictions
              </h3>
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {(trackResult.sample_predictions || []).map((pred: any) => (
                  <div key={pred.index} className="bg-gray-50 rounded-xl border border-gray-100 overflow-hidden">
                    <button
                      className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-gray-100 transition-colors"
                      onClick={() => setExpandedPrediction(expandedPrediction === pred.index ? null : pred.index)}
                    >
                      <div className="flex items-center gap-3">
                        <span className="text-xs font-bold text-gray-400">#{pred.index + 1}</span>
                        <span className="text-sm font-semibold text-gray-700">
                          Base value: <span className="text-indigo-600">{pred.base_value?.toFixed(3)}</span>
                        </span>
                      </div>
                      {expandedPrediction === pred.index
                        ? <ChevronUp className="w-4 h-4 text-gray-400" />
                        : <ChevronDown className="w-4 h-4 text-gray-400" />}
                    </button>
                    {expandedPrediction === pred.index && (
                      <div className="px-4 pb-4 space-y-1.5">
                        {(pred.top_contributors || []).map((c: any, ci: number) => (
                          <div key={ci} className="flex items-center justify-between text-sm py-1.5 border-t border-gray-100">
                            <div className="flex items-center gap-2">
                              {c.impact === 'increases'
                                ? <ArrowUpRight className="w-4 h-4 text-emerald-500 shrink-0" />
                                : <ArrowDownRight className="w-4 h-4 text-red-400 shrink-0" />}
                              <span className="font-semibold text-gray-700">{c.feature}</span>
                            </div>
                            <div className="flex items-center gap-3">
                              <span className="text-xs text-gray-400 font-mono">
                                val={typeof c.value === 'number' ? c.value.toFixed(3) : c.value}
                              </span>
                              <span className={`text-xs font-bold ${c.impact === 'increases' ? 'text-emerald-600' : 'text-red-500'}`}>
                                {c.shap_value >= 0 ? '+' : ''}{c.shap_value.toFixed(4)}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {trackResult?.error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-red-700 font-medium flex items-center gap-2">
          <AlertCircle className="w-5 h-5 shrink-0" /> Epoch error: {trackResult.error}
        </div>
      )}

      {/* ── Evolution section ──────────────────────────────────────────────── */}
      {evolutionError && (
        <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-center gap-2 text-amber-700 font-medium">
          <Info className="w-5 h-5 shrink-0" /> {evolutionError}
        </div>
      )}

      {loadingEvolution && (
        <div className="flex items-center justify-center py-16">
          <div className="flex flex-col items-center gap-4 text-gray-400">
            <Loader2 className="w-10 h-10 animate-spin text-indigo-400" />
            <span className="font-semibold">Loading evolution data…</span>
          </div>
        </div>
      )}

      {evolution && !loadingEvolution && (
        <div className="space-y-6 animate-in fade-in duration-500">
          <div className="flex items-center gap-3">
            <div className="h-px flex-1 bg-gray-200" />
            <span className="text-sm font-bold text-gray-500 uppercase tracking-widest">Evolution Summary</span>
            <div className="h-px flex-1 bg-gray-200" />
          </div>

          {/* Stats row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="card-custom p-6 shadow-sm flex items-center gap-5">
              <ScoreRing score={consistency?.consistency_score ?? 1} />
              <div>
                <p className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-1">Consistency</p>
                <p className="text-base font-black text-gray-800 leading-tight">{consistency?.interpretation}</p>
                <p className="text-sm text-gray-500 mt-1">
                  {consistency?.total_epochs} epoch{consistency?.total_epochs !== 1 ? 's' : ''} tracked
                </p>
              </div>
            </div>

            <div className="card-custom p-6 shadow-sm">
              <p className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-3">Initial Dominant Feature</p>
              <p className="text-2xl font-black text-indigo-600 break-words">{evolution.initial_top_feature || '—'}</p>
              <p className="text-sm text-gray-400 mt-2">Model started by relying on this feature most</p>
            </div>

            <div className="card-custom p-6 shadow-sm">
              <p className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-3">Final Dominant Feature</p>
              <p className="text-2xl font-black text-emerald-600 break-words">{evolution.final_top_feature || '—'}</p>
              <p className="text-sm text-gray-400 mt-2">
                {evolution.initial_top_feature === evolution.final_top_feature
                  ? 'Consistent priority throughout training'
                  : 'Dominant feature shifted during training'}
              </p>
            </div>
          </div>

          {/* Feature Evolution Chart */}
          {evolutionTraces.length > 0 && (
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-indigo-500" />
                Feature Importance Evolution Across Epochs
              </h3>
              <Plot
                data={evolutionTraces as any}
                layout={{
                  height: 380,
                  margin: { l: 50, r: 20, t: 10, b: 50 },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: '#f9fafb',
                  legend: { orientation: 'h', y: -0.25 },
                  xaxis: { title: { text: 'Epoch' }, dtick: 1, tickfont: { size: 11 }, gridcolor: '#e5e7eb' },
                  yaxis: { title: { text: 'Importance' }, tickfont: { size: 11 }, gridcolor: '#e5e7eb' },
                }}
                config={{ displayModeBar: false, responsive: true }}
                className="w-full"
              />
            </div>
          )}

          {/* Critical Moments + Narrative */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-custom p-6 shadow-sm">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <AlertCircle className="w-5 h-5 text-red-500" />
                Critical Shift Moments
                <span className="ml-auto text-xs bg-red-100 text-red-600 font-bold px-2 py-0.5 rounded-full">
                  {criticalMoments.length}
                </span>
              </h3>
              {criticalMoments.length > 0 ? (
                <div className="space-y-4 max-h-80 overflow-y-auto pr-1">
                  {criticalMoments.map((moment: any, i: number) => (
                    <div key={i} className="p-4 bg-red-50 rounded-xl border-l-4 border-red-400">
                      <div className="flex items-center justify-between mb-2">
                        <span className="font-black text-gray-800 text-sm">Epoch {moment.epoch}</span>
                        <span className="text-xs bg-red-100 text-red-600 font-bold px-2 py-0.5 rounded-full">
                          {(moment.change_type || 'major shift').replace(/_/g, ' ')}
                        </span>
                      </div>
                      <p className="text-sm text-gray-600 mb-3">{moment.description}</p>
                      <div className="grid grid-cols-2 gap-2 text-xs">
                        <div>
                          <p className="text-gray-400 font-semibold mb-1">Previous Top</p>
                          <div className="flex flex-wrap gap-1">
                            {(moment.previous_top_features || []).map((f: string) => (
                              <span key={f} className="bg-gray-200 text-gray-600 px-1.5 py-0.5 rounded font-mono">{f}</span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <p className="text-gray-400 font-semibold mb-1">New Top</p>
                          <div className="flex flex-wrap gap-1">
                            {(moment.new_top_features || []).map((f: string) => (
                              <span key={f} className="bg-indigo-100 text-indigo-700 px-1.5 py-0.5 rounded font-mono">{f}</span>
                            ))}
                          </div>
                        </div>
                      </div>
                      <p className="text-xs text-gray-400 mt-2">
                        Feature overlap: {moment.overlap_count}/5 retained
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-12 text-gray-400">
                  <Clock className="w-10 h-10 mx-auto mb-3 opacity-40" />
                  <p className="font-bold italic">No critical shifts detected.</p>
                  <p className="text-sm mt-1">Model logic evolved consistently across epochs.</p>
                </div>
              )}
            </div>

            <div className="card-custom p-6 shadow-sm flex flex-col">
              <h3 className="text-base font-bold text-gray-800 mb-4 flex items-center gap-2">
                <BookOpen className="w-5 h-5 text-purple-500" />
                Evolution Narrative
              </h3>
              <div className="flex-1 bg-gray-50 rounded-xl p-4 border border-gray-100 mb-4">
                <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-line font-medium">
                  {evolution.narrative || 'No narrative available.'}
                </p>
              </div>
              {evolution.feature_evolution && (
                <>
                  <p className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-2">Features Tracked</p>
                  <div className="flex flex-wrap gap-2">
                    {Object.keys(evolution.feature_evolution).map((feat, i) => (
                      <span
                        key={feat}
                        className="text-xs font-semibold px-2.5 py-1 rounded-full"
                        style={{ backgroundColor: `${COLORS[i % COLORS.length]}22`, color: COLORS[i % COLORS.length] }}
                      >
                        {feat}
                      </span>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ── Empty state ────────────────────────────────────────────────────── */}
      {!evolution && !loadingEvolution && !trackResult && (
        <div className="card-custom p-20 text-center bg-gray-50/50 border-2 border-dashed border-gray-200">
          <History className="w-20 h-20 text-gray-300 mx-auto mb-6" />
          <h2 className="text-2xl font-black text-gray-700 mb-2">Track Model Evolution</h2>
          <p className="text-gray-500 max-w-md mx-auto font-medium">
            Select a model and dataset above, then click <strong>Track Epoch</strong> to record a SHAP snapshot.
            Use <strong>Load Evolution</strong> to replay previously tracked history.
          </p>
        </div>
      )}

      <button
        onClick={() => window.location.href = '/explain'}
        className="btn-primary w-full py-4 text-lg mt-4 mb-8"
      >
        Next: Explain Predictions →
      </button>
    </div>
  )
}
