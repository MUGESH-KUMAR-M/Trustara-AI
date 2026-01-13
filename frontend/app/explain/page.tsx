'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { modelAPI, dataAPI } from '@/lib/api'
import { Loader2 } from 'lucide-react'

export default function ExplainPage() {
    const router = useRouter()
    const [modelId, setModelId] = useState<string | null>(null)
    const [columns, setColumns] = useState<any[]>([])
    const [features, setFeatures] = useState<Record<string, any>>({})
    const [predicting, setPredicting] = useState(false)
    const [prediction, setPrediction] = useState<any>(null)
    const [error, setError] = useState<string | null>(null)

    const [models, setModels] = useState<any[]>([])
    const [datasets, setDatasets] = useState<any[]>([])

    useEffect(() => {
        const initialize = async () => {
            // Load available assets
            try {
                const [modelsData, datasetsData] = await Promise.all([
                    modelAPI.listModels(),
                    dataAPI.listDatasets('default') // Assuming default project for now
                ])
                setModels(modelsData || [])
                setDatasets(datasetsData || [])

                // Check local storage or existing state
                const storedModelId = localStorage.getItem('currentModelId')
                const storedFileId = localStorage.getItem('currentFileId')

                if (storedModelId) setModelId(storedModelId)
                if (storedFileId) {
                    loadColumns(storedFileId) // This sets state which might be enough
                }
            } catch (error) {
                console.error("Failed to load assets", error)
            }
        }
        initialize()
    }, [])

    const handleConfiguration = (mId: string, fId: string) => {
        setModelId(mId)
        loadColumns(fId)
        localStorage.setItem('currentModelId', mId)
        localStorage.setItem('currentFileId', fId)
    }

    const loadColumns = async (fileId: string) => {
        try {
            const response = await dataAPI.getColumns(fileId)
            setColumns(response.columns)

            // Initialize feature values
            const initialFeatures: Record<string, any> = {}
            response.columns.forEach((col: any) => {
                initialFeatures[col.name] = col.dtype === 'int64' || col.dtype === 'float64' ? 0 : ''
            })
            setFeatures(initialFeatures)
        } catch (err) {
            setError('Failed to load columns')
        }
    }

    const handlePredict = async () => {
        if (!modelId) return

        setPredicting(true)
        setError(null)
        setPrediction(null)

        try {
            const result = await modelAPI.predict(modelId, features)
            setPrediction(result)
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to make prediction')
        } finally {
            setPredicting(false)
        }
    }

    return (
        <div className="max-w-6xl mx-auto space-y-8">
            <div>
                <h1 className="text-3xl font-black text-black italic">Explain Predictions</h1>
                <p className="text-lg text-gray-600">
                    Make predictions and understand the model's reasoning
                </p>
            </div>

            {/* Configuration */}
            {!modelId ? (
                <div className="card-custom p-6 bg-blue-50 border-blue-100">
                    <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
                        <span className="bg-blue-600 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs">1</span>
                        Select Model & Data
                    </h2>
                    <div className="grid md:grid-cols-2 gap-4">
                        <div>
                            <label className="label-custom">Select Model</label>
                            <select
                                className="input-custom"
                                onChange={(e) => {
                                    const m = models.find(m => m.model_id === e.target.value)
                                    if (m) {
                                        // Auto-select associated project/file if possible, or just set model
                                        // setModelId(m.model_id) // Don't set immediately, let user confirm
                                    }
                                }}
                                id="model-select"
                            >
                                <option value="">Select a model...</option>
                                {models.map(m => (
                                    <option key={m.model_id} value={m.model_id}>
                                        {m.model_type} ({m.model_id.slice(0, 8)})
                                    </option>
                                ))}
                            </select>
                        </div>
                        <div>
                            <label className="label-custom">Select Dataset (for Features)</label>
                            <select
                                className="input-custom"
                                id="file-select"
                            >
                                <option value="">Select a dataset...</option>
                                {datasets.map(d => (
                                    <option key={d.file_id} value={d.file_id}>
                                        {d.filename}
                                    </option>
                                ))}
                            </select>
                        </div>
                    </div>
                    <button
                        className="btn-primary mt-4 w-full"
                        onClick={() => {
                            const mSelect = document.getElementById('model-select') as HTMLSelectElement
                            const fSelect = document.getElementById('file-select') as HTMLSelectElement
                            if (mSelect.value && fSelect.value) {
                                handleConfiguration(mSelect.value, fSelect.value)
                            }
                        }}
                    >
                        Start Explaining →
                    </button>
                </div>
            ) : (
                <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg border border-gray-200">
                    <div>
                        <span className="text-xs font-bold text-gray-500 uppercase">Active Configuration</span>
                        <div className="font-medium text-sm">
                            Model: <span className="font-mono">{modelId.slice(0, 8)}</span> •
                            Data loaded
                        </div>
                    </div>
                    <button
                        onClick={() => {
                            setModelId(null)
                            setColumns([])
                            localStorage.removeItem('currentModelId')
                        }}
                        className="text-sm text-red-600 hover:text-red-700 font-medium"
                    >
                        Change
                    </button>
                </div>
            )}

            {/* Input Form */}
            {modelId && (
                <div className="card-custom p-6">
                    <h2 className="text-2xl font-bold mb-6">Make New Prediction</h2>

                    <div className="grid md:grid-cols-2 gap-4 mb-6">
                        {columns.map((col) => (
                            <div key={col.name}>
                                <label className="block text-sm font-medium mb-2">
                                    {col.name}
                                    <span className="text-gray-500 text-xs ml-2">({col.dtype})</span>
                                </label>
                                <input
                                    type={col.dtype.includes('int') || col.dtype.includes('float') ? 'number' : 'text'}
                                    step={col.dtype.includes('float') ? '0.01' : '1'}
                                    value={features[col.name] || ''}
                                    onChange={(e) => setFeatures({
                                        ...features,
                                        [col.name]: col.dtype.includes('int') || col.dtype.includes('float')
                                            ? parseFloat(e.target.value)
                                            : e.target.value
                                    })}
                                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:border-black"
                                />
                            </div>
                        ))}
                    </div>

                    <button
                        onClick={handlePredict}
                        disabled={predicting}
                        className="btn-primary w-full py-3 disabled:opacity-50 flex items-center justify-center gap-2"
                    >
                        {predicting ? (
                            <>
                                <Loader2 className="w-5 h-5 animate-spin" />
                                Predicting...
                            </>
                        ) : (
                            'Get Prediction & Explanation'
                        )}
                    </button>
                </div>
            )}

            {error && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-800">
                    <strong>Error:</strong> {error}
                </div>
            )}

            {/* Prediction Result */}
            {prediction && (
                <div className="card-custom p-6 space-y-6">
                    <h2 className="text-2xl font-bold">Prediction Result</h2>

                    {/* Main Prediction */}
                    <div className="p-6 bg-green-50 border-2 border-green-500 rounded-lg text-center">
                        <div className="text-sm text-green-700 font-medium mb-2">PREDICTED VALUE</div>
                        <div className="text-4xl font-bold text-green-900">
                            {Array.isArray(prediction.prediction)
                                ? prediction.prediction[0].toFixed(2)
                                : prediction.prediction}
                        </div>
                        {prediction.confidence && (
                            <div className="text-sm text-green-700 mt-2">
                                Confidence: {(prediction.confidence[0] * 100).toFixed(1)}%
                            </div>
                        )}
                    </div>

                    {/* Feature Contributions */}
                    {prediction.feature_contributions && (
                        <div>
                            <h3 className="text-xl font-bold mb-4">Feature Contributions</h3>
                            <div className="space-y-2">
                                {Object.entries(prediction.feature_contributions)
                                    .sort((a: any, b: any) => b[1].importance - a[1].importance)
                                    .slice(0, 10)
                                    .map(([feature, info]: [string, any]) => (
                                        <div key={feature} className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg">
                                            <div className="w-40 text-sm font-medium truncate">{feature}</div>
                                            <div className="flex-1">
                                                <div className="text-xs text-gray-600 mb-1">
                                                    Value: {typeof info.value === 'number' ? info.value.toFixed(2) : info.value}
                                                </div>
                                                <div className="bg-gray-200 rounded-full h-4 overflow-hidden">
                                                    <div
                                                        className="bg-black h-full"
                                                        style={{ width: `${info.importance * 100}%` }}
                                                    />
                                                </div>
                                            </div>
                                            <div className="text-sm font-bold w-16 text-right">
                                                {(info.importance * 100).toFixed(1)}%
                                            </div>
                                        </div>
                                    ))}
                            </div>
                        </div>
                    )}

                    {/* Natural Language Explanation */}
                    {prediction.natural_language && (
                        <div>
                            <h3 className="text-xl font-bold mb-4">Explanation</h3>
                            <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg">
                                <pre className="whitespace-pre-wrap font-sans text-blue-900">
                                    {prediction.natural_language}
                                </pre>
                            </div>
                        </div>
                    )}

                    {/* SHAP Values */}
                    {prediction.shap_values && (
                        <div>
                            <h3 className="text-xl font-bold mb-4">SHAP Values (Feature Impact)</h3>
                            <div className="space-y-2">
                                {Object.entries(prediction.shap_values)
                                    .sort((a: any, b: any) => Math.abs(b[1]) - Math.abs(a[1]))
                                    .slice(0, 10)
                                    .map(([feature, value]: [string, any]) => (
                                        <div key={feature} className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg">
                                            <div className="w-40 text-sm font-medium truncate">{feature}</div>
                                            <div className="flex-1 flex items-center gap-2">
                                                <div className="flex-1 h-6 bg-gray-200 rounded relative">
                                                    <div
                                                        className={`absolute h-full ${value > 0 ? 'bg-blue-500' : 'bg-red-500'}`}
                                                        style={{
                                                            width: `${Math.abs(value) * 50}%`,
                                                            [value > 0 ? 'left' : 'right']: '50%'
                                                        }}
                                                    />
                                                    <div className="absolute left-1/2 top-0 bottom-0 w-px bg-black" />
                                                </div>
                                            </div>
                                            <div className={`text-sm font-bold w-20 text-right ${value > 0 ? 'text-blue-600' : 'text-red-600'}`}>
                                                {value > 0 ? '↑' : '↓'} {Math.abs(value).toFixed(3)}
                                            </div>
                                        </div>
                                    ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            <button
                onClick={() => router.push('/trust')}
                className="btn-primary w-full py-4 text-lg"
            >
                Next: Trust Monitor →
            </button>
        </div>
    )
}