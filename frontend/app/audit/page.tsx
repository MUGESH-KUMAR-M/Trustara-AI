'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { auditAPI } from '@/lib/api'
import {
  Loader2,
  Download,
  CheckCircle,
  XCircle,
  Clock,
  ShieldCheck,
  GitBranch,
  LayoutDashboard,
  RefreshCw,
  Search,
  ExternalLink
} from 'lucide-react'

type TabType = 'summary' | 'timeline' | 'compliance' | 'lineage'

export default function AuditPage() {
  const router = useRouter()
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<TabType>('summary')
  const [auditReport, setAuditReport] = useState<any>(null)
  const [timeline, setTimeline] = useState<any[]>([])
  const [compliance, setCompliance] = useState<any>(null)
  const [lineageInfo, setLineageInfo] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)


  const loadAllData = useCallback(async (projectId: string, silent = false) => {
    if (!silent) setLoading(true)
    else setRefreshing(true)
    setError(null)

    try {
      // Parallel fetch for main components
      const [report, timelineData, complianceData] = await Promise.all([
        auditAPI.getReport(projectId),
        auditAPI.getTimeline(projectId),
        auditAPI.getCompliance(projectId)
      ])

      setAuditReport(report)
      setTimeline(timelineData.timeline || timelineData) // Handle potential wrapper
      setCompliance(complianceData.compliance || complianceData)
    } catch (err: any) {
      console.error("Error loading audit data:", err)
      setError(err.response?.data?.detail || 'Failed to load audit data')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    const activeProjectId = localStorage.getItem('active_project_id')
    if (!activeProjectId) {
      router.push('/projects')
      return
    }
    loadAllData(activeProjectId)
  }, [loadAllData, router])

  const handleLineageSearch = async (type: 'data' | 'model', hash: string) => {
    const activeProjectId = localStorage.getItem('active_project_id')
    if (!activeProjectId || !hash) return

    setLoading(true)
    try {
      const data = type === 'data'
        ? await auditAPI.getDataLineage(activeProjectId, hash)
        : await auditAPI.getModelLineage(activeProjectId, hash)
      setLineageInfo(data)
    } catch (err) {
      console.error("Lineage trace failed:", err)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="w-12 h-12 animate-spin" />
        <span className="ml-3 text-lg">Loading audit trail...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-red-800">
        <strong>Error:</strong> {error}
      </div>
    )
  }

  return (
    <div className="max-w-7xl mx-auto space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-gray-200 pb-6">
        <div>
          <h1 className="text-3xl font-black text-black italic">Compliance & Audit</h1>
          <p className="text-lg text-gray-600 mt-2">
            Verifiable evidence and complete traceability for every decision.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => auditReport && loadAllData(localStorage.getItem('active_project_id')!, true)}
            className="btn-secondary flex items-center gap-2"
            disabled={refreshing}
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            Sync
          </button>
          <div className="bg-gray-100 p-1 rounded-lg flex gap-1">
            <TabButton active={activeTab === 'summary'} onClick={() => setActiveTab('summary')} icon={LayoutDashboard} label="Dashboard" />
            <TabButton active={activeTab === 'timeline'} onClick={() => setActiveTab('timeline')} icon={Clock} label="Timeline" />
            <TabButton active={activeTab === 'compliance'} onClick={() => setActiveTab('compliance')} icon={ShieldCheck} label="Compliance" />
            <TabButton active={activeTab === 'lineage'} onClick={() => setActiveTab('lineage')} icon={GitBranch} label="Lineage" />
          </div>
        </div>
      </div>

      {auditReport && (
        <div className="space-y-8">
          {activeTab === 'summary' && (
            <div className="space-y-8 animate-in slide-in-from-bottom-4 duration-300">
              <div className="grid md:grid-cols-4 gap-6">
                <SummaryCard label="Total Operations" value={auditReport.summary.total_actions} icon={LayoutDashboard} color="blue" />
                <SummaryCard label="Transformations" value={auditReport.summary.data_transformations} icon={GitBranch} color="purple" />
                <SummaryCard label="Models Built" value={auditReport.summary.models_trained} icon={ShieldCheck} color="green" />
                <SummaryCard label="Verified Predictions" value={auditReport.summary.predictions_made} icon={CheckCircle} color="orange" />
              </div>

              <div className="grid lg:grid-cols-2 gap-8">
                <div className="card-custom p-8 flex flex-col items-center justify-center text-center">
                  <h3 className="text-xl font-bold mb-6">Global Compliance Score</h3>
                  <div className="relative w-48 h-48 mb-6">
                    <svg className="w-full h-full" viewBox="0 0 100 100">
                      <circle className="text-gray-100 stroke-current" strokeWidth="8" fill="transparent" r="40" cx="50" cy="50" />
                      <circle
                        className={`${auditReport.compliance.status === 'COMPLIANT' ? 'text-green-500' : 'text-yellow-500'} stroke-current transition-all duration-1000 ease-out`}
                        strokeWidth="8"
                        strokeDasharray={`${auditReport.compliance.compliance_score * 251.2} 251.2`}
                        strokeLinecap="round"
                        fill="transparent"
                        r="40" cx="50" cy="50"
                        transform="rotate(-90 50 50)"
                      />
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <span className="text-4xl font-black">{(auditReport.compliance.compliance_score * 100).toFixed(0)}%</span>
                      <span className="text-xs font-bold uppercase tracking-widest text-gray-500">{auditReport.compliance.status}</span>
                    </div>
                  </div>
                  <p className="text-gray-600 max-w-xs mx-auto">
                    Your project currently meets {auditReport.compliance.compliance_score * 100}% of TrustAI architectural best practices.
                  </p>
                </div>

                <div className="card-custom p-8">
                  <h3 className="text-xl font-bold mb-6 flex items-center gap-2">
                    <Clock className="w-5 h-5" /> Recent Activity
                  </h3>
                  <div className="space-y-4">
                    {timeline.slice(0, 5).map((event: any, i: number) => (
                      <div key={i} className="flex gap-4 items-start p-3 bg-gray-50 rounded-xl hover:bg-gray-100 transition-all border border-transparent hover:border-gray-200">
                        <div className="w-2 h-2 mt-2 rounded-full bg-black shrink-0" />
                        <div>
                          <p className="text-sm font-bold text-black">{event.action}</p>
                          <p className="text-xs text-gray-500">{event.description}</p>
                          <p className="text-[10px] text-gray-400 mt-1 uppercase font-medium">{new Date(event.timestamp).toLocaleTimeString()}</p>
                        </div>
                      </div>
                    ))}
                    <button onClick={() => setActiveTab('timeline')} className="w-full py-2 text-sm font-bold text-gray-500 hover:text-black hover:bg-white border border-gray-100 rounded-lg transition-all mt-4">
                      View Full History
                    </button>
                  </div>
                </div>
              </div>

              {/* Completion CTA */}
              <div className="card-custom p-10 text-center bg-black text-white relative overflow-hidden group">
                <div className="absolute top-0 right-0 w-64 h-64 bg-white/5 rounded-full -mr-32 -mt-32 blur-3xl group-hover:bg-white/10 transition-all duration-700" />
                <h2 className="text-4xl font-black mb-4 relative z-10">Trusted Decision Framework</h2>
                <p className="text-gray-400 text-lg mb-8 max-w-2xl mx-auto relative z-10">
                  This audit trail provides a cryptographically verifiable record of all data transformations and model decisions, meeting industry standards for AI transparency.
                </p>
                <div className="flex flex-col sm:flex-row items-center justify-center gap-4 relative z-10">
                  <button onClick={() => exportReport('json')} className="btn-secondary bg-white/10 border-white/20 text-white hover:bg-white hover:text-black px-8 py-3 w-full sm:w-auto">
                    Export JSON Proof
                  </button>
                  <button onClick={() => router.push('/')} className="btn-primary bg-white text-black hover:bg-gray-200 px-8 py-3 w-full sm:w-auto">
                    Finish Review
                  </button>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'timeline' && (
            <div className="card-custom p-8 animate-in slide-in-from-right-4 duration-300">
              <h2 className="text-2xl font-bold mb-8 flex items-center gap-2">
                <Clock className="w-6 h-6" /> Immutable Event Log
              </h2>
              <div className="relative border-l-2 border-gray-100 ml-4 pl-8 space-y-12">
                {timeline.map((event: any, i: number) => (
                  <div key={i} className="relative group">
                    <div className="absolute -left-[41px] top-1 w-4 h-4 rounded-full bg-white border-4 border-black group-hover:scale-125 transition-transform" />
                    <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-2">
                      <div className="font-black text-xl tracking-tight uppercase">{event.action}</div>
                      <div className="text-sm font-bold px-3 py-1 bg-gray-100 rounded-full text-gray-500">
                        {new Date(event.timestamp).toLocaleString()}
                      </div>
                    </div>
                    <div className="p-6 bg-gray-50 rounded-2xl border border-transparent group-hover:border-gray-200 group-hover:bg-white transition-all shadow-sm group-hover:shadow-md">
                      <p className="text-gray-700 leading-relaxed font-medium">{event.description}</p>
                      {event.data_hash && (
                        <div className="mt-4 pt-4 border-t border-gray-200 flex gap-4">
                          <button
                            onClick={() => { setActiveTab('lineage'); handleLineageSearch('data', event.data_hash); }}
                            className="text-xs font-bold uppercase tracking-tighter text-blue-600 hover:text-blue-800 flex items-center gap-1"
                          >
                            <Search className="w-3 h-3" /> Trace Lineage
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'compliance' && compliance && (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6 animate-in slide-in-from-bottom-4 duration-300">
              {Object.entries(compliance)
                .filter(([key]) => !['compliance_score', 'status'].includes(key))
                .map(([key, value]: [string, any]) => (
                  <div key={key} className={`card-custom p-6 border-l-8 ${value ? 'border-green-500 bg-green-50/20' : 'border-gray-200 bg-gray-50/50'}`}>
                    <div className="flex justify-between items-start mb-4">
                      {value ? (
                        <div className="p-2 bg-green-500 rounded-lg text-white">
                          <CheckCircle className="w-5 h-5" />
                        </div>
                      ) : (
                        <div className="p-2 bg-gray-200 rounded-lg text-gray-500">
                          <XCircle className="w-5 h-5" />
                        </div>
                      )}
                      <span className={`text-[10px] font-black uppercase tracking-widest ${value ? 'text-green-600' : 'text-gray-400'}`}>
                        {value ? 'Compliant' : 'Missing'}
                      </span>
                    </div>
                    <h3 className="text-lg font-bold text-black mb-2 leading-tight">
                      {key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                    </h3>
                    <p className="text-xs text-gray-500 font-medium">
                      {value
                        ? "Verification successful. Architectural standards met for this metric."
                        : "Action required to meet full TrustAI compliance standards."}
                    </p>
                  </div>
                ))}
            </div>
          )}

          {activeTab === 'lineage' && (
            <div className="space-y-8 animate-in zoom-in-95 duration-300">
              <div className="card-custom p-8 bg-black text-white">
                <h3 className="text-xl font-bold mb-6 flex items-center gap-2">
                  <Search className="w-5 h-5" /> Lineage Explorer
                </h3>
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="Enter Dataset or Model Hash..."
                    className="flex-1 bg-white/10 border-white/20 rounded-xl px-6 py-3 text-white focus:ring-2 focus:ring-white/50 outline-none transition-all placeholder:text-gray-500"
                    id="hash-search"
                  />
                  <button
                    onClick={() => {
                      const val = (document.getElementById('hash-search') as HTMLInputElement).value;
                      handleLineageSearch(val.length > 12 ? 'model' : 'data', val);
                    }}
                    className="btn-primary bg-white text-black hover:bg-gray-200 px-8 font-black uppercase tracking-tight"
                  >
                    Trace
                  </button>
                </div>
              </div>

              {lineageInfo ? (
                <div className="card-custom p-8 bg-gray-50">
                  <div className="flex items-center justify-between mb-8">
                    <h2 className="text-2xl font-black uppercase tracking-tight">Lineage Results</h2>
                    <span className="text-xs font-mono bg-white px-4 py-2 rounded-full border border-gray-200 shadow-sm">{lineageInfo.target_hash || lineageInfo.model_hash}</span>
                  </div>

                  {lineageInfo.lineage_chain ? (
                    <div className="space-y-4">
                      {lineageInfo.lineage_chain.map((step: any, i: number) => (
                        <div key={i} className="flex gap-4 items-center">
                          <div className="shrink-0 w-12 h-12 rounded-full bg-black text-white flex items-center justify-center font-black">{i + 1}</div>
                          <div className="flex-1 p-6 bg-white rounded-2xl border border-gray-200 shadow-sm">
                            <div className="flex justify-between mb-2">
                              <span className="font-black uppercase text-sm">{step.stage}</span>
                              <span className="text-xs font-mono text-gray-400">{step.hash}</span>
                            </div>
                            <p className="text-xs text-gray-500 mb-2">{new Date(step.timestamp).toLocaleString()}</p>
                            {step.operations && step.operations.length > 0 && (
                              <div className="flex gap-2 flex-wrap mt-4">
                                {step.operations.map((op: string) => (
                                  <span key={op} className="text-[10px] font-bold px-2 py-1 bg-gray-100 rounded-md border border-gray-200">{op}</span>
                                ))}
                              </div>
                            )}
                          </div>
                          {i < lineageInfo.lineage_chain.length - 1 && <div className="h-8 w-px bg-gray-300 mx-auto" />}
                        </div>
                      ))}
                    </div>
                  ) : lineageInfo.training_data_lineage ? (
                    <div className="grid md:grid-cols-2 gap-8">
                      <div className="card-custom bg-white p-6">
                        <h4 className="font-black text-sm uppercase mb-4 text-gray-400">Model Definition</h4>
                        <div className="space-y-2">
                          <div className="flex justify-between"><span className="text-gray-500 text-sm">Type</span><span className="font-bold">{lineageInfo.model_type}</span></div>
                          <div className="flex justify-between"><span className="text-gray-500 text-sm">Created</span><span className="font-bold">{new Date(lineageInfo.trained_at).toLocaleDateString()}</span></div>
                        </div>
                      </div>
                      <div className="card-custom bg-white p-6">
                        <h4 className="font-black text-sm uppercase mb-4 text-gray-400">Source Lineage</h4>
                        <p className="text-sm font-medium mb-4">This model was trained on dataset with {lineageInfo.training_data_lineage.total_transformations} transformations.</p>
                        <button
                          onClick={() => setLineageInfo(lineageInfo.training_data_lineage)}
                          className="btn-secondary w-full py-2 text-xs uppercase font-black"
                        >
                          View Data History
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : (
                <div className="grid md:grid-cols-2 gap-8">
                  <div className="card-custom p-8 border-dashed flex flex-col items-center justify-center text-center text-gray-400 h-64">
                    <GitBranch className="w-12 h-12 mb-4 opacity-20" />
                    <p className="font-medium">Recent Data Sources</p>
                    <div className="mt-4 flex flex-wrap justify-center gap-2">
                      {Object.entries(auditReport.data_lineage).map(([stage, info]: [string, any]) => (
                        <button key={stage} onClick={() => handleLineageSearch('data', info.hash)} className="text-[10px] font-black uppercase bg-gray-50 hover:bg-black hover:text-white px-3 py-1 rounded-full border border-gray-200 transition-all">
                          {stage}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="card-custom p-8 border-dashed flex flex-col items-center justify-center text-center text-gray-400 h-64">
                    <ShieldCheck className="w-12 h-12 mb-4 opacity-20" />
                    <p className="font-medium">Model Lineage History</p>
                    <div className="mt-4 flex flex-wrap justify-center gap-2">
                      {auditReport.model_versions.slice(0, 3).map((v: any, i: number) => (
                        <button key={`${v.model_hash}-${i}`} onClick={() => handleLineageSearch('model', v.model_hash)} className="text-[10px] font-black uppercase bg-gray-50 hover:bg-black hover:text-white px-3 py-1 rounded-full border border-gray-200 transition-all">
                          {v.model_hash.substring(0, 8)}...
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
      <button
        onClick={() => router.push('/projects')}
        className="btn-primary w-full py-4 text-lg mt-8 mb-12"
      >
        Return to Project Dashboard
      </button>
    </div>
  )

  function exportReport(format: 'json' | 'html' | 'markdown') {
    const dataStr = format === 'json'
      ? JSON.stringify(auditReport, null, 2)
      : `# Audit Report\n\n${JSON.stringify(auditReport, null, 2)}`

    const blob = new Blob([dataStr], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `audit_report.${format}`
    link.click()
    URL.revokeObjectURL(url)
  }
}

function TabButton({ active, onClick, icon: Icon, label }: { active: boolean, onClick: () => void, icon: any, label: string }) {
  return (
    <button
      onClick={onClick}
      className={`
        flex items-center gap-2 px-4 py-2 rounded-md transition-all duration-200 font-bold text-sm tracking-tight
        ${active
          ? 'bg-white text-black shadow-sm scale-105'
          : 'text-gray-500 hover:text-black hover:bg-white/50'
        }
      `}
    >
      <Icon className="w-4 h-4" />
      <span className="hidden sm:inline">{label}</span>
    </button>
  )
}

function SummaryCard({ label, value, icon: Icon, color }: { label: string; value: number; icon: any; color: 'blue' | 'purple' | 'green' | 'orange' }) {
  const colors = {
    blue: 'text-blue-600 bg-blue-50',
    purple: 'text-purple-600 bg-purple-50',
    green: 'text-green-600 bg-green-50',
    orange: 'text-orange-600 bg-orange-50'
  }

  return (
    <div className="card-custom p-6 border-transparent hover:border-gray-200 transition-all">
      <div className={`p-3 rounded-xl w-fit ${colors[color]} mb-4`}>
        <Icon className="w-6 h-6" />
      </div>
      <div className="text-3xl font-black text-black tracking-tighter">{value}</div>
      <div className="text-xs font-bold text-gray-500 uppercase tracking-widest mt-1">{label}</div>
    </div>
  )
}