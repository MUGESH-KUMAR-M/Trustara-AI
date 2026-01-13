'use client'

import React, { useState } from 'react'
import { X, Activity, AlertTriangle, CheckCircle, BarChart2 } from 'lucide-react'
import { dataAPI } from '@/lib/api'
import DatasetSelector from './DatasetSelector'

interface DriftAnalysisModalProps {
    isOpen: boolean
    onClose: () => void
    currentFileId: string
}

export default function DriftAnalysisModal({
    isOpen,
    onClose,
    currentFileId
}: DriftAnalysisModalProps) {
    const [baselineId, setBaselineId] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<any>(null)
    const [error, setError] = useState<string | null>(null)

    const handleAnalyze = async () => {
        if (!baselineId) return
        setLoading(true)
        setError(null)
        try {
            const data = await dataAPI.checkDrift(currentFileId, baselineId)
            setResult(data)
        } catch (err: any) {
            console.error("Drift check failed:", err)
            setError(err.message || "Failed to analyze drift")
        } finally {
            setLoading(false)
        }
    }

    const reset = () => {
        setResult(null)
        setBaselineId(null)
        setError(null)
    }

    if (!isOpen) return null

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
            <div className="bg-[#1A1A1A] border border-white/10 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                {/* Header */}
                <div className="flex items-center justify-between p-6 border-b border-white/10 bg-white/5">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-purple-500/20 rounded-lg">
                            <Activity className="w-6 h-6 text-purple-400" />
                        </div>
                        <div>
                            <h2 className="text-xl font-bold text-white">Neural Drift Analysis</h2>
                            <p className="text-sm text-gray-400">Compare data distributions against a baseline</p>
                        </div>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-400 hover:text-white hover:bg-white/10 rounded-lg transition-colors"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>

                {/* Content */}
                <div className="p-6 max-h-[70vh] overflow-y-auto">
                    {error && (
                        <div className="mb-6 p-4 bg-red-500/10 border border-red-500/20 rounded-xl flex items-center gap-3 text-red-400">
                            <AlertTriangle className="w-5 h-5" />
                            <span>{error}</span>
                        </div>
                    )}

                    {!result ? (
                        <div className="space-y-6">
                            <div>
                                <label className="block text-sm font-medium text-gray-300 mb-2">
                                    Select Baseline Dataset
                                </label>
                                <p className="text-sm text-gray-500 mb-4">
                                    Choose a reference dataset (e.g., training data) to check for distribution shifts.
                                </p>
                                <div className="border border-white/10 rounded-xl overflow-hidden invert">
                                    <DatasetSelector
                                        onSelect={(fileId) => setBaselineId(fileId)}
                                    />
                                </div>
                            </div>

                            <div className="flex justify-end pt-4">
                                <button
                                    onClick={handleAnalyze}
                                    disabled={!baselineId || loading}
                                    className="px-6 py-3 bg-gradient-to-r from-purple-500 to-blue-500 hover:from-purple-600 hover:to-blue-600 text-white font-semibold rounded-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 transition-all shadow-lg hover:shadow-purple-500/25"
                                >
                                    {loading ? (
                                        <>
                                            <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                            Analyzing...
                                        </>
                                    ) : (
                                        <>
                                            <Activity className="w-5 h-5" />
                                            Run Drift Analysis
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>
                    ) : (
                        <div className="space-y-6">
                            {/* Result Summary */}
                            <div className={`p-6 rounded-xl border ${result.drift_detected ? 'bg-amber-500/10 border-amber-500/30' : 'bg-green-500/10 border-green-500/30'}`}>
                                <div className="flex items-center gap-4">
                                    <div className={`p-3 rounded-full ${result.drift_detected ? 'bg-amber-500/20 text-amber-400' : 'bg-green-500/20 text-green-400'}`}>
                                        {result.drift_detected ? <AlertTriangle className="w-8 h-8" /> : <CheckCircle className="w-8 h-8" />}
                                    </div>
                                    <div>
                                        <h3 className={`text-xl font-bold ${result.drift_detected ? 'text-amber-400' : 'text-green-400'}`}>
                                            {result.drift_detected ? 'Drift Detected' : 'No Significant Drift'}
                                        </h3>
                                        <p className="text-gray-300 mt-1">
                                            {result.drift_detected
                                                ? "Significant distribution shifts were found in the dataset compared to the baseline."
                                                : "The dataset's distribution matches the baseline within configured thresholds."
                                            }
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {/* Feature Breakdown */}
                            {result.features && (
                                <div className="bg-white/5 rounded-xl border border-white/10 overflow-hidden">
                                    <div className="p-4 border-b border-white/10 bg-white/5 flex items-center justify-between">
                                        <h4 className="font-semibold text-white flex items-center gap-2">
                                            <BarChart2 className="w-4 h-4 text-gray-400" />
                                            Feature Drift Scores
                                        </h4>
                                        <span className="text-xs text-gray-400">Lower is better</span>
                                    </div>
                                    <div className="divide-y divide-white/10">
                                        {Object.entries(result.features).map(([feature, score]: [string, any]) => (
                                            <div key={feature} className="p-4 flex items-center justify-between hover:bg-white/5 transition-colors">
                                                <span className="text-sm text-gray-300 font-medium">{feature}</span>
                                                <div className="flex items-center gap-4">
                                                    <div className="w-32 h-2 bg-gray-700 rounded-full overflow-hidden">
                                                        <div
                                                            className={`h-full rounded-full ${Number(score) > 0.1 ? 'bg-amber-500' : 'bg-green-500'}`}
                                                            style={{ width: `${Math.min(Number(score) * 100, 100)}%` }}
                                                        />
                                                    </div>
                                                    <span className={`text-sm font-mono ${Number(score) > 0.1 ? 'text-amber-400' : 'text-gray-400'}`}>
                                                        {Number(score).toFixed(4)}
                                                    </span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            <div className="flex justify-between pt-4">
                                <button
                                    onClick={reset}
                                    className="px-4 py-2 text-gray-300 hover:text-white transition-colors"
                                >
                                    Analyze Another
                                </button>
                                <button
                                    onClick={onClose}
                                    className="px-6 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors border border-white/10"
                                >
                                    Close
                                </button>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}
