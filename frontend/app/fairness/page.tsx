'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
    AlertCircle, AlertTriangle, ArrowRight, BarChart3, CheckCircle2,
    ChevronDown, ChevronRight, Download, FileText, Fingerprint, Info,
    Scale, ShieldCheck, Wand2, XCircle,
} from 'lucide-react'
import { dataAPI, fairnessAPI, modelAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import {
    Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
    PageHeader, ScoreRing, Select, Slider, Stat, TableWrap, Tabs, Td, Th,
} from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { BiasResult, CounterfactualResult, FairFeatureSelection, FairnessReport, FeatureAnalysisResult, ModelSummary } from '@/lib/types'

type TabKey = 'detector' | 'engineer' | 'counterfactual' | 'report'

/** Classify a free-text recommendation into a tone. */
function RecommendationBadge({ text }: { text: string }) {
    const clean = text.replace(/[^\x20-\x7E]/g, '').replace(/^\s*[-–—]\s*/, '').trim()
    const upper = clean.toUpperCase()
    const danger = /DANGER|REMOVE|HIGH BIAS/.test(upper)
    const warn = !danger && /WARNING|MODERATE|CAUTION|NEUTRAL/.test(upper)
    const good = !danger && !warn && /GOOD|KEEP|LOW BIAS|SAFE/.test(upper)

    const tone = danger ? 'error' : warn ? 'warning' : good ? 'success' : 'info'
    const Icon = danger ? XCircle : warn ? AlertTriangle : good ? CheckCircle2 : Info

    return <Badge tone={tone} icon={Icon}>{clean}</Badge>
}

/** Bias magnitude bar — colour encodes severity, not just length. */
function BiasBar({ value }: { value: number }) {
    const pct = Math.min(100, Math.abs(value) * 100)
    const tone = Math.abs(value) > 0.3 ? 'bg-red-500'
        : Math.abs(value) > 0.1 ? 'bg-amber-500' : 'bg-green-500'
    return (
        <div className="w-full h-2 rounded-full bg-gray-200 overflow-hidden">
            <div className={cn('h-full rounded-full transition-all duration-500', tone)} style={{ width: `${pct}%` }} />
        </div>
    )
}

export default function FairnessPage() {
    const router = useRouter()

    const [fileId, setFileId] = useState<string | null>(
        () => (typeof window !== 'undefined' ? localStorage.getItem('currentFileId') : null),
    )
    const [targetColumn, setTargetColumn] = useState('')
    const [sensitiveAttr, setSensitiveAttr] = useState('')
    const [columns, setColumns] = useState<string[]>([])
    const [biasResult, setBiasResult] = useState<BiasResult | null>(null)
    const [activeLoading, setActiveLoading] = useState<string | null>(null)
    const [error, setError] = useState<string | null>(null)
    const [activeTab, setActiveTab] = useState<TabKey>('detector')

    const [analysisResult, setAnalysisResult] = useState<FeatureAnalysisResult | null>(null)

    const [optimizationResult, setOptimizationResult] = useState<FairFeatureSelection | null>(null)
    const [maxBias, setMaxBias] = useState(0.3)
    const [minUtility, setMinUtility] = useState(0.1)
    const [expandedRejected, setExpandedRejected] = useState(false)

    const [models, setModels] = useState<ModelSummary[]>([])
    const [selectedModelId, setSelectedModelId] = useState('')
    const [sampleSize, setSampleSize] = useState(100)
    const [counterfactualResult, setCounterfactualResult] = useState<CounterfactualResult | null>(null)
    const [showAllExamples, setShowAllExamples] = useState(false)

    const [reportData, setReportData] = useState<FairnessReport | null>(null)

    useEffect(() => {
        if (!fileId) return
        dataAPI.getColumns(fileId)
            .then((data) => setColumns((data.columns || []).map((c) => c.name)))
            .catch(() => setColumns([]))
    }, [fileId])

    useEffect(() => {
        modelAPI.listModels().then((list) => setModels(list || [])).catch(() => setModels([]))
    }, [])

    const run = async (key: string, fn: () => Promise<void>) => {
        setActiveLoading(key)
        setError(null)
        try {
            await fn()
        } catch (err) {
            setError(errorMessage(err, 'That step failed.'))
        } finally {
            setActiveLoading(null)
        }
    }

    const handleDetectBias = () => run('bias', async () => {
        if (!fileId || !targetColumn) return
        setBiasResult(await fairnessAPI.detectBias(fileId, targetColumn))
    })

    const handleAnalyzeFeatures = () => run('analyze', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setAnalysisResult(await fairnessAPI.analyzeFeatures({
            file_id: fileId, target_column: targetColumn, sensitive_attribute: sensitiveAttr,
        }))
    })

    const handleOptimize = () => run('optimize', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setOptimizationResult(await fairnessAPI.selectFairFeatures({
            file_id: fileId, target_column: targetColumn, sensitive_attribute: sensitiveAttr,
            max_bias_threshold: maxBias, min_utility_threshold: minUtility,
        }))
    })

    const handleCounterfactual = () => run('counterfactual', async () => {
        if (!fileId || !selectedModelId || !sensitiveAttr) return
        setCounterfactualResult(await fairnessAPI.checkCounterfactual({
            model_id: selectedModelId, file_id: fileId,
            sensitive_attribute: sensitiveAttr, sample_size: sampleSize,
        }))
    })

    const handleGenerateReport = () => run('report', async () => {
        if (!fileId || !targetColumn || !sensitiveAttr) return
        setReportData(await fairnessAPI.getReport(fileId, targetColumn, sensitiveAttr))
    })

    /** The old "Download PDF" button did nothing; export the real report text. */
    const downloadReport = () => {
        if (!reportData?.report) return
        const blob = new Blob([reportData.report], { type: 'text/markdown' })
        const url = URL.createObjectURL(blob)
        try {
            const a = document.createElement('a')
            a.href = url
            a.download = `fairness_report_${fileId}.md`
            a.click()
        } finally {
            URL.revokeObjectURL(url)
        }
    }

    const loading = activeLoading !== null
    const configured = Boolean(fileId && targetColumn && sensitiveAttr)
    const violationRate = counterfactualResult?.violation_rate ?? 0
    const cfPass = violationRate < 0.1

    return (
        <div>
            <PageHeader
                icon={Scale}
                eyebrow="Step 7"
                title="Fairness"
                description="Detect bias, measure which features amplify it, and test whether the model's decisions actually depend on a protected attribute."
            />

            <Card className="mb-5" padded={false}>
                <div className="p-5">
                    <DatasetSelector onSelect={setFileId} currentFileId={fileId || undefined} />
                </div>
            </Card>

            {!fileId ? (
                <Card>
                    <EmptyState
                        icon={Scale}
                        title="No dataset selected"
                        description="Upload a dataset to detect demographic bias and build a fairness-optimised feature set."
                        action={<Button icon={ArrowRight} onClick={() => router.push('/upload')}>Go to upload</Button>}
                    />
                </Card>
            ) : (
                <>
                    {error && (
                        <Alert tone="error" className="mb-5">
                            <span className="flex items-start gap-3">
                                <span className="flex-1">{error}</span>
                                <button
                                    onClick={() => setError(null)}
                                    className="shrink-0 font-bold opacity-60 hover:opacity-100"
                                    aria-label="Dismiss"
                                >
                                    ✕
                                </button>
                            </span>
                        </Alert>
                    )}

                    <div className="grid lg:grid-cols-4 gap-5 items-start">
                        {/* ── Configuration ──────────────────────────── */}
                        <div className="lg:col-span-1">
                            <Card className="lg:sticky lg:top-20">
                                <CardHeader icon={Wand2} title="Configuration" subtitle="Applies to every tab" />

                                <div className="space-y-4">
                                    <Field label="Target column" hint="What the model predicts" required>
                                        <Select value={targetColumn} onChange={(e) => setTargetColumn(e.target.value)}>
                                            <option value="">Select…</option>
                                            {columns.map((col) => <option key={col} value={col}>{col}</option>)}
                                        </Select>
                                    </Field>

                                    <Field
                                        label="Protected attribute"
                                        hint="e.g. sex, race, age band"
                                        required
                                    >
                                        <Select value={sensitiveAttr} onChange={(e) => setSensitiveAttr(e.target.value)}>
                                            <option value="">Select…</option>
                                            {columns.map((col) => <option key={col} value={col}>{col}</option>)}
                                        </Select>
                                    </Field>

                                    <Button
                                        fullWidth
                                        icon={BarChart3}
                                        onClick={handleDetectBias}
                                        loading={activeLoading === 'bias'}
                                        disabled={!targetColumn || loading}
                                    >
                                        Quick bias check
                                    </Button>

                                    {biasResult && (
                                        <div className={cn(
                                            'p-3.5 rounded-xl border text-[12.5px]',
                                            biasResult.severity === 'HIGH'
                                                ? 'bg-red-50 border-red-200'
                                                : biasResult.severity === 'MODERATE'
                                                    ? 'bg-amber-50 border-amber-200'
                                                    : 'bg-green-50 border-green-200',
                                        )}>
                                            <div className="flex justify-between mb-1">
                                                <span className="text-gray-500">Severity</span>
                                                <span className="font-bold text-gray-900">{biasResult.severity}</span>
                                            </div>
                                            <div className="flex justify-between">
                                                <span className="text-gray-500">Class ratio</span>
                                                <span className="font-bold text-gray-900 tabular">
                                                    {biasResult.ratio?.toFixed(2)}×
                                                </span>
                                            </div>
                                        </div>
                                    )}
                                </div>
                            </Card>
                        </div>

                        {/* ── Workspace ──────────────────────────────── */}
                        <div className="lg:col-span-3 space-y-5">
                            <Tabs
                                value={activeTab}
                                onChange={setActiveTab}
                                tabs={[
                                    { id: 'detector', label: 'Bias detector', icon: BarChart3 },
                                    { id: 'engineer', label: 'Feature engineering', icon: Fingerprint },
                                    { id: 'counterfactual', label: 'Counterfactual', icon: ShieldCheck },
                                    { id: 'report', label: 'Report', icon: FileText },
                                ]}
                            />

                            {/* ── Detector ─────────────────────────── */}
                            {activeTab === 'detector' && (
                                <div className="fade-in">
                                    {biasResult ? (
                                        <Card>
                                            <CardHeader
                                                icon={BarChart3}
                                                title="Class balance"
                                                subtitle={`Target column: ${targetColumn}`}
                                                action={
                                                    <Badge tone={biasResult.is_imbalanced ? 'warning' : 'success'}>
                                                        {biasResult.is_imbalanced ? 'Imbalanced' : 'Balanced'}
                                                    </Badge>
                                                }
                                            />

                                            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                                                {Object.entries(biasResult.distribution || {}).map(([label, pct]) => (
                                                    <Stat
                                                        key={label}
                                                        label={label || '(blank)'}
                                                        value={Number(pct).toFixed(1)}
                                                        unit="%"
                                                        hint="of all rows"
                                                        tone={Number(pct) < 10 ? 'warning' : 'brand'}
                                                    />
                                                ))}
                                            </div>

                                            <Alert
                                                tone={biasResult.is_imbalanced ? 'warning' : 'success'}
                                                className="mt-5"
                                                title={biasResult.is_imbalanced ? 'Class imbalance detected' : 'Distribution looks reasonable'}
                                            >
                                                {biasResult.is_imbalanced
                                                    ? `The majority class outweighs the minority by ${biasResult.ratio?.toFixed(1)}×. Consider resampling or class weights — an imbalanced target inflates accuracy while hiding poor minority-class performance.`
                                                    : `Class ratio is ${biasResult.ratio?.toFixed(1)}×. No resampling needed.`}
                                            </Alert>
                                        </Card>
                                    ) : (
                                        <Card>
                                            <EmptyState
                                                icon={Scale}
                                                title="Run a bias check"
                                                description="Pick a target column on the left, then run the quick bias check to see the class distribution."
                                            />
                                        </Card>
                                    )}
                                </div>
                            )}

                            {/* ── Feature engineering ──────────────── */}
                            {activeTab === 'engineer' && (
                                <div className="space-y-5 fade-in">
                                    <Card>
                                        <CardHeader
                                            icon={Fingerprint}
                                            title="Feature fairness"
                                            subtitle="How much each feature amplifies bias relative to the protected attribute"
                                        />

                                        <Button
                                            variant="secondary"
                                            onClick={handleAnalyzeFeatures}
                                            loading={activeLoading === 'analyze'}
                                            disabled={!configured || loading}
                                        >
                                            Analyse all features
                                        </Button>

                                        {!configured && (
                                            <p className="text-[12.5px] text-gray-400 mt-2">
                                                Select a target column and a protected attribute first.
                                            </p>
                                        )}

                                        {analysisResult && (
                                            <div className="mt-5 space-y-2.5">
                                                <p className="text-[12.5px] text-gray-400">
                                                    {analysisResult.total_analyzed} features analysed ·{' '}
                                                    <strong className="text-gray-700">
                                                        {analysisResult.high_bias_features?.length ?? 0}
                                                    </strong>{' '}
                                                    flagged as high bias
                                                </p>
                                                {analysisResult.features.map((f) => (
                                                    <div key={f.feature} className="p-4 rounded-xl border border-gray-200 bg-gray-100/40">
                                                        <div className="flex items-start justify-between gap-4 mb-2.5">
                                                            <div className="min-w-0">
                                                                <p className="text-[13.5px] font-bold text-gray-900 truncate">
                                                                    {f.feature}
                                                                </p>
                                                                <p className="text-[11.5px] text-gray-400 mt-0.5 tabular">
                                                                    target corr {f.correlation_with_target?.toFixed(3) ?? 'n/a'}
                                                                    {' · '}
                                                                    protected corr {f.correlation_with_sensitive?.toFixed(3) ?? 'n/a'}
                                                                </p>
                                                            </div>
                                                            <div className="flex items-center gap-3 shrink-0">
                                                                <ScoreRing
                                                                    score={(f.fairness_score ?? 0) * 100}
                                                                    size={52}
                                                                    strokeWidth={6}
                                                                />
                                                                <RecommendationBadge text={f.recommendation ?? 'keep'} />
                                                            </div>
                                                        </div>
                                                        <BiasBar value={f.bias_amplification ?? 0} />
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </Card>

                                    <Card>
                                        <CardHeader
                                            icon={Scale}
                                            title="Pareto optimisation"
                                            subtitle="Selects the feature subset that trades utility against fairness"
                                        />

                                        <div className="grid sm:grid-cols-2 gap-6 mb-5">
                                            <Slider
                                                label="Max bias"
                                                value={maxBias}
                                                onChange={setMaxBias}
                                                format={(v) => v.toFixed(2)}
                                                ticks={['0', '0.5', '1']}
                                                hint="Features above this are rejected"
                                            />
                                            <Slider
                                                label="Min utility"
                                                value={minUtility}
                                                onChange={setMinUtility}
                                                format={(v) => v.toFixed(2)}
                                                ticks={['0', '0.5', '1']}
                                                hint="Features below this are rejected"
                                            />
                                        </div>

                                        <Button
                                            onClick={handleOptimize}
                                            loading={activeLoading === 'optimize'}
                                            disabled={!configured || loading}
                                        >
                                            Optimise feature set
                                        </Button>
                                    </Card>

                                    {optimizationResult && (
                                        <Card className="scale-in">
                                            <CardHeader
                                                icon={CheckCircle2}
                                                title="Optimisation complete"
                                                subtitle="Retrain on the selected features to apply this"
                                            />

                                            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
                                                <Stat label="Analysed" value={optimizationResult.summary?.total_analyzed ?? '—'} tone="brand" />
                                                <Stat
                                                    label="Selected"
                                                    value={optimizationResult.summary?.selected ?? optimizationResult.selected_features?.length ?? '—'}
                                                    tone="success"
                                                />
                                                <Stat
                                                    label="Rejected"
                                                    value={optimizationResult.summary?.rejected ?? optimizationResult.rejected_features?.length ?? '—'}
                                                    tone="error"
                                                />
                                                <Stat
                                                    label="Avg bias cut"
                                                    value={((optimizationResult.summary?.average_bias_reduction ?? 0) * 100).toFixed(1)}
                                                    unit="%"
                                                    tone="neutral"
                                                />
                                            </div>

                                            <div className="mb-5">
                                                <p className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-2">
                                                    Keep these features
                                                </p>
                                                <div className="flex flex-wrap gap-1.5">
                                                    {optimizationResult.selected_features?.map((f: string) => (
                                                        <span
                                                            key={f}
                                                            className="px-2.5 py-1 rounded-full bg-green-50 border border-green-200 font-mono text-[11.5px] text-green-700"
                                                        >
                                                            {f}
                                                        </span>
                                                    ))}
                                                </div>
                                            </div>

                                            {optimizationResult.rejected_features?.length > 0 && (
                                                <div className="mb-5">
                                                    <button
                                                        onClick={() => setExpandedRejected((v) => !v)}
                                                        className="flex items-center gap-1.5 text-[12.5px] font-semibold text-red-600 hover:text-red-700 transition-colors mb-2"
                                                    >
                                                        {expandedRejected
                                                            ? <ChevronDown size={14} strokeWidth={2.5} />
                                                            : <ChevronRight size={14} strokeWidth={2.5} />}
                                                        {optimizationResult.rejected_features.length} rejected
                                                    </button>
                                                    {expandedRejected && (
                                                        <div className="space-y-1.5">
                                                            {optimizationResult.rejected_features.map((r) => (
                                                                <div
                                                                    key={r.feature}
                                                                    className="flex justify-between gap-3 px-3 py-2 rounded-lg bg-red-50 border border-red-200 text-[12px]"
                                                                >
                                                                    <span className="font-mono font-semibold text-gray-900 truncate">
                                                                        {r.feature}
                                                                    </span>
                                                                    <span className="text-red-700 shrink-0">{r.reason}</span>
                                                                </div>
                                                            ))}
                                                        </div>
                                                    )}
                                                </div>
                                            )}

                                            {optimizationResult.pareto_frontier?.length > 0 && (
                                                <div>
                                                    <p className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-2">
                                                        Pareto frontier
                                                    </p>
                                                    <div className="space-y-1.5">
                                                        {optimizationResult.pareto_frontier.map((p) => (
                                                            <div key={p.feature} className="flex items-center gap-3 px-3 py-2 rounded-lg bg-gray-100/60 border border-gray-200">
                                                                <span className="w-32 shrink-0 font-mono text-[11.5px] font-semibold text-gray-700 truncate">
                                                                    {p.feature}
                                                                </span>
                                                                <div className="flex-1"><BiasBar value={p.bias} /></div>
                                                                <span className="shrink-0 text-[11.5px] text-gray-400 tabular">
                                                                    utility {p.utility?.toFixed(3)}
                                                                </span>
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                            )}
                                        </Card>
                                    )}
                                </div>
                            )}

                            {/* ── Counterfactual ───────────────────── */}
                            {activeTab === 'counterfactual' && (
                                <div className="space-y-5 fade-in">
                                    <Card>
                                        <CardHeader
                                            icon={ShieldCheck}
                                            title="Counterfactual fairness"
                                            subtitle="Flips the protected attribute and checks whether the prediction changes. It should not."
                                        />

                                        <div className="grid sm:grid-cols-2 gap-5 mb-5">
                                            <Field label="Model" required>
                                                <Select
                                                    value={selectedModelId}
                                                    onChange={(e) => setSelectedModelId(e.target.value)}
                                                >
                                                    <option value="">Select a model…</option>
                                                    {models.map((m) => (
                                                        <option key={m.model_id} value={m.model_id}>
                                                            {m.model_type} — {m.model_id.slice(0, 8)}
                                                        </option>
                                                    ))}
                                                </Select>
                                            </Field>

                                            <Slider
                                                label="Sample size"
                                                value={sampleSize}
                                                onChange={(v) => setSampleSize(Math.round(v))}
                                                min={10}
                                                max={500}
                                                step={10}
                                                format={(v) => `${v} rows`}
                                                ticks={['10', '500']}
                                            />
                                        </div>

                                        <Button
                                            onClick={handleCounterfactual}
                                            loading={activeLoading === 'counterfactual'}
                                            disabled={!selectedModelId || !sensitiveAttr || loading}
                                        >
                                            Run counterfactual check
                                        </Button>
                                    </Card>

                                    {counterfactualResult && (
                                        <div className="space-y-5 scale-in">
                                            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                                                <Stat label="Samples tested" value={counterfactualResult.total_tested} tone="brand" />
                                                <Stat label="Violations" value={counterfactualResult.fairness_violations} tone="error" />
                                                <Stat
                                                    label="Violation rate"
                                                    value={(violationRate * 100).toFixed(1)} unit="%"
                                                    tone={cfPass ? 'success' : 'error'}
                                                />
                                                <Stat
                                                    label="Fairness rate"
                                                    value={((1 - violationRate) * 100).toFixed(1)} unit="%"
                                                    tone={cfPass ? 'success' : 'warning'}
                                                />
                                            </div>

                                            <Alert tone={cfPass ? 'success' : 'error'}>
                                                {counterfactualResult.interpretation}
                                            </Alert>

                                            {counterfactualResult.examples?.length > 0 && (
                                                <Card padded={false}>
                                                    <div className="px-6 pt-5 pb-4">
                                                        <CardHeader
                                                            className="mb-0"
                                                            icon={AlertCircle}
                                                            title="Violation examples"
                                                            subtitle="Cases where flipping the protected attribute flipped the decision"
                                                            action={
                                                                counterfactualResult.examples.length > 5 && (
                                                                    <button
                                                                        onClick={() => setShowAllExamples((v) => !v)}
                                                                        className="text-[13px] font-semibold text-brand-600 hover:text-brand-700"
                                                                    >
                                                                        {showAllExamples
                                                                            ? 'Show fewer'
                                                                            : `Show all ${counterfactualResult.examples.length}`}
                                                                    </button>
                                                                )
                                                            }
                                                        />
                                                    </div>
                                                    <TableWrap className="rounded-none border-x-0 border-b-0">
                                                        <thead>
                                                            <tr>
                                                                <Th>Row</Th>
                                                                <Th>Original</Th>
                                                                <Th>Counterfactual</Th>
                                                                <Th>Attribute flip</Th>
                                                            </tr>
                                                        </thead>
                                                        <tbody>
                                                            {(showAllExamples
                                                                ? counterfactualResult.examples
                                                                : counterfactualResult.examples.slice(0, 5)
                                                            ).map((ex, i) => (
                                                                <tr key={i} className="hover:bg-gray-100/50 transition-colors">
                                                                    <Td mono>{ex.index}</Td>
                                                                    <Td className="font-semibold text-gray-900">
                                                                        {String(ex.original_prediction)}
                                                                    </Td>
                                                                    <Td className="font-semibold text-red-600">
                                                                        {String(ex.counterfactual_prediction)}
                                                                    </Td>
                                                                    <Td>
                                                                        <span className="inline-flex items-center gap-1.5 font-mono text-[12px]">
                                                                            {String(ex.original_sensitive_value)}
                                                                            <ArrowRight size={12} className="text-gray-400" />
                                                                            {String(ex.counterfactual_sensitive_value)}
                                                                        </span>
                                                                    </Td>
                                                                </tr>
                                                            ))}
                                                        </tbody>
                                                    </TableWrap>
                                                </Card>
                                            )}
                                        </div>
                                    )}
                                </div>
                            )}

                            {/* ── Report ───────────────────────────── */}
                            {activeTab === 'report' && (
                                <div className="space-y-5 fade-in">
                                    {!reportData ? (
                                        <Card>
                                            <EmptyState
                                                icon={FileText}
                                                title="Fairness audit report"
                                                description="Generates a full written report across every feature, plus the Pareto frontier — suitable for a compliance pack."
                                                action={
                                                    <Button
                                                        icon={FileText}
                                                        onClick={handleGenerateReport}
                                                        loading={activeLoading === 'report'}
                                                        disabled={!configured || loading}
                                                    >
                                                        Generate report
                                                    </Button>
                                                }
                                            />
                                            {!configured && (
                                                <p className="text-[12.5px] text-gray-400 text-center -mt-8">
                                                    Select a target column and a protected attribute first.
                                                </p>
                                            )}
                                        </Card>
                                    ) : (
                                        <Card>
                                            <CardHeader
                                                icon={FileText}
                                                title="Fairness audit report"
                                                subtitle={`${targetColumn} vs ${sensitiveAttr}`}
                                                action={
                                                    <Button
                                                        variant="secondary" size="sm" icon={Download}
                                                        onClick={downloadReport}
                                                    >
                                                        Download
                                                    </Button>
                                                }
                                            />

                                            <pre className="p-5 rounded-xl bg-gray-100/60 border border-gray-200 font-mono text-[12px] leading-relaxed whitespace-pre-wrap overflow-x-auto text-gray-600">
                                                {reportData.report}
                                            </pre>

                                            {reportData.feature_scores && (
                                                <div className="mt-6">
                                                    <h3 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                                                        Per-feature scores
                                                    </h3>
                                                    <TableWrap>
                                                        <thead>
                                                            <tr>
                                                                <Th>Feature</Th>
                                                                <Th align="right">Fairness</Th>
                                                                <Th align="right">Bias amp.</Th>
                                                                <Th align="right">Utility</Th>
                                                                <Th align="center">Recommendation</Th>
                                                            </tr>
                                                        </thead>
                                                        <tbody>
                                                            {Object.entries(reportData.feature_scores)
                                                                .sort(([, a], [, b]) =>
                                                                    (a.fairness_score ?? 0) - (b.fairness_score ?? 0))
                                                                .map(([feature, score]) => (
                                                                    <tr key={feature} className="hover:bg-gray-100/50 transition-colors">
                                                                        <Td mono className="font-semibold text-gray-900">{feature}</Td>
                                                                        <Td align="right" mono>
                                                                            {score.fairness_score?.toFixed(3) ?? '—'}
                                                                        </Td>
                                                                        <Td align="right" mono className="text-red-600">
                                                                            {score.bias_amplification?.toFixed(3) ?? '—'}
                                                                        </Td>
                                                                        <Td align="right" mono>
                                                                            {score.correlation_with_target?.toFixed(3) ?? '—'}
                                                                        </Td>
                                                                        <Td align="center">
                                                                            <RecommendationBadge text={score.recommendation ?? 'keep'} />
                                                                        </Td>
                                                                    </tr>
                                                                ))}
                                                        </tbody>
                                                    </TableWrap>
                                                </div>
                                            )}

                                            {reportData.pareto_frontier?.length > 0 && (
                                                <div className="mt-6">
                                                    <h3 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                                                        Pareto frontier
                                                    </h3>
                                                    <div className="space-y-1.5">
                                                        {reportData.pareto_frontier.map((p) => (
                                                            <div key={p.feature} className="flex items-center gap-3 px-3 py-2 rounded-lg bg-gray-100/60 border border-gray-200">
                                                                <span className="w-36 shrink-0 font-mono text-[11.5px] font-semibold text-gray-700 truncate">
                                                                    {p.feature}
                                                                </span>
                                                                <div className="flex-1"><BiasBar value={p.bias} /></div>
                                                                <span className="shrink-0 text-[11.5px] text-gray-400 tabular">
                                                                    utility {p.utility?.toFixed(3)}
                                                                </span>
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                            )}
                                        </Card>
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
                        onClick={() => router.push('/trust')}
                    >
                        Next: trust monitor
                    </Button>
                </>
            )}
        </div>
    )
}
