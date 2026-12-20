'use client'

import { useCallback, useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  Activity, ArrowRight, CheckCircle2, Clock, Cpu, Database, Download,
  FileCheck, Filter, GitBranch, LayoutDashboard, RefreshCw, Search,
  ShieldCheck, Target, TrendingUp, XCircle,
} from 'lucide-react'
import { auditAPI } from '@/lib/api'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, Field,
  LoadingState, PageHeader, ScoreRing, Stat, Tabs,
} from '@/components/ui'
import { cn, humanize, relativeTime } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { AuditReport, ComplianceChecks, LineageResult, TimelineEvent } from '@/lib/types'

type Tab = 'summary' | 'timeline' | 'compliance' | 'lineage'

function clean(s: string) {
  return (s ?? '').replace(/[^\x20-\x7E\n]/g, '').trim()
}

const STATUS_TONE: Record<string, 'success' | 'warning' | 'error'> = {
  CHECKS_COMPLETE: 'success',
  INCOMPLETE: 'warning',
  PARTIAL: 'warning',
}

export default function AuditPage() {
  const router = useRouter()

  const [tab, setTab] = useState<Tab>('summary')
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [report, setReport] = useState<AuditReport | null>(null)
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])
  const [compliance, setCompliance] = useState<ComplianceChecks | null>(null)

  const [hashInput, setHashInput] = useState('')
  const [lineageType, setLineageType] = useState<'data' | 'model'>('data')
  const [lineageResult, setLineageResult] = useState<LineageResult | null>(null)
  const [lineageLoading, setLineageLoading] = useState(false)
  const [lineageError, setLineageError] = useState<string | null>(null)

  /** Fetch and apply; the caller sets the loading flags (so the mount effect stays async-only). */
  const fetchAll = useCallback((pid: string) =>
    Promise.all([auditAPI.getReport(pid), auditAPI.getTimeline(pid), auditAPI.getCompliance(pid)])
      .then(([rep, tl, comp]) => {
        setReport(rep)
        setTimeline(tl.timeline ?? [])
        setCompliance(comp)
        setError(null)
      })
      .catch((err) => setError(errorMessage(err, 'Could not load the audit trail.')))
      .finally(() => { setLoading(false); setRefreshing(false) }), [])

  const loadAll = useCallback(async (pid: string, silent = false) => {
    if (silent) setRefreshing(true)
    else setLoading(true)
    await fetchAll(pid)
  }, [fetchAll])

  useEffect(() => {
    const pid = localStorage.getItem('active_project_id')
    if (!pid) { router.push('/projects'); return }
    void fetchAll(pid)                     // `loading` starts true
  }, [fetchAll, router])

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
      if ('error' in data && typeof data.error === 'string') setLineageError(data.error)
      else setLineageResult(data)
    } catch (err) {
      setLineageError(errorMessage(err, 'Lineage trace failed.'))
    } finally {
      setLineageLoading(false)
    }
  }

  const exportReport = () => {
    if (!report) return
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    try {
      const a = document.createElement('a')
      a.href = url
      a.download = `audit_report_${report.session_id ?? 'export'}.json`
      a.click()
    } finally {
      URL.revokeObjectURL(url)
    }
  }

  if (loading) return <Card><LoadingState label="Loading the audit trail…" /></Card>
  if (error) return <Alert tone="error">{error}</Alert>

  const summ = report?.summary ?? {}
  const dataLineage = lineageResult && 'lineage_chain' in lineageResult ? lineageResult : null
  const modelLineage = lineageResult && 'training_data_lineage' in lineageResult ? lineageResult : null
  const comp: Partial<ComplianceChecks> = report?.compliance ?? compliance ?? {}
  const complianceScore = (comp.compliance_score ?? 0) * 100
  const checklist = Object.entries(comp).filter(
    ([k]) => !['compliance_score', 'status'].includes(k),
  )

  return (
    <div>
      <PageHeader
        icon={FileCheck}
        eyebrow="Step 9"
        title="Audit trail"
        description="A traceable record of every action: which data produced which model, which model produced which prediction, and what was changed along the way."
        actions={
          <>
            <Button
              variant="secondary" size="sm" icon={RefreshCw} loading={refreshing}
              onClick={() => {
                const pid = localStorage.getItem('active_project_id')
                if (pid) void loadAll(pid, true)
              }}
            >
              Sync
            </Button>
            <Button variant="secondary" size="sm" icon={Download} onClick={exportReport}>
              Export JSON
            </Button>
          </>
        }
      />

      <Tabs
        className="mb-5"
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'summary', label: 'Overview', icon: LayoutDashboard },
          { id: 'timeline', label: 'Timeline', icon: Clock, count: timeline.length || undefined },
          { id: 'compliance', label: 'Compliance', icon: ShieldCheck },
          { id: 'lineage', label: 'Lineage', icon: GitBranch },
        ]}
      />

      {/* ── Overview ───────────────────────────────────────── */}
      {tab === 'summary' && (
        <div className="space-y-5 fade-in">
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4 stagger">
            <Stat label="Total actions" value={summ.total_actions ?? 0} icon={Activity} tone="brand" />
            <Stat label="Transformations" value={summ.data_transformations ?? 0} icon={Database} tone="brand" />
            <Stat label="Models trained" value={summ.models_trained ?? 0} icon={Cpu} tone="success" />
            <Stat label="Predictions" value={summ.predictions_made ?? 0} icon={Target} tone="neutral" />
            <Stat label="Bias checks" value={summ.bias_checks ?? 0} icon={Filter} tone="warning" />
            <Stat label="Drift checks" value={summ.drift_checks ?? 0} icon={TrendingUp} tone="warning" />
          </div>

          <div className="grid lg:grid-cols-2 gap-5">
            <Card className="flex flex-col items-center justify-center py-9">
              <p className="text-[10.5px] font-bold uppercase tracking-[0.13em] text-gray-400 mb-5">
                Compliance score
              </p>
              <ScoreRing score={complianceScore} size={150} label={comp.status ?? 'unknown'} />
              <Badge tone={STATUS_TONE[String(comp.status).toUpperCase()] ?? 'error'} className="mt-5">
                {humanize(String(comp.status ?? 'unknown'))}
              </Badge>
              <p className="mt-4 text-[13px] text-gray-500 text-center max-w-xs leading-relaxed">
                {checklist.filter(([, v]) => v).length} of {checklist.length} governance checks satisfied.
              </p>
            </Card>

            <Card>
              <CardHeader
                icon={Clock}
                title="Recent activity"
                subtitle={timeline.length > 0 ? `${timeline.length} events recorded` : undefined}
                action={
                  timeline.length > 5 && (
                    <button
                      onClick={() => setTab('timeline')}
                      className="text-[13px] font-semibold text-brand-600 hover:text-brand-700"
                    >
                      View all
                    </button>
                  )
                }
              />
              {timeline.length === 0 ? (
                <EmptyState
                  icon={Clock}
                  title="Nothing recorded yet"
                  description="Uploads, cleaning, training and predictions all appear here."
                />
              ) : (
                <ol className="space-y-3.5">
                  {timeline.slice(-5).reverse().map((ev, i) => (
                    <li key={i} className="flex gap-3">
                      <span className="shrink-0 mt-1.5 w-2 h-2 rounded-full bg-brand-500" />
                      <span className="min-w-0">
                        <span className="block text-[11px] font-bold uppercase tracking-[0.1em] text-gray-400">
                          {clean(ev.action)}
                        </span>
                        <span className="block text-[13px] text-gray-700 mt-0.5 leading-snug text-pretty">
                          {clean(ev.description ?? '')}
                        </span>
                        <span className="block text-[11.5px] text-gray-400 mt-0.5">
                          {relativeTime(ev.timestamp)}
                        </span>
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>

          {report?.report_generated && (
            <Card static className="p-4">
              <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
                {[
                  ['Project', report.project_name],
                  ['Session', report.session_id],
                  ['Generated', relativeTime(report.report_generated)],
                ].map(([label, value]) => (
                  <span key={String(label)}>
                    <span className="block text-[10.5px] font-bold uppercase tracking-[0.1em] text-gray-400">
                      {label}
                    </span>
                    <span className="block text-[13.5px] font-semibold text-gray-900 mt-0.5 font-mono">
                      {String(value)}
                    </span>
                  </span>
                ))}
                <Button size="sm" icon={Download} onClick={exportReport} className="ml-auto">
                  Download report
                </Button>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* ── Timeline ───────────────────────────────────────── */}
      {tab === 'timeline' && (
        <Card className="fade-in">
          <CardHeader
            icon={Clock}
            title="Event log"
            subtitle="Newest first — every recorded action in this project"
          />
          {timeline.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="No events recorded"
              description="Work through the pipeline and the log fills in automatically."
            />
          ) : (
            <ol className="relative ml-2 pl-7 border-l border-gray-200 space-y-6">
              {[...timeline].reverse().map((ev, i) => (
                <li key={i} className="relative group">
                  <span className="absolute -left-[35px] top-1 w-3.5 h-3.5 rounded-full bg-white border-[3px] border-brand-500 transition-transform group-hover:scale-125" />
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <span className="text-[11px] font-bold uppercase tracking-[0.11em] text-brand-600">
                      {clean(ev.action)}
                    </span>
                    <span className="text-[11.5px] text-gray-400">{relativeTime(ev.timestamp)}</span>
                  </div>
                  <div className="p-4 rounded-xl bg-gray-100/60 border border-gray-200 transition-colors group-hover:bg-white group-hover:border-gray-300">
                    <p className="text-[13.5px] text-gray-700 leading-relaxed text-pretty">
                      {clean(ev.description ?? '')}
                    </p>
                    {ev.data_hash && (
                      <div className="mt-3 pt-3 border-t border-gray-200 flex flex-wrap items-center gap-3">
                        <span className="font-mono text-[11.5px] px-2 py-0.5 rounded bg-white border border-gray-200 text-gray-500">
                          {ev.data_hash}
                        </span>
                        <button
                          onClick={() => { setHashInput(ev.data_hash ?? ""); setLineageType('data'); setTab('lineage') }}
                          className="inline-flex items-center gap-1 text-[12px] font-semibold text-brand-600 hover:text-brand-700 transition-colors"
                        >
                          <Search size={12} strokeWidth={2.5} /> Trace lineage
                        </button>
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          )}
        </Card>
      )}

      {/* ── Compliance ─────────────────────────────────────── */}
      {tab === 'compliance' && (
        <div className="space-y-5 fade-in">
          <Card>
            <div className="flex flex-col sm:flex-row items-center gap-7">
              <ScoreRing score={complianceScore} size={130} label={comp.status ?? 'unknown'} />
              <div className="flex-1 text-center sm:text-left">
                <p className="text-2xl font-extrabold text-gray-900">
                  {complianceScore.toFixed(0)}% of audit-trail checks satisfied
                </p>
                <Badge tone={STATUS_TONE[String(comp.status).toUpperCase()] ?? 'error'} className="mt-2">
                  {humanize(String(comp.status ?? 'unknown'))}
                </Badge>
                <p className="mt-3 text-[13.5px] text-gray-500 leading-relaxed max-w-lg">
                  Each check below is satisfied automatically as you work through the pipeline.
                  Missing items point at a stage you have not run yet.
                </p>
              </div>
            </div>
          </Card>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 stagger">
            {checklist.map(([key, val]) => (
              <Card
                key={key}
                static
                className={cn('p-5', val ? 'border-green-200' : 'border-gray-200')}
              >
                <div className="flex items-start justify-between gap-3 mb-3">
                  <span className={cn(
                    'w-9 h-9 rounded-lg border flex items-center justify-center',
                    val
                      ? 'bg-green-50 border-green-200 text-green-600'
                      : 'bg-gray-100 border-gray-200 text-gray-400',
                  )}>
                    {val ? <CheckCircle2 size={17} strokeWidth={2.2} /> : <XCircle size={17} strokeWidth={2.2} />}
                  </span>
                  <Badge tone={val ? 'success' : 'neutral'}>
                    {val ? 'Satisfied' : 'Outstanding'}
                  </Badge>
                </div>
                <h3 className="text-[14px] font-bold text-gray-900 leading-snug">
                  {humanize(key)}
                </h3>
                <p className="text-[12.5px] text-gray-500 mt-1.5 leading-relaxed">
                  {val
                    ? 'Recorded in the audit trail.'
                    : 'Run this stage to satisfy the check.'}
                </p>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* ── Lineage ────────────────────────────────────────── */}
      {tab === 'lineage' && (
        <div className="space-y-5 fade-in">
          <Card>
            <CardHeader
              icon={GitBranch}
              title="Lineage explorer"
              subtitle="Trace a dataset or model hash back through every transformation"
            />

            <div className="flex flex-wrap gap-3 items-end">
              <div>
                <span className="label-custom">Type</span>
                <div className="flex gap-0.5 p-0.5 rounded-lg bg-gray-100 border border-gray-200">
                  {(['data', 'model'] as const).map((t) => (
                    <button
                      key={t}
                      onClick={() => setLineageType(t)}
                      className={cn(
                        'px-3.5 py-1.5 rounded-md text-[13px] font-semibold transition-all duration-200 capitalize',
                        lineageType === t
                          ? 'bg-white text-gray-900 shadow-sm'
                          : 'text-gray-500 hover:text-gray-800',
                      )}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>

              <Field
                className="flex-1 min-w-[13rem]"
                label={lineageType === 'data' ? 'Dataset hash' : 'Model hash'}
              >
                <input
                  className="input-custom font-mono"
                  value={hashInput}
                  onChange={(e) => setHashInput(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter') void handleLineageSearch() }}
                  placeholder={lineageType === 'data' ? 'e.g. 73cc414c' : 'e.g. 1fc6d140'}
                />
              </Field>

              <Button
                icon={Search}
                onClick={handleLineageSearch}
                loading={lineageLoading}
                disabled={!hashInput.trim()}
              >
                Trace
              </Button>
            </div>

            {(Object.keys(report?.data_lineage ?? {}).length > 0 ||
              (report?.model_versions?.length ?? 0) > 0) && (
              <div className="mt-5 pt-4 border-t border-gray-200">
                <p className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-2.5">
                  Known hashes in this project
                </p>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(report?.data_lineage ?? {}).map(([stage, info]) => (
                    <button
                      key={stage}
                      onClick={() => { setHashInput(info.hash ?? ''); setLineageType('data') }}
                      className="px-2.5 py-1 rounded-full border border-gray-200 bg-gray-100/60 text-[11.5px] font-semibold text-gray-600 hover:border-brand-300 hover:text-brand-700 transition-colors"
                    >
                      {humanize(stage)}
                    </button>
                  ))}
                  {(report?.model_versions ?? []).slice(0, 6).map((v, i) => (
                    <button
                      key={i}
                      onClick={() => { setHashInput(v.model_hash ?? ''); setLineageType('model') }}
                      className="px-2.5 py-1 rounded-full border border-gray-200 bg-gray-100/60 text-[11.5px] font-mono text-gray-600 hover:border-brand-300 hover:text-brand-700 transition-colors"
                    >
                      {(v.model_hash ?? '').slice(0, 8)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </Card>

          {lineageError && <Alert tone="error">{lineageError}</Alert>}

          {lineageResult && !lineageError && (
            <Card className="scale-in">
              <CardHeader
                icon={GitBranch}
                title="Lineage"
                action={
                  <Badge tone="neutral" className="font-mono">
                    {dataLineage?.target_hash || modelLineage?.model_hash || hashInput}
                  </Badge>
                }
              />

              {dataLineage && (
                dataLineage.lineage_chain.length === 0 ? (
                  <EmptyState
                    icon={GitBranch}
                    title="No transformation chain recorded"
                    description={`Target ${dataLineage.target_hash} exists but has no recorded upstream steps.`}
                  />
                ) : (
                  <ol className="space-y-3">
                    {dataLineage.lineage_chain.map((step, i) => (
                      <li key={i} className="flex gap-3.5 items-start">
                        <span className="shrink-0 w-8 h-8 rounded-lg gradient-primary text-white flex items-center justify-center text-[12px] font-bold tabular">
                          {i + 1}
                        </span>
                        <div className="flex-1 min-w-0 p-4 rounded-xl bg-gray-100/60 border border-gray-200">
                          <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                            <span className="text-[12px] font-bold uppercase tracking-[0.1em] text-gray-700">
                              {humanize(step.stage)}
                            </span>
                            <span className="font-mono text-[11.5px] text-gray-400">{step.hash}</span>
                          </div>
                          <p className="text-[11.5px] text-gray-400">{relativeTime(step.timestamp)}</p>
                          {(step.operations?.length ?? 0) > 0 && (
                            <div className="flex flex-wrap gap-1.5 mt-2.5">
                              {(step.operations ?? []).map((op: string) => (
                                <span key={op} className="badge badge-neutral">{op}</span>
                              ))}
                            </div>
                          )}
                        </div>
                      </li>
                    ))}
                  </ol>
                )
              )}

              {modelLineage && (
                <div className="grid md:grid-cols-2 gap-4">
                  <div className="p-5 rounded-xl bg-gray-100/60 border border-gray-200">
                    <h4 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                      Model
                    </h4>
                    <dl className="space-y-2 text-[13.5px]">
                      <div className="flex justify-between gap-3">
                        <dt className="text-gray-500">Type</dt>
                        <dd className="font-semibold text-gray-900">{modelLineage.model_type}</dd>
                      </div>
                      <div className="flex justify-between gap-3">
                        <dt className="text-gray-500">Trained</dt>
                        <dd className="font-semibold text-gray-900">
                          {relativeTime(modelLineage.trained_at)}
                        </dd>
                      </div>
                    </dl>
                  </div>
                  <div className="p-5 rounded-xl bg-gray-100/60 border border-gray-200 flex flex-col">
                    <h4 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                      Training data
                    </h4>
                    <p className="text-[13.5px] text-gray-600 leading-relaxed flex-1">
                      Trained on a dataset with{' '}
                      <strong className="text-gray-900">
                        {modelLineage.training_data_lineage.total_transformations}
                      </strong>{' '}
                      recorded transformations.
                    </p>
                    <Button
                      variant="secondary" size="sm" className="mt-3"
                      onClick={() => setLineageResult(modelLineage.training_data_lineage)}
                    >
                      View data history
                    </Button>
                  </div>
                </div>
              )}
            </Card>
          )}

          {!lineageResult && !lineageError && !lineageLoading && (
            <div className="grid md:grid-cols-2 gap-4">
              <Card static>
                <EmptyState
                  icon={Database}
                  title="Data lineage"
                  description="Enter a dataset hash, or pick one of the known hashes above."
                />
              </Card>
              <Card static>
                <EmptyState
                  icon={Cpu}
                  title="Model lineage"
                  description="Enter a model hash to see which data produced it."
                />
              </Card>
            </div>
          )}
        </div>
      )}

      <Button
        className="mt-6"
        size="lg"
        fullWidth
        variant="secondary"
        iconRight={ArrowRight}
        onClick={() => router.push('/')}
      >
        Back to dashboard
      </Button>
    </div>
  )
}
