'use client'

import { useState } from 'react'
import { Activity, BarChart3 } from 'lucide-react'
import { dataAPI } from '@/lib/api'
import DatasetSelector from './DatasetSelector'
import { Alert, Button, Modal } from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { DriftResult } from '@/lib/types'

interface DriftAnalysisModalProps {
    isOpen: boolean
    onClose: () => void
    currentFileId: string
}

/** PSI convention: below 0.1 is stable, 0.1–0.25 moderate, above is severe. */
const DRIFT_WARN = 0.1
const DRIFT_SEVERE = 0.25

export default function DriftAnalysisModal({
    isOpen, onClose, currentFileId,
}: DriftAnalysisModalProps) {
    const [baselineId, setBaselineId] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<DriftResult | null>(null)
    const [error, setError] = useState<string | null>(null)

    const handleAnalyze = async () => {
        if (!baselineId) return
        setLoading(true)
        setError(null)
        try {
            setResult(await dataAPI.checkDrift(currentFileId, baselineId))
        } catch (err) {
            setError(errorMessage(err, 'Could not analyse drift.'))
        } finally {
            setLoading(false)
        }
    }

    const reset = () => {
        setResult(null)
        setBaselineId(null)
        setError(null)
    }

    const features = Object.entries(result?.features ?? {}) as [string, number][]
    const sorted = features.sort((a, b) => Number(b[1]) - Number(a[1]))

    return (
        <Modal
            open={isOpen}
            onClose={onClose}
            title="Drift analysis"
            description="Compare this dataset against a baseline to see which columns have shifted."
            size="lg"
            footer={
                result ? (
                    <>
                        <Button variant="secondary" onClick={reset}>Analyse another</Button>
                        <Button onClick={onClose}>Done</Button>
                    </>
                ) : (
                    <>
                        <Button variant="secondary" onClick={onClose}>Cancel</Button>
                        <Button
                            icon={Activity}
                            onClick={handleAnalyze}
                            loading={loading}
                            disabled={!baselineId}
                        >
                            Run analysis
                        </Button>
                    </>
                )
            }
        >
            {error && <Alert tone="error" className="mb-5">{error}</Alert>}

            {!result ? (
                <div>
                    <p className="text-[13.5px] text-gray-500 leading-relaxed mb-4">
                        Pick the reference dataset — usually the data the model was trained on.
                        Every column is compared against it.
                    </p>
                    <DatasetSelector
                        label="Baseline dataset"
                        onSelect={(fileId) => setBaselineId(fileId)}
                    />
                </div>
            ) : (
                <div className="space-y-5">
                    <Alert
                        tone={result.drift_detected ? 'warning' : 'success'}
                        title={result.drift_detected ? 'Drift detected' : 'No significant drift'}
                    >
                        {result.drift_detected
                            ? 'One or more columns have shifted away from the baseline. Retraining may be needed.'
                            : 'Every column matches the baseline within threshold.'}
                    </Alert>

                    {sorted.length > 0 && (
                        <div className="rounded-xl border border-gray-200 overflow-hidden">
                            <div className="flex items-center justify-between gap-3 px-4 py-3 bg-gray-100/60 border-b border-gray-200">
                                <span className="flex items-center gap-2 text-[12.5px] font-bold text-gray-700">
                                    <BarChart3 size={14} strokeWidth={2.3} className="text-gray-400" />
                                    Drift score per column
                                </span>
                                <span className="text-[11.5px] text-gray-400">Lower is better</span>
                            </div>

                            <div className="divide-y divide-gray-100 max-h-72 overflow-y-auto">
                                {sorted.map(([feature, score]) => {
                                    const v = Number(score)
                                    const severe = v >= DRIFT_SEVERE
                                    const warn = !severe && v >= DRIFT_WARN
                                    return (
                                        <div
                                            key={feature}
                                            className="flex items-center gap-3 px-4 py-2.5 hover:bg-gray-100/50 transition-colors"
                                        >
                                            <span className="min-w-0 flex-1 text-[13px] font-medium text-gray-700 truncate">
                                                {feature}
                                            </span>
                                            <div className="w-28 h-2 shrink-0 rounded-full bg-gray-200 overflow-hidden">
                                                <div
                                                    className={cn(
                                                        'h-full rounded-full transition-all duration-500',
                                                        severe ? 'bg-red-500' : warn ? 'bg-amber-500' : 'bg-green-500',
                                                    )}
                                                    style={{ width: `${Math.min(v * 100, 100)}%` }}
                                                />
                                            </div>
                                            <span className={cn(
                                                'w-16 shrink-0 text-right font-mono text-[12px] tabular',
                                                severe ? 'text-red-600' : warn ? 'text-amber-600' : 'text-gray-400',
                                            )}>
                                                {v.toFixed(4)}
                                            </span>
                                        </div>
                                    )
                                })}
                            </div>

                            <div className="flex flex-wrap items-center gap-4 px-4 py-2.5 border-t border-gray-200 bg-gray-100/40">
                                <span className="flex items-center gap-1.5 text-[11.5px] text-gray-400">
                                    <span className="w-2.5 h-2.5 rounded-sm bg-green-500" /> stable &lt; {DRIFT_WARN}
                                </span>
                                <span className="flex items-center gap-1.5 text-[11.5px] text-gray-400">
                                    <span className="w-2.5 h-2.5 rounded-sm bg-amber-500" /> moderate
                                </span>
                                <span className="flex items-center gap-1.5 text-[11.5px] text-gray-400">
                                    <span className="w-2.5 h-2.5 rounded-sm bg-red-500" /> severe ≥ {DRIFT_SEVERE}
                                </span>
                            </div>
                        </div>
                    )}
                </div>
            )}
        </Modal>
    )
}
