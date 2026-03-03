'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { modelAPI, dataAPI } from '@/lib/api'
import { Loader2, Brain, Database, Target, Info } from 'lucide-react'

export default function ExplainPage() {
    const router = useRouter()

    // Committed (active) configuration
    const [modelId, setModelId] = useState<string | null>(null)
    const [activeFileId, setActiveFileId] = useState<string | null>(null)
    const [targetColumn, setTargetColumn] = useState<string>('')
    const [modelType, setModelType] = useState<string>('')

    // Dropdown selections (before committing)
    const [selectedModelId, setSelectedModelId] = useState<string>('')
    const [selectedFileId, setSelectedFileId] = useState<string>('')

    const [columns, setColumns] = useState<any[]>([])         // only feature columns (not target)
    const [features, setFeatures] = useState<Record<string, any>>({})
    const [predicting, setPredicting] = useState(false)
    const [prediction, setPrediction] = useState<any>(null)
    const [error, setError] = useState<string | null>(null)
    const [configLoading, setConfigLoading] = useState(false)
    const [loadingData, setLoadingData] = useState(true)

    const [models, setModels] = useState<any[]>([])
    const [datasets, setDatasets] = useState<any[]>([])

    useEffect(() => {
        const initialize = async () => {
            setLoadingData(true)
            try {
                const [modelsData, datasetsData] = await Promise.all([
                    modelAPI.listModels(),
                    dataAPI.listDatasets('all')
                ])
                const mArr = modelsData || []
                const dArr = datasetsData || []
                setModels(mArr)
                setDatasets(dArr)

                // Pre-select from localStorage
                const storedModelId = localStorage.getItem('currentModelId') || ''
                const storedFileId = localStorage.getItem('currentFileId') || ''

                const validModel = storedModelId && mArr.some((m: any) => m.model_id === storedModelId)
                const validFile = storedFileId && dArr.some((d: any) => d.file_id === storedFileId)

                if (validModel) setSelectedModelId(storedModelId)
                else if (mArr.length > 0) setSelectedModelId(mArr[0].model_id)

                if (validFile) setSelectedFileId(storedFileId)
                else if (dArr.length > 0) setSelectedFileId(dArr[0].file_id)
            } catch (err) {
                console.error('Failed to load assets', err)
                setError('Failed to load models or datasets')
            } finally {
                setLoadingData(false)
            }
        }
        initialize()
    }, [])

    const handleStartExplaining = async () => {
        if (!selectedModelId || !selectedFileId) {
            setError('Please select both a model and a dataset.')
            return
        }
        setError(null)
        setConfigLoading(true)
        try {
            // Fetch model info (for feature_columns + target_column) AND dataset columns in parallel
            const [modelInfo, colResponse] = await Promise.all([
                modelAPI.getModelInfo(selectedModelId),
                dataAPI.getColumns(selectedFileId)
            ])

            const allCols: any[] = colResponse.columns || []
            const target: string = modelInfo?.target_column || ''
            const featureCols: string[] = modelInfo?.feature_columns || []
            const mType: string = modelInfo?.model_type || models.find((m: any) => m.model_id === selectedModelId)?.model_type || ''

            setTargetColumn(target)
            setModelType(mType)

            // Filter to only the columns the model was actually trained on
            // If feature_columns is available, use it; otherwise exclude target from all cols
            let filteredCols: any[]
            if (featureCols.length > 0) {
                filteredCols = featureCols.map((name: string) => {
                    const found = allCols.find((c: any) => c.name === name)
                    return found || { name, dtype: 'object' }
                })
            } else {
                filteredCols = allCols.filter((c: any) => c.name !== target)
            }

            setColumns(filteredCols)

            // Initialize feature values
            const initialFeatures: Record<string, any> = {}
            filteredCols.forEach((col: any) => {
                initialFeatures[col.name] = col.dtype === 'int64' || col.dtype === 'float64' ? 0 : ''
            })
            setFeatures(initialFeatures)

            setModelId(selectedModelId)
            setActiveFileId(selectedFileId)
            localStorage.setItem('currentModelId', selectedModelId)
            localStorage.setItem('currentFileId', selectedFileId)
        } catch (e: any) {
            setError('Failed to load model or dataset info: ' + (e?.response?.data?.detail || e?.message || 'Unknown error'))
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

                    {loadingData ? (
                        <div className="flex items-center gap-3 py-6 justify-center text-gray-500">
                            <Loader2 className="w-5 h-5 animate-spin" />
                            <span className="font-medium">Loading models and datasets...</span>
                        </div>
                    ) : (
                        <>
                            <div className="grid md:grid-cols-2 gap-4">
                                <div>
                                    <label className="label-custom flex items-center gap-2 mb-1">
                                        <Brain className="w-4 h-4 text-blue-600" /> Select Model
                                    </label>
                                    <select
                                        className="input-custom"
                                        value={selectedModelId}
                                        onChange={(e) => setSelectedModelId(e.target.value)}
                                    >
                                        <option value="">Select a model...</option>
                                        {models.map(m => (
                                            <option key={m.model_id} value={m.model_id}>
                                                {m.model_type} — {m.model_id.slice(0, 8)}
                                                {m.target_column ? ` (target: ${m.target_column})` : ''}
                                            </option>
                                        ))}
                                    </select>
                                    {models.length === 0 && (
                                        <p className="text-xs text-orange-600 mt-1 font-medium">No trained models found. Train a model first.</p>
                                    )}
                                </div>
                                <div>
                                    <label className="label-custom flex items-center gap-2 mb-1">
                                        <Database className="w-4 h-4 text-blue-600" /> Select Dataset (for Features)
                                    </label>
                                    <select
                                        className="input-custom"
                                        value={selectedFileId}
                                        onChange={(e) => setSelectedFileId(e.target.value)}
                                    >
                                        <option value="">Select a dataset...</option>
                                        {datasets.map(d => (
                                            <option key={d.file_id} value={d.file_id}>
                                                {d.filename}
                                            </option>
                                        ))}
                                    </select>
                                    {datasets.length === 0 && (
                                        <p className="text-xs text-orange-600 mt-1 font-medium">No datasets found. Upload a dataset first.</p>
                                    )}
                                </div>
                            </div>

                            {error && (
                                <div className="mt-3 text-sm text-red-600 font-medium bg-red-50 border border-red-200 rounded-lg px-4 py-2">
                                    {error}
                                </div>
                            )}

                            <button
                                className="btn-primary mt-4 w-full py-3 flex items-center justify-center gap-2 disabled:opacity-50"
                                disabled={!selectedModelId || !selectedFileId || configLoading}
                                onClick={handleStartExplaining}
                            >
                                {configLoading ? (
                                    <><Loader2 className="w-4 h-4 animate-spin" /> Loading columns...</>
                                ) : (
                                    'Start Explaining →'
                                )}
                            </button>
                        </>
                    )}
                </div>
            ) : (
                <div className="flex items-center justify-between p-4 bg-emerald-50 rounded-lg border border-emerald-200">
                    <div className="space-y-1">
                        <span className="text-xs font-bold text-emerald-700 uppercase tracking-widest">Active Configuration</span>
                        <div className="flex items-center gap-4 text-sm font-medium">
                            <span className="flex items-center gap-1.5">
                                <Brain className="w-3.5 h-3.5 text-blue-500" />
                                {modelType || 'Model'} — <span className="font-mono text-xs">{modelId!.slice(0, 8)}</span>
                            </span>
                            <span className="text-gray-300">|</span>
                            <span className="flex items-center gap-1.5">
                                <Database className="w-3.5 h-3.5 text-emerald-600" />
                                {datasets.find(d => d.file_id === activeFileId)?.filename || 'Dataset loaded'}
                            </span>
                            {targetColumn && (
                                <>
                                    <span className="text-gray-300">|</span>
                                    <span className="flex items-center gap-1.5">
                                        <Target className="w-3.5 h-3.5 text-purple-500" />
                                        Predicting: <strong className="text-purple-700">{targetColumn}</strong>
                                    </span>
                                </>
                            )}
                            <span className="flex items-center gap-1.5 text-emerald-600">
                                <Info className="w-3.5 h-3.5" />
                                {columns.length} feature{columns.length !== 1 ? 's' : ''}
                            </span>
                        </div>
                    </div>
                    <button
                        onClick={() => {
                            setModelId(null)
                            setActiveFileId(null)
                            setColumns([])
                            setPrediction(null)
                            setError(null)
                            setTargetColumn('')
                            setModelType('')
                        }}
                        className="text-sm text-red-600 hover:text-red-700 font-medium shrink-0 ml-4"
                    >
                        Change
                    </button>
                </div>
            )}

            {/* Input Form */}
            {modelId && (
                <div className="card-custom p-6">
                    <div className="flex items-center justify-between mb-6">
                        <h2 className="text-2xl font-bold">Make New Prediction</h2>
                        {targetColumn && (
                            <div className="flex items-center gap-2 px-3 py-1.5 bg-purple-50 border border-purple-200 rounded-lg text-sm font-bold text-purple-700">
                                <Target className="w-4 h-4" />
                                Predicting: {targetColumn}
                            </div>
                        )}
                    </div>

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

            {modelId && error && (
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