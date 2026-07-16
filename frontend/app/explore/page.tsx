'use client'

import { useState, useEffect } from 'react'
import { Search, BarChart2, MessageSquare, Loader2, TrendingUp, AlertTriangle, Target, Lightbulb, ArrowRight } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, BarChart, Bar, Tooltip } from 'recharts'
import { edaAPI, dataAPI } from '@/lib/api'

import DatasetSelector from '@/components/DatasetSelector'
import DriftAnalysisModal from '@/components/DriftAnalysisModal'
import SchemaValidationModal from '@/components/SchemaValidationModal'

export default function ExplorePage() {
  const [fileId, setFileId] = useState<string>('')
  
  useEffect(() => {
    const saved = localStorage.getItem('currentFileId')
    if (saved) setFileId(saved)
  }, [])

  const [loading, setLoading] = useState(false)
  const [data, setData] = useState<any>(null)
  const [mounted, setMounted] = useState(false)

  useEffect(() => { setMounted(true) }, [])

  // Modal states
  const [isDriftOpen, setIsDriftOpen] = useState(false)
  const [isValidationOpen, setIsValidationOpen] = useState(false)

  // Natural Language Query
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<any>(null)
  const [asking, setAsking] = useState(false)
  const [askError, setAskError] = useState('')

  const handleDatasetSelect = (id: string) => {
    setFileId(id)
    setData(null)
    setAnswer(null)
  }

  const handleAnalyze = async () => {
    if (!fileId) return
    setLoading(true)
    try {
      const [result, summary, columns, viz, health] = await Promise.all([
        edaAPI.analyze(fileId),
        dataAPI.getSummary(fileId),
        dataAPI.getColumns(fileId),
        edaAPI.getVisualizations(fileId),
        dataAPI.checkHealth(fileId)
      ])

      setData({
        ...result,
        summary: { ...result.summary, ...summary },
        columns,
        visualizations: viz,
        shape: result.summary?.shape || [0, 0],
        missing_values: {
          total: health.missing_values?.total_missing || 0
        },
        duplicates: health.duplicates?.count || 0,
        patterns: result.patterns || [],
        anomalies: result.anomalies || [],
        drivers: result.drivers || null,
        insights: result.insights || []
      })
    } catch (err) {
      console.error(err)
      alert("Failed to analyze architecture")
    } finally {
      setLoading(false)
    }
  }

  const handleAsk = async () => {
    if (!question || !fileId) return
    setAsking(true)
    setAskError('')
    setAnswer(null)
    try {
      const res = await edaAPI.askQuestion(fileId, question)
      setAnswer(res)
    } catch (err: any) {
      setAskError(err?.response?.data?.detail || 'Failed to get an answer. Try again.')
    } finally {
      setAsking(false)
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-black text-black italic">EXPLORE ARCHITECTURE</h1>
        <p className="text-gray-400 font-bold uppercase tracking-[0.2em] text-[10px]">Autonomous EDA and Logic Synthesis</p>
      </div>

      {/* Control Panel */}
      <div className="card-custom p-8 bg-black">
        <div className="flex flex-col md:flex-row gap-6 items-end">
          <div className="flex-1 w-full invert contrast-[2]">
            <DatasetSelector onSelect={handleDatasetSelect} currentFileId={fileId || undefined} />
          </div>
          <button
            onClick={handleAnalyze}
            disabled={loading || !fileId}
            className="w-full md:w-auto h-[52px] bg-white text-black font-black uppercase tracking-widest text-xs px-12 rounded-xl hover:bg-white/90 active:scale-95 transition-all disabled:opacity-50"
          >
            {loading ? <Loader2 className="animate-spin" /> : 'Run Neural Analysis'}
          </button>
        </div>

        <div className="flex flex-wrap gap-3 mt-6">
          <button
            onClick={() => setIsDriftOpen(true)}
            className="px-4 py-2 border border-white/20 text-white/70 text-[10px] font-black uppercase tracking-[0.2em] rounded-lg hover:bg-white/10 transition-all"
          >
            Check Neural Drift
          </button>
          <button
            onClick={() => setIsValidationOpen(true)}
            className="px-4 py-2 border border-white/20 text-white/70 text-[10px] font-black uppercase tracking-[0.2em] rounded-lg hover:bg-white/10 transition-all"
          >
            Validate Logical Schema
          </button>
          <button
            onClick={async () => {
              if (!fileId) return;
              const blob = await dataAPI.downloadReport(fileId, 'html');
              const url = window.URL.createObjectURL(new Blob([blob]));
              const link = document.createElement('a');
              link.href = url;
              link.setAttribute('download', `report_${fileId}.html`);
              document.body.appendChild(link);
              link.click();
              link.remove();
            }}
            className="px-4 py-2 bg-white/5 border border-white/20 text-white/70 text-[10px] font-black uppercase tracking-[0.2em] rounded-lg hover:bg-white/10 transition-all"
          >
            Generate Synthesis Report
          </button>
        </div>
      </div>

      {!fileId && !data && (
        <div className="py-20 text-center border-2 border-dashed border-gray-200 rounded-xl flex flex-col items-center justify-center">
          <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
            <Search className="w-8 h-8 text-gray-300" />
          </div>
          <h3 className="text-xl font-black text-black mb-2">No Dataset Selected</h3>
          <p className="text-gray-500 text-sm mb-6 max-w-sm">
            Upload a dataset to run neural analysis, explore logical schemas, and detect drift.
          </p>
          <a href="/upload" className="btn-primary inline-flex items-center gap-2">
            Go to Data Upload
          </a>
        </div>
      )}

      {fileId && !data && !loading && (
        <div className="py-20 text-center border-2 border-dashed border-gray-200 rounded-xl flex flex-col items-center justify-center">
          <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
            <BarChart2 className="w-8 h-8 text-gray-300" />
          </div>
          <h3 className="text-xl font-black text-black mb-2">Ready for Neural Analysis</h3>
          <p className="text-gray-500 text-sm mb-6 max-w-sm">
            Click &quot;Run Neural Analysis&quot; above to synthesize the logical schema and generate autonomous EDA.
          </p>
        </div>
      )}

      {data && (
        <div className="space-y-8 animate-slide-up">
          {/* Summary Stats */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Stat label="Total Nodes" value={data.shape?.[0] || 0} sub="Rows" />
            <Stat label="Neural Inputs" value={data.shape?.[1] || 0} sub="Columns" />
            <Stat label="Loss Buffers" value={data.missing_values?.total ?? 0} sub="Missing" />
            <Stat label="Redundancy" value={data.duplicates ?? 0} sub="Duplicates" />
          </div>

          {/* Statistical Matrix */}
          {data.summary?.numeric_summary && (
            <div className="card-custom overflow-hidden">
              <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between">
                <h3 className="text-xs font-black uppercase tracking-[0.2em]">Statistical Matrix</h3>
                <div className="px-3 py-1 bg-gray-100 text-black rounded-full text-[10px] font-black uppercase tracking-widest">Numerical</div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-gray-50/50">
                      <th className="px-8 py-4 text-[10px] font-black uppercase text-gray-400">Parameter</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Mean</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Std Dev</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Min</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">50%</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Max</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-50">
                    {Object.entries(data.summary.numeric_summary).map(([col, stats]: [string, any]) => {
                      const fmt = (v: any) => (v == null || isNaN(Number(v))) ? '—' : Number(v).toFixed(4)
                      return (
                        <tr key={col} className="hover:bg-gray-50/50 transition-colors">
                          <td className="px-8 py-4 text-sm font-black text-black">{col}</td>
                          <td className="px-6 py-4 text-sm font-mono text-gray-500">{fmt(stats.mean)}</td>
                          <td className="px-6 py-4 text-sm font-mono text-gray-500">{fmt(stats.std)}</td>
                          <td className="px-6 py-4 text-sm font-mono text-gray-500">{fmt(stats.min)}</td>
                          <td className="px-6 py-4 text-sm font-mono text-gray-500">{fmt(stats['50%'])}</td>
                          <td className="px-6 py-4 text-sm font-mono text-gray-500">{fmt(stats.max)}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Categorical Summary */}
          {data.summary?.categorical_summary && (
            <div className="card-custom overflow-hidden">
              <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between">
                <h3 className="text-xs font-black uppercase tracking-[0.2em]">Categorical Matrix</h3>
                <div className="px-3 py-1 bg-black text-white rounded-full text-[10px] font-black uppercase tracking-widest">Categorical</div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-gray-50/50">
                      <th className="px-8 py-4 text-[10px] font-black uppercase text-gray-400">Column</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Unique Values</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Top Value</th>
                      <th className="px-6 py-4 text-[10px] font-black uppercase text-gray-400">Top Frequency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-50">
                    {Object.entries(data.summary.categorical_summary).map(([col, stats]: [string, any]) => (
                      <tr key={col} className="hover:bg-gray-50/50 transition-colors">
                        <td className="px-8 py-4 text-sm font-black text-black">{col}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats.unique_values}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-700">{String(stats.top_value).trim()}</td>
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-3">
                            <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-black rounded-full"
                                style={{ width: `${Math.min(100, (stats.top_frequency / (data.shape?.[0] || 1)) * 100)}%` }}
                              />
                            </div>
                            <span className="text-xs font-mono text-gray-500 shrink-0">{stats.top_frequency != null ? Number(stats.top_frequency).toLocaleString() : '—'}</span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Synergy Correlations */}
            <div className="card-custom p-8">
              <h3 className="text-xs font-black uppercase tracking-[0.2em] mb-6 flex items-center gap-2">
                <BarChart2 size={16} /> Synergy Correlations
              </h3>
              <div className="space-y-3 h-80 overflow-auto pr-2 custom-scrollbar">
                {data.correlations && data.correlations.length > 0 ? (
                  data.correlations.map((corr: any, i: number) => (
                    <div key={i} className="p-4 bg-gray-50 rounded-xl border-l-4 border-black hover:bg-gray-100 transition-colors">
                      <div className="flex justify-between items-start mb-1">
                        <div className="text-[10px] font-black uppercase tracking-wider text-black">
                          {corr.feature_1} ↔ {corr.feature_2}
                        </div>
                        <div className={`text-[10px] font-black px-2 py-0.5 rounded-full ${Math.abs(corr.correlation) > 0.7 ? 'bg-black text-white' : 'bg-gray-100 text-black'}`}>
                          {corr.strength}
                        </div>
                      </div>
                      <div className="text-xs text-gray-600 leading-relaxed">
                        {corr.description}
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="h-full flex flex-col items-center justify-center text-gray-400 opacity-50">
                    <BarChart2 size={48} className="mb-4 stroke-1" />
                    <div className="text-[10px] font-black uppercase tracking-[0.2em]">No Strong Synergies Detected</div>
                  </div>
                )}
              </div>
            </div>

            {/* Neural Inputs */}
            {data.columns?.columns && (
              <div className="card-custom p-8">
                <h3 className="text-xs font-black uppercase tracking-[0.2em] mb-6">Input Architecture</h3>
                <div className="space-y-4">
                  {data.columns.columns.slice(0, 5).map((col: any) => (
                    <div key={col.name} className="flex items-center justify-between p-4 bg-gray-50 rounded-xl group border border-transparent hover:border-black/5 transition-all">
                      <div>
                        <div className="text-xs font-black text-black">{col.name}</div>
                        <div className="text-[10px] font-bold text-gray-400 uppercase tracking-tighter">{col.dtype}</div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs font-black text-black">{col.unique}</div>
                        <div className="text-[10px] font-bold text-gray-400 uppercase tracking-tighter">Unique Val</div>
                      </div>
                    </div>
                  ))}
                  {data.columns.columns.length > 5 && (
                    <div className="text-center text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] pt-4">
                      + {data.columns.columns.length - 5} additional inputs
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Pattern Intelligence */}
          {data.patterns && data.patterns.length > 0 && (
            <div className="card-custom overflow-hidden">
              <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between flex-wrap gap-3">
                <h3 className="text-xs font-black uppercase tracking-[0.2em] flex items-center gap-2">
                  <TrendingUp size={14} /> Pattern Intelligence
                  <span className="ml-2 px-2 py-0.5 bg-black text-white rounded-full text-[10px]">{data.patterns.length}</span>
                </h3>
                <div className="flex flex-wrap gap-2">
                  {(['Skewed Distribution', 'Bimodal Distribution', 'Low Variance'] as const).map((t: string) => {
                    const count = data.patterns.filter((p: any) => p.type === t).length
                    if (count === 0) return null
                    return (
                      <span key={t} className={`px-2 py-0.5 rounded-full text-[10px] font-black ${
                        t === 'Skewed Distribution' ? 'bg-black text-white' :
                        t === 'Bimodal Distribution' ? 'bg-gray-200 text-black' :
                        'bg-gray-100 text-gray-500'
                      }`}>{count} {t}</span>
                    )
                  })}
                </div>
              </div>
              <div className="p-6">
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 max-h-[500px] overflow-y-auto pr-1 custom-scrollbar">
                  {data.patterns.map((p: any, i: number) => (
                    <div key={i} className="p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-white hover:border-black/10 hover:shadow-sm transition-all">
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <span className="text-xs font-black text-black">{p.column}</span>
                        <span className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-black ${
                          p.type === 'Skewed Distribution' ? 'bg-black text-white' :
                          p.type === 'Bimodal Distribution' ? 'bg-gray-200 text-black' :
                          'bg-gray-100 text-gray-500'
                        }`}>{p.type}</span>
                      </div>
                      <p className="text-[11px] text-gray-600 leading-relaxed mb-2">{p.description}</p>
                      <p className="text-[10px] font-bold text-gray-400 uppercase tracking-wide border-t border-gray-200 pt-2">{p.implication}</p>
                      {p.skewness != null && (
                        <div className="mt-1.5 text-[10px] font-mono text-gray-500">skewness: {Number(p.skewness).toFixed(3)}</div>
                      )}
                      {p.unique_ratio != null && (
                        <div className="mt-1 text-[10px] font-mono text-gray-400">unique ratio: {(Number(p.unique_ratio) * 100).toFixed(3)}%</div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Anomalies */}
          {data.anomalies && data.anomalies.length > 0 && (
            <div className="card-custom overflow-hidden">
              <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between flex-wrap gap-3">
                <h3 className="text-xs font-black uppercase tracking-[0.2em] flex items-center gap-2">
                  <AlertTriangle size={14} /> Statistical Anomalies
                  <span className="ml-2 px-2 py-0.5 bg-red-100 text-red-600 rounded-full text-[10px]">{data.anomalies.length}</span>
                </h3>
              </div>
              <div className="p-6 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {data.anomalies.map((a: any, i: number) => (
                  <div key={i} className="p-4 rounded-xl border border-red-100 bg-red-50/50 hover:bg-red-50 transition-all">
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <span className="text-xs font-black text-black">{a.column}</span>
                      <span className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-black ${
                        a.severity === 'HIGH' ? 'bg-red-200 text-red-700' :
                        a.severity === 'MODERATE' ? 'bg-orange-100 text-orange-600' :
                        'bg-yellow-100 text-yellow-600'
                      }`}>{a.severity}</span>
                    </div>
                    <p className="text-[11px] text-gray-600 leading-relaxed mb-2">{a.description}</p>
                    <div className="flex items-center justify-between mt-2 pt-2 border-t border-red-100">
                      <span className="text-[10px] font-black text-red-500">{a.count != null ? a.count.toLocaleString() : '0'} outliers</span>
                      <span className="text-[10px] font-mono text-gray-400">{a.percentage != null ? Number(a.percentage).toFixed(2) : '—'}%</span>
                    </div>
                    {a.example_values && a.example_values.length > 0 && (
                      <div className="mt-1.5 text-[10px] text-gray-400">
                        e.g. {a.example_values.slice(0, 3).join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Key Drivers */}
          {data.drivers?.key_drivers && data.drivers.key_drivers.length > 0 && (
            <div className="card-custom overflow-hidden">
              <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between flex-wrap gap-3">
                <h3 className="text-xs font-black uppercase tracking-[0.2em] flex items-center gap-2">
                  <Target size={14} /> Key Drivers
                </h3>
                <span className="text-[10px] font-bold text-gray-400 uppercase tracking-widest">
                  Target: <span className="text-black font-black">{data.drivers.target_column}</span>
                </span>
              </div>
              <div className="p-6 space-y-3">
                {[...data.drivers.key_drivers]
                  .sort((a: any, b: any) => (b.chi2_statistic ?? 0) - (a.chi2_statistic ?? 0))
                  .map((d: any, i: number) => {
                    const max = data.drivers.key_drivers.reduce((m: number, x: any) => Math.max(m, x.chi2_statistic ?? 0), 1)
                    const pct = Math.min(100, ((d.chi2_statistic ?? 0) / max) * 100)
                    return (
                      <div key={i} className="flex items-center gap-4">
                        <div className="w-32 shrink-0 text-xs font-black text-black">{d.feature}</div>
                        <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-black rounded-full transition-all"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <div className="w-24 text-right">
                          <span className="text-[10px] font-mono text-gray-500">χ²={(d.chi2_statistic ?? 0).toFixed(0)}</span>
                        </div>
                      </div>
                    )
                  })}
              </div>
            </div>
          )}

        </div>
      )}

      {data && data.visualizations && (
        <div className="space-y-8 animate-slide-up">
          <div className="card-custom p-8">
            <h3 className="text-xs font-black uppercase tracking-[0.2em] mb-6 flex items-center gap-2">
              Visual Schema Synthesis
            </h3>

            {/* Distributions */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
              {/* Numeric Distributions */}
              {data.visualizations.distributions && Object.entries(data.visualizations.distributions).map(([col, values]: [string, any]) => {
                // Simple client-side binning
                const numericValues = values.filter((v: any) => typeof v === 'number');
                if (numericValues.length === 0) return null;
                // Use reduce instead of spread to avoid call-stack overflow on large datasets
                const min = numericValues.reduce((a: number, b: number) => a < b ? a : b, numericValues[0]);
                const max = numericValues.reduce((a: number, b: number) => a > b ? a : b, numericValues[0]);
                const step = max === min ? 1 : (max - min) / 20;
                const bins = Array.from({ length: 20 }, (_, i) => ({
                  bin: (min + i * step).toFixed(1),
                  count: 0
                }));
                numericValues.forEach((v: number) => {
                  const binIdx = max === min ? 0 : Math.min(Math.floor((v - min) / step), 19);
                  if (binIdx >= 0 && binIdx < 20) bins[binIdx].count++;
                });

                if (!mounted) return null;
                return (
                  <div key={col} className="p-4 bg-gray-50 rounded-xl border border-transparent hover:border-black/5 transition-all">
                    <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">{col}</div>
                    <div className="h-32 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={bins}>
                          <defs>
                            <linearGradient id={`color-${col.replace(/\W+/g, '_')}`} x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#000" stopOpacity={0.8} />
                              <stop offset="95%" stopColor="#000" stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <Area type="monotone" dataKey="count" stroke="#000" fillOpacity={1} fill={`url(#color-${col.replace(/\W+/g, '_')})`} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#000', border: 'none', borderRadius: '4px' }}
                            itemStyle={{ color: '#fff', fontSize: '10px' }}
                            labelStyle={{ display: 'none' }}
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                );
              })}

              {/* Categorical Distributions */}
              {data.visualizations.categorical_distributions && Object.entries(data.visualizations.categorical_distributions).map(([col, catDist]: [string, any]) => {
                if (!mounted) return null;
                const chartData = (catDist.labels || []).map((label: string, i: number) => ({
                  name: label,
                  value: catDist.values[i]
                }));

                return (
                  <div key={col} className="p-4 bg-gray-50 rounded-xl border border-transparent hover:border-black/5 transition-all">
                    <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">{col}</div>
                    <div className="h-32 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData}>
                          <Bar dataKey="value" fill="#000" radius={[4, 4, 0, 0]} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#000', border: 'none', borderRadius: '4px' }}
                            itemStyle={{ color: '#fff', fontSize: '10px' }}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Correlation Heatmap */}
            {data.visualizations.correlation && (
              <div>
                <h4 className="text-[10px] font-black uppercase tracking-[0.2em] mb-4 text-gray-400">Correlation Field</h4>
                <div className="overflow-x-auto">
                  <div
                    className="grid gap-1"
                    style={{
                      gridTemplateColumns: `repeat(${data.visualizations.correlation.columns.length}, minmax(40px, 1fr))`
                    }}
                  >
                    {/* Headers */}
                    {data.visualizations.correlation.columns.map((col: string) => (
                      <div key={col} className="text-[8px] font-bold uppercase tracking-tighter text-gray-500 rotate-45 origin-bottom-left translate-y-4 whitespace-nowrap overflow-visible">
                        {col.substring(0, 10)}
                      </div>
                    ))}
                  </div>
                  <div
                    className="grid gap-1 mt-12"
                    style={{
                      gridTemplateColumns: `repeat(${data.visualizations.correlation.columns.length}, minmax(40px, 1fr))`
                    }}
                  >
                    {data.visualizations.correlation.values.flat().map((val: number, i: number) => (
                      <div
                        key={i}
                        className="aspect-square rounded-sm transition-all hover:scale-150 hover:z-10 relative group"
                        style={{
                          backgroundColor: val > 0 ? `rgba(0, 0, 0, ${val})` : `rgba(255, 0, 0, ${Math.abs(val)})`,
                          opacity: Math.abs(val)
                        }}
                      >
                        <div className="hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-1 px-2 py-1 bg-black text-white text-[10px] rounded whitespace-nowrap pointer-events-none z-20">
                          {(val * 100).toFixed(0)}%
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Insights */}
      {data?.insights && data.insights.length > 0 && (
        <div className="card-custom overflow-hidden animate-slide-up">
          <div className="px-8 py-6 border-b border-gray-100 flex items-center gap-2">
            <Lightbulb size={14} />
            <h3 className="text-xs font-black uppercase tracking-[0.2em]">Neural Insights</h3>
          </div>
          <div className="p-6">
            <ul className="space-y-2">
              {data.insights.map((line: string, i: number) => {
                const text = line.replace(/[^\x20-\x7E\n]/g, '').trim()
                if (!text) return null
                return (
                  <li key={i} className={`text-sm leading-relaxed ${
                    text.startsWith('  ') ? 'ml-6 text-gray-500' : 'font-bold text-black'
                  }`}>{text}</li>
                )
              })}
            </ul>
          </div>
        </div>
      )}

      {/* AI Assistant */}
      <div className="card-custom overflow-hidden">
        <div className="px-8 py-6 border-b border-gray-100 flex items-center gap-2">
          <MessageSquare size={14} />
          <h3 className="text-xs font-black uppercase tracking-[0.2em]">AI Assistant</h3>
          {!fileId && <span className="ml-auto text-[10px] text-gray-400 font-bold uppercase tracking-widest">Select a dataset first</span>}
        </div>
        <div className="p-6">
          <div className="flex gap-3 mb-4">
            <input
              type="text"
              className="input-custom flex-1"
              placeholder="Ask a question about your data..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !asking && fileId && handleAsk()}
              disabled={asking}
            />
            <button
              onClick={handleAsk}
              disabled={asking || !fileId || !question.trim()}
              className="btn-secondary shrink-0"
            >
              {asking ? <Loader2 size={16} className="animate-spin" /> : 'Ask'}
            </button>
          </div>

          {askError && (
            <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded-xl text-red-600 text-sm font-medium">
              {askError}
            </div>
          )}

          {asking && (
            <div className="p-6 bg-gray-50 rounded-xl space-y-3 animate-pulse">
              <div className="h-3 bg-gray-200 rounded w-3/4" />
              <div className="h-3 bg-gray-200 rounded w-full" />
              <div className="h-3 bg-gray-200 rounded w-5/6" />
            </div>
          )}

          {answer && !asking && (
            <div className="bg-gray-950 text-white p-6 rounded-xl animate-fade-in">
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-400 mb-4">Answer</p>
              <div className="space-y-2">
                {(answer.answer || JSON.stringify(answer))
                  .replace(/[^\x20-\x7E\n]/g, '')
                  .split('\n')
                  .filter((l: string) => l.trim())
                  .map((line: string, i: number) => {
                    const isNumbered = /^\d+\.\s/.test(line.trim())
                    const isBullet = /^[•\-\*]\s/.test(line.trim())
                    const isIndented = line.startsWith('  ')
                    return (
                      <p key={i} className={`leading-relaxed ${
                        isNumbered || isBullet ? 'text-sm text-white/90 pl-4 border-l border-white/10' :
                        isIndented ? 'text-sm text-white/60 pl-6' :
                        'text-sm text-white'
                      }`}>{line.trim()}</p>
                    )
                  })}
              </div>
              {answer.code && (
                <pre className="mt-4 bg-gray-900 p-4 rounded-lg text-sm overflow-x-auto border border-white/10 text-white font-mono">
                  {answer.code}
                </pre>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Modals */}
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

      <button
        onClick={() => window.location.href = '/models'}
        className="btn-primary w-full py-4 text-lg mt-6 flex items-center justify-center gap-2"
      >
        Next: Build Model <ArrowRight className="w-5 h-5" />
      </button>
    </div>
  )
}

function Stat({ label, value, sub }: { label: string, value: any, sub: string }) {
  return (
    <div className="card-custom p-6 bg-white border-2 border-black shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] hover:translate-x-[2px] hover:translate-y-[2px] hover:shadow-none transition-all">
      <div className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-400 mb-1">{label}</div>
      <div className="flex items-baseline gap-2">
        <div className="text-2xl font-black text-black">{value}</div>
        <div className="text-[10px] font-bold text-gray-400 uppercase italic">{sub}</div>
      </div>
    </div>
  )
}