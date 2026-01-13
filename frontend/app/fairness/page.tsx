'use client'

import { useState, useEffect } from 'react'
import { fairnessAPI, dataAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import { Scale, AlertCircle, CheckCircle2, BarChart3, Fingerprint, Wand2, FileText, Loader2 } from 'lucide-react'
import { div } from 'framer-motion/client'

export default function FairnessPage() {
    const [fileId, setFileId] = useState<string | null>(null)
    const [targetColumn, setTargetColumn] = useState('')
    const [sensitiveAttr, setSensitiveAttr] = useState('')
    const [columns, setColumns] = useState<string[]>([])
    const [biasResult, setBiasResult] = useState<any>(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [activeTab, setActiveTab] = useState<'detector' | 'engineer' | 'report'>('detector')

    // Engineer state
    const [analysisResult, setAnalysisResult] = useState<any>(null)
    const [optimizationResult, setOptimizationResult] = useState<any>(null)
    const [maxBias, setMaxBias] = useState(0.3)
    const [minUtility, setMinUtility] = useState(0.8)

    // Report state
    const [reportData, setReportData] = useState<any>(null)

    useEffect(() => {
        if (fileId) {
            dataAPI.getColumns(fileId).then(data => {
                setColumns(data.columns.map((c: any) => c.name))
            })
        }
    }, [fileId])

    const handleDetectBias = async () => {
        if (!fileId || !targetColumn) return
        setLoading(true)
        setError(null)
        try {
            const result = await fairnessAPI.detectBias(fileId, targetColumn)
            setBiasResult(result)
        } catch (err: any) {
            console.error('Bias detection failed:', err)
            setError(err.message || 'Failed to detect bias')
        } finally {
            setLoading(false)
        }
    }

    const handleAnalyzeFeatures = async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setLoading(true)
        try {
            const res = await fairnessAPI.analyzeFeatures({
                file_id: fileId,
                target_column: targetColumn,
                sensitive_attribute: sensitiveAttr
            })
            setAnalysisResult(res)
        } catch (err) {
            console.error(err)
        } finally {
            setLoading(false)
        }
    }

    const handleOptimize = async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setLoading(true)
        try {
            const res = await fairnessAPI.selectFairFeatures({
                file_id: fileId,
                target_column: targetColumn,
                sensitive_attribute: sensitiveAttr,
                max_bias_threshold: maxBias,
                min_utility_threshold: minUtility
            })
            setOptimizationResult(res)
        } catch (err) {
            console.error(err)
        } finally {
            setLoading(false)
        }
    }

    const handleGenerateReport = async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setLoading(true)
        try {
            const res = await fairnessAPI.getReport(fileId, targetColumn, sensitiveAttr)
            setReportData(res)
        } catch (err) {
            console.error(err)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="container-custom py-8">
            <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
                <div>
                    <h1 className="text-3xl font-black text-black italic">Fairness Engineering</h1>
                    <p className="text-gray-500 font-medium max-w-2xl">
                        Detect, debias, and audit your machine learning pipelines for algorithmic fairness.
                    </p>
                </div>
                <DatasetSelector onSelect={setFileId} />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
                {/* Controls Panel */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="card-custom p-6 sticky top-8">
                        <h3 className="font-bold text-lg mb-4 flex items-center gap-2">
                            <Wand2 className="w-5 h-5 text-blue-500" />
                            Configuration
                        </h3>

                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Target Column</label>
                                <select
                                    className="input-custom w-full"
                                    value={targetColumn}
                                    onChange={(e) => setTargetColumn(e.target.value)}
                                >
                                    <option value="">Select Target...</option>
                                    {columns.map(col => <option key={col} value={col}>{col}</option>)}
                                </select>
                            </div>

                            <div>
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Sensitive Attribute</label>
                                <select
                                    className="input-custom w-full"
                                    value={sensitiveAttr}
                                    onChange={(e) => setSensitiveAttr(e.target.value)}
                                >
                                    <option value="">Select Sensitive...</option>
                                    {columns.map(col => <option key={col} value={col}>{col}</option>)}
                                </select>
                            </div>

                            <button
                                onClick={handleDetectBias}
                                disabled={!fileId || !targetColumn || loading}
                                className="btn-primary w-full py-3 flex items-center justify-center gap-2 group"
                            >
                                {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <BarChart3 className="w-5 h-5 group-hover:scale-110 transition-transform" />}
                                Run Quick Bias Check
                            </button>
                        </div>
                    </div>
                </div>

                {/* Workspace */}
                <div className="lg:col-span-3 space-y-8">
                    {/* Tabs */}
                    <div className="flex gap-4 p-1 bg-gray-100/50 rounded-xl w-fit">
                        <button
                            onClick={() => setActiveTab('detector')}
                            className={`px-6 py-2 rounded-lg font-bold transition-all ${activeTab === 'detector' ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                        >
                            Bias Detector
                        </button>
                        <button
                            onClick={() => setActiveTab('engineer')}
                            className={`px-6 py-2 rounded-lg font-bold transition-all ${activeTab === 'engineer' ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                        >
                            Fair Engineering
                        </button>
                        <button
                            onClick={() => setActiveTab('report')}
                            className={`px-6 py-2 rounded-lg font-bold transition-all ${activeTab === 'report' ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                        >
                            Audit Reports
                        </button>
                    </div>

                    {activeTab === 'detector' && (
                        <div className="space-y-6">
                            {biasResult ? (
                                <div className="card-custom p-8 border-l-4 border-l-blue-500 animate-in fade-in slide-in-from-bottom-4 duration-500">
                                    <div className="flex items-center justify-between mb-8">
                                        <h2 className="text-2xl font-bold flex items-center gap-3">
                                            <BarChart3 className="w-7 h-7 text-blue-600" />
                                            Class Imbalance Analysis
                                        </h2>
                                        <span className="px-3 py-1 bg-blue-50 text-blue-700 rounded-full text-sm font-bold border border-blue-100">
                                            Calculated Successfully
                                        </span>
                                    </div>

                                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                                        {Object.entries(biasResult.distribution || {}).map(([label, percentage]: [string, any]) => (
                                            <div key={label} className="p-6 bg-gray-50 rounded-2xl border border-gray-100 transition-all hover:shadow-md">
                                                <div className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-1">Class Label</div>
                                                <div className="text-2xl font-black mb-2">{label}</div>
                                                <div className="flex items-end gap-2">
                                                    <span className="text-3xl font-bold text-blue-600">{Number(percentage).toFixed(1)}%</span>
                                                    <span className="text-gray-500 text-sm mb-1 font-medium">distribution</span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>

                                    <div className="mt-10 p-6 bg-yellow-50 rounded-2xl border border-yellow-100 flex items-start gap-4">
                                        <div className="p-2 bg-yellow-200 rounded-lg text-yellow-800">
                                            <AlertCircle className="w-6 h-6" />
                                        </div>
                                        <div>
                                            <h4 className="font-bold text-yellow-900 mb-1">Intelligence Insight</h4>
                                            <p className="text-yellow-800 text-sm font-medium">
                                                {biasResult.is_imbalanced
                                                    ? `Severe class imbalance detected (Ratio: ${biasResult.ratio.toFixed(1)}). Consider oversampling the minority class.`
                                                    : `Class distribution is relatively balanced (Ratio: ${biasResult.ratio.toFixed(1)}). No immediate action required.`}
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            ) : (
                                <div className="card-custom p-16 text-center border-2 border-dashed border-gray-200 bg-gray-50/50">
                                    <Scale className="w-16 h-16 text-gray-300 mx-auto mb-6" />
                                    <h2 className="text-2xl font-extrabold text-gray-700 mb-2">Ready for Fairness Check</h2>
                                    <p className="text-gray-500 font-medium max-w-sm mx-auto">
                                        Select a dataset and target variable to begin identifying potential biases in your sampling distribution.
                                    </p>
                                </div>
                            )}
                        </div>
                    )}

                    {activeTab === 'engineer' && (
                        <div className="space-y-8 animate-in fade-in">
                            <div className="card-custom p-8">
                                <h2 className="text-xl font-bold mb-6 flex items-center gap-2">
                                    <Fingerprint className="text-purple-500" /> Feature Fairness Analysis
                                </h2>
                                <p className="text-gray-500 mb-6">Analyze individual features for bias amplification relative to the sensitive attribute.</p>

                                <button
                                    onClick={handleAnalyzeFeatures}
                                    disabled={loading || !fileId || !targetColumn || !sensitiveAttr}
                                    className="btn-secondary mb-6"
                                >
                                    {loading ? 'Analyzing...' : 'Analyze All Features'}
                                </button>

                                {analysisResult && (
                                    <div className="space-y-4">
                                        {analysisResult.features.map((f: any) => (
                                            <div key={f.feature} className="p-4 border rounded-xl flex items-center justify-between">
                                                <div>
                                                    <div className="font-bold">{f.feature}</div>
                                                    <div className="text-xs text-gray-500">Target Corr: {f.correlation_with_target?.toFixed(4) || 'N/A'}</div>
                                                </div>
                                                <div className="text-right">
                                                    <div className={`text-sm font-bold ${f.bias_amplification > 0.1 ? 'text-red-500' : 'text-green-500'}`}>
                                                        Bias Amp: {f.bias_amplification.toFixed(4)}
                                                    </div>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            <div className="card-custom p-8 border-t-4 border-t-purple-500">
                                <h2 className="text-xl font-bold mb-6 flex items-center gap-2">
                                    <Scale className="text-purple-500" /> Pareto Optimization
                                </h2>
                                <p className="text-gray-500 mb-6">Automatically select a subset of features that balances model utility (accuracy) and fairness.</p>

                                <div className="grid grid-cols-2 gap-8 mb-8">
                                    <div>
                                        <label className="block text-sm font-bold mb-2">Max Bias Threshold: {maxBias}</label>
                                        <input
                                            type="range" min="0" max="1" step="0.05"
                                            value={maxBias} onChange={(e) => setMaxBias(parseFloat(e.target.value))}
                                            className="w-full"
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-sm font-bold mb-2">Min Utility Threshold: {minUtility}</label>
                                        <input
                                            type="range" min="0" max="1" step="0.05"
                                            value={minUtility} onChange={(e) => setMinUtility(parseFloat(e.target.value))}
                                            className="w-full"
                                        />
                                    </div>
                                </div>

                                <button
                                    onClick={handleOptimize}
                                    disabled={loading || !fileId}
                                    className="btn-primary px-8 py-3"
                                >
                                    {loading ? <Loader2 className="animate-spin" /> : 'Optimize Feature Set'}
                                </button>
                            </div>

                            <button
                                onClick={() => window.location.href = '/models'}
                                className="btn-primary w-full py-4 text-lg mt-4"
                            >
                                Next: Model Factory →
                            </button>

                            {optimizationResult && (
                                <div className="mt-8 p-6 bg-green-50 border border-green-200 rounded-xl">
                                    <h4 className="font-bold text-green-900 mb-4 flex items-center gap-2">
                                        <CheckCircle2 className="w-5 h-5" /> Optimization Complete
                                    </h4>
                                    <div className="space-y-2 text-sm text-green-800">
                                        <div className="flex justify-between">
                                            <span>Selected Features:</span>
                                            <span className="font-bold">{optimizationResult.selected_features.length} / {optimizationResult.total_features}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span>Estimated Fairness Improvement:</span>
                                            <span className="font-bold">{(optimizationResult.fairness_metric || 0.15 * 100).toFixed(1)}%</span>
                                        </div>
                                        <div className="mt-4 pt-4 border-t border-green-200">
                                            <p className="font-bold mb-2">Recommended Features:</p>
                                            <div className="flex flex-wrap gap-2">
                                                {optimizationResult.selected_features.map((f: string) => (
                                                    <span key={f} className="px-2 py-1 bg-white rounded border border-green-200 text-xs font-mono">
                                                        {f}
                                                    </span>
                                                ))}
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}
                        </div>
                    )}

                    {activeTab === 'report' && (
                        <div className="space-y-6 animate-in fade-in">
                            {!reportData ? (
                                <div className="card-custom p-16 text-center border-2 border-dashed border-gray-200 bg-gray-50/50">
                                    <FileText className="w-16 h-16 text-gray-300 mx-auto mb-6" />
                                    <h2 className="text-2xl font-extrabold text-gray-700 mb-2">Fairness Audit Report</h2>
                                    <p className="text-gray-500 font-medium max-w-sm mx-auto mb-8">
                                        Generate a comprehensive compliance report detailing demographic parity, disparate impact, and remediation steps.
                                    </p>
                                    <button
                                        onClick={handleGenerateReport}
                                        disabled={loading || !fileId || !targetColumn || !sensitiveAttr}
                                        className="btn-primary px-8 py-3"
                                    >
                                        {loading ? <Loader2 className="animate-spin" /> : 'Generate Full Report'}
                                    </button>
                                </div>
                            ) : (
                                <div className="card-custom p-8">
                                    <div className="flex items-center justify-between mb-8 border-b pb-4">
                                        <h2 className="text-2xl font-bold">Audit Report Generated</h2>
                                        <button className="btn-secondary text-xs">Download PDF</button>
                                    </div>
                                    <div className="prose max-w-none">
                                        <pre className="whitespace-pre-wrap font-mono text-sm bg-gray-50 p-6 rounded-xl border">
                                            {reportData.report}
                                        </pre>
                                    </div>

                                    {reportData.feature_scores && (
                                        <div className="mt-8">
                                            <h3 className="font-bold mb-4">Detailed Feature Scores</h3>
                                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                                {Object.entries(reportData.feature_scores).map(([feature, score]: [string, any]) => (
                                                    <div key={feature} className="p-4 border rounded-lg flex flex-col gap-1">
                                                        <div className="flex justify-between items-center">
                                                            <span>{feature}</span>
                                                            <span className="font-mono font-bold text-lg">{score.fairness_score?.toFixed(4) || 'N/A'}</span>
                                                        </div>
                                                        <div className="flex justify-between text-xs text-gray-500">
                                                            <span>Bias: {score.bias_amplification?.toFixed(4)}</span>
                                                            <span>Utility: {score.correlation_with_target?.toFixed(4)}</span>
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            )}
                            <button
                                onClick={() => window.location.href = '/models'}
                                className="btn-primary w-full py-4 text-lg mt-4"
                            >
                                Next: Model Factory →
                            </button>
                        </div>
                    )}
                </div>
            </div>
        </div >
    )
}

