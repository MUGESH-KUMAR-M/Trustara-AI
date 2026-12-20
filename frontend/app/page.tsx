'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import {
  Activity, ArrowRight, Brain, Database, FileCheck, HeartPulse,
  Scale, Search, Shield, Sparkles, Upload, Clock, MessageSquare,
  type LucideIcon,
} from 'lucide-react'
import { auditAPI, dataAPI, modelAPI, trustAPI } from '@/lib/api'
import {
  Card, CardHeader, EmptyState, Progress, ScoreRing,
  SkeletonCard, Stat, Badge, Button,
} from '@/components/ui'
import { cn } from '@/lib/utils'

type Dataset = { file_id: string; filename: string; rows: number; columns: number; uploaded_at: string | null; is_cleaned: boolean }
type Model = { model_id: string; model_type: string; problem_type: string; target_column: string; performance: Record<string, number>; created_at: string }
type TimelineEvent = { timestamp: string; action: string; description: string }
type TrustScore = { overall_score: number; breakdown: Record<string, number | { score: number; weight: number }>; timestamp: string | null }

const QUICK_ACTIONS: { href: string; label: string; desc: string; icon: LucideIcon }[] = [
  { href: '/upload', label: 'Upload data', desc: 'CSV or Excel, up to 200 MB', icon: Upload },
  { href: '/health', label: 'Check health', desc: 'Score and auto-clean issues', icon: HeartPulse },
  { href: '/explore', label: 'Explore', desc: 'Automated EDA and charts', icon: Search },
  { href: '/models', label: 'Train a model', desc: 'AutoML with SHAP built in', icon: Brain },
  { href: '/fairness', label: 'Audit fairness', desc: 'Bias detection and mitigation', icon: Scale },
  { href: '/trust', label: 'Trust score', desc: 'Continuous 0-100 monitoring', icon: Shield },
]

/** Maps an audit action code to an icon + tone. */
function eventStyle(action: string): { icon: LucideIcon; tone: string } {
  if (action.includes('UPLOAD')) return { icon: Upload, tone: 'text-brand-600 bg-brand-50 border-brand-200' }
  if (action.includes('CLEAN')) return { icon: Sparkles, tone: 'text-accent-600 bg-accent-50 border-accent-200' }
  if (action.includes('MODEL')) return { icon: Brain, tone: 'text-purple-600 bg-purple-50 border-purple-200' }
  if (action.includes('BIAS') || action.includes('FAIR')) return { icon: Scale, tone: 'text-amber-600 bg-amber-50 border-amber-200' }
  if (action.includes('DRIFT')) return { icon: Activity, tone: 'text-red-600 bg-red-50 border-red-200' }
  if (action.includes('PREDICT')) return { icon: MessageSquare, tone: 'text-green-600 bg-green-50 border-green-200' }
  return { icon: FileCheck, tone: 'text-gray-500 bg-gray-100 border-gray-200' }
}

