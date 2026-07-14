'use client'

import { useState, useEffect, useRef } from 'react'
import { dataAPI } from '@/lib/api'
import { FileText, ChevronDown, Check, Loader2 } from 'lucide-react'

interface DatasetSelectorProps {
    onSelect: (fileId: string) => void;
    currentFileId?: string;
}

export default function DatasetSelector({ onSelect, currentFileId }: DatasetSelectorProps) {
    const [datasets, setDatasets] = useState<any[]>([])
    const [loading, setLoading] = useState(false)
    const [isOpen, setIsOpen] = useState(false)
    const [selectedDataset, setSelectedDataset] = useState<any>(null)
    // Track whether we have already fired onSelect during auto-init
    const autoSelectedRef = useRef(false)

    useEffect(() => {
        const activeProjectId = localStorage.getItem('active_project_id')
        if (activeProjectId) {
            fetchDatasets(activeProjectId)
        }
    }, [])

    useEffect(() => {
        if (datasets.length === 0) return
        if (currentFileId) {
            // Just highlight — caller already knows this id, no need to fire onSelect again
            const selected = datasets.find(d => d.file_id === currentFileId)
            if (selected) setSelectedDataset(selected)
        } else if (!autoSelectedRef.current) {
            // Nothing pre-selected: auto-pick the first dataset and notify caller once
            autoSelectedRef.current = true
            handleSelect(datasets[0])
        }
    }, [currentFileId, datasets])

    const fetchDatasets = async (projectId: string) => {
        setLoading(true)
        try {
            const data = await dataAPI.listDatasets(projectId)
            setDatasets(data || [])
        } catch (error) {
            console.error('Failed to fetch datasets', error)
        } finally {
            setLoading(false)
        }
    }

    const handleSelect = (dataset: any) => {
        setSelectedDataset(dataset)
        localStorage.setItem('currentFileId', dataset.file_id)
        onSelect(dataset.file_id)
        setIsOpen(false)
    }

    if (loading && datasets.length === 0) {
        return (
            <div className="flex items-center gap-2 p-2 text-gray-400">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span className="text-sm italic">Loading datasets...</span>
            </div>
        )
    }

    return (
        <div className="relative w-full">
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-widest mb-2 ml-1">Active Dataset</label>
            <div
                onClick={() => setIsOpen(!isOpen)}
                className="flex items-center justify-between gap-3 px-4 py-3 bg-white border border-gray-200 rounded-xl cursor-pointer hover:border-black transition-all shadow-sm group min-w-0"
            >
                <div className="flex items-center gap-3 min-w-0 flex-1">
                    <div className="p-2 bg-gray-50 rounded-lg group-hover:bg-gray-100 transition-colors shrink-0">
                        <FileText size={18} className="text-gray-600" />
                    </div>
                    <div className="min-w-0 flex-1">
                        <div
                            className="text-sm font-bold text-gray-900 truncate"
                            title={selectedDataset?.filename || (datasets.length === 0 && !loading ? 'No datasets available' : 'Select a dataset')}
                        >
                            {selectedDataset?.filename || (datasets.length === 0 && !loading ? 'No datasets available' : 'Select a dataset')}
                        </div>
                        <div className="text-[10px] text-gray-400 font-mono truncate">
                            {selectedDataset?.file_id || '---'} • {selectedDataset?.rows || 0} rows
                        </div>
                    </div>
                </div>
                <ChevronDown size={16} className={`text-gray-400 transition-transform shrink-0 ${isOpen ? 'rotate-180' : ''}`} />
            </div>

            {isOpen && (
                <div className="absolute top-full left-0 right-0 mt-2 bg-white border border-gray-200 rounded-xl shadow-2xl z-50 py-2 max-h-64 overflow-y-auto animate-in fade-in zoom-in-95">
                    {datasets.length === 0 ? (
                        <div className="px-4 py-8 text-center flex flex-col items-center">
                            <p className="text-sm text-gray-500 mb-4 font-medium">No datasets found.</p>
                            <a href="/upload" className="btn-primary inline-flex items-center gap-2 text-xs py-2">
                                Upload Data
                            </a>
                        </div>
                    ) : (
                        datasets.map((d) => (
                            <div
                                key={d.file_id}
                                onClick={() => handleSelect(d)}
                                className={`
                                    px-4 py-3 cursor-pointer flex items-center justify-between gap-3 hover:bg-gray-50 transition-colors min-w-0
                                    ${selectedDataset?.file_id === d.file_id ? 'bg-black/5' : ''}
                                `}
                            >
                                <div className="flex items-center gap-3 min-w-0 flex-1">
                                    <FileText size={16} className={`shrink-0 ${selectedDataset?.file_id === d.file_id ? 'text-black' : 'text-gray-400'}`} />
                                    <div className="min-w-0 flex-1">
                                        <div
                                            className={`text-sm truncate ${selectedDataset?.file_id === d.file_id ? 'font-bold text-black' : 'text-gray-700'}`}
                                            title={d.filename}
                                        >
                                            {d.filename}
                                        </div>
                                        <div className="text-[10px] text-gray-400 font-mono truncate">
                                            {d.rows} rows • {new Date(d.uploaded_at).toLocaleDateString()}
                                        </div>
                                    </div>
                                </div>
                                {selectedDataset?.file_id === d.file_id && (
                                    <Check size={16} className="text-black" />
                                )}
                            </div>
                        ))
                    )}
                </div>
            )}
        </div>
    )
}
