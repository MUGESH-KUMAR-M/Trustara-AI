'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  Activity, AlertCircle, ArrowDownRight, ArrowRight, ArrowUpRight,
  BarChart3, BookOpen, ChevronDown, ChevronUp, Clock, History,
  RefreshCw, Sparkles, Target, TrendingUp, Zap,
} from 'lucide-react'
import { modelAPI, temporalAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
  LoadingState, PageHeader, ScoreRing, Select,
} from '@/components/ui'
import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import ChartDataTable from '@/components/ChartDataTable'
import { AXIS_TICK, CHART_GRID, TOOLTIP_STYLE, seriesColor } from '@/lib/charts'
import { cn, humanize } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { ConsistencyResult, CriticalMoment, EvolutionSummary, ModelSummary, TrackResult } from '@/lib/types'

function HBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
  const pct = max > 0 ? Math.min((value / max) * 100, 100) : 0
  return (
    <div className="flex items-center gap-3">
      <span className="w-36 shrink-0 text-[12.5px] font-medium text-gray-600 truncate text-right" title={label}>
        {label}
      </span>
      <div className="flex-1 h-2.5 rounded-full bg-gray-200 overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
      <span className="w-14 shrink-0 text-right text-[12px] font-bold text-gray-900 tabular">
        {value.toFixed(3)}
      </span>
    </div>
  )
}

