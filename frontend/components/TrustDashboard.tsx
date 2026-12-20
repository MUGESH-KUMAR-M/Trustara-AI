'use client'

import { useCallback, useEffect, useState } from 'react'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import { BarChart3, Brain, RefreshCw } from 'lucide-react'
import { trustAPI } from '@/lib/api'
import { Button, Card, CardHeader, EmptyState, LoadingState } from '@/components/ui'

const Plot = dynamic(() => import('react-plotly.js'), {
    ssr: false,
    loading: () => <LoadingState label="Loading charts…" className="h-[560px]" />,
})

interface TrustDashboardProps {
    projectId: string
}

export default function TrustDashboard({ projectId }: TrustDashboardProps) {
    const [plotData, setPlotData] = useState<any>(null)
    const [loading, setLoading] = useState(true)
    const [refreshing, setRefreshing] = useState(false)
    const [error, setError] = useState<string | null>(null)

    const fetchDashboard = useCallback(async (silent = false) => {
        if (silent) setRefreshing(true)
        else setLoading(true)
        setError(null)
        try {
            setPlotData(await trustAPI.getDashboard(projectId))
        } catch {
            setError('Could not load the dashboard. It needs at least one completed trust audit.')
        } finally {
            setLoading(false)
            setRefreshing(false)
        }
    }, [projectId])

    useEffect(() => {
        if (projectId) void fetchDashboard()
    }, [projectId, fetchDashboard])

    if (loading) {
        return <Card><LoadingState label="Building the trust dashboard…" className="h-[520px]" /></Card>
    }

    if (error) {
        return (
            <Card>
                <EmptyState
                    icon={BarChart3}
                    title="Dashboard unavailable"
                    description={error}
                    action={
                        <Button variant="secondary" icon={RefreshCw} onClick={() => fetchDashboard()}>
                            Try again
                        </Button>
                    }
                />
            </Card>
        )
    }

    if (!plotData || (plotData.data && plotData.data.length === 0)) {
        return (
            <Card>
                <EmptyState
                    icon={BarChart3}
                    title="No trust history yet"
                    description="Train a model and run a trust audit — the charts build from that history."
                    action={
                        <Link href="/models">
                            <Button icon={Brain}>Train a model</Button>
                        </Link>
                    }
                />
            </Card>
        )
    }

    // The API renders its own layout; re-tint the type and gridlines so the
    // chart matches the product palette rather than Plotly's defaults.
    const ink = '#394159'
    const grid = '#dfe3ec'

    return (
        <Card padded={false}>
            <div className="px-6 pt-5 pb-3">
                <CardHeader
                    className="mb-0"
                    icon={BarChart3}
                    title="Trust dashboard"
                    subtitle="Score history, pillar breakdown and drift"
                    action={
                        <button
                            onClick={() => fetchDashboard(true)}
                            title="Refresh"
                            aria-label="Refresh dashboard"
                            className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                        >
                            <RefreshCw size={15} className={refreshing ? 'animate-spin' : ''} strokeWidth={2.2} />
                        </button>
                    }
                />
            </div>

            <div className="px-3 pb-4 overflow-x-auto">
                <Plot
                    data={plotData.data}
                    layout={{
                        ...plotData.layout,
                        autosize: true,
                        margin: { l: 48, r: 32, t: 56, b: 44 },
                        paper_bgcolor: 'rgba(0,0,0,0)',
                        plot_bgcolor: 'rgba(0,0,0,0)',
                        font: { family: 'inherit', color: ink, size: 12 },
                        xaxis: { ...(plotData.layout?.xaxis ?? {}), gridcolor: grid, zerolinecolor: grid },
                        yaxis: { ...(plotData.layout?.yaxis ?? {}), gridcolor: grid, zerolinecolor: grid },
                        legend: { ...(plotData.layout?.legend ?? {}), font: { color: ink } },
                    }}
                    useResizeHandler
                    style={{ width: '100%', height: '560px' }}
                    config={{
                        responsive: true,
                        displaylogo: false,
                        modeBarButtonsToRemove: ['select2d', 'lasso2d'],
                    }}
                />
            </div>
        </Card>
    )
}
