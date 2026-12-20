'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  ArrowRight, Brain, Database, Info, MessageSquare,
  Play, Target, TrendingDown, TrendingUp,
} from 'lucide-react'
import { dataAPI, modelAPI } from '@/lib/api'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
  LoadingState, PageHeader, Select,
} from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { DatasetSummary, ModelSummary, PredictionResult } from '@/lib/types'
import type { Scalar } from '@/lib/types'

type Column = { name: string; dtype: string }

const isNumeric = (dtype: string) => /int|float|number/i.test(dtype)

export default function ExplainPage() {
  const router = useRouter()

  // Committed configuration
  const [modelId, setModelId] = useState<string | null>(null)
  const [activeFileId, setActiveFileId] = useState<string | null>(null)
  const [targetColumn, setTargetColumn] = useState('')
  const [modelType, setModelType] = useState('')

  // Pending selections
  const [selectedModelId, setSelectedModelId] = useState('')
  const [selectedFileId, setSelectedFileId] = useState('')

  const [columns, setColumns] = useState<Column[]>([])
  const [features, setFeatures] = useState<Record<string, Scalar>>({})
  const [predicting, setPredicting] = useState(false)
  const [prediction, setPrediction] = useState<PredictionResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [configLoading, setConfigLoading] = useState(false)
  const [loadingData, setLoadingData] = useState(true)

  const [models, setModels] = useState<ModelSummary[]>([])
  const [datasets, setDatasets] = useState<DatasetSummary[]>([])

  useEffect(() => {
    ;(async () => {
      setLoadingData(true)
      try {
        const [modelsData, datasetsData] = await Promise.all([
          modelAPI.listModels(),
          dataAPI.listDatasets('all'),
        ])
        const mArr = modelsData || []
        const dArr = datasetsData || []
        setModels(mArr)
        setDatasets(dArr)

        const storedModelId = localStorage.getItem('currentModelId') || ''
        const storedFileId = localStorage.getItem('currentFileId') || ''

        setSelectedModelId(
          mArr.some((m) => m.model_id === storedModelId) ? storedModelId : mArr[0]?.model_id || '',
        )
        setSelectedFileId(
          dArr.some((d) => d.file_id === storedFileId) ? storedFileId : dArr[0]?.file_id || '',
        )
      } catch {
        setError('Could not load your models or datasets.')
      } finally {
        setLoadingData(false)
      }
    })()
  }, [])

  const handleStartExplaining = async () => {
    if (!selectedModelId || !selectedFileId) {
      setError('Choose both a model and a dataset.')
      return
    }
    setError(null)
    setConfigLoading(true)
    try {
      const [modelInfo, colResponse] = await Promise.all([
        modelAPI.getModelInfo(selectedModelId),
        dataAPI.getColumns(selectedFileId),
      ])

      const allCols: Column[] = colResponse.columns || []
      const target: string = modelInfo?.target_column || ''
      const featureCols: string[] = modelInfo?.feature_columns || []

      setTargetColumn(target)
      setModelType(
        modelInfo?.model_type ||
          models.find((m) => m.model_id === selectedModelId)?.model_type ||
          '',
      )

      // Restrict inputs to the columns the model was actually trained on
      const filtered: Column[] = featureCols.length > 0
        ? featureCols.map((name) => allCols.find((c) => c.name === name) || { name, dtype: 'object' })
        : allCols.filter((c) => c.name !== target)

      setColumns(filtered)
      setFeatures(
        Object.fromEntries(filtered.map((c) => [c.name, isNumeric(c.dtype) ? 0 : ''])),
      )

      setModelId(selectedModelId)
      setActiveFileId(selectedFileId)
      localStorage.setItem('currentModelId', selectedModelId)
      localStorage.setItem('currentFileId', selectedFileId)
    } catch (e) {
      setError(errorMessage(e, 'Could not load the model or dataset details.'))
    } finally {
      setConfigLoading(false)
    }
  }

  const handlePredict = async () => {
    if (!modelId) return
    setPredicting(true)
    setError(null)
    setPrediction(null)
    try {
      setPrediction(await modelAPI.predict(modelId, features))
    } catch (err) {
      setError(errorMessage(err, 'Prediction failed.'))
    } finally {
      setPredicting(false)
    }
  }

  const resetConfig = () => {
    setModelId(null)
    setActiveFileId(null)
    setColumns([])
    setPrediction(null)
    setError(null)
    setTargetColumn('')
    setModelType('')
  }

  /** SHAP values normalised against the largest magnitude, so bars never overflow. */
  const shapRows = useMemo(() => {
    const raw = prediction?.shap_values
    if (!raw) return []
    const entries = Object.entries(raw) as [string, number][]
    const max = Math.max(...entries.map(([, v]) => Math.abs(Number(v))), 1e-9)
    return entries
      .sort((a, b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1])))
      .slice(0, 12)
      .map(([feature, value]) => ({
        feature,
        value: Number(value),
        pct: (Math.abs(Number(value)) / max) * 50, // half-width, diverging from centre
      }))
  }, [prediction])

  const contributions = useMemo(() => {
    const raw = prediction?.feature_contributions
    if (!raw) return []
    return Object.entries(raw)
      .sort((a, b) => b[1].importance - a[1].importance)
      .slice(0, 10)
  }, [prediction])

  const predictedValue = Array.isArray(prediction?.prediction)
    ? prediction.prediction[0]
    : prediction?.prediction

  return (
    <div>
      <PageHeader
        icon={MessageSquare}
        eyebrow="Step 5"
        title="Explain predictions"
        description="Enter a case, get a prediction, and see exactly which features drove it — with SHAP attributions per feature."
      />

      {/* ── Configuration ──────────────────────────────────── */}
      {!modelId ? (
        <Card>
          <CardHeader
            icon={Brain}
            title="Choose a model and a dataset"
            subtitle="The dataset supplies the input schema; the model supplies the prediction"
          />

          {loadingData ? (
            <LoadingState label="Loading your models and datasets…" />
          ) : models.length === 0 ? (
            <EmptyState
              icon={Brain}
              title="No trained models yet"
              description="Train a model first — it will arrive with SHAP explanations already attached."
              action={<Button icon={Brain} onClick={() => router.push('/models')}>Train a model</Button>}
            />
          ) : (
            <>
              <div className="grid md:grid-cols-2 gap-4">
                <Field label="Model" required>
                  <Select value={selectedModelId} onChange={(e) => setSelectedModelId(e.target.value)}>
                    <option value="">Select a model…</option>
                    {models.map((m) => (
                      <option key={m.model_id} value={m.model_id}>
                        {m.model_type} — {m.model_id.slice(0, 8)}
                        {m.target_column ? ` (target: ${m.target_column})` : ''}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field
                  label="Dataset"
                  hint={datasets.length === 0 ? 'No datasets found — upload one first.' : 'Supplies the input columns'}
                  required
                >
                  <Select value={selectedFileId} onChange={(e) => setSelectedFileId(e.target.value)}>
                    <option value="">Select a dataset…</option>
                    {datasets.map((d) => (
                      <option key={d.file_id} value={d.file_id}>{d.filename}</option>
                    ))}
                  </Select>
                </Field>
              </div>

              {error && <Alert tone="error" className="mt-4">{error}</Alert>}

              <Button
                className="mt-5"
                fullWidth
                size="lg"
                iconRight={ArrowRight}
                disabled={!selectedModelId || !selectedFileId}
                loading={configLoading}
                onClick={handleStartExplaining}
              >
                {configLoading ? 'Loading columns…' : 'Continue'}
              </Button>
            </>
          )}
        </Card>
      ) : (
        <Card static className="p-4">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            <span className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400">
              Active
            </span>
            <span className="flex items-center gap-1.5 text-[13px] font-semibold text-gray-800">
              <Brain size={14} className="text-brand-600" strokeWidth={2.2} />
              {modelType || 'Model'}
              <span className="font-mono text-[11.5px] text-gray-400">{modelId.slice(0, 8)}</span>
            </span>
            <span className="flex items-center gap-1.5 text-[13px] font-semibold text-gray-800">
              <Database size={14} className="text-gray-400" strokeWidth={2.2} />
              {datasets.find((d) => d.file_id === activeFileId)?.filename || 'Dataset'}
            </span>
            {targetColumn && (
              <span className="flex items-center gap-1.5 text-[13px] text-gray-500">
                <Target size={14} className="text-gray-400" strokeWidth={2.2} />
                Predicting <strong className="text-gray-900 font-semibold">{targetColumn}</strong>
              </span>
            )}
            <Badge tone="neutral" icon={Info}>
              {columns.length} feature{columns.length === 1 ? '' : 's'}
            </Badge>
            <button
              onClick={resetConfig}
              className="ml-auto text-[13px] font-semibold text-brand-600 hover:text-brand-700 transition-colors"
            >
              Change
            </button>
          </div>
        </Card>
      )}

      {/* ── Input form ─────────────────────────────────────── */}
      {modelId && (
        <Card className="mt-5">
          <CardHeader
            icon={Play}
            title="Describe the case"
            subtitle="Values are passed to the model exactly as entered"
          />

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {columns.map((col) => {
              const numeric = isNumeric(col.dtype)
              return (
                <Field
                  key={col.name}
                  label={col.name}
                  hint={col.dtype}
                >
                  <input
                    className="input-custom"
                    type={numeric ? 'number' : 'text'}
                    step={/float|number/i.test(col.dtype) ? '0.01' : '1'}
                    value={String(features[col.name] ?? '')}
                    onChange={(e) => {
                      const raw = e.target.value
                      setFeatures((prev) => ({
                        ...prev,
                        [col.name]: numeric
                          ? (raw === '' ? '' : Number(raw))
                          : raw,
                      }))
                    }}
                  />
                </Field>
              )
            })}
          </div>

          <Button
            className="mt-6"
            fullWidth
            size="lg"
            icon={Play}
            onClick={handlePredict}
            loading={predicting}
          >
            {predicting ? 'Predicting…' : 'Predict and explain'}
          </Button>

          {error && <Alert tone="error" className="mt-4">{error}</Alert>}
        </Card>
      )}

      {/* ── Result ─────────────────────────────────────────── */}
      {prediction && (
        <div className="mt-5 space-y-5 scale-in">
          <div className="grid sm:grid-cols-3 gap-4">
            <Card className="sm:col-span-1 flex flex-col items-center justify-center py-8">
              <p className="text-[10.5px] font-bold uppercase tracking-[0.13em] text-gray-400">
                Predicted {targetColumn || 'value'}
              </p>
              <p className="mt-3 text-[38px] font-extrabold text-gray-900 leading-none tabular">
                {typeof predictedValue === 'number'
                  ? (Number.isInteger(predictedValue) ? predictedValue : predictedValue.toFixed(3))
                  : String(predictedValue ?? '—')}
              </p>
              {prediction.confidence && (
                <Badge tone="success" className="mt-4">
                  {(prediction.confidence[0] * 100).toFixed(1)}% confidence
                </Badge>
              )}
            </Card>

            {prediction.natural_language && (
              <Card className="sm:col-span-2">
                <CardHeader icon={MessageSquare} title="Why the model decided this" className="mb-3" />
                <p className="text-[13.5px] text-gray-600 leading-relaxed whitespace-pre-wrap text-pretty">
                  {prediction.natural_language}
                </p>
              </Card>
            )}
          </div>

          {/* SHAP: diverging bars around a centre line */}
          {shapRows.length > 0 && (
            <Card>
              <CardHeader
                icon={TrendingUp}
                title="SHAP attributions"
                subtitle="How far each feature pushed the prediction up or down from the baseline"
              />
              <div className="space-y-1.5">
                {shapRows.map(({ feature, value, pct }) => {
                  const up = value > 0
                  return (
                    <div key={feature} className="flex items-center gap-3">
                      <span className="w-36 shrink-0 text-[12.5px] font-medium text-gray-600 truncate text-right" title={feature}>
                        {feature}
                      </span>
                      <div className="relative flex-1 h-6 rounded-md bg-gray-100 overflow-hidden">
                        <span className="absolute left-1/2 top-0 bottom-0 w-px bg-gray-300" />
                        <span
                          className={cn(
                            'absolute top-1 bottom-1 rounded-sm transition-all duration-700',
                            up ? 'bg-green-500 left-1/2' : 'bg-red-500 right-1/2',
                          )}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      <span
                        className={cn(
                          'w-20 shrink-0 flex items-center justify-end gap-1 text-[12.5px] font-bold tabular',
                          up ? 'text-green-600' : 'text-red-600',
                        )}
                      >
                        {up ? <TrendingUp size={12} strokeWidth={2.8} /> : <TrendingDown size={12} strokeWidth={2.8} />}
                        {Math.abs(value).toFixed(3)}
                      </span>
                    </div>
                  )
                })}
              </div>
              <div className="mt-4 pt-3 border-t border-gray-200 flex items-center gap-5 text-[11.5px] text-gray-400">
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-2.5 rounded-sm bg-green-500" /> pushes prediction up
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-3 h-2.5 rounded-sm bg-red-500" /> pushes prediction down
                </span>
              </div>
            </Card>
          )}

          {/* Relative importance */}
          {contributions.length > 0 && (
            <Card>
              <CardHeader
                icon={Target}
                title="Feature contributions"
                subtitle="Relative influence on this single prediction"
              />
              <div className="space-y-2.5">
                {contributions.map(([feature, info]) => (
                  <div key={feature} className="flex items-center gap-3">
                    <span className="w-36 shrink-0 text-[12.5px] font-medium text-gray-600 truncate text-right" title={feature}>
                      {feature}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-baseline justify-between mb-1">
                        <span className="text-[11.5px] text-gray-400">
                          value: <span className="font-mono">
                            {typeof info.value === 'number' ? info.value.toFixed(2) : String(info.value)}
                          </span>
                        </span>
                        <span className="text-[12px] font-bold text-gray-900 tabular">
                          {(info.importance * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-gray-200 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-brand-500 transition-all duration-700"
                          style={{ width: `${Math.min(100, info.importance * 100)}%` }}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {prediction && (
        <Button
          className="mt-5"
          size="lg"
          fullWidth
          variant="secondary"
          iconRight={ArrowRight}
          onClick={() => router.push('/temporal')}
        >
          Next: temporal XAI
        </Button>
      )}
    </div>
  )
}
