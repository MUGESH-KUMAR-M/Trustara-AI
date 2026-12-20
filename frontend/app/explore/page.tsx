'use client'

import { Fragment, useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  AlertTriangle, ArrowRight, BarChart3, Columns3, Copy, Download,
  Grid3x3, Lightbulb, MessageSquare, Rows3, ScanSearch,
  Search, ShieldCheck, Sparkles, Target, TrendingUp,
} from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, ResponsiveContainer, Tooltip } from 'recharts'
import { dataAPI, edaAPI } from '@/lib/api'
import DatasetSelector from '@/components/DatasetSelector'
import DriftAnalysisModal from '@/components/DriftAnalysisModal'
import SchemaValidationModal from '@/components/SchemaValidationModal'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, LoadingState,
  PageHeader, Stat, TableWrap, Td, Th,
} from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { ColumnsResponse, EdaAnalysis, EdaVisualizations } from '@/lib/types'

/** Everything the page renders, assembled from five endpoints. */
type ExploreData = EdaAnalysis & {
  columns: ColumnsResponse
  visualizations: EdaVisualizations
  shape: [number, number]
  missing_values: { total: number }
  duplicates: number
}

const BINS = 20

const SEVERITY_TONE: Record<string, 'error' | 'warning' | 'info'> = {
  HIGH: 'error',
  MODERATE: 'warning',
}

/** Diverging colour for a correlation in [-1, 1]. */
function corrColor(v: number) {
  const m = Math.min(1, Math.abs(v))
  // violet for positive, rose for negative — never rely on hue alone,
  // opacity carries the magnitude too.
  return v >= 0
    ? `color-mix(in srgb, var(--color-brand-500) ${(m * 100).toFixed(0)}%, transparent)`
    : `color-mix(in srgb, var(--color-red-500) ${(m * 100).toFixed(0)}%, transparent)`
}

