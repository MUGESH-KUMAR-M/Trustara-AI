'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { dataAPI } from '@/lib/api'
import DataHealthCard from '@/components/DataHealthCard'
import { Loader2, Activity } from 'lucide-react'

import DatasetSelector from '@/components/DatasetSelector'

export default function HealthPage() {
    const router = useRouter()
    const [loading, setLoading] = useState(false)
    const [healthReport, setHealthReport] = useState<any>(null)
    const [cleaning, setCleaning] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [fileId, setFileId] = useState<string | null>(null)

    useEffect(() => {
        const storedFileId = localStorage.getItem('currentFileId')
        if (storedFileId) {
            setFileId(storedFileId)
            runHealthCheck(storedFileId)
        }
    }, [])

    const handleDatasetSelect = (id: string) => {
        setFileId(id)
        runHealthCheck(id)
    }

    const runHealthCheck = async (id: string) => {
        setLoading(true)
        setError(null)

        try {
            const report = await dataAPI.checkHealth(id)
            setHealthReport(report)
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to check data health')
        } finally {
            setLoading(false)
        }
    }

    const handleClean = async (aggressive: boolean) => {
        const fileId = localStorage.getItem('currentFileId')
        if (!fileId) return

        setCleaning(true)
        setError(null)

        try {
            const result = await dataAPI.cleanData(fileId, aggressive)

            // Update file ID to cleaned version
            localStorage.setItem('currentFileId', result.cleaned_id)

            // Re-run health check
            await runHealthCheck(result.cleaned_id)

            alert(`Data cleaned!\n\nChanges made:\n${result.changes.join('\n')}`)
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to clean data')
        } finally {
            setCleaning(false)
        }
    }

    if (loading) {
        return (
            <div className="flex items-center justify-center h-96">
                <Loader2 className="w-12 h-12 animate-spin" />
                <span className="ml-3 text-lg">Running health check...</span>
            </div>
        )
    }

    if (error) {
        return (
            <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-red-800">
                <strong>Error:</strong> {error}
            </div>
        )
    } return (
        <div className="max-w-6xl mx-auto space-y-8">
            <div>
                <h1 className="text-3xl font-black text-black italic">
                    <Activity className="w-10 h-10 text-emerald-500" />
                    Data Health Check
                </h1>
                <p className="text-lg text-gray-600">
                    Comprehensive analysis of your data quality with actionable recommendations
                </p>
            </div>{healthReport && (
                <>
                    <DataHealthCard healthReport={healthReport} />

                    {/* Missing Values */}
                    {healthReport?.missing_values?.recommendations?.length > 0 && (
                        <div className="card-custom p-6">
                            <h2 className="text-2xl font-bold mb-4">Missing Values Analysis</h2>
                            <div className="space-y-3">
                                {healthReport?.missing_values?.recommendations?.map((rec: any, i: number) => (
                                    <div
                                        key={i}
                                        className={`p-4 border rounded-lg ${rec.severity === 'CRITICAL' ? 'border-red-300 bg-red-50' :
                                            rec.severity === 'HIGH' ? 'border-orange-300 bg-orange-50' :
                                                'border-yellow-300 bg-yellow-50'
                                            }`}
                                    >
                                        <div className="font-bold">{rec.column} - {rec.missing_pct}</div>
                                        <div className="text-sm mt-1">
                                            <strong>Action:</strong> {rec.recommended_action}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Cleaning Options */}
                    <div className="card-custom p-6">
                        <h2 className="text-2xl font-bold mb-4">Auto-Clean Options</h2>
                        <div className="grid md:grid-cols-2 gap-4">
                            <button
                                onClick={() => handleClean(false)}
                                disabled={cleaning}
                                className="btn-secondary p-6 disabled:opacity-50"
                            >
                                <div className="font-bold text-lg mb-2">Conservative Clean</div>
                                <div className="text-sm text-gray-600">
                                    Safe cleaning: removes duplicates, simple imputation
                                </div>
                            </button>

                            <button
                                onClick={() => handleClean(true)}
                                disabled={cleaning}
                                className="btn-secondary p-6 disabled:opacity-50"
                            >
                                <div className="font-bold text-lg mb-2">Aggressive Clean</div>
                                <div className="text-sm text-gray-600">
                                    Thorough: drops problematic columns, caps outliers
                                </div>
                            </button>
                        </div>

                        {cleaning && (
                            <div className="mt-4 flex items-center justify-center gap-2 text-gray-600">
                                <Loader2 className="w-5 h-5 animate-spin" />
                                <span>Cleaning data...</span>
                            </div>
                        )}
                    </div>

                    <button
                        onClick={() => router.push('/explore')}
                        className="btn-primary w-full py-4 text-lg"
                    >
                        Next: Explore Data →
                    </button>
                </>
            )}
        </div>
    )
}