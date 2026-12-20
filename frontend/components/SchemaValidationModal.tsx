'use client'

import { useState } from 'react'
import { FileCheck, Info } from 'lucide-react'
import { dataAPI } from '@/lib/api'
import DatasetSelector from './DatasetSelector'
import { Alert, Button, Modal } from '@/components/ui'
import { errorMessage } from '@/lib/errors'
import type { SchemaValidationResult } from '@/lib/types'

interface SchemaValidationModalProps {
    isOpen: boolean
    onClose: () => void
    currentFileId: string
}

export default function SchemaValidationModal({
    isOpen, onClose, currentFileId,
}: SchemaValidationModalProps) {
    const [schemaSourceId, setSchemaSourceId] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [result, setResult] = useState<SchemaValidationResult | null>(null)
    const [error, setError] = useState<string | null>(null)

    const handleValidate = async () => {
        if (!schemaSourceId) return
        setLoading(true)
        setError(null)
        try {
            setResult(await dataAPI.validateSchema(currentFileId, schemaSourceId))
        } catch (err) {
            setError(errorMessage(err, 'Could not validate the schema.'))
        } finally {
            setLoading(false)
        }
    }

    const reset = () => {
        setResult(null)
        setSchemaSourceId(null)
        setError(null)
    }

    const issues: string[] = result?.errors ?? []

    return (
        <Modal
            open={isOpen}
            onClose={onClose}
            title="Schema validation"
            description="Check this dataset's columns and types against a reference dataset."
            size="lg"
            footer={
                result ? (
                    <>
                        <Button variant="secondary" onClick={reset}>Validate another</Button>
                        <Button onClick={onClose}>Done</Button>
                    </>
                ) : (
                    <>
                        <Button variant="secondary" onClick={onClose}>Cancel</Button>
                        <Button
                            icon={FileCheck}
                            onClick={handleValidate}
                            loading={loading}
                            disabled={!schemaSourceId}
                        >
                            Run validation
                        </Button>
                    </>
                )
            }
        >
            {error && <Alert tone="error" className="mb-5">{error}</Alert>}

            {!result ? (
                <div>
                    <p className="text-[13.5px] text-gray-500 leading-relaxed mb-4">
                        Pick the dataset whose structure is correct. This file&rsquo;s column names
                        and data types are compared against it.
                    </p>
                    <DatasetSelector
                        label="Reference schema"
                        onSelect={(fileId) => setSchemaSourceId(fileId)}
                    />
                </div>
            ) : (
                <div className="space-y-5">
                    <Alert
                        tone={result.valid ? 'success' : 'error'}
                        title={result.valid ? 'Schema matches' : 'Schema mismatch'}
                    >
                        {result.valid
                            ? 'Every column name and type matches the reference.'
                            : `${issues.length} discrepanc${issues.length === 1 ? 'y' : 'ies'} found between this dataset and the reference.`}
                    </Alert>

                    {issues.length > 0 && (
                        <div className="rounded-xl border border-gray-200 overflow-hidden">
                            <div className="flex items-center gap-2 px-4 py-3 bg-gray-100/60 border-b border-gray-200">
                                <Info size={14} strokeWidth={2.3} className="text-gray-400" />
                                <span className="text-[12.5px] font-bold text-gray-700">
                                    What differs
                                </span>
                            </div>
                            <ul className="divide-y divide-gray-100 max-h-72 overflow-y-auto">
                                {issues.map((issue, idx) => (
                                    <li
                                        key={idx}
                                        className="flex items-start gap-3 px-4 py-3 hover:bg-gray-100/50 transition-colors"
                                    >
                                        <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-red-500" />
                                        <span className="text-[13px] text-gray-700 leading-relaxed text-pretty">
                                            {issue}
                                        </span>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}
                </div>
            )}
        </Modal>
    )
}
