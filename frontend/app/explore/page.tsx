'use client'

import { useState } from 'react'
import { Search, BarChart2, MessageSquare, Loader2 } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, BarChart, Bar, Tooltip, XAxis, YAxis } from 'recharts'
import { edaAPI, dataAPI } from '@/lib/api'

import DatasetSelector from '@/components/DatasetSelector'
import DriftAnalysisModal from '@/components/DriftAnalysisModal'
import SchemaValidationModal from '@/components/SchemaValidationModal'

export default function ExplorePage() {
  const [fileId, setFileId] = useState('')
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState<any>(null)

  // Modal states
  const [isDriftOpen, setIsDriftOpen] = useState(false)
  const [isValidationOpen, setIsValidationOpen] = useState(false)

  // Natural Language Query
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<any>(null)
  const [asking, setAsking] = useState(false)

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
        duplicates: health.duplicates?.count || 0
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
    try {
      const res = await edaAPI.askQuestion(fileId, question)
      setAnswer(res)
    } catch (err) {
      console.error(err)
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
            className="px-4 py-2 bg-blue-600/20 border border-blue-500/50 text-blue-400 text-[10px] font-black uppercase tracking-[0.2em] rounded-lg hover:bg-blue-600/30 transition-all"
          >
            Generate Synthesis Report
          </button>
        </div>
      </div>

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
                <div className="px-3 py-1 bg-blue-50 text-blue-600 rounded-full text-[10px] font-black uppercase tracking-widest">Numerical</div>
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
                    {Object.entries(data.summary.numeric_summary).map(([col, stats]: [string, any]) => (
                      <tr key={col} className="hover:bg-gray-50/50 transition-colors">
                        <td className="px-8 py-4 text-sm font-black text-black">{col}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats.mean.toFixed(4)}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats.std.toFixed(4)}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats.min.toFixed(4)}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats['50%'].toFixed(4)}</td>
                        <td className="px-6 py-4 text-sm font-mono text-gray-500">{stats.max.toFixed(4)}</td>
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
                        <div className={`text-[10px] font-black px-2 py-0.5 rounded-full ${Math.abs(corr.correlation) > 0.7 ? 'bg-red-100 text-red-600' : 'bg-blue-100 text-blue-600'}`}>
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
                const min = Math.min(...numericValues);
                const max = Math.max(...numericValues);
                const step = (max - min) / 20;
                const bins = Array.from({ length: 20 }, (_, i) => ({
                  bin: (min + i * step).toFixed(1),
                  count: 0
                }));
                numericValues.forEach((v: number) => {
                  const binIdx = Math.min(Math.floor((v - min) / step), 19);
                  bins[binIdx].count++;
                });

                return (
                  <div key={col} className="p-4 bg-gray-50 rounded-xl border border-transparent hover:border-black/5 transition-all">
                    <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">{col}</div>
                    <div className="h-32 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={bins}>
                          <defs>
                            <linearGradient id={`color-${col}`} x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#000" stopOpacity={0.8} />
                              <stop offset="95%" stopColor="#000" stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <Area type="monotone" dataKey="count" stroke="#000" fillOpacity={1} fill={`url(#color-${col})`} />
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
              {data.visualizations.categorical_distributions && Object.entries(data.visualizations.categorical_distributions).map(([col, data]: [string, any]) => {
                const chartData = data.labels.map((label: string, i: number) => ({
                  name: label,
                  value: data.values[i]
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

      {/* AI Assistant */}
      <div className="card-custom p-6">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <MessageSquare className="w-5 h-5" /> AI Assistant
        </h2>
        <div className="flex gap-4 mb-4">
          <input
            type="text"
            className="input-custom"
            placeholder="Ask a question about your data..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button
            onClick={handleAsk}
            disabled={asking || !fileId}
            className="btn-secondary"
          >
            {asking ? 'Thinking...' : 'Ask'}
          </button>
        </div>

        {answer && (
          <div className="bg-gray-900 text-white p-6 rounded-xl animate-fade-in">
            <p className="font-medium mb-2 opacity-75">Answer:</p>
            <p className="text-lg">{answer.answer || JSON.stringify(answer)}</p>
            {answer.code && (
              <pre className="mt-4 bg-black p-4 rounded-lg text-sm overflow-x-auto">
                {answer.code}
              </pre>
            )}
          </div>
        )}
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