export default function ExplorePage() {
  const router = useRouter()

  const [fileId, setFileId] = useState('')
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState<ExploreData | null>(null)
  const [error, setError] = useState('')
  const [mounted, setMounted] = useState(false)

  const [isDriftOpen, setIsDriftOpen] = useState(false)
  const [isValidationOpen, setIsValidationOpen] = useState(false)
  const [exporting, setExporting] = useState(false)

  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<{ answer: string } | null>(null)
  const [asking, setAsking] = useState(false)
  const [askError, setAskError] = useState('')

  useEffect(() => { setMounted(true) }, [])
  useEffect(() => {
    const saved = localStorage.getItem('currentFileId')
    if (saved) setFileId(saved)
  }, [])

  const handleDatasetSelect = (id: string) => {
    setFileId(id)
    setData(null)
    setAnswer(null)
    setError('')
  }

  const handleAnalyze = async () => {
    if (!fileId) return
    setLoading(true)
    setError('')
    try {
      const [result, summary, columns, viz, health] = await Promise.all([
        edaAPI.analyze(fileId),
        dataAPI.getSummary(fileId),
        dataAPI.getColumns(fileId),
        edaAPI.getVisualizations(fileId),
        dataAPI.checkHealth(fileId),
      ])

      setData({
        ...result,
        summary: { ...result.summary, ...summary },
        columns,
        visualizations: viz,
        shape: result.summary?.shape || [0, 0],
        missing_values: { total: health.missing_values?.total_missing || 0 },
        duplicates: health.duplicates?.count || 0,
        patterns: result.patterns || [],
        anomalies: result.anomalies || [],
        drivers: result.drivers || null,
        insights: result.insights || [],
      })
    } catch (err) {
      setError(errorMessage(err, 'Analysis failed. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  const handleExport = async () => {
    if (!fileId) return
    setExporting(true)
    try {
      const blob = await dataAPI.downloadReport(fileId, 'html')
      const url = window.URL.createObjectURL(new Blob([blob]))
      try {
        const a = document.createElement('a')
        a.href = url
        a.download = `eda_report_${fileId}.html`
        a.click()
      } finally {
        window.URL.revokeObjectURL(url)
      }
    } catch {
      setError('Could not export the report.')
    } finally {
      setExporting(false)
    }
  }

  const handleAsk = async () => {
    if (!question || !fileId) return
    setAsking(true)
    setAskError('')
    setAnswer(null)
    try {
      setAnswer(await edaAPI.askQuestion(fileId, question))
    } catch (err) {
      setAskError(errorMessage(err, 'Could not get an answer. The local LLM may not be running.'))
    } finally {
      setAsking(false)
    }
  }

  const chartInk = '#2f4370'
  const tooltipStyle = {
    backgroundColor: '#ffffff',
    border: '1px solid #dfe3ec',
    borderRadius: '8px',
    fontSize: '12px',
    boxShadow: '0 4px 12px -2px rgb(19 26 46 / 0.09)',
  }
  const tooltipItem = { color: '#161d33', fontSize: '12px' }

  /** Bin numeric distributions once per data change, not on every render. */
  const numericBins = useMemo(() => {
    const dists = data?.visualizations?.distributions
    if (!dists) return []
    return Object.entries(dists).map(([col, values]) => {
      const nums = values.filter((v): v is number => typeof v === 'number')
      if (nums.length === 0) return null
      // reduce, not spread — spread overflows the call stack on large columns
      const min = nums.reduce((a, b) => (a < b ? a : b), nums[0])
      const max = nums.reduce((a, b) => (a > b ? a : b), nums[0])
      const step = max === min ? 1 : (max - min) / BINS
      const bins = Array.from({ length: BINS }, (_, i) => ({
        bin: (min + i * step).toFixed(1),
        count: 0,
      }))
      for (const v of nums) {
        const idx = max === min ? 0 : Math.min(Math.floor((v - min) / step), BINS - 1)
        if (idx >= 0 && idx < BINS) bins[idx].count++
      }
      return { col, bins }
    }).filter((x): x is { col: string; bins: { bin: string; count: number }[] } => x !== null)
  }, [data])

  const correlation = data?.visualizations?.correlation

  return (
    <div>
      <PageHeader
        icon={ScanSearch}
        eyebrow="Step 3"
        title="Explore data"
        description="Automated EDA: distributions, correlations, patterns, anomalies and the features that actually drive the target."
      />

      {/* ── Controls ───────────────────────────────────────── */}
      <Card className="mb-5">
        <div className="flex flex-col lg:flex-row gap-4 lg:items-end">
          <div className="flex-1 min-w-0">
            <DatasetSelector onSelect={handleDatasetSelect} currentFileId={fileId || undefined} />
          </div>
          <Button
            size="lg" icon={Search}
            onClick={handleAnalyze}
            loading={loading}
            disabled={!fileId}
          >
            {loading ? 'Analysing…' : 'Run analysis'}
          </Button>
        </div>

        <div className="flex flex-wrap gap-2 mt-4 pt-4 border-t border-gray-200">
          <Button
            variant="secondary" size="sm" icon={TrendingUp}
            onClick={() => setIsDriftOpen(true)} disabled={!fileId}
          >
            Check drift
          </Button>
          <Button
            variant="secondary" size="sm" icon={ShieldCheck}
            onClick={() => setIsValidationOpen(true)} disabled={!fileId}
          >
            Validate schema
          </Button>
          <Button
            variant="secondary" size="sm" icon={Download}
            onClick={handleExport} loading={exporting} disabled={!fileId}
          >
            Export report
          </Button>
        </div>
      </Card>

      {error && <Alert tone="error" className="mb-5">{error}</Alert>}

      {!fileId && (
        <Card>
          <EmptyState
            icon={ScanSearch}
            title="No dataset selected"
            description="Pick or upload a dataset, then run the analysis."
            action={<Button icon={ArrowRight} onClick={() => router.push('/upload')}>Go to upload</Button>}
          />
        </Card>
      )}

      {fileId && !data && !loading && (
        <Card>
          <EmptyState
            icon={BarChart3}
            title="Ready to analyse"
            description="Run the analysis to profile every column, surface correlations, and flag anomalies."
            action={<Button icon={Search} onClick={handleAnalyze}>Run analysis</Button>}
          />
        </Card>
      )}

      {loading && <Card><LoadingState label="Profiling every column…" /></Card>}

      {data && !loading && (
        <div className="space-y-5 fade-in">
          {/* ── Summary ──────────────────────────────────── */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 stagger">
            <Stat label="Rows" value={(data.shape?.[0] || 0).toLocaleString()} icon={Rows3} tone="brand" />
            <Stat label="Columns" value={data.shape?.[1] || 0} icon={Columns3} tone="brand" />
            <Stat
              label="Missing values" value={(data.missing_values?.total ?? 0).toLocaleString()}
              icon={AlertTriangle}
              tone={(data.missing_values?.total ?? 0) > 0 ? 'warning' : 'success'}
            />
            <Stat
              label="Duplicate rows" value={(data.duplicates ?? 0).toLocaleString()}
              icon={Copy}
              tone={(data.duplicates ?? 0) > 0 ? 'warning' : 'success'}
            />
          </div>

          {/* ── Numeric summary ──────────────────────────── */}
          {data.summary?.numeric_summary && (
            <Card padded={false}>
              <div className="px-6 pt-5 pb-4">
                <CardHeader
                  className="mb-0"
                  icon={BarChart3}
                  title="Numeric columns"
                  subtitle="Descriptive statistics per column"
                />
              </div>
              <TableWrap className="rounded-none border-x-0 border-b-0">
                <thead>
                  <tr>
                    <Th>Column</Th>
                    <Th align="right">Mean</Th>
                    <Th align="right">Std dev</Th>
                    <Th align="right">Min</Th>
                    <Th align="right">Median</Th>
                    <Th align="right">Max</Th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data.summary.numeric_summary).map(([col, stats]) => {
                    const fmt = (v: number | null | undefined) =>
                      v == null || Number.isNaN(Number(v)) ? '—' : Number(v).toFixed(4)
                    return (
                      <tr key={col} className="hover:bg-gray-100/50 transition-colors">
                        <Td className="font-semibold text-gray-900">{col}</Td>
                        <Td align="right" mono>{fmt(stats.mean)}</Td>
                        <Td align="right" mono>{fmt(stats.std)}</Td>
                        <Td align="right" mono>{fmt(stats.min)}</Td>
                        <Td align="right" mono>{fmt(stats['50%'])}</Td>
                        <Td align="right" mono>{fmt(stats.max)}</Td>
                      </tr>
                    )
                  })}
                </tbody>
              </TableWrap>
            </Card>
          )}

          {/* ── Categorical summary ──────────────────────── */}
          {data.summary?.categorical_summary && (
            <Card padded={false}>
              <div className="px-6 pt-5 pb-4">
                <CardHeader
                  className="mb-0"
                  icon={Grid3x3}
                  title="Categorical columns"
                  subtitle="Cardinality and the most frequent value"
                />
              </div>
              <TableWrap className="rounded-none border-x-0 border-b-0">
                <thead>
                  <tr>
                    <Th>Column</Th>
                    <Th align="right">Unique</Th>
                    <Th>Most frequent</Th>
                    <Th>Share of rows</Th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data.summary.categorical_summary).map(([col, stats]) => {
                    const share = Math.min(
                      100,
                      (Number(stats.top_frequency) / (data.shape?.[0] || 1)) * 100,
                    )
                    return (
                      <tr key={col} className="hover:bg-gray-100/50 transition-colors">
                        <Td className="font-semibold text-gray-900">{col}</Td>
                        <Td align="right" mono>{stats.unique_values}</Td>
                        <Td className="max-w-[14rem] truncate">{String(stats.top_value).trim()}</Td>
                        <Td>
                          <div className="flex items-center gap-3 min-w-[9rem]">
                            <div className="flex-1 h-2 rounded-full bg-gray-200 overflow-hidden">
                              <div
                                className="h-full rounded-full bg-brand-500"
                                style={{ width: `${share}%` }}
                              />
                            </div>
                            <span className="shrink-0 text-[11.5px] text-gray-400 tabular">
                              {share.toFixed(1)}%
                            </span>
                          </div>
                        </Td>
                      </tr>
                    )
                  })}
                </tbody>
              </TableWrap>
            </Card>
          )}

          {/* ── Correlations + columns ───────────────────── */}
          <div className="grid lg:grid-cols-2 gap-5">
            <Card>
              <CardHeader
                icon={BarChart3}
                title="Notable correlations"
                subtitle="Pairs the engine considers meaningfully related"
              />
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {data.correlations?.length > 0 ? (
                  data.correlations.map((corr, i) => (
                    <div
                      key={i}
                      className="p-3.5 rounded-xl bg-gray-100/60 border border-gray-200"
                    >
                      <div className="flex items-start justify-between gap-3 mb-1.5">
                        <span className="text-[12.5px] font-bold text-gray-900 min-w-0 truncate">
                          {corr.feature_1} ↔ {corr.feature_2}
                        </span>
                        <Badge tone={Math.abs(corr.correlation) > 0.7 ? 'error' : 'info'}>
                          {corr.strength}
                        </Badge>
                      </div>
                      <p className="text-[12.5px] text-gray-500 leading-snug text-pretty">
                        {corr.description}
                      </p>
                    </div>
                  ))
                ) : (
                  <EmptyState
                    icon={BarChart3}
                    title="No strong correlations"
                    description="No column pair crossed the significance threshold."
                  />
                )}
              </div>
            </Card>

            {data.columns?.columns && (
              <Card>
                <CardHeader
                  icon={Columns3}
                  title="Columns"
                  subtitle={`${data.columns.columns.length} in this dataset`}
                />
                <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                  {data.columns.columns.map((col) => (
                    <div
                      key={col.name}
                      className="flex items-center justify-between gap-3 p-3 rounded-xl bg-gray-100/60 border border-gray-200"
                    >
                      <span className="min-w-0">
                        <span className="block text-[12.5px] font-bold text-gray-900 truncate">
                          {col.name}
                        </span>
                        <span className="block text-[11px] font-mono text-gray-400 mt-0.5">
                          {col.dtype}
                        </span>
                      </span>
                      <span className="text-right shrink-0">
                        <span className="block text-[12.5px] font-bold text-gray-900 tabular">
                          {Number(col.unique).toLocaleString()}
                        </span>
                        <span className="block text-[10.5px] text-gray-400 uppercase tracking-[0.08em]">
                          unique
                        </span>
                      </span>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>

          {/* ── Patterns ─────────────────────────────────── */}
          {data.patterns?.length > 0 && (
            <Card>
              <CardHeader
                icon={TrendingUp}
                title="Distribution patterns"
                subtitle="Shapes that affect which model and preprocessing to choose"
                action={<Badge tone="info">{data.patterns.length}</Badge>}
              />
              <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3 max-h-[30rem] overflow-y-auto pr-1">
                {data.patterns.map((p, i) => (
                  <div key={i} className="p-4 rounded-xl border border-gray-200 bg-gray-100/40">
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <span className="text-[12.5px] font-bold text-gray-900 truncate">{p.column}</span>
                      <Badge tone="neutral">{p.type}</Badge>
                    </div>
                    <p className="text-[12px] text-gray-500 leading-snug text-pretty">{p.description}</p>
                    <p className="text-[11.5px] text-gray-400 mt-2 pt-2 border-t border-gray-200 leading-snug text-pretty">
                      {p.implication}
                    </p>
                    {p.skewness != null && (
                      <p className="mt-1.5 text-[11px] font-mono text-gray-400">
                        skewness {Number(p.skewness).toFixed(3)}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* ── Anomalies ────────────────────────────────── */}
          {data.anomalies?.length > 0 && (
            <Card>
              <CardHeader
                icon={AlertTriangle}
                title="Statistical anomalies"
                subtitle="Columns with values well outside the expected range"
                action={<Badge tone="error">{data.anomalies.length}</Badge>}
              />
              <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
                {data.anomalies.map((a, i) => (
                  <div key={i} className="p-4 rounded-xl border border-red-200 bg-red-50/60">
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <span className="text-[12.5px] font-bold text-gray-900 truncate">{a.column}</span>
                      <Badge tone={SEVERITY_TONE[a.severity] ?? 'info'}>{a.severity}</Badge>
                    </div>
                    <p className="text-[12px] text-gray-600 leading-snug text-pretty">{a.description}</p>
                    <div className="flex items-center justify-between gap-2 mt-2.5 pt-2.5 border-t border-red-200">
                      <span className="text-[11.5px] font-bold text-red-600 tabular">
                        {(a.count ?? 0).toLocaleString()} outliers
                      </span>
                      <span className="text-[11.5px] font-mono text-gray-400">
                        {a.percentage != null ? Number(a.percentage).toFixed(2) : '—'}%
                      </span>
                    </div>
                    {(a.example_values?.length ?? 0) > 0 && (
                      <p className="mt-1.5 text-[11px] text-gray-400 truncate">
                        e.g. {(a.example_values ?? []).slice(0, 3).join(', ')}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* ── Key drivers ──────────────────────────────── */}
          {data.drivers && data.drivers.key_drivers.length > 0 && (
            <Card>
              <CardHeader
                icon={Target}
                title="Key drivers"
                subtitle={`Chi-squared association with ${data.drivers.target_column}`}
              />
              <div className="space-y-2.5">
                {(() => {
                  const drivers = data.drivers?.key_drivers ?? []
                  const max = drivers.reduce((m, x) => Math.max(m, x.chi2_statistic ?? 0), 1)
                  return [...drivers]
                    .sort((a, b) => (b.chi2_statistic ?? 0) - (a.chi2_statistic ?? 0))
                    .map((d, i) => (
                      <div key={i} className="flex items-center gap-3">
                        <span className="w-32 shrink-0 text-[12.5px] font-medium text-gray-600 truncate text-right">
                          {d.feature}
                        </span>
                        <div className="flex-1 h-2 rounded-full bg-gray-200 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-brand-500 transition-all duration-700"
                            style={{ width: `${Math.min(100, ((d.chi2_statistic ?? 0) / max) * 100)}%` }}
                          />
                        </div>
                        <span className="w-20 shrink-0 text-right text-[11.5px] font-mono text-gray-400">
                          χ² {(d.chi2_statistic ?? 0).toFixed(0)}
                        </span>
                      </div>
                    ))
                })()}
              </div>
            </Card>
          )}

          {/* ── Charts ───────────────────────────────────── */}
          {mounted && data.visualizations && (
            <Card>
              <CardHeader
                icon={BarChart3}
                title="Distributions"
                subtitle="Shape of each column at a glance"
              />

              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {numericBins.map(({ col, bins }) => {
                  const gid = `grad-${col.replace(/\W+/g, '_')}`
                  return (
                    <div key={col} className="p-4 rounded-xl bg-gray-100/50 border border-gray-200">
                      <p className="text-[11px] font-bold uppercase tracking-[0.09em] text-gray-400 mb-2 truncate">
                        {col}
                      </p>
                      <div className="h-32 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <AreaChart data={bins}>
                            <defs>
                              <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
                                <stop offset="5%" stopColor={chartInk} stopOpacity={0.7} />
                                <stop offset="95%" stopColor={chartInk} stopOpacity={0.04} />
                              </linearGradient>
                            </defs>
                            <Area
                              type="monotone" dataKey="count"
                              stroke={chartInk} strokeWidth={2}
                              fillOpacity={1} fill={`url(#${gid})`}
                            />
                            <Tooltip
                              contentStyle={tooltipStyle}
                              itemStyle={tooltipItem}
                              labelStyle={{ display: 'none' }}
                            />
                          </AreaChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )
                })}

                {data.visualizations.categorical_distributions &&
                  Object.entries(data.visualizations.categorical_distributions).map(
                    ([col, catDist]) => {
                      const chartData = (catDist.labels || []).map((label: string, i: number) => ({
                        name: label,
                        value: catDist.values[i],
                      }))
                      return (
                        <div key={col} className="p-4 rounded-xl bg-gray-100/50 border border-gray-200">
                          <p className="text-[11px] font-bold uppercase tracking-[0.09em] text-gray-400 mb-2 truncate">
                            {col}
                          </p>
                          <div className="h-32 w-full">
                            <ResponsiveContainer width="100%" height="100%">
                              <BarChart data={chartData}>
                                <Bar dataKey="value" fill={chartInk} radius={[4, 4, 0, 0]} />
                                <Tooltip contentStyle={tooltipStyle} itemStyle={tooltipItem} />
                              </BarChart>
                            </ResponsiveContainer>
                          </div>
                        </div>
                      )
                    },
                  )}
              </div>

              {/* Correlation matrix */}
              {correlation && (
                <div className="mt-7 pt-6 border-t border-gray-200">
                  <h4 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-4">
                    Correlation matrix
                  </h4>
                  <div className="overflow-x-auto pb-2">
                    <div className="inline-block min-w-full">
                      <div
                        className="grid gap-1"
                        style={{
                          gridTemplateColumns: `7rem repeat(${correlation.columns.length}, minmax(34px, 1fr))`,
                        }}
                      >
                        {/* header row */}
                        <span />
                        {correlation.columns.map((col: string) => (
                          <span
                            key={col}
                            title={col}
                            className="text-[9.5px] font-semibold text-gray-400 truncate text-center pb-1"
                          >
                            {col.slice(0, 6)}
                          </span>
                        ))}

                        {/* body rows, each labelled */}
                        {correlation.values.map((row: number[], r: number) => (
                          // A keyless fragment inside a map warns at runtime
                          <Fragment key={`row-${r}`}>
                            <span
                              title={correlation.columns[r]}
                              className="text-[10.5px] font-medium text-gray-500 truncate text-right pr-2 self-center"
                            >
                              {correlation.columns[r]}
                            </span>
                            {row.map((val: number, c: number) => (
                              <span
                                key={`${r}-${c}`}
                                title={`${correlation.columns[r]} ↔ ${correlation.columns[c]}: ${val.toFixed(2)}`}
                                className="aspect-square rounded-[3px] border border-gray-200/50"
                                style={{ backgroundColor: corrColor(val) }}
                              />
                            ))}
                          </Fragment>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-5 mt-3 text-[11.5px] text-gray-400">
                    <span className="flex items-center gap-1.5">
                      <span className="w-3 h-3 rounded-sm bg-brand-500" /> positive
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="w-3 h-3 rounded-sm bg-red-500" /> negative
                    </span>
                    <span>Opacity encodes strength.</span>
                  </div>
                </div>
              )}
            </Card>
          )}

          {/* ── Insights ─────────────────────────────────── */}
          {data.insights?.length > 0 && (
            <Card>
              <CardHeader icon={Lightbulb} title="Insights" subtitle="Generated from the profile above" />
              <ul className="space-y-1.5">
                {data.insights.map((line: string, i: number) => {
                  const text = line.replace(/[^\x20-\x7E\n]/g, '')
                  if (!text.trim()) return null
                  const indented = /^\s{2,}/.test(text)
                  return (
                    <li
                      key={i}
                      className={cn(
                        'leading-relaxed text-pretty',
                        indented
                          ? 'ml-5 text-[13px] text-gray-500'
                          : 'text-[13.5px] font-semibold text-gray-900',
                      )}
                    >
                      {text.trim()}
                    </li>
                  )
                })}
              </ul>
            </Card>
          )}
        </div>
      )}

      {/* ── Ask a question ─────────────────────────────────── */}
      <Card className="mt-5">
        <CardHeader
          icon={MessageSquare}
          title="Ask about this data"
          subtitle="Answered by the local LLM — nothing leaves your network"
          action={!fileId && <Badge tone="neutral">Select a dataset first</Badge>}
        />

        <div className="flex gap-2.5">
          <input
            className="input-custom flex-1"
            placeholder="e.g. which column has the most missing values?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !asking && fileId) void handleAsk() }}
            disabled={asking || !fileId}
          />
          <Button
            icon={Sparkles}
            onClick={handleAsk}
            loading={asking}
            disabled={!fileId || !question.trim()}
          >
            Ask
          </Button>
        </div>

        {askError && <Alert tone="error" className="mt-4">{askError}</Alert>}

        {asking && (
          <div className="mt-4 space-y-2.5">
            <div className="skeleton h-3 w-3/4" />
            <div className="skeleton h-3 w-full" />
            <div className="skeleton h-3 w-5/6" />
          </div>
        )}

        {answer && !asking && (
          <div className="mt-4 p-5 rounded-xl bg-gray-100/60 border border-gray-200 scale-in">
            <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gray-400 mb-3">
              Answer
            </p>
            <div className="space-y-2">
              {(answer.answer || JSON.stringify(answer))
                .replace(/[^\x20-\x7E\n]/g, '')
                .split('\n')
                .filter((l: string) => l.trim())
                .map((line: string, i: number) => {
                  const listItem = /^\s*(\d+\.|[•\-*])\s/.test(line)
                  return (
                    <p
                      key={i}
                      className={cn(
                        'text-[13.5px] leading-relaxed text-pretty',
                        listItem
                          ? 'pl-3 border-l-2 border-brand-200 text-gray-600'
                          : 'text-gray-700',
                      )}
                    >
                      {line.trim()}
                    </p>
                  )
                })}
            </div>
          </div>
        )}
      </Card>

      <DriftAnalysisModal
        isOpen={isDriftOpen}
        onClose={() => setIsDriftOpen(false)}
        currentFileId={fileId}
      />
      <SchemaValidationModal
        isOpen={isValidationOpen}
        onClose={() => setIsValidationOpen(false)}
        currentFileId={fileId}
      />

      <Button
        className="mt-6"
        size="lg"
        fullWidth
        variant="secondary"
        iconRight={ArrowRight}
        onClick={() => router.push('/models')}
      >
        Next: build a model
      </Button>
    </div>
  )
}
