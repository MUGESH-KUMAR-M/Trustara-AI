'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { dataAPI } from '@/lib/api'
import { Check, ChevronDown, Database, Loader2, Sparkles, Upload } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useClientValue } from '@/lib/useClientValue'

type Dataset = {
    file_id: string
    filename: string
    rows: number
    columns: number
    uploaded_at: string | null
    is_cleaned?: boolean
}

interface DatasetSelectorProps {
    onSelect: (fileId: string) => void
    currentFileId?: string
    label?: string
}

export default function DatasetSelector({ onSelect, currentFileId, label = 'Active dataset' }: DatasetSelectorProps) {
    const activeProjectId = useClientValue(() => localStorage.getItem('active_project_id'), null)
    /** null until the list for the active project has loaded */
    const [loaded, setLoaded] = useState<{ projectId: string; datasets: Dataset[] } | null>(null)
    const [isOpen, setIsOpen] = useState(false)
    const [chosen, setChosen] = useState<Dataset | null>(null)
    const autoSelectedRef = useRef(false)
    const rootRef = useRef<HTMLDivElement>(null)

    const datasets = useMemo(
        () => (loaded && loaded.projectId === activeProjectId ? loaded.datasets : []),
        [loaded, activeProjectId],
    )
    const loading = activeProjectId !== null && loaded?.projectId !== activeProjectId
    // The caller's id wins (only highlighted, never re-fired); else the user's pick.
    const selected = (currentFileId ? datasets.find((d) => d.file_id === currentFileId) : null) ?? chosen

    const handleSelect = useCallback((dataset: Dataset) => {
        setChosen(dataset)
        localStorage.setItem('currentFileId', dataset.file_id)
        onSelect(dataset.file_id)
        setIsOpen(false)
    }, [onSelect])

    // Latest props for the async callback below
    const currentFileIdRef = useRef(currentFileId)
    const handleSelectRef = useRef(handleSelect)
    useEffect(() => {
        currentFileIdRef.current = currentFileId
        handleSelectRef.current = handleSelect
    })

    useEffect(() => {
        if (!activeProjectId) return
        let cancelled = false
        dataAPI.listDatasets(activeProjectId)
            .then((data) => {
                if (cancelled) return
                const list = data || []
                setLoaded({ projectId: activeProjectId, datasets: list })
                // Auto-select the newest dataset once, when the caller has no selection yet.
                if (!currentFileIdRef.current && !autoSelectedRef.current && list.length > 0) {
                    autoSelectedRef.current = true
                    handleSelectRef.current(list[0])
                }
            })
            .catch(() => { if (!cancelled) setLoaded({ projectId: activeProjectId, datasets: [] }) })
        return () => { cancelled = true }
    }, [activeProjectId])

    useEffect(() => {
        if (!isOpen) return
        const onClick = (e: MouseEvent) => {
            if (rootRef.current && !rootRef.current.contains(e.target as Node)) setIsOpen(false)
        }
        const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setIsOpen(false) }
        document.addEventListener('mousedown', onClick)
        document.addEventListener('keydown', onKey)
        return () => {
            document.removeEventListener('mousedown', onClick)
            document.removeEventListener('keydown', onKey)
        }
    }, [isOpen])

    if (loading && datasets.length === 0) {
        return (
            <div>
                <span className="label-custom">{label}</span>
                <div className="flex items-center gap-2.5 px-3.5 py-3 rounded-xl border border-gray-200 bg-white">
                    <Loader2 size={15} className="animate-spin text-brand-500" />
                    <span className="text-[13px] text-gray-400">Loading datasets…</span>
                </div>
            </div>
        )
    }

    const empty = datasets.length === 0

    return (
        // While open the whole component is lifted into its own stacking
        // context. Without this, cards further down the page paint over the
        // menu because they come later in the DOM.
        <div className={cn('relative w-full', isOpen && 'z-[70]')} ref={rootRef}>
            <span className="label-custom">{label}</span>

            <button
                type="button"
                onClick={() => setIsOpen((v) => !v)}
                disabled={empty}
                aria-haspopup="listbox"
                aria-expanded={isOpen}
                className={cn(
                    'w-full flex items-center gap-3 px-3 py-2.5 rounded-xl border bg-white text-left transition-all duration-200 group',
                    'shadow-xs min-w-0',
                    empty
                        ? 'border-gray-200 opacity-70 cursor-not-allowed'
                        : 'border-gray-300 hover:border-brand-400 hover:shadow-md cursor-pointer',
                    isOpen && 'border-brand-500 shadow-md',
                )}
            >
                <span className={cn(
                    'shrink-0 w-9 h-9 rounded-lg border flex items-center justify-center transition-colors',
                    selected ? 'bg-brand-50 border-brand-200' : 'bg-gray-100 border-gray-200',
                )}>
                    <Database size={16} className={selected ? 'text-brand-600' : 'text-gray-400'} strokeWidth={2.1} />
                </span>

                <span className="min-w-0 flex-1">
                    <span className="block text-[13.5px] font-semibold text-gray-900 truncate" title={selected?.filename}>
                        {selected?.filename || (empty ? 'No datasets available' : 'Select a dataset')}
                    </span>
                    <span className="block text-[11.5px] text-gray-400 truncate mt-0.5 tabular">
                        {selected
                            ? <>
                                <span className="font-mono">{selected.file_id}</span>
                                {' · '}{(selected.rows || 0).toLocaleString()} rows
                                {' · '}{selected.columns} cols
                            </>
                            : 'Upload a file to begin'}
                    </span>
                </span>

                {selected?.is_cleaned && (
                    <span className="shrink-0 badge badge-success">
                        <Sparkles size={10} strokeWidth={2.6} /> Cleaned
                    </span>
                )}

                {!empty && (
                    <ChevronDown
                        size={16}
                        className={cn('shrink-0 text-gray-400 transition-transform duration-200', isOpen && 'rotate-180')}
                    />
                )}
            </button>

            {isOpen && !empty && (
                <div
                    role="listbox"
                    className="absolute top-full left-0 right-0 mt-2 bg-white border border-gray-200 rounded-xl shadow-2xl z-[70] py-1.5 max-h-72 overflow-y-auto scale-in origin-top"
                >
                    {datasets.map((d) => {
                        const active = selected?.file_id === d.file_id
                        return (
                            <button
                                key={d.file_id}
                                type="button"
                                role="option"
                                aria-selected={active}
                                onClick={() => handleSelect(d)}
                                className={cn(
                                    'w-full flex items-center gap-3 px-3 py-2.5 text-left transition-colors min-w-0',
                                    active ? 'bg-brand-50' : 'hover:bg-gray-100',
                                )}
                            >
                                <Database
                                    size={15}
                                    strokeWidth={2.1}
                                    className={cn('shrink-0', active ? 'text-brand-600' : 'text-gray-400')}
                                />
                                <span className="min-w-0 flex-1">
                                    <span
                                        className={cn(
                                            'block text-[13px] truncate',
                                            active ? 'font-bold text-brand-700' : 'font-medium text-gray-700',
                                        )}
                                        title={d.filename}
                                    >
                                        {d.filename}
                                    </span>
                                    <span className="block text-[11px] text-gray-400 truncate mt-0.5 tabular">
                                        {(d.rows || 0).toLocaleString()} rows
                                        {d.uploaded_at && ` · ${new Date(d.uploaded_at).toLocaleDateString()}`}
                                    </span>
                                </span>
                                {d.is_cleaned && (
                                    <Sparkles size={12} className="shrink-0 text-accent-500" strokeWidth={2.4} />
                                )}
                                {active && <Check size={15} strokeWidth={2.8} className="shrink-0 text-brand-600" />}
                            </button>
                        )
                    })}
                </div>
            )}

            {empty && !loading && (
                <Link
                    href="/upload"
                    className="mt-2 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-brand-600 hover:text-brand-700 transition-colors"
                >
                    <Upload size={13} strokeWidth={2.4} />
                    Upload your first dataset
                </Link>
            )}
        </div>
    )
}