export default function TemporalPage() {
  const router = useRouter()

  const [models, setModels] = useState<ModelSummary[]>([])
  const [selectedModel, setSelectedModel] = useState('')
  const [fileId, setFileId] = useState('')
  const [epoch, setEpoch] = useState(1)
  const [sampleSize, setSampleSize] = useState(100)

  const [tracking, setTracking] = useState(false)
  const [trackResult, setTrackResult] = useState<TrackResult | null>(null)
  const [trackError, setTrackError] = useState<string | null>(null)

  const [evolution, setEvolution] = useState<EvolutionSummary | null>(null)
  const [consistency, setConsistency] = useState<ConsistencyResult | null>(null)
  const [criticalMoments, setCriticalMoments] = useState<CriticalMoment[]>([])
  const [loadingEvolution, setLoadingEvolution] = useState(false)
  const [evolutionError, setEvolutionError] = useState<string | null>(null)

  const [expandedPrediction, setExpandedPrediction] = useState<number | null>(null)

  useEffect(() => {
    modelAPI.listModels()
      .then((data) => setModels(Array.isArray(data) ? data : Object.values(data || {})))
      .catch(() => setModels([]))

    const savedModel = localStorage.getItem('temporalModelId')
    if (savedModel) setSelectedModel(savedModel)
    const savedFile = localStorage.getItem('currentFileId')
    if (savedFile) setFileId(savedFile)
  }, [])

  const loadEvolution = useCallback(async (modelId: string) => {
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
    } catch (err) {
      setEvolutionError(
        errorMessage(err, 'No evolution history for this model yet. Track a data-fraction checkpoint, or retrain with temporal tracking enabled.'),
      )
    } finally {
      setLoadingEvolution(false)
    }
  }, [])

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
    } catch (err) {
      setTrackError(errorMessage(err, 'Tracking failed.'))
    } finally {
      setTracking(false)
    }
  }

  /** One row per checkpoint, one column per feature (top 8). */
  const evolution_ = useMemo(() => {
    if (!evolution?.feature_evolution) return { features: [] as string[], rows: [] as Record<string, number>[] }
    const features = Object.keys(evolution.feature_evolution).slice(0, 8)
    const byEpoch = new Map<number, Record<string, number>>()
    for (const feat of features) {
      for (const p of evolution.feature_evolution[feat] || []) {
        const row = byEpoch.get(p.epoch) ?? { epoch: p.epoch }
        row[feat] = p.importance
        byEpoch.set(p.epoch, row)
      }
    }
    return { features, rows: [...byEpoch.values()].sort((a, b) => a.epoch - b.epoch) }
  }, [evolution])

  /** Top 12 features by importance, largest first. */
  const shapBars = useMemo(() => {
    if (!trackResult?.feature_importance) return []
    return Object.entries(trackResult.feature_importance)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 12)
      .map(([feature, importance]) => ({ feature, importance }))
  }, [trackResult])

  const importanceMax = trackResult?.feature_importance
    ? Math.max(...Object.values(trackResult.feature_importance))
    : 1

  const shapRows = useMemo(() => {
    if (!trackResult?.shap_values) return []
    const entries = Object.entries(trackResult.shap_values as Record<string, number>)
    const max = Math.max(...entries.map(([, v]) => Math.abs(v)), 1e-9)
    return entries
      .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
      .map(([feat, val]) => ({ feat, val, pct: (Math.abs(val) / max) * 50 }))
  }, [trackResult])

  const hasAnything = evolution || trackResult

  return (
    <div>
      <PageHeader
        icon={Clock}
        eyebrow="Step 6"
        title="Temporal XAI"
        description="Track how SHAP attributions shift across checkpoints. A model whose reasoning changes late in training is a model worth questioning."
      />

      {/* M0-09: honest status of this feature (docs/00 §8.2) */}
      <div
        role="note"
        className="mb-5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm"
      >
        <strong>Experimental — not validated.</strong> In our own benchmark this
        explanation-drift signal did not outperform a simple PSI baseline and raised
        false alarms on stable models, so do not use it as evidence on its own. When
        tracking is enabled at training time, &ldquo;checkpoints&rdquo; are refits on
        20/40/60/80/100% of the data, not training epochs.
      </div>

      {/* ── Track a checkpoint ─────────────────────────────── */}
      <Card className="mb-5">
        <CardHeader
          icon={Zap}
          title="Record a checkpoint"
          subtitle="Captures SHAP over a sample and appends it to this model's history"
        />

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
          <Field label="Model" className="lg:col-span-2">
            <Select value={selectedModel} onChange={(e) => setSelectedModel(e.target.value)}>
              <option value="">Select a trained model…</option>
              {models.map((m) => (
                <option key={m.model_id} value={m.model_id}>
                  {m.model_type ? `${m.model_type} — ` : ''}{m.model_id}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Checkpoint number" hint="1 = earliest">
            <input
              type="number" min={1}
              className="input-custom"
              value={epoch}
              onChange={(e) => setEpoch(Math.max(1, Number(e.target.value)))}
            />
          </Field>

          <Field label="Sample size" hint="10–500 rows">
            <input
              type="number" min={10} max={500}
              className="input-custom"
              value={sampleSize}
              onChange={(e) => setSampleSize(Number(e.target.value))}
            />
          </Field>
        </div>

        <div className="mb-4">
          <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
        </div>

        <div className="flex flex-wrap gap-2.5">
          <Button icon={Zap} onClick={handleTrack} loading={tracking} disabled={!selectedModel || !fileId}>
            {tracking ? 'Recording…' : 'Record checkpoint'}
          </Button>
          {selectedModel && (
            <Button
              variant="secondary" icon={RefreshCw}
              onClick={() => loadEvolution(selectedModel)}
              loading={loadingEvolution}
            >
              Load history
            </Button>
          )}
        </div>

        {trackError && <Alert tone="error" className="mt-4">{trackError}</Alert>}
        {trackResult?.error && (
          <Alert tone="error" className="mt-4">Checkpoint error: {trackResult.error}</Alert>
        )}
      </Card>

      {/* ── Checkpoint result ──────────────────────────────── */}
      {trackResult && !trackResult.error && (
        <div className="space-y-5 mb-5 fade-in">
          <div className="grid lg:grid-cols-2 gap-5">
            <Card>
              <CardHeader
                icon={BarChart3}
                title={`Feature importance · checkpoint ${trackResult.epoch}`}
                subtitle="Top 12 by magnitude"
              />
              {shapBars.length > 0 && (
                <>
                  <div className="h-80 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={shapBars} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
                        <CartesianGrid stroke={CHART_GRID} horizontal={false} />
                        <XAxis type="number" tick={AXIS_TICK} stroke={CHART_GRID} />
                        <YAxis type="category" dataKey="feature" width={120} tick={AXIS_TICK} stroke={CHART_GRID} />
                        <Tooltip {...TOOLTIP_STYLE} formatter={(v) => Number(v).toFixed(4)} />
                        <Bar dataKey="importance" name="Importance" fill="#2f4370" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <ChartDataTable
                    caption={`Feature importance at checkpoint ${trackResult.epoch}`}
                    columns={['Feature', 'Importance']}
                    rows={shapBars.map((b) => [b.feature, b.importance])}
                  />
                </>
              )}
            </Card>

            <Card>
              <CardHeader
                icon={Activity}
                title="Average SHAP value"
                subtitle="Direction and magnitude per feature"
              />
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {shapRows.map(({ feat, val, pct }) => {
                  const up = val >= 0
                  return (
                    <div key={feat} className="flex items-center gap-3">
                      <span className="w-32 shrink-0 text-[12px] font-medium text-gray-600 truncate text-right" title={feat}>
                        {feat}
                      </span>
                      <div className="relative flex-1 h-5 rounded-md bg-gray-100 overflow-hidden">
                        <span className="absolute left-1/2 top-0 bottom-0 w-px bg-gray-300" />
                        <span
                          className={cn(
                            'absolute top-1 bottom-1 rounded-sm transition-all duration-700',
                            up ? 'bg-green-500 left-1/2' : 'bg-red-500 right-1/2',
                          )}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      <span className={cn(
                        'w-16 shrink-0 text-right text-[12px] font-bold tabular',
                        up ? 'text-green-600' : 'text-red-600',
                      )}>
                        {up ? '+' : ''}{val.toFixed(4)}
                      </span>
                    </div>
                  )
                })}
              </div>
            </Card>

            <Card>
              <CardHeader icon={Target} title="Top 5 features" subtitle="Where this checkpoint put its weight" />
              <div className="space-y-3">
                {(trackResult.top_features || []).map((feat: string, i: number) => (
                  <HBar
                    key={feat}
                    label={`${i + 1}. ${feat}`}
                    value={trackResult.feature_importance?.[feat] || 0}
                    max={importanceMax}
                    color={seriesColor(i)}
                  />
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader
                icon={Sparkles}
                title="Sample predictions"
                subtitle="Expand a row to see its per-feature contributions"
              />
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {(trackResult.sample_predictions || []).map((pred) => {
                  const open = expandedPrediction === pred.index
                  return (
                    <div
                      key={pred.index}
                      className="rounded-xl border border-gray-200 bg-gray-100/50 overflow-hidden"
                    >
                      <button
                        onClick={() => setExpandedPrediction(open ? null : pred.index)}
                        aria-expanded={open}
                        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left hover:bg-gray-100 transition-colors"
                      >
                        <span className="flex items-center gap-3 min-w-0">
                          <span className="text-[11px] font-bold text-gray-400 tabular">
                            #{pred.index + 1}
                          </span>
                          <span className="text-[13px] text-gray-600">
                            base value{' '}
                            <span className="font-semibold text-gray-900 tabular">
                              {pred.base_value?.toFixed(3)}
                            </span>
                          </span>
                        </span>
                        {open
                          ? <ChevronUp size={15} className="shrink-0 text-gray-400" />
                          : <ChevronDown size={15} className="shrink-0 text-gray-400" />}
                      </button>

                      {open && (
                        <div className="px-4 pb-3">
                          {(pred.top_contributors || []).map((c, ci) => {
                            const up = c.impact === 'increases'
                            return (
                              <div
                                key={ci}
                                className="flex items-center justify-between gap-3 py-2 border-t border-gray-200 text-[12.5px]"
                              >
                                <span className="flex items-center gap-2 min-w-0">
                                  {up
                                    ? <ArrowUpRight size={14} className="shrink-0 text-green-600" strokeWidth={2.5} />
                                    : <ArrowDownRight size={14} className="shrink-0 text-red-600" strokeWidth={2.5} />}
                                  <span className="font-semibold text-gray-700 truncate">{c.feature}</span>
                                </span>
                                <span className="flex items-center gap-3 shrink-0">
                                  <span className="text-[11.5px] text-gray-400 font-mono">
                                    {typeof c.value === 'number' ? c.value.toFixed(3) : c.value}
                                  </span>
                                  <span className={cn(
                                    'font-bold tabular',
                                    up ? 'text-green-600' : 'text-red-600',
                                  )}>
                                    {c.shap_value >= 0 ? '+' : ''}{c.shap_value.toFixed(4)}
                                  </span>
                                </span>
                              </div>
                            )
                          })}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </Card>
          </div>
        </div>
      )}

      {evolutionError && <Alert tone="warning" className="mb-5">{evolutionError}</Alert>}
      {loadingEvolution && <Card className="mb-5"><LoadingState label="Loading evolution history…" /></Card>}

      {/* ── Evolution ──────────────────────────────────────── */}
      {evolution && !loadingEvolution && (
        <div className="space-y-5 fade-in">
          <div className="grid md:grid-cols-3 gap-4">
            <Card className="flex items-center gap-5">
              <ScoreRing
                score={(consistency?.consistency_score ?? 1) * 100}
                size={112}
                strokeWidth={9}
              />
              <div className="min-w-0">
                <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gray-400">
                  Consistency
                </p>
                <p className="text-[15px] font-bold text-gray-900 leading-tight mt-1">
                  {consistency?.interpretation || '—'}
                </p>
                <p className="text-[12.5px] text-gray-500 mt-1">
                  {consistency?.total_epochs ?? 0} checkpoint
                  {consistency?.total_epochs === 1 ? '' : 's'} tracked
                </p>
              </div>
            </Card>

            <Card>
              <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gray-400">
                First dominant feature
              </p>
              <p className="text-xl font-extrabold text-gray-900 mt-2 break-words">
                {evolution.initial_top_feature || '—'}
              </p>
              <p className="text-[12.5px] text-gray-400 mt-2 leading-relaxed">
                What the model leaned on earliest in training.
              </p>
            </Card>

            <Card>
              <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gray-400">
                Final dominant feature
              </p>
              <p className="text-xl font-extrabold text-gray-900 mt-2 break-words">
                {evolution.final_top_feature || '—'}
              </p>
              <p className="text-[12.5px] text-gray-400 mt-2 leading-relaxed">
                {evolution.initial_top_feature === evolution.final_top_feature
                  ? 'Unchanged throughout — stable reasoning.'
                  : 'The model shifted priority during training.'}
              </p>
            </Card>
          </div>

          {evolution_.rows.length > 0 && (
            <Card>
              <CardHeader
                icon={TrendingUp}
                title="Importance across checkpoints"
                subtitle="Crossing lines mean the model reordered its reasoning between data-fraction checkpoints"
              />
              <div className="h-96 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={evolution_.rows} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                    <CartesianGrid stroke={CHART_GRID} />
                    <XAxis dataKey="epoch" tick={AXIS_TICK} stroke={CHART_GRID} allowDecimals={false}
                      label={{ value: 'Checkpoint', position: 'insideBottom', offset: -2, fill: '#69718a', fontSize: 11 }} />
                    <YAxis tick={AXIS_TICK} stroke={CHART_GRID} />
                    <Tooltip {...TOOLTIP_STYLE} formatter={(v) => Number(v).toFixed(4)} labelFormatter={(l) => `Checkpoint ${l}`} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    {evolution_.features.map((f, i) => (
                      <Line key={f} type="monotone" dataKey={f} stroke={seriesColor(i)} strokeWidth={2.5} dot={{ r: 3 }} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <ChartDataTable
                caption="Feature importance per data-fraction checkpoint"
                columns={['Checkpoint', ...evolution_.features]}
                rows={evolution_.rows.map((r) => [String(r.epoch), ...evolution_.features.map((f) => r[f] ?? 0)])}
              />
            </Card>
          )}

          <div className="grid lg:grid-cols-2 gap-5">
            <Card>
              <CardHeader
                icon={AlertCircle}
                title="Critical shifts"
                subtitle="Checkpoints where the top features changed substantially"
                action={
                  <Badge tone={criticalMoments.length > 0 ? 'error' : 'success'}>
                    {criticalMoments.length}
                  </Badge>
                }
              />
              {criticalMoments.length > 0 ? (
                <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
                  {criticalMoments.map((moment, i) => (
                    <div key={i} className="p-4 rounded-xl bg-red-50 border border-red-200">
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="text-[13px] font-bold text-gray-900">
                          Checkpoint {moment.epoch}
                        </span>
                        <Badge tone="error">
                          {humanize(moment.change_type || 'major shift')}
                        </Badge>
                      </div>
                      <p className="text-[13px] text-gray-600 leading-snug mb-3 text-pretty">
                        {moment.description}
                      </p>
                      <div className="grid grid-cols-2 gap-3">
                        {([
                          ['Previously top', moment.previous_top_features],
                          ['Now top', moment.new_top_features],
                        ] as const).map(([label, feats]) => (
                          <div key={label}>
                            <p className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-gray-400 mb-1.5">
                              {label}
                            </p>
                            <div className="flex flex-wrap gap-1">
                              {feats.map((f) => (
                                <span
                                  key={f}
                                  className="px-1.5 py-0.5 rounded bg-white border border-red-200 font-mono text-[10.5px] text-gray-600"
                                >
                                  {f}
                                </span>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                      <p className="text-[11.5px] text-gray-400 mt-2.5">
                        {moment.new_top_features.filter((f) => moment.previous_top_features.includes(f)).length}
                        /{moment.previous_top_features.length} top features retained
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={Clock}
                  title="No critical shifts"
                  description="The model's reasoning stayed consistent across every tracked checkpoint."
                />
              )}
            </Card>

            <Card className="flex flex-col">
              <CardHeader icon={BookOpen} title="Narrative" subtitle="Generated from the tracked history" />
              <div className="flex-1 p-4 rounded-xl bg-gray-100/60 border border-gray-200 mb-4">
                <p className="text-[13.5px] text-gray-700 leading-relaxed whitespace-pre-line text-pretty">
                  {evolution.narrative || 'No narrative available.'}
                </p>
              </div>
              {evolution.feature_evolution && (
                <>
                  <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gray-400 mb-2">
                    Features tracked
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.keys(evolution.feature_evolution).map((feat, i) => (
                      <span
                        key={feat}
                        className="px-2.5 py-1 rounded-full text-[11.5px] font-semibold border"
                        style={{
                          color: seriesColor(i),
                          borderColor: `${seriesColor(i)}55`,
                          backgroundColor: `${seriesColor(i)}14`,
                        }}
                      >
                        {feat}
                      </span>
                    ))}
                  </div>
                </>
              )}
            </Card>
          </div>
        </div>
      )}

      {!hasAnything && !loadingEvolution && (
        <Card>
          <EmptyState
            icon={History}
            title="No checkpoints tracked yet"
            description="Pick a model and dataset above, then record a checkpoint. If you trained with temporal tracking enabled, use Load history instead."
          />
        </Card>
      )}

      <Button
        className="mt-6"
        size="lg"
        fullWidth
        variant="secondary"
        iconRight={ArrowRight}
        onClick={() => router.push('/fairness')}
      >
        Next: fairness analysis
      </Button>
    </div>
  )
}
