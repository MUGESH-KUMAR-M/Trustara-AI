'use client'

import { useState, useEffect } from 'react'
import { fairnessAPI, dataAPI, modelAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import {
    Scale, AlertCircle, CheckCircle2, BarChart3, Fingerprint, Wand2,
    FileText, Loader2, ShieldCheck, TrendingUp, TrendingDown, ChevronDown,
    ChevronUp, ChevronRight, Info, Target, ArrowRight, AlertTriangle, XCircle
} from 'lucide-react'

/* ─── RecommendationBadge ────────────────────────────────────────── */
function RecommendationBadge({ text }: { text: string }) {
    // Strip ALL non-printable-ASCII characters (includes every emoji variant)
    const clean = text.replace(/[^\x20-\x7E]/g, '').replace(/^\s*[-–—]\s*/, '').trim()
    const upper = clean.toUpperCase()
    const isDanger = upper.includes('DANGER') || upper.includes('REMOVE') || upper.includes('HIGH BIAS')
    const isWarn = !isDanger && (upper.includes('WARNING') || upper.includes('MODERATE') || upper.includes('CAUTION') || upper.includes('NEUTRAL'))
    const isGood = !isDanger && !isWarn && (upper.includes('GOOD') || upper.includes('KEEP') || upper.includes('LOW BIAS') || upper.includes('SAFE'))
    const cls = isDanger ? 'bg-red-100 text-red-700 border-red-200'
        : isWarn ? 'bg-yellow-100 text-yellow-700 border-yellow-200'
            : isGood ? 'bg-green-100 text-green-700 border-green-200'
                : 'bg-blue-50 text-blue-700 border-blue-100'
    const Icon = isDanger ? XCircle : isWarn ? AlertTriangle : isGood ? CheckCircle2 : Info
    return (
        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
            <Icon className="w-3 h-3 shrink-0" />{clean}
        </span>
    )
}

/* ─── tiny helpers ──────────────────────────────────────────────── */
function ScoreRing({ value, size = 80, color = '#6366f1' }: { value: number; size?: number; color?: string }) {
    const r = size / 2 - 8
    const circ = 2 * Math.PI * r
    const pct = Math.max(0, Math.min(1, value))
    return (
        <svg width={size} height={size} className="rotate-[-90deg]">
            <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e5e7eb" strokeWidth={7} />
            <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={7}
                strokeDasharray={circ} strokeDashoffset={circ * (1 - pct)} strokeLinecap="round"
                style={{ transition: 'stroke-dashoffset 0.8s ease' }} />
            <text x="50%" y="50%" dominantBaseline="middle" textAnchor="middle"
                fill={color} fontSize={size * 0.2} fontWeight="bold"
                style={{ transform: 'rotate(90deg)', transformOrigin: '50% 50%' }}>
                {(pct * 100).toFixed(0)}%
            </text>
        </svg>
    )
}

function BiasBar({ value }: { value: number }) {
    const pct = Math.min(100, value * 100)
    const color = value > 0.3 ? '#ef4444' : value > 0.1 ? '#f59e0b' : '#22c55e'
    return (
        <div className="w-full bg-gray-100 rounded-full h-2">
            <div className="h-2 rounded-full transition-all duration-500" style={{ width: `${pct}%`, background: color }} />
        </div>
    )
}

function StatCard({ label, value, sub, color = 'blue' }: { label: string; value: string | number; sub?: string; color?: string }) {
    const bg: Record<string, string> = {
        blue: 'bg-black border-black', green: 'bg-green-50 border-green-100',
        red: 'bg-red-50 border-red-100', yellow: 'bg-yellow-50 border-yellow-100',
        purple: 'bg-black border-black', indigo: 'bg-black border-black',
        gray: 'bg-gray-50 border-gray-100'
    }
    const txt: Record<string, string> = {
        blue: 'text-white', green: 'text-green-700', red: 'text-red-700',
        yellow: 'text-yellow-700', purple: 'text-white', indigo: 'text-white',
        gray: 'text-gray-700'
    }
    return (
        <div className={`p-4 rounded-xl border ${bg[color] || bg.blue}`}>
            <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">{label}</div>
            <div className={`text-2xl font-black ${txt[color] || txt.blue}`}>{value}</div>
            {sub && <div className="text-xs text-gray-400 mt-0.5">{sub}</div>}
        </div>
    )
}

/* ─── page ──────────────────────────────────────────────────────── */
export default function FairnessPage() {
    const [fileId, setFileId] = useState<string | null>(
        () => (typeof window !== 'undefined' ? localStorage.getItem('currentFileId') : null)
    )
    const [targetColumn, setTargetColumn] = useState('')
    const [sensitiveAttr, setSensitiveAttr] = useState('')
    const [columns, setColumns] = useState<string[]>([])
    const [biasResult, setBiasResult] = useState<any>(null)
    const [activeLoading, setActiveLoading] = useState<string | null>(null)
    const [error, setError] = useState<string | null>(null)
    const [activeTab, setActiveTab] = useState<'detector' | 'engineer' | 'counterfactual' | 'report'>('detector')

    // Feature Analysis state
    const [analysisResult, setAnalysisResult] = useState<any>(null)

    // Feature Selection state
    const [optimizationResult, setOptimizationResult] = useState<any>(null)
    const [maxBias, setMaxBias] = useState(0.3)
    const [minUtility, setMinUtility] = useState(0.1)
    const [expandedRejected, setExpandedRejected] = useState(false)

    // Counterfactual state
    const [models, setModels] = useState<any[]>([])
    const [selectedModelId, setSelectedModelId] = useState('')
    const [sampleSize, setSampleSize] = useState(100)
    const [counterfactualResult, setCounterfactualResult] = useState<any>(null)
    const [showAllExamples, setShowAllExamples] = useState(false)

    // Report state
    const [reportData, setReportData] = useState<any>(null)

    useEffect(() => {
        if (fileId) {
            dataAPI.getColumns(fileId).then((data: any) => {
                setColumns(data.columns.map((c: any) => c.name))
            }).catch(() => {})
        }
    }, [fileId])

    useEffect(() => {
        modelAPI.listModels().then((list: any[]) => setModels(list || [])).catch(() => {})
    }, [])

    const run = async (key: string, fn: () => Promise<void>) => {
        setActiveLoading(key)
        setError(null)
        try { await fn() } catch (err: any) {
            setError(err.response?.data?.detail || err.message || `${key} failed`)
        } finally { setActiveLoading(null) }
    }

    const handleDetectBias = () => run('bias', async () => {
        if (!fileId || !targetColumn) return
        const result = await fairnessAPI.detectBias(fileId, targetColumn)
        setBiasResult(result)
    })

    const handleAnalyzeFeatures = () => run('analyze', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        const res = await fairnessAPI.analyzeFeatures({ file_id: fileId, target_column: targetColumn, sensitive_attribute: sensitiveAttr })
        setAnalysisResult(res)
    })

    const handleOptimize = () => run('optimize', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        const res = await fairnessAPI.selectFairFeatures({ file_id: fileId, target_column: targetColumn, sensitive_attribute: sensitiveAttr, max_bias_threshold: maxBias, min_utility_threshold: minUtility })
        setOptimizationResult(res)
    })

    const handleCounterfactual = () => run('counterfactual', async () => {
        if (!fileId || !selectedModelId || !sensitiveAttr) return
        const res = await fairnessAPI.checkCounterfactual({ model_id: selectedModelId, file_id: fileId, sensitive_attribute: sensitiveAttr, sample_size: sampleSize })
        setCounterfactualResult(res)
    })

    const handleGenerateReport = () => run('report', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        const res = await fairnessAPI.getReport(fileId, targetColumn, sensitiveAttr)
        setReportData(res)
    })

    const loading = activeLoading !== null

    const TABS = [
        { key: 'detector' as const, label: 'Bias Detector', icon: BarChart3 },
        { key: 'engineer' as const, label: 'Feature Engineering', icon: Fingerprint },
        { key: 'counterfactual' as const, label: 'Counterfactual', icon: ShieldCheck },
        { key: 'report' as const, label: 'Audit Report', icon: FileText },
    ]

    return (
        <div className="container-custom py-8">
            <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
                <div>
                    <h1 className="text-3xl font-black text-black italic">Fairness Engineering</h1>
                    <p className="text-gray-500 font-medium max-w-2xl">
                        Detect, debias, and audit your machine learning pipelines for algorithmic fairness.
                    </p>
                </div>
                <div className="w-full md:w-64">
                    <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
                </div>
            </div>

            {!fileId ? (
                <div className="py-24 mt-8 text-center border-2 border-dashed border-gray-200 rounded-xl flex flex-col items-center justify-center">
                    <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                        <Scale className="w-8 h-8 text-gray-300" />
                    </div>
                    <h3 className="text-xl font-black text-black mb-2">No Dataset Selected</h3>
                    <p className="text-gray-500 text-sm mb-6 max-w-md mx-auto">
                        Upload a dataset to detect demographic bias, analyze sensitive features, and build Pareto-optimal fair models.
                    </p>
                    <a href="/upload" className="btn-primary inline-flex items-center gap-2">
                        Go to Data Upload
                    </a>
                </div>
            ) : (
                <>

            {error && (
                <div className="flex items-start gap-3 p-4 mb-2 bg-red-50 border border-red-200 rounded-xl text-red-800 text-sm font-medium">
                    <AlertCircle className="w-5 h-5 mt-0.5 shrink-0 text-red-500" />
                    <span>{error}</span>
                    <button onClick={() => setError(null)} className="ml-auto text-red-400 hover:text-red-600 font-bold">✕</button>
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
                {/* Controls Panel */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="card-custom p-6 sticky top-8">
                        <h3 className="font-bold text-lg mb-4 flex items-center gap-2">
                            <Wand2 className="w-5 h-5 text-black" />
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
                                {activeLoading === 'bias' ? <Loader2 className="w-5 h-5 animate-spin" /> : <BarChart3 className="w-5 h-5 group-hover:scale-110 transition-transform" />}
                                Run Quick Bias Check
                            </button>
                            {biasResult && (
                                <div className={`p-3 rounded-xl border text-xs font-semibold ${biasResult.severity === 'HIGH' ? 'bg-red-50 border-red-200 text-red-700' : biasResult.severity === 'MODERATE' ? 'bg-yellow-50 border-yellow-200 text-yellow-700' : 'bg-green-50 border-green-200 text-green-700'}`}>
                                    <div className="flex justify-between mb-1"><span>Severity</span><span className="font-black">{biasResult.severity}</span></div>
                                    <div className="flex justify-between"><span>Ratio</span><span className="font-black">{biasResult.ratio?.toFixed(2)}x</span></div>
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Workspace */}
                <div className="lg:col-span-3 space-y-8">
                    {/* Tabs */}
                    <div className="flex flex-wrap gap-2 p-1 bg-gray-100/50 rounded-xl w-fit">
                        {TABS.map(({ key, label, icon: Icon }) => (
                            <button key={key} onClick={() => setActiveTab(key)}
                                className={`flex items-center gap-2 px-5 py-2 rounded-lg font-bold transition-all text-sm ${activeTab === key ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}>
                                <Icon className="w-4 h-4" />{label}
                            </button>
                        ))}
                    </div>

                    {activeTab === 'detector' && (
                        <div className="space-y-6">
                            {biasResult ? (
                                <div className="card-custom p-8 border-l-4 border-l-black animate-in fade-in slide-in-from-bottom-4 duration-500">
                                    <div className="flex items-center justify-between mb-8">
                                        <h2 className="text-2xl font-bold flex items-center gap-3">
                                            <BarChart3 className="w-7 h-7 text-black" />
                                            Class Imbalance Analysis
                                        </h2>
                                        <span className="px-3 py-1 bg-gray-100 text-black rounded-full text-sm font-bold border border-gray-200">
                                            Calculated Successfully
                                        </span>
                                    </div>

                                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                                        {Object.entries(biasResult.distribution || {}).map(([label, percentage]: [string, any]) => (
                                            <div key={label} className="p-6 bg-gray-50 rounded-2xl border border-gray-100 transition-all hover:shadow-md">
                                                <div className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-1">Class Label</div>
                                                <div className="text-2xl font-black mb-2">{label}</div>
                                                <div className="flex items-end gap-2">
                                                    <span className="text-3xl font-bold text-black">{Number(percentage).toFixed(1)}%</span>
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
                                    <Fingerprint className="text-black" /> Feature Fairness Analysis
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
                                    <div className="space-y-3">
                                        <p className="text-xs text-gray-400">{analysisResult.total_analyzed} features analysed — {analysisResult.high_bias_features?.length ?? 0} high-bias</p>
                                        {analysisResult.features.map((f: any) => (
                                            <div key={f.feature} className="p-4 border rounded-xl space-y-2">
                                                <div className="flex items-start justify-between gap-4">
                                                    <div>
                                                        <div className="font-bold text-sm">{f.feature}</div>
                                                        <div className="text-xs text-gray-400 mt-0.5">Target corr: {f.correlation_with_target?.toFixed(3) ?? 'N/A'} · Sensitive corr: {f.correlation_with_sensitive?.toFixed(3) ?? 'N/A'}</div>
                                                    </div>
                                                    <div className="flex items-center gap-3 shrink-0">
                                                        <ScoreRing value={f.fairness_score ?? 0} size={48} />
                                                        <RecommendationBadge text={f.recommendation ?? 'keep'} />
                                                    </div>
                                                </div>
                                                <BiasBar value={Math.abs(f.bias_amplification ?? 0)} />
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            <div className="card-custom p-8 border-t-4 border-t-black">
                                <h2 className="text-xl font-bold mb-6 flex items-center gap-2">
                                    <Scale className="text-black" /> Pareto Optimization
                                </h2>
                                <p className="text-gray-500 mb-6">Automatically select a subset of features that balances model utility (accuracy) and fairness.</p>

                                <div className="grid grid-cols-2 gap-8 mb-8">
                                    <div className="space-y-3">
                                        <div className="flex items-center justify-between">
                                            <label className="text-sm font-bold text-gray-700">Max Bias Threshold</label>
                                            <span className="px-2.5 py-0.5 bg-black text-white text-xs font-black rounded-full tabular-nums">{maxBias.toFixed(2)}</span>
                                        </div>
                                        <div className="relative pt-1">
                                            <input
                                                type="range" min="0" max="1" step="0.05"
                                                value={maxBias}
                                                onChange={(e) => setMaxBias(parseFloat(e.target.value))}
                                                className="range-custom"
                                                style={{ backgroundImage: `linear-gradient(to right, #111827 0%, #111827 ${maxBias * 100}%, #e5e7eb ${maxBias * 100}%, #e5e7eb 100%)`, backgroundSize: '100% 6px', backgroundRepeat: 'no-repeat', backgroundPosition: 'center' }}
                                            />
                                            <div className="flex justify-between text-[10px] font-bold text-gray-400 mt-1.5">
                                                <span>0</span><span>0.5</span><span>1</span>
                                            </div>
                                        </div>
                                    </div>
                                    <div className="space-y-3">
                                        <div className="flex items-center justify-between">
                                            <label className="text-sm font-bold text-gray-700">Min Utility Threshold</label>
                                            <span className="px-2.5 py-0.5 bg-black text-white text-xs font-black rounded-full tabular-nums">{minUtility.toFixed(2)}</span>
                                        </div>
                                        <div className="relative pt-1">
                                            <input
                                                type="range" min="0" max="1" step="0.05"
                                                value={minUtility}
                                                onChange={(e) => setMinUtility(parseFloat(e.target.value))}
                                                className="range-custom"
                                                style={{ backgroundImage: `linear-gradient(to right, #111827 0%, #111827 ${minUtility * 100}%, #e5e7eb ${minUtility * 100}%, #e5e7eb 100%)`, backgroundSize: '100% 6px', backgroundRepeat: 'no-repeat', backgroundPosition: 'center' }}
                                            />
                                            <div className="flex justify-between text-[10px] font-bold text-gray-400 mt-1.5">
                                                <span>0</span><span>0.5</span><span>1</span>
                                            </div>
                                        </div>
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
                            {optimizationResult && (
                                <div className="card-custom p-6 border-t-4 border-t-green-500">
                                    <h4 className="font-bold text-green-900 mb-4 flex items-center gap-2">
                                        <CheckCircle2 className="w-5 h-5 text-green-600" /> Optimization Complete
                                    </h4>
                                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                                        <StatCard label="Total Analysed" value={optimizationResult.summary?.total_analyzed ?? '—'} color="blue" />
                                        <StatCard label="Selected" value={optimizationResult.summary?.selected ?? optimizationResult.selected_features?.length ?? '—'} color="green" />
                                        <StatCard label="Rejected" value={optimizationResult.summary?.rejected ?? optimizationResult.rejected_features?.length ?? '—'} color="red" />
                                        <StatCard label="Avg Bias Reduction" value={`${((optimizationResult.summary?.average_bias_reduction ?? 0) * 100).toFixed(1)}%`} color="purple" />
                                    </div>
                                    <div className="mb-4">
                                        <p className="text-sm font-bold mb-2">Selected Features</p>
                                        <div className="flex flex-wrap gap-2">
                                            {optimizationResult.selected_features?.map((f: string) => (
                                                <span key={f} className="px-2 py-1 bg-green-50 rounded border border-green-200 text-xs font-mono text-green-800">{f}</span>
                                            ))}
                                        </div>
                                    </div>
                                    {optimizationResult.rejected_features?.length > 0 && (
                                        <div className="mb-4">
                                            <button className="text-sm font-bold text-red-700 flex items-center gap-1 mb-2" onClick={() => setExpandedRejected(v => !v)}>
                                                <AlertCircle className="w-4 h-4" />
                                                {expandedRejected ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                                                Rejected Features ({optimizationResult.rejected_features.length})
                                            </button>
                                            {expandedRejected && (
                                                <div className="space-y-1">
                                                    {optimizationResult.rejected_features.map((r: any) => (
                                                        <div key={r.feature} className="flex justify-between text-xs px-3 py-2 bg-red-50 border border-red-100 rounded-lg">
                                                            <span className="font-mono font-bold text-red-800">{r.feature}</span>
                                                            <span className="text-red-600">{r.reason}</span>
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                        </div>
                                    )}
                                    {optimizationResult.pareto_frontier?.length > 0 && (
                                        <div>
                                            <p className="text-sm font-bold mb-2">Pareto Frontier</p>
                                            <div className="space-y-1">
                                                {optimizationResult.pareto_frontier.map((p: any) => (
                                                    <div key={p.feature} className="flex items-center gap-3 text-xs px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg">
                                                        <span className="font-mono font-bold w-32 shrink-0">{p.feature}</span>
                                                        <div className="flex-1"><BiasBar value={p.bias} /></div>
                                                        <span className="text-gray-500 shrink-0">utility {p.utility?.toFixed(3)}</span>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            )}
                            <button onClick={() => window.location.href = '/models'} className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-2">
                                Next: Model Factory <ArrowRight className="w-5 h-5" />
                            </button>
                        </div>
                    )}

                    {activeTab === 'counterfactual' && (
                        <div className="space-y-8 animate-in fade-in">
                            <div className="card-custom p-8 border-t-4 border-t-black">
                                <h2 className="text-xl font-bold mb-2 flex items-center gap-2">
                                    <ShieldCheck className="text-black" /> Counterfactual Fairness
                                </h2>
                                <p className="text-gray-500 mb-6">Test whether flipping the sensitive attribute changes model predictions. High violation rate indicates the model is sensitive-attribute-dependent.</p>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
                                    <div>
                                        <label className="block text-sm font-bold mb-2">Select Trained Model</label>
                                        <select className="input-custom w-full" value={selectedModelId} onChange={(e) => setSelectedModelId(e.target.value)}>
                                            <option value="">Select a model...</option>
                                            {models.map((m: any) => (
                                                <option key={m.model_id} value={m.model_id}>{m.model_type} — {m.model_id.slice(0, 8)}</option>
                                            ))}
                                        </select>
                                    </div>
                                    <div>
                                        <label className="block text-sm font-bold mb-2">Sample Size: {sampleSize}</label>
                                        <input type="range" min="10" max="500" step="10" value={sampleSize} onChange={(e) => setSampleSize(parseInt(e.target.value))} className="w-full" />
                                    </div>
                                </div>
                                <button onClick={handleCounterfactual} disabled={loading || !fileId || !selectedModelId || !sensitiveAttr} className="btn-primary px-8 py-3">
                                    {activeLoading === 'counterfactual' ? <Loader2 className="animate-spin inline" /> : 'Run Counterfactual Check'}
                                </button>
                            </div>

                            {counterfactualResult && (
                                <>
                                    <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
                                        <StatCard label="Samples Tested" value={counterfactualResult.total_tested} color="blue" />
                                        <StatCard label="Violations" value={counterfactualResult.fairness_violations} color="red" />
                                        <StatCard label="Violation Rate" value={`${((counterfactualResult.violation_rate ?? 0) * 100).toFixed(1)}%`} color={counterfactualResult.violation_rate < 0.1 ? 'green' : 'red'} />
                                        <StatCard label="Fairness Rate" value={`${((1 - (counterfactualResult.violation_rate ?? 0)) * 100).toFixed(1)}%`} color={counterfactualResult.violation_rate < 0.1 ? 'green' : 'yellow'} />
                                    </div>

                                    <div className={`card-custom p-5 border-l-4 flex items-start gap-3 ${
                                        counterfactualResult.violation_rate < 0.1 ? 'border-l-green-500 bg-green-50' : 'border-l-red-500 bg-red-50'
                                    }`}>
                                        {counterfactualResult.violation_rate < 0.1
                                            ? <CheckCircle2 className="w-5 h-5 text-green-600 mt-0.5 shrink-0" />
                                            : <AlertCircle className="w-5 h-5 text-red-600 mt-0.5 shrink-0" />}
                                        <p className={`text-sm font-semibold ${
                                            counterfactualResult.violation_rate < 0.1 ? 'text-green-800' : 'text-red-800'
                                        }`}>{counterfactualResult.interpretation}</p>
                                    </div>

                                    {counterfactualResult.examples?.length > 0 && (
                                        <div className="card-custom p-6">
                                            <div className="flex items-center justify-between mb-4">
                                                <h3 className="font-bold">Violation Examples</h3>
                                                {counterfactualResult.examples.length > 5 && (
                                                    <button className="text-xs text-black font-bold" onClick={() => setShowAllExamples(v => !v)}>
                                                        {showAllExamples ? 'Show less' : `Show all ${counterfactualResult.examples.length}`}
                                                    </button>
                                                )}
                                            </div>
                                            <div className="space-y-3">
                                                {(showAllExamples ? counterfactualResult.examples : counterfactualResult.examples.slice(0, 5)).map((ex: any, i: number) => (
                                                    <div key={i} className="grid grid-cols-2 md:grid-cols-4 gap-2 p-3 bg-gray-50 border border-gray-200 rounded-xl text-xs">
                                                        <div><span className="text-gray-400">Index</span><div className="font-mono font-bold text-black">{ex.index}</div></div>
                                                        <div><span className="text-gray-400">Orig. Prediction</span><div className="font-bold text-black">{ex.original_prediction}</div></div>
                                                        <div><span className="text-gray-400">CF Prediction</span><div className="font-bold text-red-700">{ex.counterfactual_prediction}</div></div>
                                                        <div><span className="text-gray-400">Sensitive flip</span><div className="font-bold text-black flex items-center gap-1">{ex.original_sensitive_value} <ArrowRight className="w-3 h-3 text-gray-400" /> {ex.counterfactual_sensitive_value}</div></div>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                    <button onClick={() => window.location.href = '/models'} className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-2">
                                        Next: Model Factory <ArrowRight className="w-5 h-5" />
                                    </button>
                                </>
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
                                            <div className="overflow-x-auto rounded-xl border">
                                                <table className="w-full text-sm">
                                                    <thead className="bg-gray-50 text-gray-600 font-bold text-xs uppercase tracking-wide">
                                                        <tr>
                                                            <th className="px-4 py-3 text-left">Feature</th>
                                                            <th className="px-4 py-3 text-right">Fairness Score</th>
                                                            <th className="px-4 py-3 text-right">Bias Amp</th>
                                                            <th className="px-4 py-3 text-right">Utility</th>
                                                            <th className="px-4 py-3 text-center">Recommendation</th>
                                                        </tr>
                                                    </thead>
                                                    <tbody className="divide-y">
                                                        {Object.entries(reportData.feature_scores)
                                                            .sort(([, a]: any, [, b]: any) => (a.fairness_score ?? 0) - (b.fairness_score ?? 0))
                                                            .map(([feature, score]: [string, any]) => (
                                                                <tr key={feature} className="hover:bg-gray-50">
                                                                    <td className="px-4 py-3 font-mono font-bold">{feature}</td>
                                                                    <td className="px-4 py-3 text-right font-bold">{score.fairness_score?.toFixed(3) ?? 'N/A'}</td>
                                                                    <td className="px-4 py-3 text-right text-red-600">{score.bias_amplification?.toFixed(3) ?? 'N/A'}</td>
                                                                    <td className="px-4 py-3 text-right text-black font-mono">{score.correlation_with_target?.toFixed(3) ?? 'N/A'}</td>
                                                                    <td className="px-4 py-3 text-center"><RecommendationBadge text={score.recommendation ?? 'keep'} /></td>
                                                                </tr>
                                                            ))}
                                                    </tbody>
                                                </table>
                                            </div>
                                        </div>
                                    )}
                                    {reportData.pareto_frontier?.length > 0 && (
                                        <div className="mt-8">
                                            <h3 className="font-bold mb-4">Pareto Frontier</h3>
                                            <div className="space-y-2">
                                                {reportData.pareto_frontier.map((p: any) => (
                                                    <div key={p.feature} className="flex items-center gap-4 px-4 py-2 bg-gray-50 border border-gray-200 rounded-xl text-sm">
                                                        <span className="font-mono font-bold w-36 shrink-0 text-black">{p.feature}</span>
                                                        <div className="flex-1"><BiasBar value={p.bias} /></div>
                                                        <span className="text-gray-500 shrink-0 text-xs">utility {p.utility?.toFixed(3)}</span>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            )}
                            <button
                                onClick={() => window.location.href = '/temporal'}
                                className="btn-primary w-full py-4 text-lg mt-4 flex items-center justify-center gap-2"
                            >
                                Next: Temporal XAI <ArrowRight className="w-5 h-5" />
                            </button>
                        </div>
                    )}
                </div>
            </div>
            </>
            )}
        </div >
    )
}

