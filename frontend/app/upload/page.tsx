'use client'

import { useCallback, useRef, useState } from 'react'
import Link from 'next/link'
import {
  ArrowRight, Building2, Database, FileSpreadsheet, GraduationCap,
  HeartPulse, Home, Scale, Stethoscope, Trash2, Upload as UploadIcon,
  Users, Wallet, type LucideIcon,
} from 'lucide-react'
import { dataAPI, datasetsV1, ensureActiveProject } from '@/lib/api'
import {
  Alert, Badge, Button, Card, CardHeader, PageHeader,
  ScoreRing, Stat, TableWrap, Td, Th,
} from '@/components/ui'
import { cn, formatBytes, scoreTone } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { HealthReport, UploadResult, V1ColumnProfile } from '@/lib/types'

/** Accepted by the /v1 upload flow (presigned upload + profiling job). */
const ACCEPTED = ['.csv', '.xlsx', '.parquet']
const MAX_BYTES = 200 * 1024 * 1024

type Benchmark = {
  id: string
  name: string
  domain: string
  task: 'Classification' | 'Regression'
  icon: LucideIcon
}

const BENCHMARKS: Benchmark[] = [
  { id: 'adult', name: 'Adult Income', domain: 'Finance', task: 'Classification', icon: Wallet },
  { id: 'german', name: 'German Credit', domain: 'Lending', task: 'Classification', icon: Building2 },
  { id: 'compas', name: 'COMPAS Recidivism', domain: 'Justice', task: 'Classification', icon: Scale },
  { id: 'framingham', name: 'Framingham Heart', domain: 'Healthcare', task: 'Classification', icon: HeartPulse },
  { id: 'ibm_hr', name: 'IBM HR Attrition', domain: 'Human resources', task: 'Classification', icon: Users },
  { id: 'california_housing', name: 'California Housing', domain: 'Real estate', task: 'Regression', icon: Home },
  { id: 'medical_cost', name: 'Medical Cost', domain: 'Insurance', task: 'Regression', icon: Stethoscope },
  { id: 'student_performance', name: 'Student Performance', domain: 'Education', task: 'Classification', icon: GraduationCap },
]

