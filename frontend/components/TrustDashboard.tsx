'use client'

import React, { useEffect, useState } from 'react'
import dynamic from 'next/dynamic'
import { trustAPI } from '@/lib/api'
import { Loader2, RefreshCw, BarChart3 } from 'lucide-react'

// Dynamic import for Plotly to avoid SSR issues
const Plot = dynamic(() => import('react-plotly.js'), {
    ssr: false,
    loading: () => (
        <div className="flex items-center justify-center h-[600px] bg-gray-50 rounded-xl border-2 border-dashed border-gray-200">
            <div className="flex flex-col items-center gap-3">
                <Loader2 className="w-10 h-10 text-blue-500 animate-spin" />
                <p className="text-gray-500 font-medium">Initializing Visualization Engine...</p>
            </div>
        </div>
    )
})

interface TrustDashboardProps {
    projectId: string
}

const TrustDashboard: React.FC<TrustDashboardProps> = ({ projectId }) => {
    const [plotData, setPlotData] = useState<any>(null)
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    const fetchDashboard = async () => {
        setLoading(true)
        setError(null)
        try {
            const data = await trustAPI.getDashboard(projectId)
            setPlotData(data)
        } catch (err: any) {
            console.error('Error fetching dashboard:', err)
            setError('Failed to load trust dashboard. Ensure trust scores have been calculated for this project.')
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        if (projectId) {
            fetchDashboard()
        }
    }, [projectId])

    if (loading) {
        return (
            <div className="flex items-center justify-center h-[600px] bg-white rounded-xl shadow-lg border border-gray-100">
                <div className="flex flex-col items-center gap-3">
                    <Loader2 className="w-12 h-12 text-blue-600 animate-spin" />
                    <p className="text-gray-600 font-semibold text-lg">Synthesizing Trust Intelligence...</p>
                </div>
            </div>
        )
    }

    if (error) {
        return (
            <div className="flex items-center justify-center h-[600px] bg-red-50 rounded-xl border border-red-100">
                <div className="text-center p-8 max-w-md">
                    <RefreshCw className="w-12 h-12 text-red-400 mx-auto mb-4 cursor-pointer hover:rotate-180 transition-transform" onClick={fetchDashboard} />
                    <p className="text-red-700 font-bold text-xl mb-2">Analysis Unavailable</p>
                    <p className="text-red-600 mb-6">{error}</p>
                    <button
                        onClick={fetchDashboard}
                        className="px-6 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors font-semibold"
                    >
                        Retry Analysis
                    </button>
                </div>
            </div>
        )
    }

    if (!plotData || (plotData.data && plotData.data.length === 0)) {
        return (
            <div className="card-custom bg-white p-12 text-center border-dashed border-2 flex flex-col items-center justify-center min-h-[400px]">
                <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <BarChart3 className="w-8 h-8 text-gray-300" />
                </div>
                <h3 className="text-xl font-black text-black mb-2">No Trust Data Available</h3>
                <p className="text-gray-500 max-w-md mx-auto mb-6 text-sm font-medium">
                    Train a model and run a trust audit to generate your continuous intelligence dashboard.
                </p>
                <a href="/models" className="btn-primary inline-flex items-center gap-2">
                   Go to Model Factory
                </a>
            </div>
        )
    }

    return (
        <div className="card-custom bg-white p-4 shadow-xl border border-gray-100/50">
            <div className="flex items-center justify-between mb-4 px-2">
                <h3 className="text-xl font-bold text-gray-800">Intelligence Dashboard</h3>
                <button
                    onClick={fetchDashboard}
                    className="p-2 text-gray-500 hover:text-blue-600 hover:bg-blue-50 rounded-full transition-all"
                    title="Refresh Dashboard"
                >
                    <RefreshCw className="w-5 h-5" />
                </button>
            </div>

            {plotData && (
                <div className="rounded-lg overflow-hidden border border-gray-100">
                    <Plot
                        data={plotData.data}
                        layout={{
                            ...plotData.layout,
                            autosize: true,
                            margin: { l: 40, r: 40, t: 60, b: 40 },
                            paper_bgcolor: 'rgba(0,0,0,0)',
                            plot_bgcolor: 'rgba(0,0,0,0)',
                            font: { family: 'inherit' }
                        }}
                        useResizeHandler={true}
                        style={{ width: '100%', height: '600px' }}
                        config={{
                            responsive: true,
                            displayModeBar: true,
                            displaylogo: false,
                            modeBarButtonsToRemove: ['select2d', 'lasso2d']
                        }}
                    />
                </div>
            )}
        </div>
    )
}

export default TrustDashboard
