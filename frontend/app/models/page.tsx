'use client'

import { useState, useEffect } from 'react'
import { Brain, Play, Activity, Loader2 } from 'lucide-react'
import { modelAPI } from '@/lib/api'

import DatasetSelector from '@/components/DatasetSelector'

export default function ModelsPage() {
  const [models, setModels] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  // Training Form
  const [fileId, setFileId] = useState('')
  const [targetCol, setTargetCol] = useState('')
  const [useFairness, setUseFairness] = useState(false)
  const [useTemporal, setUseTemporal] = useState(false)
  const [training, setTraining] = useState(false)

  // Prediction
  const [selectedModel, setSelectedModel] = useState<string | null>(null)
  const [features, setFeatures] = useState<string>('{}')
  const [prediction, setPrediction] = useState<any>(null)
  const [predicting, setPredicting] = useState(false)

  useEffect(() => {
    loadModels()
  }, [])

  const loadModels = async () => {
    try {
      const data = await modelAPI.listModels()
      setModels(Object.values(data)) // API returns dict of models
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  const handleTrain = async (e: React.FormEvent) => {
    e.preventDefault()
    setTraining(true)
    try {
      await modelAPI.train({
        file_id: fileId,
        target_column: targetCol,
        test_size: 0.2,
        model_preference: useFairness ? 'fairness' : 'accuracy',
        enable_temporal: useTemporal
      })
      alert("Training started/completed!")
      loadModels()
    } catch (e) {
      alert("Training failed")
    } finally {
      setTraining(false)
    }
  }

  const handlePredict = async () => {
    if (!selectedModel) return
    setPredicting(true)
    try {
      const feats = JSON.parse(features)
      const res = await modelAPI.predict(selectedModel, feats)
      setPrediction(res)
    } catch (e) {
      alert("Invalid JSON or Prediction Error")
    } finally {
      setPredicting(false)
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-black text-black italic">Model Factory</h1>
        <p className="text-gray-500">Train, evaluate, and deploy explainable models</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Train & Models List */}
        <div className="col-span-1 space-y-6">
          {/* Train Card */}
          <div className="card-custom p-6">
            <h2 className="text-lg font-bold mb-4 flex items-center gap-2">
              <Activity className="w-5 h-5 text-blue-600" /> Train New Model
            </h2>
            <form onSubmit={handleTrain} className="space-y-4">
              <div className="mb-4">
                <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
              </div>
              <div>
                <label className="label-custom">Target Column</label>
                <input
                  className="input-custom"
                  value={targetCol}
                  onChange={e => setTargetCol(e.target.value)}
                  placeholder="e.g. Price"
                  required
                />
              </div>

              <div className="space-y-3 py-2">
                <label className="flex items-center gap-3 cursor-pointer group">
                  <div className={`w-10 h-6 rounded-full transition-all relative ${useFairness ? 'bg-blue-600' : 'bg-gray-200'}`}>
                    <div className={`absolute top-1 left-1 w-4 h-4 bg-white rounded-full transition-all ${useFairness ? 'translate-x-4' : ''}`} />
                  </div>
                  <input type="checkbox" className="hidden" checked={useFairness} onChange={() => setUseFairness(!useFairness)} />
                  <span className="text-sm font-bold text-gray-700 group-hover:text-black font-semibold">Fairness-Aware Selection</span>
                </label>

                <label className="flex items-center gap-3 cursor-pointer group">
                  <div className={`w-10 h-6 rounded-full transition-all relative ${useTemporal ? 'bg-purple-600' : 'bg-gray-200'}`}>
                    <div className={`absolute top-1 left-1 w-4 h-4 bg-white rounded-full transition-all ${useTemporal ? 'translate-x-4' : ''}`} />
                  </div>
                  <input type="checkbox" className="hidden" checked={useTemporal} onChange={() => setUseTemporal(!useTemporal)} />
                  <span className="text-sm font-bold text-gray-700 group-hover:text-black font-semibold">Enable Temporal Tracking</span>
                </label>
              </div>
              <button
                type="submit"
                disabled={training || !fileId}
                className="btn-primary w-full flex justify-center items-center gap-2"
              >
                {training ? <Loader2 className="animate-spin" /> : <Play size={16} />}
                Start Auto-ML
              </button>
            </form>
          </div>

          {/* Model List */}
          <div className="card-custom p-6 h-[400px] overflow-auto">
            <h2 className="text-lg font-bold mb-4">Available Models</h2>
            <div className="space-y-3">
              {models.map((m: any, i) => (
                <div
                  key={i}
                  onClick={() => setSelectedModel(m.model_card?.model_details?.version || 'default')}
                  className={`
                     p-4 rounded-lg border cursor-pointer transition-all
                     ${selectedModel === (m.model_card?.model_details?.version || 'default')
                      ? 'border-black bg-gray-50 ring-1 ring-black'
                      : 'border-gray-200 hover:border-gray-300'
                    }
                   `}
                >
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-bold text-sm bg-black text-white px-2 py-0.5 rounded-full">
                      {m.model_type}
                    </span>
                    <span className="text-xs text-gray-400">
                      {m.problem_type}
                    </span>
                  </div>
                  {m.performance && (
                    <div className="text-xs text-gray-500 mt-2">
                      Perf: {JSON.stringify(m.performance).slice(0, 30)}...
                    </div>
                  )}
                </div>
              ))}
              {models.length === 0 && (
                <div className="text-center text-gray-400 py-10">
                  No models found
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Prediction & Explainer */}
        <div className="col-span-1 lg:col-span-2 space-y-6">
          {selectedModel ? (
            <div className="card-custom p-6 min-h-[500px]">
              <h2 className="text-lg font-bold mb-6 flex items-center gap-2 border-b pb-4">
                <Brain className="w-5 h-5 text-purple-600" />
                Prediction Playground
              </h2>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <div>
                  <label className="label-custom">Input Features (JSON)</label>
                  <textarea
                    className="input-custom font-mono text-xs h-[300px]"
                    value={features}
                    onChange={e => setFeatures(e.target.value)}
                    placeholder='{"Age": 25, "Income": 50000 ...}'
                  />
                  <button
                    onClick={handlePredict}
                    disabled={predicting}
                    className="btn-success w-full mt-4"
                  >
                    {predicting ? 'Predicting...' : 'Predict & Explain'}
                  </button>
                </div>

                <div className="bg-gray-50 rounded-xl p-6 border border-gray-100">
                  {prediction ? (
                    <div className="animate-fade-in space-y-4">
                      <div>
                        <span className="text-xs font-bold text-gray-500 uppercase">Prediction</span>
                        <div className="text-3xl font-black text-black mt-1">
                          {prediction.prediction}
                        </div>
                      </div>

                      {prediction.explanation?.natural_language && (
                        <div className="bg-white p-4 rounded-lg border border-gray-200 text-sm">
                          <p className="whitespace-pre-line leading-relaxed">
                            {prediction.explanation.natural_language}
                          </p>
                        </div>
                      )}

                      {prediction.explanation?.feature_importance && (
                        <div>
                          <span className="text-xs font-bold text-gray-500 uppercase">Top Drivers</span>
                          <div className="space-y-2 mt-2">
                            {Object.entries(prediction.explanation.feature_importance)
                              .slice(0, 3)
                              .map(([k, v]: any) => (
                                <div key={k} className="flex justify-between text-sm">
                                  <span>{k}</span>
                                  <span className="font-bold">{v.toFixed(3)}</span>
                                </div>
                              ))
                            }
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="h-full flex flex-col items-center justify-center text-gray-400">
                      <Play className="w-12 h-12 mb-2 opacity-20" />
                      <p>Run a prediction to see explanations</p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="h-full flex items-center justify-center card-custom text-gray-400">
              Select a model to start predicting
            </div>
          )}

        </div>
      </div>

      <button
        onClick={() => window.location.href = '/temporal'}
        className="btn-primary w-full py-4 text-lg"
      >
        Next: Temporal Analysis →
      </button>
    </div>
  )
}