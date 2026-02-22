'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { auditAPI } from '@/lib/api'
import {
  Loader2, RefreshCw, ShieldCheck, Clock, GitBranch, LayoutDashboard,
  CheckCircle2, XCircle, Search, AlertTriangle, Download, ArrowRight,
  Activity, Database, Cpu, Target, Filter, Info, ChevronRight
} from 'lucide-react'

/* ─── helpers ───────────────────────────────────────────────── */
type Tab = 'summary' | 'timeline' | 'compliance' | 'lineage'

function clean(s: string) { return (s ?? '').replace(/[^\x20-\x7E\n]/g, '').trim() }

function statusBadge(status: string) {
  const s = status?.toUpperCase() ?? ''
  if (s === 'COMPLIANT') return 'bg-green-100 text-green-700 border-green-200'
  if (s === 'PARTIAL') return 'bg-yellow-100 text-yellow-700 border-yellow-200'
  return 'bg-red-100 text-red-700 border-red-200'
}

function ComplianceRing({ score, status }: { score: number; status: string }) {
  /* score is 0–1 fraction from the API */
  const r = 44, c = 2 * Math.PI * r
  const dash = score * c
  const color = score >= 0.8 ? '#22c55e' : score >= 0.5 ? '#eab308' : '#ef4444'
  return (
    <div className="flex flex-col items-center">
      <svg width="120" height="120" viewBox="0 0 120 120">
        <circle cx="60" cy="60" r={r} fill="none" stroke="#f3f4f6" strokeWidth="10" />
        <circle cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="10"
          strokeDasharray={`${dash} ${c}`} strokeDashoffset={c * 0.25} strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 1s ease' }} />
        <text x="60" y="55" textAnchor="middle" dominantBaseline="middle" fontSize="22" fontWeight="900" fill={color}>
          {(score * 100).toFixed(0)}%
        </text>
        <text x="60" y="73" textAnchor="middle" dominantBaseline="middle" fontSize="9" fill="#9ca3af">
          {status}
        </text>
      </svg>
    </div>
  )
}

function StatCard({ label, value, icon: Icon, color }: { label: string; value: number; icon: any; color: string }) {
  const map: Record<string, string> = {
    blue:   'bg-blue-50 text-blue-600',
    purple: 'bg-purple-50 text-purple-600',
    green:  'bg-green-50 text-green-600',
    orange: 'bg-orange-50 text-orange-600',
    rose:   'bg-rose-50 text-rose-600',
    teal:   'bg-teal-50 text-teal-600',
  }
  return (
    <div className="card-custom p-5">
      <div className={`p-2.5 rounded-xl w-fit mb-3 ${map[color] ?? map.blue}`}>
        <Icon className="w-5 h-5" />
      </div>
      <div className="text-3xl font-black tracking-tight">{value}</div>
      <div className="text-xs font-bold text-gray-400 uppercase tracking-widest mt-1">{label}</div>
    </div>
  )
}