/** Drop the emoji-prefixed section headers the API mixes into the list. */
function usefulRecommendations(recs: string[] = []): string[] {
  return recs.filter((r) => r.length > 5 && !/[\u{1F300}-\u{1FAFF}]/u.test(r)).slice(0, 5)
}

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [loadingBenchmark, setLoadingBenchmark] = useState<string | null>(null)
  const [healthCheck, setHealthCheck] = useState<HealthReport | null>(null)
  const [uploadData, setUploadData] = useState<UploadResult | null>(null)
  /** Column summary of a /v1 upload (the profile never exposes raw rows) */
  const [columns, setColumns] = useState<{ filename: string; rows: number; items: V1ColumnProfile[] } | null>(null)
  const [stage, setStage] = useState<{ label: string; percent: number } | null>(null)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const busy = uploading || Boolean(loadingBenchmark)

  const reset = () => {
    setError('')
    setHealthCheck(null)
    setUploadData(null)
    setColumns(null)
  }

  const acceptFile = useCallback((candidate: File) => {
    const ext = '.' + (candidate.name.split('.').pop() || '').toLowerCase()
    if (!ACCEPTED.includes(ext)) {
      setError(`${ext || 'That file type'} is not supported. Use a CSV, Excel (.xlsx) or Parquet file.`)
      return
    }
    if (candidate.size > MAX_BYTES) {
      setError(`That file is ${formatBytes(candidate.size)}. The limit is 200 MB.`)
      return
    }
    reset()
    setFile(candidate)
  }, [])

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const dropped = e.dataTransfer.files?.[0]
    if (dropped) acceptFile(dropped)
  }

  async function analyse(fileId: string) {
    localStorage.setItem('currentFileId', fileId)
    setHealthCheck(await dataAPI.checkHealth(fileId))
  }

  const handleUpload = async () => {
    if (!file) return
    setUploading(true)
    setError('')
    try {
      const project = await ensureActiveProject()
      const dataset = await datasetsV1.upload(file, project.id, (label, percent) => setStage({ label, percent }))
      const profile = await datasetsV1.profile(dataset.id)
      setColumns({ filename: dataset.filename, rows: profile.rows, items: profile.column_profiles })
      // Bridge period: the analysis pages use the legacy id of the same dataset
      if (dataset.legacy_file_id) await analyse(dataset.legacy_file_id)
    } catch (err) {
      setError(errorMessage(err, 'Upload failed. Please try again.'))
    } finally {
      setUploading(false)
      setStage(null)
    }
  }

  const handleLoadBenchmark = async (id: string) => {
    setLoadingBenchmark(id)
    setError('')
    setFile(null)
    try {
      const project = await ensureActiveProject()
      const data = await dataAPI.loadBenchmark(id, project.legacy_project_id ?? undefined)
      setUploadData(data)
      await analyse(data.file_id)
    } catch (err) {
      setError(errorMessage(err, 'Could not load that benchmark dataset.'))
    } finally {
      setLoadingBenchmark(null)
    }
  }

  const score = healthCheck?.overall_score ?? 0
  const recommendations = usefulRecommendations(healthCheck?.recommendations)

  return (
    <div>
      <PageHeader
        icon={UploadIcon}
        eyebrow="Step 1"
        title="Upload data"
        description="Drop in a CSV or Excel file, or start from one of eight built-in benchmark datasets. A health check runs automatically."
      />

      {error && <Alert tone="error" className="mb-5">{error}</Alert>}

      <div className="grid xl:grid-cols-2 gap-5 items-start">
        {/* ── Upload ─────────────────────────────────────────── */}
        <Card>
          <CardHeader
            title="Your file"
            subtitle="CSV, XLSX or XLS · up to 200 MB"
            icon={FileSpreadsheet}
          />

          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={() => !file && inputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (!file && (e.key === 'Enter' || e.key === ' ')) {
                e.preventDefault(); inputRef.current?.click()
              }
            }}
            className={cn(
              'rounded-xl border-2 border-dashed px-6 py-11 text-center transition-all duration-200',
              file ? 'cursor-default' : 'cursor-pointer',
              dragging
                ? 'border-brand-500 bg-brand-50'
                : 'border-gray-300 hover:border-brand-400 hover:bg-gray-100/60',
            )}
          >
            <input
              ref={inputRef}
              type="file"
              className="hidden"
              accept={ACCEPTED.join(',')}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) acceptFile(f) }}
            />

            {file ? (
              <div className="flex flex-col items-center gap-2">
                <span className="w-14 h-14 rounded-2xl bg-brand-50 border border-brand-200 flex items-center justify-center">
                  <FileSpreadsheet size={24} className="text-brand-600" strokeWidth={1.9} />
                </span>
                <p className="text-[15px] font-bold text-gray-900 mt-1 break-all max-w-full px-4">
                  {file.name}
                </p>
                <p className="text-[12.5px] text-gray-400 font-mono">{formatBytes(file.size)}</p>
                <button
                  onClick={(e) => { e.stopPropagation(); setFile(null); reset() }}
                  className="mt-2 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-red-600 hover:text-red-700 transition-colors"
                >
                  <Trash2 size={13} strokeWidth={2.3} /> Remove
                </button>
              </div>
            ) : (
              <div className="flex flex-col items-center gap-2">
                <span className={cn(
                  'w-14 h-14 rounded-2xl border flex items-center justify-center transition-colors',
                  dragging ? 'bg-brand-100 border-brand-300' : 'bg-gray-100 border-gray-200',
                )}>
                  <UploadIcon
                    size={23}
                    strokeWidth={1.9}
                    className={dragging ? 'text-brand-600' : 'text-gray-400'}
                  />
                </span>
                <p className="text-[15px] font-bold text-gray-900 mt-1">
                  {dragging ? 'Drop it here' : 'Drag a file here'}
                </p>
                <p className="text-[13px] text-gray-400">
                  or <span className="text-brand-600 font-semibold">browse your computer</span>
                </p>
              </div>
            )}
          </div>

          <Button
            className="mt-5"
            size="lg"
            fullWidth
            onClick={handleUpload}
            disabled={!file || busy}
            loading={uploading}
            iconRight={ArrowRight}
          >
            {uploading ? (stage?.label ?? 'Uploading…') : 'Upload and check health'}
          </Button>

          {stage && (
            <div className="mt-3" role="status" aria-live="polite">
              <div className="h-1.5 rounded-full bg-gray-200 overflow-hidden">
                <div className="h-full rounded-full bg-brand-600 transition-all duration-500" style={{ width: `${stage.percent}%` }} />
              </div>
              <p className="mt-1.5 text-[12px] text-gray-500">{stage.label} · {stage.percent}%</p>
            </div>
          )}

          <div className="mt-5 pt-5 border-t border-gray-200 flex items-center gap-2 flex-wrap">
            <span className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mr-1">
              Accepted
            </span>
            {['CSV', 'XLSX', 'PARQUET'].map((f) => (
              <span key={f} className="badge badge-neutral font-mono">{f}</span>
            ))}
          </div>
        </Card>

        {/* ── Health synopsis ────────────────────────────────── */}
        {healthCheck ? (
          <Card className="scale-in">
            <CardHeader
              title="Health synopsis"
              subtitle={uploadData?.filename}
              icon={HeartPulse}
              action={
                <Badge tone={scoreTone(score)}>
                  {score >= 80 ? 'Ready to model' : score >= 50 ? 'Needs cleaning' : 'Poor quality'}
                </Badge>
              }
            />

            <div className="flex flex-col sm:flex-row items-center gap-6">
              <ScoreRing score={score} size={140} label="out of 100" />

              <div className="grid grid-cols-2 gap-3 flex-1 w-full">
                <Stat
                  label="Rows"
                  value={(healthCheck.schema?.total_rows ?? 0).toLocaleString()}
                  tone="brand"
                />
                <Stat
                  label="Columns"
                  value={healthCheck.schema?.total_columns ?? 0}
                  tone="brand"
                />
                <Stat
                  label="Missing"
                  value={(healthCheck.missing_values?.total_missing ?? 0).toLocaleString()}
                  tone={(healthCheck.missing_values?.total_missing ?? 0) > 0 ? 'warning' : 'success'}
                />
                <Stat
                  label="Duplicates"
                  value={(healthCheck.duplicates?.count ?? 0).toLocaleString()}
                  tone={(healthCheck.duplicates?.count ?? 0) > 0 ? 'warning' : 'success'}
                />
              </div>
            </div>

            {recommendations.length > 0 && (
              <div className="mt-6 pt-5 border-t border-gray-200">
                <h3 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                  What to fix first
                </h3>
                <ul className="space-y-2">
                  {recommendations.map((rec, i) => (
                    <li
                      key={i}
                      className="flex gap-2.5 items-start p-3 rounded-lg bg-amber-50 border border-amber-200"
                    >
                      <span className="shrink-0 w-5 h-5 rounded-md bg-amber-100 text-amber-700 text-[10px] font-bold flex items-center justify-center tabular">
                        {i + 1}
                      </span>
                      <span className="text-[13px] text-gray-700 leading-snug text-pretty">{rec}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <Link href="/health" className="block mt-6">
              <Button fullWidth variant="secondary" iconRight={ArrowRight}>
                Open the full health report
              </Button>
            </Link>
          </Card>
        ) : (
          <Card>
            <CardHeader
              title="Benchmark datasets"
              subtitle="Eight prepared datasets — useful for demos and for reproducing the paper"
              icon={Database}
            />
            <div className="grid sm:grid-cols-2 gap-2.5">
              {BENCHMARKS.map((b) => (
                <button
                  key={b.id}
                  onClick={() => handleLoadBenchmark(b.id)}
                  disabled={busy}
                  className={cn(
                    'group flex items-center gap-3 p-3 rounded-xl border text-left transition-all duration-200',
                    'border-gray-200 hover:border-brand-300 hover:bg-brand-50/40',
                    'disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:border-gray-200 disabled:hover:bg-transparent',
                  )}
                >
                  <span className="shrink-0 w-9 h-9 rounded-lg bg-gray-100 border border-gray-200 flex items-center justify-center transition-colors group-hover:bg-white">
                    <b.icon size={16} className="text-gray-500 group-hover:text-brand-600 transition-colors" strokeWidth={2} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[13px] font-bold text-gray-900 truncate">{b.name}</span>
                    <span className="block text-[11.5px] text-gray-400 truncate mt-0.5">
                      {b.domain} · {b.task}
                    </span>
                  </span>
                  {loadingBenchmark === b.id && (
                    <span className="loading-spinner shrink-0 w-4 h-4" />
                  )}
                </button>
              ))}
            </div>
          </Card>
        )}
      </div>

      {/* ── Column summary (/v1 uploads) ────────────────────── */}
      {columns && (
        <Card className="mt-5 scale-in" padded={false}>
          <div className="px-6 pt-5 pb-4">
            <CardHeader
              className="mb-0"
              title="Columns"
              subtitle={`${columns.filename} · ${columns.rows.toLocaleString()} rows`}
              icon={Database}
              action={<Badge tone="neutral">{columns.items.length} columns</Badge>}
            />
          </div>
          <TableWrap className="rounded-none border-x-0 border-b-0">
            <thead>
              <tr>
                <Th>Column</Th><Th>Type</Th><Th align="right">Missing</Th><Th align="right">Distinct</Th><Th>Most common / range</Th>
              </tr>
            </thead>
            <tbody>
              {columns.items.map((c) => (
                <tr key={c.name} className="hover:bg-gray-100/50 transition-colors">
                  <Td className="font-semibold text-gray-900">{c.name}</Td>
                  <Td mono>{c.kind === 'numeric' ? 'number' : 'category'} <span className="text-gray-400">({c.dtype})</span></Td>
                  <Td align="right" mono>{(c.missing_ratio * 100).toFixed(1)}%</Td>
                  <Td align="right" mono>{c.unique.toLocaleString()}</Td>
                  <Td>
                    {c.kind === 'numeric' && c.stats
                      ? <span className="font-mono">{c.stats.min.toLocaleString()} – {c.stats.max.toLocaleString()}</span>
                      : (c.top ?? []).slice(0, 3).map((v) => v.value).join(', ')}
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
        </Card>
      )}

      {/* ── Preview ──────────────────────────────────────────── */}
      {uploadData && uploadData.preview.length > 0 && (
        <Card className="mt-5 scale-in" padded={false}>
          <div className="px-6 pt-5 pb-4">
            <CardHeader
              className="mb-0"
              title="Data preview"
              subtitle={`First ${uploadData.preview.length} of ${(uploadData.rows ?? 0).toLocaleString()} rows`}
              icon={Database}
              action={
                <Badge tone="neutral">
                  {uploadData.column_names?.length ?? 0} columns
                </Badge>
              }
            />
          </div>

          <TableWrap className="rounded-none border-x-0 border-b-0">
            <thead>
              <tr>
                {uploadData.column_names.map((col: string) => (
                  <Th key={col}>
                    <span className="block">{col}</span>
                    <span className="block text-[9.5px] font-mono font-medium text-gray-400 normal-case tracking-normal mt-0.5">
                      {uploadData.dtypes?.[col]}
                    </span>
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {uploadData.preview.map((row, i) => (
                <tr key={i} className="hover:bg-gray-100/50 transition-colors">
                  {uploadData.column_names.map((col: string) => {
                    const v = row[col]
                    return (
                      <Td key={col} mono={typeof v === 'number'}>
                        {v === null || v === undefined
                          ? <span className="text-gray-300">null</span>
                          : typeof v === 'number'
                            ? Number.isInteger(v) ? v.toLocaleString() : v.toFixed(4)
                            : String(v)}
                      </Td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </TableWrap>
        </Card>
      )}
    </div>
  )
}
