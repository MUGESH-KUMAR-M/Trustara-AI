'use client'

import { useState, useEffect, useRef } from 'react'
import {
  Brain, Play, Activity, Loader2, ChevronRight, BarChart3,
  Zap, ShieldCheck, Clock, Target, TrendingUp, Info,
  CheckCircle2, AlertTriangle, ArrowRight, RefreshCw, Cpu
} from 'lucide-react'
import { modelAPI, dataAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'

/* helpers */
function StatBadge({ label, value, color = 'blue' }: { label: string; value: string | number; color?: string }) {
  const map: Record<string, string> = {
    blue: 'bg-black text-white border-black',
    green: 'bg-black text-white border-black',
    purple: 'bg-black text-white border-black',
    yellow: 'bg-black text-white border-black',
    red: 'bg-black text-white border-black',
  }
  return (
    <div className={`px-3 py-2 rounded-xl border text-center ${map[color] ?? map.blue}`}>
      <div className="text-xs font-semibold uppercase tracking-wide opacity-70 mb-0.5">{label}</div>
      <div className="text-lg font-black">{value}</div>
    </div>
  )
}

function ImportanceBar({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = max > 0 ? (value / max) * 100 : 0
  return (
    <div className="flex items-center gap-3 text-sm">
      <span className="w-36 shrink-0 font-mono text-xs truncate" title={label}>{label}</span>
      <div className="flex-1 bg-gray-100 rounded-full h-2">
        <div className="h-2 rounded-full bg-black transition-all duration-500" style={{ width: `${pct}%` }} />
      </div>
      <span className="w-12 text-right text-xs font-bold text-gray-600">{(value * 100).toFixed(1)}%</span>
    </div>
  )
}

function cleanText(text: string): string {
  return text.replace(/[^\x20-\x7E\n]/g, '').trim()
}

function perfLabel(p: Record<string, number>): string {
  if (p.accuracy != null) return `Acc ${(p.accuracy * 100).toFixed(1)}%`
  if (p.r2 != null) return `R2 ${p.r2.toFixed(3)}`
  return ''
}

/* page */
export default function ModelsPage() {
  const [models, setModels] = useState<any[]>([])
  const [loadingModels, setLoadingModels] = useState(true)

  const [fileId, setFileId] = useState<string>(
    () => (typeof window !== 'undefined' ? localStorage.getItem('currentFileId') : null) || ''
  )
  const [columns, setColumns] = useState<string[]>([])
  const [targetCol, setTargetCol] = useState('')
  const [featureCols, setFeatureCols] = useState<string[]>([])
  const [modelPreference, setModelPreference] = useState('random_forest')
  const [testSize, setTestSize] = useState(0.2)
  const [enableTemporal, setEnableTemporal] = useState(false)
  const [training, setTraining] = useState(false)
  const [trainResult, setTrainResult] = useState<any>(null)
  const [trainError, setTrainError] = useState<string | null>(null)

  const [selectedModelId, setSelectedModelId] = useState<string | null>(null)
  const [modelInfo, setModelInfo] = useState<any>(null)
  const [loadingInfo, setLoadingInfo] = useState(false)

  const [featureInputs, setFeatureInputs] = useState<Record<string, string>>({})
  const [predicting, setPredicting] = useState(false)
  const [prediction, setPrediction] = useState<any>(null)
  const [predError, setPredError] = useState<string | null>(null)

  const [tab, setTab] = useState<'train' | 'predict'>('train')

  const lastFetchedFileId = useRef<string>('')

  useEffect(() => { loadModels() }, [])

  useEffect(() => {
    if (!fileId || fileId === lastFetchedFileId.current) return
    lastFetchedFileId.current = fileId
    dataAPI.getColumns(fileId)
      .then((d: any) => {
        const cols = d.columns.map((c: any) => c.name)
        setColumns(cols)
        setTargetCol('')
        setFeatureCols([])
      }).catch(() => {})
  }, [fileId])

  useEffect(() => {
    if (!selectedModelId) { setModelInfo(null); return }
    setLoadingInfo(true)
    setModelInfo(null)
    setPrediction(null)
    setPredError(null)
    modelAPI.getModelInfo(selectedModelId)
      .then((info: any) => {
        setModelInfo(info)
        const defaults: Record<string, string> = {}
        for (const f of (info.feature_columns ?? [])) defaults[f] = ''
        setFeatureInputs(defaults)
      }).catch(() => {})
      .finally(() => setLoadingInfo(false))
  }, [selectedModelId])

  const loadModels = async () => {
    setLoadingModels(true)
    try { setModels(await modelAPI.listModels() ?? []) }
    catch { setModels([]) }
    finally { setLoadingModels(false) }
  }

  const availableCols = columns.filter(c => c !== targetCol)
  const toggleFeature = (col: string) => setFeatureCols(prev => prev.includes(col) ? prev.filter(c => c !== col) : [...prev, col])
  const handleSelectAll = () => setFeatureCols(featureCols.length === availableCols.length ? [] : availableCols)

  const handleTrain = async (e: React.FormEvent) => {
    e.preventDefault()
    setTraining(true); setTrainError(null); setTrainResult(null)
    try {
      const res = await modelAPI.train({
        file_id: fileId, target_column: targetCol,
        feature_columns: featureCols.length > 0 ? featureCols : undefined,
        test_size: testSize, model_preference: modelPreference, enable_temporal: enableTemporal,
      })
      setTrainResult(res)
      loadModels()
    } catch (err: any) {
      setTrainError(err.response?.data?.detail || err.message || 'Training failed')
    } finally { setTraining(false) }
  }

  const handlePredict = async () => {
    if (!selectedModelId) return
    setPredicting(true); setPredError(null); setPrediction(null)
    try {
      const parsed: Record<string, any> = {}
      for (const [k, v] of Object.entries(featureInputs)) {
        if (v === '' || v == null) continue          // skip unfilled inputs
        parsed[k] = !isNaN(Number(v)) ? Number(v) : v
      }
      setPrediction(await modelAPI.predict(selectedModelId, parsed))
    } catch (err: any) {
      setPredError(err.response?.data?.detail || err.message || 'Prediction failed')
    } finally { setPredicting(false) }
  }

  return (
    <div className="container-custom py-8 space-y-8">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-black italic">Model Factory</h1>
          <p className="text-gray-500 font-medium">Train, evaluate and run predictions with explainable models</p>
        </div>
        <button onClick={loadModels} className="btn-secondary flex items-center gap-2 self-start">
          <RefreshCw className="w-4 h-4" /> Refresh Models
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
        {/* Model list */}
        <div className="lg:col-span-1 space-y-4">
          <h2 className="font-bold text-lg flex items-center gap-2"><Cpu className="w-5 h-5 text-black" /> Trained Models</h2>
          {loadingModels ? (
            <div className="flex justify-center py-10"><Loader2 className="animate-spin text-gray-400" /></div>
          ) : models.length === 0 ? (
            <div className="card-custom p-8 text-center text-gray-400 text-sm border-2 border-dashed">No models yet</div>
          ) : (
            <div className="space-y-3">
              {models.map((m: any) => (
                <div key={m.model_id}
                  onClick={() => { setSelectedModelId(m.model_id); setTab('predict') }}
                  className={`card-custom p-4 cursor-pointer transition-all hover:shadow-md ${selectedModelId === m.model_id ? 'ring-2 ring-black border-gray-200' : ''}`}>
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <span className="font-black text-sm bg-black text-white px-2 py-0.5 rounded-full">{m.model_type}</span>
                    <span className={`text-xs font-bold px-2 py-0.5 rounded-full border ${m.problem_type === 'classification' ? 'bg-blue-50 text-blue-700 border-blue-100' : 'bg-orange-50 text-orange-700 border-orange-100'}`}>{m.problem_type}</span>
                  </div>
                  <div className="text-xs font-mono text-gray-400">{m.model_id}</div>
                  {m.performance && <div className="mt-1 text-xs font-bold text-black">{perfLabel(m.performance)}</div>}
                  <div className="text-xs text-gray-400 mt-1">{m.created_at?.slice(0, 16)}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right panel */}
        <div className="lg:col-span-3 space-y-6">
          {/* Tabs */}
          <div className="flex gap-2 p-1 bg-gray-100/50 rounded-xl w-fit">
            {([['train', 'Train Model', Activity], ['predict', 'Predict & Explain', Brain]] as const).map(([key, label, Icon]) => (
              <button key={key} onClick={() => setTab(key)}
                className={`flex items-center gap-2 px-5 py-2 rounded-lg font-bold transition-all text-sm ${tab === key ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}>
                <Icon className="w-4 h-4" />{label}
              </button>
            ))}
          </div>

          {/* Train tab */}
          {tab === 'train' && (
            <div className="space-y-6 animate-in fade-in">
              <div className="card-custom p-8">
                <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-6">
                  <h2 className="text-xl font-bold flex items-center gap-2"><Zap className="text-black" /> Auto-ML Training</h2>
                  <div className="w-full md:w-72">
                    <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
                  </div>
                </div>

                {!fileId ? (
                  <div className="py-16 text-center border-2 border-dashed border-gray-200 rounded-xl flex flex-col items-center justify-center">
                    <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                        <Activity className="w-8 h-8 text-gray-300" />
                    </div>
                    <h3 className="text-xl font-black text-black mb-2">No Dataset Selected</h3>
                    <p className="text-gray-500 text-sm mb-6 max-w-sm">
                      You must upload or select a dataset to configure training features and start Auto-ML.
                    </p>
                    <a href="/upload" className="btn-primary inline-flex items-center gap-2">
                       Go to Data Upload
                    </a>
                  </div>
                ) : (
                <form onSubmit={handleTrain} className="space-y-6">

                  {columns.length > 0 && (
                    <>
                      <div>
                        <label className="block text-sm font-bold mb-2">Target Column</label>
                        <select className="input-custom w-full" value={targetCol}
                          onChange={e => { setTargetCol(e.target.value); setFeatureCols([]) }} required>
                          <option value="">Select target...</option>
                          {columns.map(c => <option key={c} value={c}>{c}</option>)}
                        </select>
                      </div>

                      {targetCol && (
                        <div>
                          <div className="flex items-center justify-between mb-2">
                            <label className="text-sm font-bold">Feature Columns</label>
                            <button type="button" onClick={handleSelectAll} className="text-xs text-black font-bold hover:underline">
                              {featureCols.length === availableCols.length ? 'Deselect all' : 'Select all'}
                            </button>
                          </div>
                          <div className="flex flex-wrap gap-2 max-h-48 overflow-y-auto p-3 bg-gray-50 rounded-xl border">
                            {availableCols.map(col => (
                              <button type="button" key={col} onClick={() => toggleFeature(col)}
                                className={`px-3 py-1 rounded-full text-xs font-bold border transition-all ${featureCols.includes(col) ? 'bg-black text-white border-black' : 'bg-white text-gray-600 border-gray-200 hover:border-black/30'}`}>
                                {col}
                              </button>
                            ))}
                          </div>
                          {featureCols.length === 0 && <p className="text-xs text-gray-400 mt-1">None selected — all columns except target will be used</p>}
                        </div>
                      )}
                    </>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    <div>
                      <label className="block text-sm font-bold mb-2">Model Type</label>
                      <select className="input-custom w-full" value={modelPreference} onChange={e => setModelPreference(e.target.value)}>
                        <option value="random_forest">Random Forest</option>
                        <option value="decision_tree">Decision Tree</option>
                        <option value="logistic_regression">Logistic Regression</option>
                        <option value="linear_regression">Linear Regression</option>
                        <option value="xgboost">XGBoost</option>
                        <option value="lightgbm">LightGBM</option>
                        <option value="performance">Auto — Best Performance</option>
                        <option value="interpretable">Auto — Most Interpretable</option>
                      </select>
                    </div>
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <label className="text-sm font-bold text-gray-700">Test Size</label>
                        <span className="px-2.5 py-0.5 bg-black text-white text-xs font-black rounded-full tabular-nums">{(testSize * 100).toFixed(0)}%</span>
                      </div>
                      <div className="relative pt-1">
                        <input type="range" min="0.1" max="0.4" step="0.05" value={testSize}
                          onChange={e => setTestSize(parseFloat(e.target.value))}
                          className="range-custom"
                          style={{ backgroundImage: `linear-gradient(to right, #111827 0%, #111827 ${((testSize - 0.1) / 0.3) * 100}%, #e5e7eb ${((testSize - 0.1) / 0.3) * 100}%, #e5e7eb 100%)`, backgroundSize: '100% 6px', backgroundRepeat: 'no-repeat', backgroundPosition: 'center' }}
                        />
                        <div className="flex justify-between text-[10px] font-bold text-gray-400 mt-1.5">
                          <span>10%</span><span>25%</span><span>40%</span>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center mt-4">
                      <label className="flex items-center gap-3 cursor-pointer">
                        <div className={`w-10 h-6 rounded-full transition-all relative shrink-0 ${enableTemporal ? 'bg-black' : 'bg-gray-200'}`}>
                          <div className={`absolute top-1 left-1 w-4 h-4 bg-white rounded-full transition-all ${enableTemporal ? 'translate-x-4' : ''}`} />
                        </div>
                        <input type="checkbox" className="hidden" checked={enableTemporal} onChange={() => setEnableTemporal(v => !v)} />
                        <span className="text-sm font-bold text-gray-700">Temporal Tracking</span>
                      </label>
                    </div>
                  </div>

                  {trainError && (
                    <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm font-medium">
                      <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />{trainError}
                    </div>
                  )}

                  <button type="submit" disabled={training || !fileId || !targetCol}
                    className="btn-primary w-full py-3 flex items-center justify-center gap-2 text-base">
                    {training ? <><Loader2 className="animate-spin w-5 h-5" /> Training...</> : <><Play className="w-5 h-5" /> Start Auto-ML</>}
                  </button>
                </form>
                )}
              </div>

              {trainResult && (
                <div className="card-custom p-8 border-t-4 border-t-black animate-in fade-in">
                  <div className="flex items-center gap-3 mb-6">
                    <CheckCircle2 className="w-6 h-6 text-black" />
                    <h3 className="text-xl font-bold">Training Complete</h3>
                    <span className="ml-auto font-mono text-xs bg-gray-100 px-2 py-1 rounded">{trainResult.model_id}</span>
                  </div>

                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                    {trainResult.performance?.accuracy != null && <StatBadge label="Accuracy" value={`${(trainResult.performance.accuracy * 100).toFixed(1)}%`} color="green" />}
                    {trainResult.performance?.f1 != null && <StatBadge label="F1 Score" value={`${(trainResult.performance.f1 * 100).toFixed(1)}%`} color="blue" />}
                    {trainResult.performance?.r2 != null && <StatBadge label="R2" value={trainResult.performance.r2.toFixed(4)} color="blue" />}
                    {trainResult.performance?.cv_mean != null && <StatBadge label="CV Mean" value={`${(trainResult.performance.cv_mean * 100).toFixed(1)}%`} color="purple" />}
                    {trainResult.performance?.rmse != null && <StatBadge label="RMSE" value={trainResult.performance.rmse.toFixed(4)} color="yellow" />}
                    {trainResult.performance?.mae != null && <StatBadge label="MAE" value={trainResult.performance.mae.toFixed(4)} color="yellow" />}
                  </div>

                  {trainResult.feature_importance && (
                    <div className="mb-6">
                      <h4 className="font-bold text-sm mb-3 flex items-center gap-2"><BarChart3 className="w-4 h-4 text-black" /> Feature Importance</h4>
                      <div className="space-y-2">
                        {(() => {
                          const entries = Object.entries(trainResult.feature_importance) as [string, number][]
                          const maxV = Math.max(...entries.map(([, v]) => v))
                          return entries.map(([k, v]) => <ImportanceBar key={k} label={k} value={v} max={maxV} />)
                        })()}
                      </div>
                    </div>
                  )}

                  {trainResult.summary && (
                    <details className="group">
                      <summary className="cursor-pointer text-sm font-bold text-gray-600 flex items-center gap-2 hover:text-black">
                        <Info className="w-4 h-4" /> View Full Model Summary
                        <ChevronRight className="w-4 h-4 group-open:rotate-90 transition-transform" />
                      </summary>
                      <pre className="mt-3 whitespace-pre-wrap font-mono text-xs bg-gray-50 p-4 rounded-xl border leading-relaxed">
                        {cleanText(trainResult.summary)}
                      </pre>
                    </details>
                  )}

                  <button onClick={() => { setSelectedModelId(trainResult.model_id); setTab('predict') }}
                    className="btn-primary w-full py-3 mt-6 flex items-center justify-center gap-2">
                    Predict with this Model <ArrowRight className="w-5 h-5" />
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Predict tab */}
          {tab === 'predict' && (
            <div className="space-y-6 animate-in fade-in">
              {!selectedModelId ? (
                <div className="card-custom p-16 text-center border-2 border-dashed border-gray-200 flex flex-col items-center justify-center min-h-[400px]">
                  <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <Brain className="w-8 h-8 text-gray-300" />
                  </div>
                  <h3 className="text-xl font-black text-black mb-2">No Model Selected</h3>
                  <p className="text-gray-500 text-sm font-medium max-w-sm mx-auto mb-6">
                    Train a new model or select an existing one from the left sidebar to run explainable predictions.
                  </p>
                  <button onClick={() => setTab('train')} className="btn-primary inline-flex items-center gap-2">
                    <Activity className="w-4 h-4" /> Go to Training
                  </button>
                </div>
              ) : loadingInfo ? (
                <div className="card-custom p-16 flex justify-center"><Loader2 className="animate-spin text-gray-400 w-8 h-8" /></div>
              ) : (
                <>
                  {modelInfo && (
                    <div className="card-custom p-5 flex flex-wrap items-center gap-6 border-l-4 border-l-black">
                      <div><div className="text-xs text-gray-400">Model</div><div className="font-black">{modelInfo.model_type}</div></div>
                      <div><div className="text-xs text-gray-400">Type</div><div className="font-bold">{modelInfo.problem_type}</div></div>
                      <div><div className="text-xs text-gray-400">Target</div><div className="font-bold">{modelInfo.target_column || '—'}</div></div>
                      <div><div className="text-xs text-gray-400">Features</div><div className="font-bold">{modelInfo.feature_columns?.length ?? '?'}</div></div>
                      {modelInfo.performance && <div className="ml-auto font-bold text-black text-sm">{perfLabel(modelInfo.performance)}</div>}
                    </div>
                  )}

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Feature inputs */}
                    <div className="card-custom p-6">
                      <h3 className="font-bold mb-4 flex items-center gap-2"><Target className="w-5 h-5 text-black" /> Input Features</h3>
                      {Object.keys(featureInputs).length === 0 ? (
                        <p className="text-sm text-gray-400">No feature columns found for this model.</p>
                      ) : (
                        <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                          {Object.keys(featureInputs).map(feat => (
                            <div key={feat}>
                              <label className="block text-xs font-bold text-gray-600 mb-1">{feat}</label>
                              <input className="input-custom w-full text-sm" placeholder={`value for ${feat}`}
                                value={featureInputs[feat]}
                                onChange={e => setFeatureInputs(prev => ({ ...prev, [feat]: e.target.value }))} />
                            </div>
                          ))}
                        </div>
                      )}
                      {predError && (
                        <div className="mt-3 flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm font-medium">
                          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />{predError}
                        </div>
                      )}
                      <button onClick={handlePredict} disabled={predicting || Object.keys(featureInputs).length === 0}
                        className="btn-primary w-full py-3 mt-4 flex items-center justify-center gap-2">
                        {predicting ? <><Loader2 className="animate-spin w-5 h-5" /> Predicting...</> : <><Zap className="w-5 h-5" /> Predict & Explain</>}
                      </button>
                    </div>

                    {/* Result */}
                    <div className="card-custom p-6">
                      <h3 className="font-bold mb-4 flex items-center gap-2"><TrendingUp className="w-5 h-5 text-black" /> Result</h3>
                      {!prediction ? (
                        <div className="h-64 flex flex-col items-center justify-center text-gray-300">
                          <Play className="w-12 h-12 mb-2 opacity-30" />
                          <p className="text-sm">Run a prediction to see results</p>
                        </div>
                      ) : (
                        <div className="space-y-5">
                          <div className="p-4 bg-gray-100 border border-gray-200 rounded-xl">
                            <div className="text-xs font-bold text-gray-500 uppercase mb-1">Prediction</div>
                            <div className="text-3xl font-black text-black">
                              {Array.isArray(prediction.prediction) ? prediction.prediction[0] : prediction.prediction}
                            </div>
                            {prediction.confidence != null && (
                              <div className="text-sm text-gray-600 mt-1">
                                Confidence: {(Array.isArray(prediction.confidence) ? prediction.confidence[0] * 100 : prediction.confidence * 100).toFixed(1)}%
                              </div>
                            )}
                          </div>

                          {prediction.natural_language && (
                            <div className="p-4 bg-gray-50 rounded-xl border text-sm leading-relaxed font-medium text-gray-700 whitespace-pre-line">
                              {cleanText(prediction.natural_language)}
                            </div>
                          )}

                          {prediction.feature_contributions && Object.keys(prediction.feature_contributions).length > 0 && (
                            <div>
                              <div className="text-xs font-bold uppercase text-gray-500 mb-2">Feature Contributions</div>
                              <div className="space-y-1.5">
                                {(() => {
                                  const entries = Object.entries(prediction.feature_contributions) as [string, any][]
                                  const maxV = Math.max(...entries.map(([, fc]) => fc.importance))
                                  return entries
                                    .sort(([, a], [, b]) => b.importance - a.importance)
                                    .slice(0, 8)
                                    .map(([feat, fc]) => <ImportanceBar key={feat} label={feat} value={fc.importance} max={maxV} />)
                                })()}
                              </div>
                            </div>
                          )}

                          {prediction.shap_values && Object.keys(prediction.shap_values).length > 0 && (
                            <details className="group">
                              <summary className="cursor-pointer text-xs font-bold text-gray-500 flex items-center gap-1 hover:text-black">
                                <ChevronRight className="w-3 h-3 group-open:rotate-90 transition-transform" /> SHAP Values
                              </summary>
                              <div className="mt-2 space-y-1">
                                {Object.entries(prediction.shap_values)
                                  .sort(([, a]: any, [, b]: any) => Math.abs(b) - Math.abs(a))
                                  .map(([feat, val]: any) => (
                                    <div key={feat} className="flex justify-between text-xs px-2 py-1 rounded bg-gray-50">
                                      <span className="font-mono">{feat}</span>
                                      <span className={`font-bold ${val >= 0 ? 'text-black' : 'text-black'}`}>
                                        {val >= 0 ? '+' : ''}{val.toFixed(4)}
                                      </span>
                                    </div>
                                  ))}
                              </div>
                            </details>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      <button onClick={() => window.location.href = '/fairness'}
        className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-2">
        Next: Fairness Analysis <ArrowRight className="w-5 h-5" />
      </button>
    </div>
  )
}
