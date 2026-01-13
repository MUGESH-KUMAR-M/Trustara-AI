'use client'

import React, { useState } from 'react'
import { X, ShieldCheck, AlertOctagon, FileCheck, Check, Info } from 'lucide-react'
import { dataAPI } from '@/lib/api'
import DatasetSelector from './DatasetSelector'

interface SchemaValidationModalProps {
    isOpen: boolean
    onClose: () => void
    currentFileId: string
}

export default function SchemaValidationModal({
    isOpen,
    onClose,
    currentFileId
}: SchemaValidationModalProps) {
    const [schemaSourceId, setSchemaSourceId] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<any>(null)
    const [error, setError] = useState<string | null>(null)

    const handleValidate = async () => {
        if (!schemaSourceId) return
        setLoading(true)
        setError(null)
        try {
            const data = await dataAPI.validateSchema(currentFileId, schemaSourceId)
            setResult(data)
        } catch (err: any) {
            console.error("Validation failed:", err)
            setError(err.message || "Failed to validate schema")
        } finally {
            setLoading(false)
        }
    }

    const reset = () => {
        setResult(null)
        setSchemaSourceId(null)
        setError(null)
    }

    if (!isOpen) return null

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
            <div className="bg-[#1A1A1A] border border-white/10 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                {/* Header */}
                <div className="flex items-center justify-between p-6 border-b border-white/10 bg-white/5">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-emerald-500/20 rounded-lg">
                            <ShieldCheck className="w-6 h-6 text-emerald-400" />
                        </div>
                        <div>
                            <h2 className="text-xl font-bold text-white">Schema Validation</h2>
                            <p className="text-sm text-gray-400">Validate dataset structure against a reference</p>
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
                            <AlertOctagon className="w-5 h-5" />
                            <span>{error}</span>
                        </div>
                    )}

                    {!result ? (
                        <div className="space-y-6">
                            <div>
                                <label className="block text-sm font-medium text-gray-300 mb-2">
                                    Select Reference Schema Source
                                </label>
                                <p className="text-sm text-gray-500 mb-4">
                                    Choose a dataset that represents the correct schema (column names and types).
                                </p>
                                <div className="border border-white/10 rounded-xl overflow-hidden invert">
                                    <DatasetSelector
                                        onSelect={(fileId) => setSchemaSourceId(fileId)}
                                    />
                                </div>
                            </div>

                            <div className="flex justify-end pt-4">
                                <button
                                    onClick={handleValidate}
                                    disabled={!schemaSourceId || loading}
                                    className="px-6 py-3 bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-600 hover:to-teal-600 text-white font-semibold rounded-xl disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 transition-all shadow-lg hover:shadow-emerald-500/25"
                                >
                                    {loading ? (
                                        <>
                                            <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                            Validating...
                                        </>
                                    ) : (
                                        <>
                                            <FileCheck className="w-5 h-5" />
                                            Run Validation
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>
                    ) : (
                        <div className="space-y-6">
                            {/* Result Summary */}
                            <div className={`p-6 rounded-xl border ${result.valid ? 'bg-emerald-500/10 border-emerald-500/30' : 'bg-red-500/10 border-red-500/30'}`}>
                                <div className="flex items-center gap-4">
                                    <div className={`p-3 rounded-full ${result.valid ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'}`}>
                                        {result.valid ? <Check className="w-8 h-8" /> : <AlertOctagon className="w-8 h-8" />}
                                    </div>
                                    <div>
                                        <h3 className={`text-xl font-bold ${result.valid ? 'text-emerald-400' : 'text-red-400'}`}>
                                            {result.valid ? 'Schema Valid' : 'Schema Invalid'}
                                        </h3>
                                        <p className="text-gray-300 mt-1">
                                            {result.valid
                                                ? "The dataset perfectly matches the reference schema."
                                                : "Discrepancies found in column structure or data types."
                                            }
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {/* Issues List */}
                            {result.issues && result.issues.length > 0 && (
                                <div className="bg-white/5 rounded-xl border border-white/10 overflow-hidden">
                                    <div className="p-4 border-b border-white/10 bg-white/5">
                                        <h4 className="font-semibold text-white flex items-center gap-2">
                                            <Info className="w-4 h-4 text-gray-400" />
                                            Identified Issues
                                        </h4>
                                    </div>
                                    <div className="divide-y divide-white/10">
                                        {result.issues.map((issue: any, idx: number) => (
                                            <div key={idx} className="p-4 flex items-start gap-3 hover:bg-white/5 transition-colors">
                                                <span className="mt-1 w-2 h-2 bg-red-400 rounded-full shrink-0" />
                                                <p className="text-sm text-gray-300 leading-relaxed">{issue.message || issue}</p>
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
                                    Validate Another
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
