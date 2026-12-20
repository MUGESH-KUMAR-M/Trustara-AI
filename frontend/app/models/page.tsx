'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  ArrowRight, BarChart3, Brain, CheckCircle2, ChevronRight, Cpu,
  Download, Info, Play, RefreshCw, Target, TrendingUp, Zap,
} from 'lucide-react'
import { dataAPI, modelAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
  LoadingState, PageHeader, Select, Slider, Stat, Tabs,
} from '@/components/ui'
import { cn, relativeTime, saveBlob } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { ModelSummary, PredictionResult, TrainResult } from '@/lib/types'
import type { Scalar } from '@/lib/types'

const MODEL_OPTIONS = [
  { value: 'random_forest', label: 'Random Forest' },
  { value: 'decision_tree', label: 'Decision Tree' },
  { value: 'logistic_regression', label: 'Logistic Regression' },
  { value: 'linear_regression', label: 'Linear Regression' },
  { value: 'xgboost', label: 'XGBoost' },
  { value: 'lightgbm', label: 'LightGBM' },
  { value: 'performance', label: 'Auto — best performance' },
  { value: 'interpretable', label: 'Auto — most interpretable' },
]

/** Model summaries occasionally carry box-drawing characters that break layout. */
function cleanText(text: string): string {
  return text.replace(/[^\x20-\x7E\n]/g, '').trim()
}

function headlineMetric(p: Record<string, number> = {}): string {
  if (p.accuracy != null) return `${(p.accuracy * 100).toFixed(1)}% accuracy`
  if (p.r2 != null) return `R² ${p.r2.toFixed(3)}`
  if (p.f1 != null) return `F1 ${p.f1.toFixed(3)}`
  return ''
}