function TabBtn({ active, onClick, icon: Icon, label }: { active: boolean; onClick: () => void; icon: any; label: string }) {
  return (
    <button onClick={onClick}
      className={`flex items-center gap-1.5 px-4 py-2 rounded-lg font-bold text-sm transition-all ${active ? 'bg-white text-black shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}>
      <Icon className="w-4 h-4" /><span className="hidden sm:inline">{label}</span>
    </button>
  )
}

/* ─── page ──────────────────────────────────────────────────── */
export default function AuditPage() {
  const router = useRouter()

  const [tab, setTab] = useState<Tab>('summary')
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [report, setReport]       = useState<any>(null)
  const [timeline, setTimeline]   = useState<any[]>([])
  const [compliance, setCompliance] = useState<any>(null)

  // lineage
  const [hashInput, setHashInput]     = useState('')
  const [lineageType, setLineageType] = useState<'data' | 'model'>('data')
  const [lineageResult, setLineageResult] = useState<any>(null)
  const [lineageLoading, setLineageLoading] = useState(false)
  const [lineageError, setLineageError]   = useState<string | null>(null)

  const loadAll = useCallback(async (pid: string, silent = false) => {
    if (!silent) setLoading(true)
    else setRefreshing(true)
    setError(null)
    try {
      const [rep, tl, comp] = await Promise.all([
        auditAPI.getReport(pid),
        auditAPI.getTimeline(pid),
        auditAPI.getCompliance(pid),
      ])
      setReport(rep)
      setTimeline(Array.isArray(tl) ? tl : (tl.timeline ?? []))
      // compliance endpoint returns flat object; report also has nested compliance
      setCompliance(comp.compliance ?? comp)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load audit data')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    const pid = localStorage.getItem('active_project_id')
    if (!pid) { router.push('/projects'); return }
    loadAll(pid)
  }, [loadAll, router])

  const handleLineageSearch = async () => {
    const pid = localStorage.getItem('active_project_id')
    if (!pid || !hashInput.trim()) return
    setLineageLoading(true)
    setLineageError(null)
    setLineageResult(null)
    try {
      const data = lineageType === 'data'
        ? await auditAPI.getDataLineage(pid, hashInput.trim())
        : await auditAPI.getModelLineage(pid, hashInput.trim())
      if (data?.error) {
        setLineageError(data.error)
      } else {
        setLineageResult(data)
      }
    } catch (err: any) {
      setLineageError(err.response?.data?.detail || 'Lineage trace failed')
    } finally {
      setLineageLoading(false)
    }
  }

  const traceFromTimeline = (hash: string) => {
    setHashInput(hash)
    setLineageType('data')
    setTab('lineage')
  }

  const exportReport = () => {
    if (!report) return
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = `audit_report_${report.session_id ?? 'export'}.json`
    a.click(); URL.revokeObjectURL(url)
  }

  /* ── loading / error screens ── */
  if (loading) return (
    <div className="flex items-center justify-center h-96 gap-3">
      <Loader2 className="w-8 h-8 animate-spin text-gray-400" />
      <span className="text-gray-500 font-medium">Loading audit trail...</span>
    </div>
  )
  if (error) return (
    <div className="flex items-center gap-3 p-6 bg-red-50 border border-red-200 rounded-2xl text-red-700">
      <AlertTriangle className="w-5 h-5 shrink-0" />{error}
    </div>
  )

  const summ = report?.summary ?? {}
  const comp = report?.compliance ?? compliance ?? {}

  return (
    <div className="container-custom py-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-black italic">Compliance &amp; Audit</h1>
          <p className="text-gray-500 font-medium">
            Verifiable evidence and complete traceability for every AI decision
            {report?.session_id && <span className="ml-2 font-mono text-xs bg-gray-100 px-2 py-0.5 rounded">{report.session_id}</span>}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => { const pid = localStorage.getItem('active_project_id'); if (pid) loadAll(pid, true) }}
            disabled={refreshing} className="btn-secondary flex items-center gap-2">
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} /> Sync
          </button>
          <button onClick={exportReport} className="btn-secondary flex items-center gap-2">
            <Download className="w-4 h-4" /> Export JSON
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 p-1 bg-gray-100/60 rounded-xl w-fit">
        <TabBtn active={tab === 'summary'}    onClick={() => setTab('summary')}    icon={LayoutDashboard} label="Dashboard" />
        <TabBtn active={tab === 'timeline'}   onClick={() => setTab('timeline')}   icon={Clock}           label="Timeline" />
        <TabBtn active={tab === 'compliance'} onClick={() => setTab('compliance')} icon={ShieldCheck}     label="Compliance" />
        <TabBtn active={tab === 'lineage'}    onClick={() => setTab('lineage')}    icon={GitBranch}       label="Lineage" />
      </div>

      {/* ── Summary Tab ──────────────────────────────────────── */}
      {tab === 'summary' && (
        <div className="space-y-8 animate-in fade-in">
          {/* 6 stat cards */}
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
            <StatCard label="Total Actions"      value={summ.total_actions ?? 0}       icon={Activity}    color="blue" />
            <StatCard label="Transformations"    value={summ.data_transformations ?? 0} icon={Database}    color="purple" />
            <StatCard label="Models Trained"     value={summ.models_trained ?? 0}       icon={Cpu}         color="green" />
            <StatCard label="Predictions"        value={summ.predictions_made ?? 0}    icon={Target}      color="orange" />
            <StatCard label="Bias Checks"        value={summ.bias_checks ?? 0}          icon={Filter}      color="rose" />
            <StatCard label="Drift Checks"       value={summ.drift_checks ?? 0}         icon={TrendingLine} color="teal" />
          </div>

          <div className="grid lg:grid-cols-2 gap-8">
            {/* Compliance ring */}
            <div className="card-custom p-8 flex flex-col items-center justify-center text-center">
              <h3 className="text-xl font-bold mb-6">Global Compliance Score</h3>
              <ComplianceRing score={comp.compliance_score ?? 0} status={comp.status ?? 'UNKNOWN'} />
              <span className={`mt-4 px-4 py-1.5 rounded-full border text-sm font-bold ${statusBadge(comp.status ?? '')}`}>
                {comp.status ?? 'UNKNOWN'}
              </span>
              <p className="mt-4 text-sm text-gray-500 max-w-xs">
                Your project meets {((comp.compliance_score ?? 0) * 100).toFixed(0)}% of TrustAI architectural best practices.
              </p>
            </div>

            {/* Recent activity */}
            <div className="card-custom p-8">
              <h3 className="text-xl font-bold mb-6 flex items-center gap-2"><Clock className="w-5 h-5" /> Recent Activity</h3>
              {timeline.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 text-gray-400 border-2 border-dashed border-gray-100 rounded-xl">
                  <Clock className="w-10 h-10 mb-2 opacity-20" />
                  <p className="text-sm font-medium">No activity recorded yet</p>
                  <p className="text-xs mt-1">Actions taken in this project will appear here</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {timeline.slice(0, 5).map((ev: any, i: number) => (
                    <div key={i} className="flex gap-3 items-start p-3 bg-gray-50 rounded-xl border border-transparent hover:border-gray-200 transition-all">
                      <div className="w-2 h-2 mt-2 rounded-full bg-black shrink-0" />
                      <div>
                        <p className="text-sm font-bold">{clean(ev.action)}</p>
                        <p className="text-xs text-gray-500">{clean(ev.description ?? '')}</p>
                        <p className="text-[10px] text-gray-400 mt-0.5">{ev.timestamp ? new Date(ev.timestamp).toLocaleString() : ''}</p>
                      </div>
                    </div>
                  ))}
                  {timeline.length > 5 && (
                    <button onClick={() => setTab('timeline')} className="w-full py-2 text-xs font-bold text-gray-500 hover:text-black border border-gray-100 rounded-xl transition-all hover:bg-white">
                      View all {timeline.length} events
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Report metadata */}
          {report?.report_generated && (
            <div className="card-custom p-6 flex flex-wrap gap-6 items-center bg-gray-50">
              <div><div className="text-xs text-gray-400">Project</div><div className="font-bold">{report.project_name}</div></div>
              <div><div className="text-xs text-gray-400">Session</div><div className="font-mono text-sm font-bold">{report.session_id}</div></div>
              <div><div className="text-xs text-gray-400">Generated</div><div className="font-bold text-sm">{new Date(report.report_generated).toLocaleString()}</div></div>
              <div className="ml-auto">
                <button onClick={exportReport} className="btn-primary flex items-center gap-2 text-sm">
                  <Download className="w-4 h-4" /> Download Full Report
                </button>
              </div>
            </div>
          )}

          {/* CTA */}
          <div className="card-custom p-10 text-center bg-black text-white relative overflow-hidden">
            <div className="absolute inset-0 bg-gradient-to-br from-indigo-900/30 to-transparent pointer-events-none" />
            <h2 className="text-3xl font-black mb-3 relative z-10">Trusted Decision Framework</h2>
            <p className="text-gray-400 mb-8 max-w-xl mx-auto relative z-10">
              This audit trail provides a verifiable record of all data transformations and model decisions, meeting industry standards for AI transparency.
            </p>
            <button onClick={() => router.push('/')}
              className="btn-primary bg-white text-black hover:bg-gray-200 px-8 py-3 relative z-10">
              Finish Review
            </button>
          </div>
        </div>
      )}

      {/* ── Timeline Tab ─────────────────────────────────────── */}
      {tab === 'timeline' && (
        <div className="card-custom p-8 animate-in fade-in">
          <h2 className="text-2xl font-bold mb-8 flex items-center gap-2"><Clock className="w-6 h-6" /> Immutable Event Log</h2>
          {timeline.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-24 text-gray-400 border-2 border-dashed border-gray-100 rounded-2xl">
              <Clock className="w-14 h-14 mb-4 opacity-20" />
              <p className="text-lg font-bold">No events recorded</p>
              <p className="text-sm mt-2">Perform operations on your dataset and models to populate the timeline.</p>
            </div>
          ) : (
            <div className="relative border-l-2 border-gray-100 ml-4 pl-8 space-y-10">
              {timeline.map((ev: any, i: number) => (
                <div key={i} className="relative group">
                  <div className="absolute -left-[41px] top-1 w-4 h-4 rounded-full bg-white border-4 border-black group-hover:scale-125 transition-transform" />
                  <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-3">
                    <div className="font-black text-lg uppercase tracking-tight">{clean(ev.action)}</div>
                    <div className="text-xs font-bold px-3 py-1 bg-gray-100 rounded-full text-gray-500">
                      {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : ''}
                    </div>
                  </div>
                  <div className="p-5 bg-gray-50 rounded-2xl border border-transparent group-hover:border-gray-200 group-hover:bg-white transition-all shadow-sm group-hover:shadow-md">
                    <p className="text-gray-700 font-medium leading-relaxed">{clean(ev.description ?? '')}</p>
                    {ev.data_hash && (
                      <div className="mt-3 pt-3 border-t border-gray-200 flex items-center gap-4">
                        <span className="font-mono text-xs bg-gray-100 px-2 py-0.5 rounded text-gray-500">{ev.data_hash}</span>
                        <button onClick={() => traceFromTimeline(ev.data_hash)}
                          className="text-xs font-bold text-blue-600 hover:text-blue-800 flex items-center gap-1">
                          <Search className="w-3 h-3" /> Trace Lineage
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Compliance Tab ───────────────────────────────────── */}
      {tab === 'compliance' && (
        <div className="space-y-6 animate-in fade-in">
          {/* Score summary bar */}
          <div className="card-custom p-6 flex flex-wrap items-center gap-6">
            <ComplianceRing score={comp.compliance_score ?? 0} status={comp.status ?? 'UNKNOWN'} />
            <div className="flex-1 min-w-[200px]">
              <div className="text-2xl font-black mb-1">{((comp.compliance_score ?? 0) * 100).toFixed(0)}% Compliant</div>
              <span className={`px-3 py-1 rounded-full border text-sm font-bold ${statusBadge(comp.status ?? '')}`}>{comp.status ?? 'UNKNOWN'}</span>
              <p className="text-sm text-gray-500 mt-3">
                Complete the missing checklist items to reach full TrustAI compliance.
              </p>
            </div>
          </div>

          {/* Checklist cards */}
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {Object.entries(comp)
              .filter(([k]) => !['compliance_score', 'status'].includes(k))
              .map(([key, val]: [string, any]) => (
                <div key={key} className={`card-custom p-6 border-l-4 ${val ? 'border-l-green-500 bg-green-50/30' : 'border-l-gray-200 bg-gray-50/50'}`}>
                  <div className="flex items-start justify-between mb-4">
                    <div className={`p-2 rounded-xl ${val ? 'bg-green-500 text-white' : 'bg-gray-200 text-gray-400'}`}>
                      {val ? <CheckCircle2 className="w-5 h-5" /> : <XCircle className="w-5 h-5" />}
                    </div>
                    <span className={`text-[10px] font-black uppercase tracking-widest ${val ? 'text-green-600' : 'text-gray-400'}`}>
                      {val ? 'Compliant' : 'Missing'}
                    </span>
                  </div>
                  <h3 className="text-base font-bold leading-tight mb-2">
                    {key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                  </h3>
                  <p className="text-xs text-gray-500">
                    {val
                      ? 'Verification successful. Standards met.'
                      : 'Action required to meet TrustAI compliance standards.'}
                  </p>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* ── Lineage Tab ──────────────────────────────────────── */}
      {tab === 'lineage' && (
        <div className="space-y-6 animate-in fade-in">
          {/* Search panel */}
          <div className="card-custom p-8 bg-black text-white">
            <h3 className="text-xl font-bold mb-5 flex items-center gap-2"><GitBranch className="w-5 h-5" /> Lineage Explorer</h3>
            <div className="flex flex-wrap gap-3 items-end">
              {/* Type toggle */}
              <div className="space-y-1">
                <label className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">Type</label>
                <div className="flex p-1 bg-white/10 rounded-lg gap-1">
                  {(['data', 'model'] as const).map(t => (
                    <button key={t} onClick={() => setLineageType(t)}
                      className={`px-4 py-1.5 rounded-md text-sm font-bold transition-all ${lineageType === t ? 'bg-white text-black' : 'text-gray-400 hover:text-white'}`}>
                      {t.charAt(0).toUpperCase() + t.slice(1)}
                    </button>
                  ))}
                </div>
              </div>

              {/* Hash input */}
              <div className="flex-1 min-w-[200px] space-y-1">
                <label className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">
                  {lineageType === 'data' ? 'Dataset Hash' : 'Model Hash'}
                </label>
                <input value={hashInput} onChange={e => setHashInput(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleLineageSearch()}
                  placeholder={lineageType === 'data' ? 'e.g. 73cc414c' : 'e.g. 1fc6d140'}
                  className="w-full bg-white/10 border border-white/20 rounded-xl px-4 py-3 text-white placeholder-gray-500 focus:ring-2 focus:ring-white/30 outline-none" />
              </div>

              <button onClick={handleLineageSearch} disabled={lineageLoading || !hashInput.trim()}
                className="btn-primary bg-white text-black hover:bg-gray-200 px-6 py-3 flex items-center gap-2 disabled:opacity-40">
                {lineageLoading ? <Loader2 className="animate-spin w-4 h-4" /> : <Search className="w-4 h-4" />}
                Trace
              </button>
            </div>

            {/* Quick shortcuts from report */}
            {(Object.keys(report?.data_lineage ?? {}).length > 0 || (report?.model_versions?.length ?? 0) > 0) && (
              <div className="mt-5 pt-5 border-t border-white/10 flex flex-wrap gap-4">
                {Object.entries(report?.data_lineage ?? {}).map(([stage, info]: [string, any]) => (
                  <button key={stage} onClick={() => { setHashInput(info.hash ?? ''); setLineageType('data') }}
                    className="text-[10px] font-bold px-3 py-1.5 rounded-full bg-white/10 text-gray-300 hover:bg-white hover:text-black transition-all uppercase tracking-wide">
                    {stage}
                  </button>
                ))}
                {(report?.model_versions ?? []).slice(0, 4).map((v: any, i: number) => (
                  <button key={i} onClick={() => { setHashInput(v.model_hash ?? ''); setLineageType('model') }}
                    className="text-[10px] font-bold px-3 py-1.5 rounded-full bg-white/10 text-gray-300 hover:bg-white hover:text-black transition-all uppercase tracking-wide">
                    {(v.model_hash ?? '').slice(0, 8)}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Error */}
          {lineageError && (
            <div className="flex items-start gap-2 p-4 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm font-medium">
              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />{lineageError}
            </div>
          )}

          {/* Result */}
          {lineageResult && !lineageError && (
            <div className="card-custom p-8 bg-gray-50 animate-in fade-in">
              <div className="flex items-center justify-between mb-6">
                <h3 className="text-xl font-bold">Lineage Results</h3>
                <span className="font-mono text-xs bg-white px-3 py-1.5 rounded-full border border-gray-200 shadow-sm">
                  {lineageResult.target_hash || lineageResult.model_hash || hashInput}
                </span>
              </div>

              {/* Data lineage chain */}
              {lineageResult.lineage_chain != null && (
                lineageResult.lineage_chain.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-12 text-gray-400 border-2 border-dashed border-gray-200 rounded-2xl">
                    <GitBranch className="w-10 h-10 mb-3 opacity-30" />
                    <p className="font-medium">No transformation chain recorded</p>
                    <div className="mt-3 flex gap-4 text-sm text-gray-500">
                      <span>Target: <span className="font-mono">{lineageResult.target_hash}</span></span>
                      <span>Transformations: {lineageResult.total_transformations === -1 ? 'N/A' : lineageResult.total_transformations}</span>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {lineageResult.lineage_chain.map((step: any, i: number) => (
                      <div key={i} className="flex gap-4 items-start">
                        <div className="w-10 h-10 rounded-full bg-black text-white flex items-center justify-center font-black text-sm shrink-0">{i + 1}</div>
                        <div className="flex-1 p-5 bg-white rounded-2xl border border-gray-200 shadow-sm">
                          <div className="flex justify-between mb-1">
                            <span className="font-black uppercase text-sm">{step.stage}</span>
                            <span className="font-mono text-xs text-gray-400">{step.hash}</span>
                          </div>
                          <p className="text-xs text-gray-400 mb-2">{step.timestamp ? new Date(step.timestamp).toLocaleString() : ''}</p>
                          {step.operations?.length > 0 && (
                            <div className="flex gap-2 flex-wrap">
                              {step.operations.map((op: string) => (
                                <span key={op} className="text-[10px] font-bold px-2 py-0.5 bg-gray-100 rounded border border-gray-200">{op}</span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              )}

              {/* Model lineage */}
              {lineageResult.training_data_lineage != null && (
                <div className="grid md:grid-cols-2 gap-6">
                  <div className="card-custom bg-white p-6">
                    <h4 className="font-bold text-sm uppercase text-gray-400 mb-4">Model Definition</h4>
                    <div className="space-y-2 text-sm">
                      <div className="flex justify-between"><span className="text-gray-500">Type</span><span className="font-bold">{lineageResult.model_type}</span></div>
                      <div className="flex justify-between"><span className="text-gray-500">Created</span><span className="font-bold">{lineageResult.trained_at ? new Date(lineageResult.trained_at).toLocaleDateString() : '—'}</span></div>
                    </div>
                  </div>
                  <div className="card-custom bg-white p-6">
                    <h4 className="font-bold text-sm uppercase text-gray-400 mb-4">Training Data Source</h4>
                    <p className="text-sm text-gray-600 mb-4">
                      Trained on dataset with <strong>{lineageResult.training_data_lineage.total_transformations}</strong> transformations.
                    </p>
                    <button onClick={() => setLineageResult(lineageResult.training_data_lineage)}
                      className="btn-secondary w-full text-xs uppercase font-black">
                      View Data History
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Empty state when no result yet */}
          {!lineageResult && !lineageError && !lineageLoading && (
            <div className="grid md:grid-cols-2 gap-8">
              <div className="card-custom p-8 border-2 border-dashed flex flex-col items-center justify-center text-center text-gray-400 h-56">
                <Database className="w-10 h-10 mb-3 opacity-20" />
                <p className="font-medium text-sm">Data Lineage</p>
                <p className="text-xs mt-1">Enter a dataset hash or click a shortcut above</p>
              </div>
              <div className="card-custom p-8 border-2 border-dashed flex flex-col items-center justify-center text-center text-gray-400 h-56">
                <Cpu className="w-10 h-10 mb-3 opacity-20" />
                <p className="font-medium text-sm">Model Lineage</p>
                <p className="text-xs mt-1">Enter a model hash or click a shortcut above</p>
              </div>
            </div>
          )}
        </div>
      )}

      <button onClick={() => router.push('/projects')} className="btn-primary w-full py-4 text-lg flex items-center justify-center gap-2">
        Return to Projects <ArrowRight className="w-5 h-5" />
      </button>
    </div>
  )
}

/* placeholder for teal icon (no TrendingLine in lucide) */
function TrendingLine({ className }: { className?: string }) {
  return <Activity className={className} />
}
