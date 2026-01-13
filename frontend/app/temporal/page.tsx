'use client'

import { useState, useEffect } from 'react'
import { temporalAPI, modelAPI } from '@/lib/api'
import { Clock, TrendingUp, Zap, Activity, AlertCircle, Loader2, Sparkles, History } from 'lucide-react'
import dynamic from 'next/dynamic'

const Plot = dynamic(() => import('react-plotly.js'), { ssr: false })

export default function TemporalPage() {
    const [models, setModels] = useState<any[]>([])
    const [selectedModel, setSelectedModel] = useState<string>('')
    const [evolution, setEvolution] = useState<any>(null)
    const [consistency, setConsistency] = useState<any>(null)
    const [criticalMoments, setCriticalMoments] = useState<any[]>([])
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)

    useEffect(() => {
        modelAPI.listModels().then(data => {
            setModels(data || [])
        })
    }, [])

    const handleAnalyze = async () => {
        if (!selectedModel) return
        setLoading(true)
        try {
            const [evolData, consData, critData] = await Promise.all([
                temporalAPI.getEvolution(selectedModel),
                temporalAPI.getConsistency(selectedModel),
                temporalAPI.getCriticalMoments(selectedModel)
            ])
            setEvolution(evolData)
            setConsistency(consData)
            setCriticalMoments(critData.critical_moments || [])
            setError(null)
        } catch (err: any) {
            console.error('Temporal analysis failed:', err)
            setError(err.response?.data?.detail || 'Temporal tracking data not found for this model.')
            setEvolution(null)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="container-custom py-8">
            <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
                <div>
                    <h1 className="text-3xl font-black text-black italic">Temporal Investigation</h1>
                    <p className="text-gray-500 font-medium max-w-2xl">
                        Track and visualize how your model's logical foundation evolves across training iterations.
                    </p>
                </div>

                <div className="flex items-center gap-3">
                    <select
                        className="input-custom min-w-[250px]"
                        value={selectedModel}
                        onChange={(e) => setSelectedModel(e.target.value)}
                    >
                        <option value="">Select Trained Model...</option>
                        {models.map(m => (
                            <option key={m.model_id} value={m.model_id}>
                                {m.name || (m.model_id ? m.model_id.slice(0, 8) : 'Unknown Model')}
                            </option>
                        ))}
                    </select>
                    <button
                        onClick={handleAnalyze}
                        disabled={!selectedModel || loading}
                        className="btn-primary py-3 px-6 flex items-center gap-2 group whitespace-nowrap"
                    >
                        {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <TrendingUp className="w-5 h-5 group-hover:scale-110 transition-transform" />}
                        Analyze Evolution
                    </button>
                </div>
            </div>

            {error && (
                <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 animate-in fade-in duration-300">
                    <AlertCircle className="w-5 h-5 flex-shrink-0" />
                    <div className="font-bold">{error}</div>
                </div>
            )}

            {!evolution && !loading && (
                <div className="card-custom p-20 text-center bg-gray-50/50 border-2 border-dashed border-gray-200">
                    <History className="w-20 h-20 text-gray-300 mx-auto mb-6" />
                    <h2 className="text-2xl font-black text-gray-700 mb-2">Historical Logic Mapping</h2>
                    <p className="text-gray-500 max-w-md mx-auto font-medium">
                        Select a model to visualize its decision-making evolution. This requires temporal tracking to have been enabled during training.
                    </p>
                </div>
            )}

            {loading && (
                <div className="flex flex-col items-center justify-center py-32 animate-pulse">
                    <Sparkles className="w-16 h-16 text-blue-500 mb-6 animate-bounce" />
                    <h3 className="text-2xl font-bold text-gray-800">Reconstructing Model History...</h3>
                    <p className="text-gray-500 mt-2 font-medium">Analyzing SHAP tensors and logic stability</p>
                </div>
            )}

            {evolution && (
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 animate-in fade-in duration-700">
                    {/* Main Visualization */}
                    <div className="lg:col-span-2 space-y-8">
                        <div className="card-custom p-6 shadow-xl">
                            <div className="flex items-center justify-between mb-6">
                                <h3 className="text-2xl font-bold flex items-center gap-2">
                                    <Activity className="w-6 h-6 text-green-500" />
                                    Logic Stability Map
                                </h3>
                            </div>
                            <div className="h-[400px] bg-gray-50 rounded-2xl flex items-center justify-center border border-gray-100 italic text-gray-400">
                                [交互式 SHAP 进化图谱 - Plotly 渲染区域]
                            </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                            <div className="card-custom p-6 bg-blue-600 text-white shadow-lg overflow-hidden relative">
                                <Zap className="absolute -right-4 -bottom-4 w-32 h-32 text-blue-500 opacity-30" />
                                <h4 className="text-blue-100 font-bold uppercase tracking-wider text-xs mb-2">Consistency Score</h4>
                                <div className="text-5xl font-black mb-2">{(consistency?.consistency_score * 100).toFixed(1)}%</div>
                                <p className="text-blue-100 text-sm font-medium">{consistency?.interpretation}</p>
                            </div>

                            <div className="card-custom p-6 shadow-lg">
                                <h4 className="text-gray-400 font-bold uppercase tracking-wider text-xs mb-4">Meta Data</h4>
                                <div className="space-y-4">
                                    <div className="flex justify-between items-center pb-2 border-b border-gray-50">
                                        <span className="text-gray-600 font-bold">Total Epochs tracked</span>
                                        <span className="font-black text-gray-800">{consistency?.total_epochs}</span>
                                    </div>
                                    <div className="flex justify-between items-center pb-2 border-b border-gray-50">
                                        <span className="text-gray-600 font-bold">Evolution Variance</span>
                                        <span className="font-black text-gray-800">LOW</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Critical Moments Sidebar */}
                    <div className="lg:col-span-1 space-y-6">
                        <div className="card-custom p-6 h-full shadow-lg">
                            <h3 className="text-xl font-bold mb-6 flex items-center gap-2">
                                <AlertCircle className="w-5 h-5 text-red-500" />
                                Critical Shift Moments
                            </h3>

                            <div className="space-y-4">
                                {criticalMoments.length > 0 ? criticalMoments.map((moment, i) => (
                                    <div key={i} className="p-4 bg-gray-50 rounded-xl border-l-4 border-l-red-400 hover:bg-white transition-all shadow-sm">
                                        <div className="font-black text-gray-800 mb-1 leading-tight">Epoch {moment.epoch}</div>
                                        <div className="text-sm text-gray-500 font-medium line-clamp-2">
                                            Major shift in {moment.feature} logic detected. Stability dropped by {moment.delta.toFixed(2)}.
                                        </div>
                                    </div>
                                )) : (
                                    <div className="text-center py-12 text-gray-400 font-bold italic">
                                        No critical leaps detected. Model logic evolved linearly.
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            )}
            <button
                onClick={() => window.location.href = '/explain'}
                className="btn-primary w-full py-4 text-lg mt-8 mb-12"
            >
                Next: Explain Predictions →
            </button>
        </div>
    )
}
