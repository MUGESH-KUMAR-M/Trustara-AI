'use client'

import { useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { BarChart3, Brain, RefreshCw } from 'lucide-react'
import {
    Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { trustAPI } from '@/lib/api'
import { Button, Card, CardHeader, EmptyState, LoadingState } from '@/components/ui'
import ChartDataTable from '@/components/ChartDataTable'
import { AXIS_TICK, CHART_GRID, TOOLTIP_STYLE, seriesColor } from '@/lib/charts'
import { humanize } from '@/lib/utils'
import type { TrustTrend } from '@/lib/types'

const HISTORY_DAYS = 30

/**
 * Trust score history and the latest per-pillar scores, built from the
 * project's recorded audits (GET /api/trust/trend).
 */
export default function TrustDashboard({ projectId }: { projectId: string }) {
    const [trend, setTrend] = useState<TrustTrend | null>(null)
    const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
    const [reloadKey, setReloadKey] = useState(0)

    useEffect(() => {
        let cancelled = false
        trustAPI.getTrend(projectId, HISTORY_DAYS)
            .then((t) => { if (!cancelled) { setTrend(t); setState('ready') } })
            .catch(() => { if (!cancelled) setState('error') })
        return () => { cancelled = true }
    }, [projectId, reloadKey])

    const reload = () => { setState('loading'); setReloadKey((k) => k + 1) }

    const history = useMemo(
        () => (trend?.history ?? [])
            .filter((h) => h.overall_score != null && h.timestamp)
            .map((h) => ({
                time: new Date(h.timestamp as string).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }),
                score: h.overall_score as number,
            })),
        [trend],
    )

    const pillars = useMemo(() => {
        const latest = trend?.history?.[trend.history.length - 1]
        return Object.entries(latest?.breakdown ?? {}).map(([key, d]) => ({ pillar: humanize(key), score: d.score }))
    }, [trend])

    if (state === 'loading') {
        return <Card><LoadingState label="Loading trust history…" className="h-[320px]" /></Card>
    }

    if (state === 'error') {
        return (
            <Card>
                <EmptyState
                    icon={BarChart3}
                    title="Dashboard unavailable"
                    description="Could not load the trust history for this project."
                    action={<Button variant="secondary" icon={RefreshCw} onClick={reload}>Try again</Button>}
                />
            </Card>
        )
    }

    if (history.length === 0) {
        return (
            <Card>
                <EmptyState
                    icon={BarChart3}
                    title="No trust history yet"
                    description="Train a model and run a trust audit — the charts build from that history."
                    action={<Link href="/models"><Button icon={Brain}>Train a model</Button></Link>}
                />
            </Card>
        )
    }

    return (
        <Card>
            <CardHeader
                icon={BarChart3}
                title="Trust dashboard"
                subtitle={`Score history (last ${HISTORY_DAYS} days) and the latest pillar scores`}
                action={
                    <button
                        onClick={reload}
                        title="Refresh"
                        aria-label="Refresh dashboard"
                        className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                    >
                        <RefreshCw size={15} strokeWidth={2.2} />
                    </button>
                }
            />

            <div className="grid lg:grid-cols-2 gap-6">
                <div>
                    <p className="text-[11px] font-bold uppercase tracking-[0.1em] text-gray-400 mb-2">Overall score</p>
                    <div className="h-64 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={history} margin={{ top: 8, right: 12, bottom: 4, left: -16 }}>
                                <CartesianGrid stroke={CHART_GRID} />
                                <XAxis dataKey="time" tick={AXIS_TICK} stroke={CHART_GRID} minTickGap={24} />
                                <YAxis domain={[0, 100]} tick={AXIS_TICK} stroke={CHART_GRID} />
                                <Tooltip {...TOOLTIP_STYLE} formatter={(v) => Number(v).toFixed(1)} />
                                <Line type="monotone" dataKey="score" name="Trust score" stroke={seriesColor(0)} strokeWidth={2.5} dot={{ r: 3 }} />
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                    <ChartDataTable
                        caption="Overall trust score per audit"
                        columns={['Audit', 'Score']}
                        rows={history.map((h) => [h.time, h.score])}
                    />
                </div>

                <div>
                    <p className="text-[11px] font-bold uppercase tracking-[0.1em] text-gray-400 mb-2">Latest pillar scores</p>
                    {pillars.length > 0 ? (
                        <>
                            <div className="h-64 w-full">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart data={pillars} layout="vertical" margin={{ top: 4, right: 12, bottom: 4, left: 8 }}>
                                        <CartesianGrid stroke={CHART_GRID} horizontal={false} />
                                        <XAxis type="number" domain={[0, 100]} tick={AXIS_TICK} stroke={CHART_GRID} />
                                        <YAxis type="category" dataKey="pillar" width={130} tick={AXIS_TICK} stroke={CHART_GRID} />
                                        <Tooltip {...TOOLTIP_STYLE} formatter={(v) => Number(v).toFixed(1)} />
                                        <Bar dataKey="score" name="Score" fill={seriesColor(0)} radius={[0, 4, 4, 0]} />
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                            <ChartDataTable
                                caption="Latest score per trust pillar"
                                columns={['Pillar', 'Score']}
                                rows={pillars.map((p) => [p.pillar, p.score])}
                            />
                        </>
                    ) : (
                        <p className="text-[13px] text-gray-500">The latest audit has no pillar with evidence.</p>
                    )}
                </div>
            </div>
        </Card>
    )
}