function relativeTime(iso: string | null): string {
  if (!iso) return '—'
  const then = new Date(iso).getTime()
  if (Number.isNaN(then)) return '—'
  const diff = Date.now() - then
  const mins = Math.round(diff / 60_000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hours = Math.round(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days}d ago`
  return new Date(iso).toLocaleDateString()
}

export default function HomePage() {
  const [loading, setLoading] = useState(true)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [trust, setTrust] = useState<TrustScore | null>(null)
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])

  const load = useCallback(async () => {
    setLoading(true)
    const projectId = typeof window !== 'undefined' ? localStorage.getItem('active_project_id') : null

    // Each panel degrades independently — one failing endpoint must not blank the dashboard
    const [ds, ms, ts, tl] = await Promise.allSettled([
      dataAPI.listDatasets('all'),
      modelAPI.listModels(),
      projectId ? trustAPI.getScore(projectId) : Promise.resolve(null),
      projectId ? auditAPI.getTimeline(projectId) : Promise.resolve({ timeline: [] }),
    ])

    if (ds.status === 'fulfilled' && Array.isArray(ds.value)) setDatasets(ds.value)
    if (ms.status === 'fulfilled' && Array.isArray(ms.value)) setModels(ms.value)
    if (ts.status === 'fulfilled' && ts.value) setTrust(ts.value as TrustScore)
    if (tl.status === 'fulfilled' && tl.value) setTimeline(((tl.value as any).timeline || []).slice(-6).reverse())

    setLoading(false)
  }, [])

  useEffect(() => { void load() }, [load])

  const totalRows = datasets.reduce((sum, d) => sum + (d.rows || 0), 0)
  const cleaned = datasets.filter((d) => d.is_cleaned).length
  const trustScore = trust?.overall_score ?? 0
  const hasTrust = Boolean(trust?.timestamp) && trustScore > 0
  // The API returns either a flat number or a { score, weight } object per pillar.
  const breakdown = Object.entries(trust?.breakdown ?? {}).map(([key, raw]) => {
    const v = raw as number | { score?: number; weight?: number }
    const rawScore = typeof v === 'number' ? (v <= 1 ? v * 100 : v) : Number(v?.score ?? 0)
    const weight = typeof v === 'object' && v !== null ? Number(v.weight ?? 0) : 0
    return { key, score: Number.isFinite(rawScore) ? rawScore : 0, weight }
  })

  const isEmpty = !loading && datasets.length === 0 && models.length === 0

  return (
    <div className="space-y-7">
      {/* ── Hero ─────────────────────────────────────────────── */}
      <section
        className="relative overflow-hidden rounded-2xl p-7 sm:p-9 fade-in"
        style={{ backgroundColor: '#131a2e' }}
      >
        {/* Same ambient treatment as the sign-in panel and the rail, so the
            three navy surfaces read as one product. */}
        <div
          className="absolute -right-24 -top-28 w-96 h-96 rounded-full blur-3xl opacity-[0.30] aurora"
          style={{ background: 'radial-gradient(circle, #2f4370, transparent 68%)' }}
          aria-hidden
        />
        <div
          className="absolute -left-24 -bottom-32 w-[26rem] h-[26rem] rounded-full blur-3xl opacity-[0.18] aurora-alt"
          style={{ background: 'radial-gradient(circle, #e8c25f, transparent 70%)' }}
          aria-hidden
        />
        <div
          className="absolute inset-0 opacity-[0.05]"
          style={{
            backgroundImage:
              'linear-gradient(to right, #fff 1px, transparent 1px), linear-gradient(to bottom, #fff 1px, transparent 1px)',
            backgroundSize: '52px 52px',
          }}
          aria-hidden
        />

        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center gap-8 justify-between">
          <div className="max-w-xl">
            <span
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/[0.07] border backdrop-blur-md text-[10.5px] font-bold uppercase tracking-[0.13em]"
              style={{ color: '#e8c25f', borderColor: '#e8c25f40' }}
            >
              <Sparkles size={11} strokeWidth={2.6} />
              Workspace
            </span>
            <h1 className="mt-4 text-[26px] sm:text-[32px] font-extrabold text-white leading-[1.15] tracking-tight text-balance">
              Every model, measured
              <span
                className="block bg-clip-text text-transparent"
                style={{ backgroundImage: 'linear-gradient(100deg, #e8c25f, #f7e7a8 45%, #e8c25f)' }}
              >
                before it ships.
              </span>
            </h1>
            <p className="mt-3 text-[14.5px] text-white/65 leading-relaxed text-pretty">
              Data quality, explainability, fairness and audit trail — tracked continuously
              across your projects.
            </p>
            <div className="mt-6 flex flex-wrap gap-2.5">
              <Link href="/upload">
                <Button size="lg" icon={Upload}>Upload a dataset</Button>
              </Link>
              <Link href="/models">
                <Button size="lg" variant="secondary" icon={Brain}>Train a model</Button>
              </Link>
            </div>
          </div>

          {/* Live trust ring — never a fabricated number */}
          <div className="shrink-0 flex flex-col items-center gap-3 rounded-2xl bg-white/[0.07] border border-white/15 backdrop-blur-md px-8 py-6">
            {hasTrust ? (
              <>
                <ScoreRing score={trustScore} size={132} />
                <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-white/55">
                  Continuous Trust Score
                </p>
              </>
            ) : (
              <div className="text-center px-2 py-4 max-w-[13rem]">
                <Shield size={30} className="mx-auto text-white/35" strokeWidth={1.7} />
                <p className="mt-3 text-[13px] font-bold text-white/85">No trust score yet</p>
                <p className="mt-1 text-[12px] text-white/50 leading-snug">
                  Train a model and run a health check to generate one.
                </p>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ── Stats ────────────────────────────────────────────── */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4 stagger">
        {loading ? (
          <>
            <SkeletonCard /><SkeletonCard /><SkeletonCard /><SkeletonCard />
          </>
        ) : (
          <>
            <Stat
              label="Datasets" value={datasets.length} icon={Database} tone="brand"
              hint={cleaned > 0 ? `${cleaned} cleaned` : 'None cleaned yet'}
            />
            <Stat
              label="Total rows" value={totalRows.toLocaleString()} icon={Activity} tone="neutral"
              hint="Across all datasets"
            />
            <Stat
              label="Models" value={models.length} icon={Brain} tone="success"
              hint={models[0] ? `Latest: ${models[0].model_type}` : 'None trained yet'}
            />
            <Stat
              label="Audit events" value={timeline.length > 0 ? `${timeline.length}+` : 0} icon={FileCheck} tone="warning"
              hint="Recorded this project"
            />
          </>
        )}
      </section>

      {isEmpty ? (
        <Card>
          <EmptyState
            icon={Database}
            title="Your workspace is empty"
            description="Upload a CSV or Excel file, or load one of the seven built-in benchmark datasets, to start the trust pipeline."
            action={
              <Link href="/upload">
                <Button icon={Upload}>Upload your first dataset</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="grid lg:grid-cols-3 gap-5">
          {/* ── Left: datasets + models ─────────────────────── */}
          <div className="lg:col-span-2 space-y-5">
            <Card>
              <CardHeader
                title="Recent datasets"
                subtitle={`${datasets.length} total`}
                icon={Database}
                action={
                  <Link href="/health" className="text-[13px] font-semibold text-brand-600 hover:text-brand-700 inline-flex items-center gap-1">
                    View all <ArrowRight size={13} strokeWidth={2.5} />
                  </Link>
                }
              />
              {loading ? (
                <div className="space-y-2">
                  {[0, 1, 2].map((i) => <div key={i} className="skeleton h-14 w-full" />)}
                </div>
              ) : datasets.length === 0 ? (
                <EmptyState icon={Database} title="No datasets" description="Upload a file to get started." />
              ) : (
                <ul className="divide-y divide-gray-100 -mx-2">
                  {datasets.slice(0, 5).map((d) => (
                    <li key={d.file_id}>
                      <Link
                        href="/health"
                        className="flex items-center gap-3 px-2 py-3 rounded-lg hover:bg-gray-100 transition-colors group"
                      >
                        <span className="shrink-0 w-9 h-9 rounded-lg bg-brand-50 border border-brand-200 flex items-center justify-center">
                          <Database size={15} className="text-brand-600" strokeWidth={2.1} />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block text-[13.5px] font-semibold text-gray-900 truncate">{d.filename}</span>
                          <span className="block text-[12px] text-gray-400 mt-0.5 tabular">
                            {(d.rows || 0).toLocaleString()} rows · {d.columns} cols · {relativeTime(d.uploaded_at)}
                          </span>
                        </span>
                        {d.is_cleaned && <Badge tone="success">Cleaned</Badge>}
                        <ArrowRight size={15} className="shrink-0 text-gray-300 group-hover:text-brand-500 group-hover:translate-x-0.5 transition-all" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card>
              <CardHeader
                title="Trained models"
                subtitle={`${models.length} total`}
                icon={Brain}
                action={
                  <Link href="/models" className="text-[13px] font-semibold text-brand-600 hover:text-brand-700 inline-flex items-center gap-1">
                    View all <ArrowRight size={13} strokeWidth={2.5} />
                  </Link>
                }
              />
              {loading ? (
                <div className="space-y-2">
                  {[0, 1].map((i) => <div key={i} className="skeleton h-14 w-full" />)}
                </div>
              ) : models.length === 0 ? (
                <EmptyState
                  icon={Brain}
                  title="No models yet"
                  description="Train one and it will arrive with SHAP explanations already attached."
                  action={<Link href="/models"><Button size="sm" icon={Brain}>Train a model</Button></Link>}
                />
              ) : (
                <ul className="divide-y divide-gray-100 -mx-2">
                  {models.slice(0, 5).map((m) => {
                    const metric = m.performance?.accuracy ?? m.performance?.r2 ?? m.performance?.f1_score
                    const metricName = m.performance?.accuracy !== undefined ? 'accuracy'
                      : m.performance?.r2 !== undefined ? 'R²' : 'F1'
                    return (
                      <li key={m.model_id}>
                        <Link
                          href="/explain"
                          className="flex items-center gap-3 px-2 py-3 rounded-lg hover:bg-gray-100 transition-colors group"
                        >
                          <span className="shrink-0 w-9 h-9 rounded-lg bg-purple-50 border border-purple-200 flex items-center justify-center">
                            <Brain size={15} className="text-purple-600" strokeWidth={2.1} />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block text-[13.5px] font-semibold text-gray-900 truncate">
                              {m.model_type}
                            </span>
                            <span className="block text-[12px] text-gray-400 mt-0.5 truncate">
                              target: <span className="font-mono">{m.target_column || '—'}</span> · {m.problem_type}
                            </span>
                          </span>
                          {typeof metric === 'number' && (
                            <Badge tone={metric >= 0.8 ? 'success' : metric >= 0.6 ? 'warning' : 'error'}>
                              {metricName} {metric.toFixed(3)}
                            </Badge>
                          )}
                          <ArrowRight size={15} className="shrink-0 text-gray-300 group-hover:text-brand-500 group-hover:translate-x-0.5 transition-all" />
                        </Link>
                      </li>
                    )
                  })}
                </ul>
              )}
            </Card>
          </div>

          {/* ── Right: trust breakdown + activity ───────────── */}
          <div className="space-y-5">
            {hasTrust && breakdown.length > 0 && (
              <Card>
                <CardHeader title="Trust breakdown" subtitle="Pillar contributions" icon={Shield} />
                <div className="space-y-3.5">
                  {breakdown.map(({ key, score, weight }) => (
                    <Progress
                      key={key}
                      label={
                        key.replace(/_/g, ' ').replace(/\b\w/g, (c: string) => c.toUpperCase()) +
                        (weight > 0 ? `  ·  ${(weight * 100).toFixed(0)}% weight` : '')
                      }
                      value={score}
                    />
                  ))}
                </div>
                <Link
                  href="/trust"
                  className="mt-5 inline-flex items-center gap-1 text-[13px] font-semibold text-brand-600 hover:text-brand-700"
                >
                  Open trust monitor <ArrowRight size={13} strokeWidth={2.5} />
                </Link>
              </Card>
            )}

            <Card>
              <CardHeader title="Recent activity" subtitle="From the audit trail" icon={Clock} />
              {timeline.length === 0 ? (
                <EmptyState icon={Clock} title="No activity yet" description="Actions appear here as you work." />
              ) : (
                <ol className="relative space-y-4 pl-1">
                  {timeline.map((e, i) => {
                    const { icon: Icon, tone } = eventStyle(e.action)
                    return (
                      <li key={`${e.timestamp}-${i}`} className="flex gap-3">
                        <span className="relative shrink-0">
                          <span className={cn('w-8 h-8 rounded-lg border flex items-center justify-center', tone)}>
                            <Icon size={14} strokeWidth={2.2} />
                          </span>
                          {i < timeline.length - 1 && (
                            <span className="absolute left-1/2 top-8 -translate-x-1/2 w-px h-[calc(100%-0.5rem)] bg-gray-200" />
                          )}
                        </span>
                        <span className="min-w-0 pb-1">
                          <span className="block text-[12.5px] font-semibold text-gray-800 leading-snug">
                            {e.description}
                          </span>
                          <span className="block text-[11px] text-gray-400 mt-0.5">
                            {relativeTime(e.timestamp)}
                          </span>
                        </span>
                      </li>
                    )
                  })}
                </ol>
              )}
              <Link
                href="/audit"
                className="mt-5 inline-flex items-center gap-1 text-[13px] font-semibold text-brand-600 hover:text-brand-700"
              >
                Full audit trail <ArrowRight size={13} strokeWidth={2.5} />
              </Link>
            </Card>
          </div>
        </div>
      )}

      {/* ── Quick actions ────────────────────────────────────── */}
      <section>
        <h2 className="text-lg font-bold text-gray-900 mb-3.5">Jump to</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3.5 stagger">
          {QUICK_ACTIONS.map(({ href, label, desc, icon: Icon }) => (
            <Link key={href} href={href}>
              <Card className="p-4 h-full group">
                <div className="flex items-center gap-3">
                  <span className="shrink-0 w-10 h-10 rounded-xl bg-gray-100 border border-gray-200 flex items-center justify-center transition-colors duration-300 group-hover:bg-brand-50 group-hover:border-brand-200">
                    <Icon size={17} className="text-gray-500 transition-colors duration-300 group-hover:text-brand-600" strokeWidth={2.1} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[13.5px] font-bold text-gray-900">{label}</span>
                    <span className="block text-[12px] text-gray-400 mt-0.5 truncate">{desc}</span>
                  </span>
                  <ArrowRight size={15} className="shrink-0 text-gray-300 group-hover:text-brand-500 group-hover:translate-x-0.5 transition-all" />
                </div>
              </Card>
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