function ImportanceBar({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = max > 0 ? (value / max) * 100 : 0
  return (
    <div className="flex items-center gap-3">
      <span className="w-36 shrink-0 text-[12.5px] font-medium text-gray-600 truncate text-right" title={label}>
        {label}
      </span>
      <div className="flex-1 h-2 rounded-full bg-gray-200 overflow-hidden">
        <div
          className="h-full rounded-full bg-brand-500 transition-all duration-700"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="w-14 shrink-0 text-right text-[12px] font-bold text-gray-900 tabular">
        {(value * 100).toFixed(1)}%
      </span>
    </div>
  )
}

export default function ModelsPage() {
  const router = useRouter()

  const [models, setModels] = useState<ModelSummary[]>([])
  const [loadingModels, setLoadingModels] = useState(true)

  const [fileId, setFileId] = useState<string>(
    () => (typeof window !== 'undefined' ? localStorage.getItem('currentFileId') : null) || '',
  )
  const [columns, setColumns] = useState<string[]>([])
  const [targetCol, setTargetCol] = useState('')
  const [featureCols, setFeatureCols] = useState<string[]>([])
  const [modelPreference, setModelPreference] = useState('random_forest')
  const [testSize, setTestSize] = useState(0.2)
  const [enableTemporal, setEnableTemporal] = useState(false)
  const [training, setTraining] = useState(false)
  const [trainResult, setTrainResult] = useState<TrainResult | null>(null)
  const [trainError, setTrainError] = useState<string | null>(null)

  const [selectedModelId, setSelectedModelId] = useState<string | null>(null)
  const [modelInfo, setModelInfo] = useState<ModelSummary | null>(null)
  const [loadingInfo, setLoadingInfo] = useState(false)

  const [featureInputs, setFeatureInputs] = useState<Record<string, string>>({})
  const [predicting, setPredicting] = useState(false)
  const [prediction, setPrediction] = useState<PredictionResult | null>(null)
  const [predError, setPredError] = useState<string | null>(null)

  const [tab, setTab] = useState<'train' | 'predict'>('train')
  const [exporting, setExporting] = useState<string | null>(null)
  const [exportError, setExportError] = useState<string | null>(null)
  const lastFetchedFileId = useRef('')

  /** Downloads the model as a runnable bundle, not just a raw pickle. */
  const handleExport = async (modelId: string, modelType?: string) => {
    setExporting(modelId)
    setExportError(null)
    try {
      const blob = await modelAPI.exportModel(modelId)
      const label = (modelType || 'model').toLowerCase().replace(/\s+/g, '_')
      saveBlob(blob, `trustara_${label}_${modelId}.zip`)
    } catch (err) {
      setExportError(errorMessage(err, 'Could not export that model.'))
    } finally {
      setExporting(null)
    }
  }

  /** Switch the prediction panel to another model, clearing the old one. */
  const selectModel = (id: string) => {
    if (id !== selectedModelId) {
      setModelInfo(null)
      setPrediction(null)
      setPredError(null)
      setLoadingInfo(Boolean(id))
    }
    setSelectedModelId(id)
  }

  const loadModels = useCallback(async () => {
    setLoadingModels(true)
    try {
      setModels((await modelAPI.listModels()) ?? [])
    } catch {
      setModels([])
    } finally {
      setLoadingModels(false)
    }
  }, [])

  useEffect(() => {
    modelAPI.listModels()                 // `loadingModels` starts true
      .then((list) => setModels(list ?? []))
      .catch(() => setModels([]))
      .finally(() => setLoadingModels(false))
  }, [])

  useEffect(() => {
    if (!fileId || fileId === lastFetchedFileId.current) return
    lastFetchedFileId.current = fileId
    dataAPI.getColumns(fileId)
      .then((d) => {
        setColumns((d.columns || []).map((c) => c.name))
        setTargetCol('')
        setFeatureCols([])
      })
      .catch(() => setColumns([]))
  }, [fileId])

  useEffect(() => {
    if (!selectedModelId) return
    modelAPI.getModelInfo(selectedModelId)
      .then((info) => {
        setModelInfo(info)
        setFeatureInputs(
          Object.fromEntries((info.feature_columns ?? []).map((f: string) => [f, ''])),
        )
      })
      .catch(() => setPredError('Could not load that model.'))
      .finally(() => setLoadingInfo(false))
  }, [selectedModelId])

  const availableCols = useMemo(
    () => columns.filter((c) => c !== targetCol),
    [columns, targetCol],
  )

  const toggleFeature = (col: string) =>
    setFeatureCols((prev) => (prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]))

  const handleSelectAll = () =>
    setFeatureCols(featureCols.length === availableCols.length ? [] : availableCols)

  const handleTrain = async (e: React.FormEvent) => {
    e.preventDefault()
    setTraining(true)
    setTrainError(null)
    setTrainResult(null)
    try {
      const res = await modelAPI.train({
        file_id: fileId,
        target_column: targetCol,
        feature_columns: featureCols.length > 0 ? featureCols : undefined,
        test_size: testSize,
        model_preference: modelPreference,
        enable_temporal: enableTemporal,
      })
      setTrainResult(res)
      localStorage.setItem('currentModelId', res.model_id)
      void loadModels()
    } catch (err) {
      setTrainError(errorMessage(err, 'Training failed.'))
    } finally {
      setTraining(false)
    }
  }

  const handlePredict = async () => {
    if (!selectedModelId) return
    setPredicting(true)
    setPredError(null)
    setPrediction(null)
    try {
      const parsed: Record<string, Scalar> = {}
      for (const [k, v] of Object.entries(featureInputs)) {
        if (v === '' || v == null) continue          // unfilled inputs are omitted
        parsed[k] = Number.isNaN(Number(v)) ? v : Number(v)
      }
      setPrediction(await modelAPI.predict(selectedModelId, parsed))
    } catch (err) {
      setPredError(errorMessage(err, 'Prediction failed.'))
    } finally {
      setPredicting(false)
    }
  }

  const importanceRows = useMemo(() => {
    const raw = trainResult?.feature_importance
    if (!raw) return []
    const entries = Object.entries(raw) as [string, number][]
    const max = Math.max(...entries.map(([, v]) => v), 1e-9)
    return entries.sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ k, v, max }))
  }, [trainResult])

  const contributionRows = useMemo(() => {
    const raw = prediction?.feature_contributions
    if (!raw) return []
    const entries = Object.entries(raw)
    const max = Math.max(...entries.map(([, fc]) => fc.importance), 1e-9)
    return entries
      .sort(([, a], [, b]) => b.importance - a.importance)
      .slice(0, 8)
      .map(([k, fc]) => ({ k, v: fc.importance, max }))
  }, [prediction])

  return (
    <div>
      <PageHeader
        icon={Brain}
        eyebrow="Step 4"
        title="Build model"
        description="AutoML picks and trains the model, then attaches SHAP explanations automatically. No model leaves here as a black box."
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={loadModels} loading={loadingModels}>
            Refresh
          </Button>
        }
      />

      <div className="grid lg:grid-cols-4 gap-5 items-start">
        {/* ── Model list ───────────────────────────────────── */}
        <div className="lg:col-span-1">
          <Card padded={false}>
            <div className="px-5 pt-5 pb-3">
              <CardHeader
                className="mb-0"
                icon={Cpu}
                title="Your models"
                subtitle={loadingModels ? 'Loading…' : `${models.length} trained`}
              />
            </div>

            {loadingModels ? (
              <LoadingState label="" className="py-10" />
            ) : models.length === 0 ? (
              <div className="px-5 pb-6">
                <p className="text-[13px] text-gray-400 text-center py-6">
                  No models yet. Train one on the right.
                </p>
              </div>
            ) : (
              <ul className="max-h-[32rem] overflow-y-auto divide-y divide-gray-100 border-t border-gray-200">
                {models.map((m) => {
                  const active = selectedModelId === m.model_id
                  return (
                    <li key={m.model_id} className="group/row relative">
                      <button
                        onClick={() => { selectModel(m.model_id); setTab('predict') }}
                        className={cn(
                          'w-full text-left pl-5 pr-11 py-3.5 transition-colors',
                          active ? 'bg-brand-50' : 'hover:bg-gray-100/60',
                        )}
                      >
                        <span className="flex items-center justify-between gap-2 mb-1.5">
                          <span className={cn(
                            'text-[13px] font-bold truncate',
                            active ? 'text-brand-700' : 'text-gray-900',
                          )}>
                            {m.model_type}
                          </span>
                          <Badge tone={m.problem_type === 'classification' ? 'info' : 'warning'}>
                            {m.problem_type === 'classification' ? 'Class' : 'Regr'}
                          </Badge>
                        </span>
                        <span className="block font-mono text-[11px] text-gray-400">{m.model_id}</span>
                        <span className="flex items-center justify-between gap-2 mt-1">
                          <span className="text-[11.5px] font-semibold text-gray-600">
                            {headlineMetric(m.performance)}
                          </span>
                          <span className="text-[11px] text-gray-400">{relativeTime(m.created_at)}</span>
                        </span>
                      </button>

                      <span
                        role="button"
                        tabIndex={0}
                        aria-label={`Export ${m.model_type}`}
                        title="Export this model"
                        onClick={(e) => { e.stopPropagation(); void handleExport(m.model_id, m.model_type) }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            void handleExport(m.model_id, m.model_type)
                          }
                        }}
                        className="absolute right-3 top-3 w-7 h-7 flex items-center justify-center rounded-lg text-gray-400 opacity-0 group-hover/row:opacity-100 focus-visible:opacity-100 hover:text-brand-600 hover:bg-brand-50 transition-all cursor-pointer"
                      >
                        {exporting === m.model_id
                          ? <span className="loading-spinner w-3.5 h-3.5" />
                          : <Download size={14} strokeWidth={2.3} />}
                      </span>
                    </li>
                  )
                })}
              </ul>
            )}
          </Card>
        </div>

        {/* ── Right panel ──────────────────────────────────── */}
        <div className="lg:col-span-3 space-y-5">
          <Tabs
            value={tab}
            onChange={setTab}
            tabs={[
              { id: 'train', label: 'Train', icon: Zap },
              { id: 'predict', label: 'Predict & explain', icon: Brain, count: models.length || undefined },
            ]}
          />

          {/* ── Train ────────────────────────────────────── */}
          {tab === 'train' && (
            <div className="space-y-5 fade-in">
              <Card>
                <CardHeader
                  icon={Zap}
                  title="AutoML training"
                  subtitle="Pick a target; everything else has a sensible default"
                />

                <div className="mb-5">
                  <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
                </div>

                {!fileId ? (
                  <EmptyState
                    icon={Brain}
                    title="No dataset selected"
                    description="Choose or upload a dataset to configure training."
                    action={<Button icon={ArrowRight} onClick={() => router.push('/upload')}>Go to upload</Button>}
                  />
                ) : (
                  <form onSubmit={handleTrain} className="space-y-5">
                    {columns.length > 0 && (
                      <>
                        <Field label="Target column" hint="What the model should predict" required>
                          <Select
                            value={targetCol}
                            onChange={(e) => { setTargetCol(e.target.value); setFeatureCols([]) }}
                            required
                          >
                            <option value="">Select a target…</option>
                            {columns.map((c) => <option key={c} value={c}>{c}</option>)}
                          </Select>
                        </Field>

                        {targetCol && (
                          <div>
                            <div className="flex items-center justify-between mb-1.5">
                              <span className="label-custom mb-0">
                                Feature columns
                                <span className="ml-1.5 font-normal normal-case tracking-normal text-gray-400">
                                  {featureCols.length > 0
                                    ? `${featureCols.length} selected`
                                    : 'all except the target'}
                                </span>
                              </span>
                              <button
                                type="button"
                                onClick={handleSelectAll}
                                className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700 transition-colors"
                              >
                                {featureCols.length === availableCols.length ? 'Clear all' : 'Select all'}
                              </button>
                            </div>
                            <div className="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto p-3 rounded-xl bg-gray-100/60 border border-gray-200">
                              {availableCols.map((col) => {
                                const on = featureCols.includes(col)
                                return (
                                  <button
                                    type="button"
                                    key={col}
                                    onClick={() => toggleFeature(col)}
                                    className={cn(
                                      'px-2.5 py-1 rounded-full text-[12px] font-semibold border transition-all duration-150',
                                      on
                                        ? 'bg-brand-500 text-white border-brand-600'
                                        : 'bg-white text-gray-600 border-gray-200 hover:border-brand-300 hover:text-brand-700',
                                    )}
                                  >
                                    {col}
                                  </button>
                                )
                              })}
                            </div>
                          </div>
                        )}
                      </>
                    )}

                    <div className="grid md:grid-cols-3 gap-5">
                      <Field label="Algorithm">
                        <Select value={modelPreference} onChange={(e) => setModelPreference(e.target.value)}>
                          {MODEL_OPTIONS.map((o) => (
                            <option key={o.value} value={o.value}>{o.label}</option>
                          ))}
                        </Select>
                      </Field>

                      <Slider
                        label="Test split"
                        value={testSize}
                        onChange={setTestSize}
                        min={0.1}
                        max={0.4}
                        step={0.05}
                        format={(v) => `${(v * 100).toFixed(0)}%`}
                        ticks={['10%', '25%', '40%']}
                      />

                      <div className="flex items-end pb-1">
                        <button
                          type="button"
                          role="switch"
                          aria-checked={enableTemporal}
                          onClick={() => setEnableTemporal((v) => !v)}
                          className="flex items-center gap-3 group"
                        >
                          <span className={cn(
                            'relative w-10 h-6 rounded-full transition-colors duration-200 shrink-0',
                            enableTemporal ? 'bg-brand-500' : 'bg-gray-300',
                          )}>
                            <span className={cn(
                              'absolute top-1 left-1 w-4 h-4 bg-white rounded-full shadow-sm transition-transform duration-200',
                              enableTemporal && 'translate-x-4',
                            )} />
                          </span>
                          <span className="text-left">
                            <span className="block text-[13px] font-semibold text-gray-800">
                              Temporal tracking
                            </span>
                            <span className="block text-[11.5px] text-gray-400">
                              SHAP at 5 checkpoints
                            </span>
                          </span>
                        </button>
                      </div>
                    </div>

                    {trainError && <Alert tone="error">{trainError}</Alert>}

                    <Button
                      type="submit"
                      size="lg"
                      fullWidth
                      icon={Play}
                      loading={training}
                      disabled={!fileId || !targetCol}
                    >
                      {training ? 'Training — this can take a minute…' : 'Start training'}
                    </Button>
                  </form>
                )}
              </Card>

              {trainResult && (
                <Card className="scale-in">
                  <CardHeader
                    icon={CheckCircle2}
                    title="Training complete"
                    subtitle={`${trainResult.model_type} · ${trainResult.problem_type}`}
                    action={<Badge tone="success">{trainResult.model_id}</Badge>}
                  />

                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
                    {trainResult.performance?.accuracy != null && (
                      <Stat label="Accuracy" value={`${(trainResult.performance.accuracy * 100).toFixed(1)}`} unit="%" tone="success" />
                    )}
                    {trainResult.performance?.f1 != null && (
                      <Stat label="F1 score" value={trainResult.performance.f1.toFixed(3)} tone="brand" />
                    )}
                    {trainResult.performance?.r2 != null && (
                      <Stat label="R²" value={trainResult.performance.r2.toFixed(4)} tone="brand" />
                    )}
                    {trainResult.performance?.cv_mean != null && (
                      <Stat
                        label="CV mean" value={`${(trainResult.performance.cv_mean * 100).toFixed(1)}`} unit="%"
                        tone="neutral"
                        hint={trainResult.performance?.cv_std != null
                          ? `± ${(trainResult.performance.cv_std * 100).toFixed(1)}%`
                          : undefined}
                      />
                    )}
                    {trainResult.performance?.rmse != null && (
                      <Stat label="RMSE" value={trainResult.performance.rmse.toFixed(4)} tone="warning" />
                    )}
                    {trainResult.performance?.mae != null && (
                      <Stat label="MAE" value={trainResult.performance.mae.toFixed(4)} tone="warning" />
                    )}
                  </div>

                  {importanceRows.length > 0 && (
                    <div className="mb-6">
                      <h4 className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                        <BarChart3 size={12} strokeWidth={2.4} /> Feature importance
                      </h4>
                      <div className="space-y-2">
                        {importanceRows.map(({ k, v, max }) => (
                          <ImportanceBar key={k} label={k} value={v} max={max} />
                        ))}
                      </div>
                    </div>
                  )}

                  {trainResult.summary && (
                    <details className="group mb-5">
                      <summary className="flex items-center gap-1.5 cursor-pointer text-[13px] font-semibold text-gray-500 hover:text-gray-900 transition-colors list-none">
                        <ChevronRight size={14} className="group-open:rotate-90 transition-transform" strokeWidth={2.4} />
                        <Info size={13} strokeWidth={2.2} />
                        Full model summary
                      </summary>
                      <pre className="mt-3 p-4 rounded-xl bg-gray-100/60 border border-gray-200 font-mono text-[11.5px] leading-relaxed whitespace-pre-wrap overflow-x-auto text-gray-600">
                        {cleanText(trainResult.summary)}
                      </pre>
                    </details>
                  )}

                  <div className="flex flex-col sm:flex-row gap-2.5">
                    <Button
                      className="flex-1"
                      iconRight={ArrowRight}
                      onClick={() => { selectModel(trainResult.model_id); setTab('predict') }}
                    >
                      Predict with this model
                    </Button>
                    <Button
                      variant="secondary"
                      icon={Download}
                      loading={exporting === trainResult.model_id}
                      onClick={() => handleExport(trainResult.model_id, trainResult.model_type)}
                    >
                      Export model
                    </Button>
                  </div>

                  {exportError && <Alert tone="error" className="mt-3">{exportError}</Alert>}
                </Card>
              )}
            </div>
          )}

          {/* ── Predict ──────────────────────────────────── */}
          {tab === 'predict' && (
            <div className="space-y-5 fade-in">
              {!selectedModelId ? (
                <Card>
                  <EmptyState
                    icon={Brain}
                    title="No model selected"
                    description="Pick a model from the list, or train a new one."
                    action={<Button icon={Zap} onClick={() => setTab('train')}>Go to training</Button>}
                  />
                </Card>
              ) : loadingInfo ? (
                <Card><LoadingState label="Loading model…" /></Card>
              ) : (
                <>
                  {modelInfo && (
                    <Card static className="p-4">
                      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
                        {[
                          ['Model', modelInfo.model_type],
                          ['Task', modelInfo.problem_type],
                          ['Target', modelInfo.target_column || '—'],
                          ['Features', modelInfo.feature_columns?.length ?? '—'],
                        ].map(([label, value]) => (
                          <span key={String(label)}>
                            <span className="block text-[10.5px] font-bold uppercase tracking-[0.1em] text-gray-400">
                              {label}
                            </span>
                            <span className="block text-[13.5px] font-semibold text-gray-900 mt-0.5">
                              {String(value)}
                            </span>
                          </span>
                        ))}
                        <span className="ml-auto flex items-center gap-2.5">
                          {modelInfo.performance && (
                            <Badge tone="success">
                              {headlineMetric(modelInfo.performance)}
                            </Badge>
                          )}
                          <Button
                            variant="secondary"
                            size="sm"
                            icon={Download}
                            loading={exporting === selectedModelId}
                            onClick={() => handleExport(selectedModelId!, modelInfo.model_type)}
                          >
                            Export
                          </Button>
                        </span>
                      </div>
                    </Card>
                  )}

                  {exportError && <Alert tone="error">{exportError}</Alert>}

                  <div className="grid lg:grid-cols-2 gap-5 items-start">
                    <Card>
                      <CardHeader icon={Target} title="Input features" subtitle="Leave a field blank to omit it" />
                      {Object.keys(featureInputs).length === 0 ? (
                        <p className="text-[13px] text-gray-400">No feature columns recorded for this model.</p>
                      ) : (
                        <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                          {Object.keys(featureInputs).map((feat) => (
                            <Field key={feat} label={feat}>
                              <input
                                className="input-custom"
                                placeholder={`value for ${feat}`}
                                value={featureInputs[feat]}
                                onChange={(e) =>
                                  setFeatureInputs((prev) => ({ ...prev, [feat]: e.target.value }))
                                }
                              />
                            </Field>
                          ))}
                        </div>
                      )}

                      {predError && <Alert tone="error" className="mt-4">{predError}</Alert>}

                      <Button
                        className="mt-4"
                        fullWidth
                        icon={Zap}
                        onClick={handlePredict}
                        loading={predicting}
                        disabled={Object.keys(featureInputs).length === 0}
                      >
                        Predict and explain
                      </Button>
                    </Card>

                    <Card>
                      <CardHeader icon={TrendingUp} title="Result" />
                      {!prediction ? (
                        <EmptyState
                          icon={Play}
                          title="No prediction yet"
                          description="Fill in the features and run a prediction."
                        />
                      ) : (
                        <div className="space-y-5">
                          <div className="p-5 rounded-xl bg-brand-50 border border-brand-200 text-center">
                            <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-brand-600">
                              Prediction
                            </p>
                            <p className="mt-2 text-[32px] font-extrabold text-gray-900 leading-none tabular">
                              {Array.isArray(prediction.prediction)
                                ? String(prediction.prediction[0])
                                : String(prediction.prediction)}
                            </p>
                            {prediction.confidence != null && (
                              <p className="mt-2 text-[12.5px] text-gray-500">
                                {(Array.isArray(prediction.confidence)
                                  ? prediction.confidence[0] * 100
                                  : prediction.confidence * 100
                                ).toFixed(1)}% confidence
                              </p>
                            )}
                          </div>

                          {prediction.natural_language && (
                            <p className="p-4 rounded-xl bg-gray-100/60 border border-gray-200 text-[13px] text-gray-600 leading-relaxed whitespace-pre-line text-pretty">
                              {cleanText(prediction.natural_language)}
                            </p>
                          )}

                          {contributionRows.length > 0 && (
                            <div>
                              <h4 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-2.5">
                                Feature contributions
                              </h4>
                              <div className="space-y-2">
                                {contributionRows.map(({ k, v, max }) => (
                                  <ImportanceBar key={k} label={k} value={v} max={max} />
                                ))}
                              </div>
                            </div>
                          )}

                          {prediction.shap_values && Object.keys(prediction.shap_values).length > 0 && (
                            <details className="group">
                              <summary className="flex items-center gap-1.5 cursor-pointer text-[12.5px] font-semibold text-gray-500 hover:text-gray-900 transition-colors list-none">
                                <ChevronRight size={13} className="group-open:rotate-90 transition-transform" strokeWidth={2.4} />
                                Raw SHAP values
                              </summary>
                              <div className="mt-2 space-y-1">
                                {(Object.entries(prediction.shap_values) as [string, number][])
                                  .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
                                  .map(([feat, val]) => (
                                    <div
                                      key={feat}
                                      className="flex justify-between gap-3 px-2.5 py-1.5 rounded-md bg-gray-100/60 text-[11.5px]"
                                    >
                                      <span className="font-mono text-gray-500 truncate">{feat}</span>
                                      <span className={cn(
                                        'font-bold tabular shrink-0',
                                        val >= 0 ? 'text-green-600' : 'text-red-600',
                                      )}>
                                        {val >= 0 ? '+' : ''}{Number(val).toFixed(4)}
                                      </span>
                                    </div>
                                  ))}
                              </div>
                            </details>
                          )}
                        </div>
                      )}
                    </Card>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      <Button
        className="mt-6"
        size="lg"
        fullWidth
        variant="secondary"
        iconRight={ArrowRight}
        onClick={() => router.push('/explain')}
      >
        Next: explain a prediction
      </Button>
    </div>
  )
}
