'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  ArrowRight, BarChart3, CheckCircle2, Copy, Download, Eye,
  HeartPulse, ListChecks, RefreshCw, ShieldAlert, Sparkles,
  TriangleAlert, Wand2,
} from 'lucide-react'
import { dataAPI } from '@/lib/api'
import DataHealthCard from '@/components/DataHealthCard'
import DatasetSelector from '@/components/DatasetSelector'
import {
  Alert, Badge, Button, Card, CardHeader, EmptyState, LoadingState,
  PageHeader, Progress, Stat, TableWrap, Td, Th,
} from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import type { CleanResult, HealthReport } from '@/lib/types'
import { readLocal } from '@/lib/storage'

const ACTION_TONE: Record<string, 'error' | 'warning' | 'success'> = {
  'CAP/REMOVE': 'error',
  REVIEW: 'warning',
}

const SEVERITY_TONE: Record<string, 'error' | 'warning' | 'info'> = {
  HIGH: 'error',
  MODERATE: 'warning',
}

/** Strip the emoji section headers and leading numbering the API mixes in. */
function cleanRecommendations(recs: string[] = []): string[] {
  return recs
    .filter((r) => r.length > 5 && !/[\u{1F300}-\u{1FAFF}]/u.test(r))
    .map((r) => r.replace(/^\d+\.\s*/, ''))
}

export default function HealthPage() {
  const router = useRouter()
  const [loading, setLoading] = useState(() => Boolean(readLocal('currentFileId')))
  const [healthReport, setHealthReport] = useState<HealthReport | null>(null)
  const [cleaning, setCleaning] = useState<'conservative' | 'aggressive' | null>(null)
  const [cleanResult, setCleanResult] = useState<CleanResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [fileId, setFileId] = useState<string | null>(() => readLocal('currentFileId'))
  const [downloading, setDownloading] = useState(false)
  const [downloadingDataset, setDownloadingDataset] = useState<'csv' | 'xlsx' | null>(null)

  const runHealthCheck = useCallback(async (id: string, force = false) => {
    setLoading(true)
    setError(null)
    setHealthReport(null)
    try {
      setHealthReport(await dataAPI.checkHealth(id, force))
    } catch (err) {
      setError(errorMessage(err, 'Could not run the health check.'))
    } finally {
      setLoading(false)
    }
  }, [])

  // Health of the remembered dataset on first render (`loading` already true)
  const initialFileId = useRef(fileId)
  useEffect(() => {
    const id = initialFileId.current
    if (!id) return
    dataAPI.checkHealth(id)
      .then(setHealthReport)
      .catch((err) => setError(errorMessage(err, 'Could not run the health check.')))
      .finally(() => setLoading(false))
  }, [])

  const handleDatasetSelect = (id: string) => {
    setFileId(id)
    setCleanResult(null)
    void runHealthCheck(id)
  }

  const handleClean = async (aggressive: boolean) => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setCleaning(aggressive ? 'aggressive' : 'conservative')
    setError(null)
    try {
      const result = await dataAPI.cleanData(id, aggressive)
      setCleanResult(result)
      localStorage.setItem('currentFileId', result.cleaned_id)
      setFileId(result.cleaned_id)
      await runHealthCheck(result.cleaned_id)
    } catch (err) {
      setError(errorMessage(err, 'Cleaning failed.'))
    } finally {
      setCleaning(null)
    }
  }

  /** Shared download plumbing — revokes the object URL in every path. */
  const saveBlob = (blob: Blob, filename: string) => {
    const url = window.URL.createObjectURL(blob)
    try {
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      a.click()
    } finally {
      window.URL.revokeObjectURL(url)
    }
  }

  const handleDownloadReport = async () => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setDownloading(true)
    try {
      saveBlob(await dataAPI.downloadReport(id, 'markdown'), `health_report_${id}.md`)
    } catch {
      setError('Could not export the report.')
    } finally {
      setDownloading(false)
    }
  }

  const handleExportDataset = async (fmt: 'csv' | 'xlsx') => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setDownloadingDataset(fmt)
    try {
      const base = cleanResult?.clean_filename
        ? cleanResult.clean_filename.replace(/\.[^.]+$/, '')
        : `cleaned_dataset_${id}`
      saveBlob(await dataAPI.downloadDataset(id, fmt), `${base}.${fmt}`)
    } catch {
      setError('Could not export the dataset.')
    } finally {
      setDownloadingDataset(null)
    }
  }

  const metrics = healthReport?.quality_metrics ?? {}
  const outliers = healthReport?.outliers
  const imbalance = healthReport?.label_imbalance
  const typeIssues = healthReport?.type_issues
  const recommendations = cleanRecommendations(healthReport?.recommendations)

  return (
    <div>
      <PageHeader
        icon={HeartPulse}
        eyebrow="Step 2"
        title="Data health"
        description="Quality diagnostics across missing values, outliers, duplicates, type integrity and label balance — with one-click remediation."
        actions={
          healthReport && (
            <>
              <Button
                variant="secondary" size="sm" icon={Download}
                onClick={handleDownloadReport} loading={downloading}
              >
                Export report
              </Button>
              <Button
                variant="secondary" size="sm" icon={RefreshCw}
                onClick={() => fileId && runHealthCheck(fileId, true)} loading={loading}
              >
                Re-scan
              </Button>
            </>
          )
        }
      />

      <Card className="mb-5" padded={false}>
        <div className="p-5">
          <DatasetSelector onSelect={handleDatasetSelect} currentFileId={fileId || undefined} />
        </div>
      </Card>

      {error && <Alert tone="error" className="mb-5">{error}</Alert>}

      {!fileId && !loading && (
        <Card>
          <EmptyState
            icon={HeartPulse}
            title="No dataset selected"
            description="Upload a dataset and its quality report will appear here automatically."
            action={<Button icon={ArrowRight} onClick={() => router.push('/upload')}>Go to upload</Button>}
          />
        </Card>
      )}

      {loading && <Card><LoadingState label="Running diagnostics…" /></Card>}

      {/* ── Cleaning result ──────────────────────────────────── */}
      {cleanResult && (
        <Card className="mb-5 border-green-200 scale-in">
          <CardHeader
            icon={CheckCircle2}
            title={`${cleanResult.clean_type === 'aggressive' ? 'Aggressive' : 'Conservative'} clean complete`}
            subtitle={cleanResult.clean_filename && `Saved as ${cleanResult.clean_filename} — now the active dataset`}
            action={<Badge tone="success">{cleanResult.cleaned_id}</Badge>}
          />

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <Stat label="Rows before" value={(cleanResult.rows_before ?? 0).toLocaleString()} />
            <Stat
              label="Rows after" value={(cleanResult.rows_after ?? 0).toLocaleString()} tone="success"
              delta={cleanResult.rows_before ? cleanResult.rows_after - cleanResult.rows_before : undefined}
            />
            <Stat label="Columns before" value={cleanResult.columns_before ?? 0} />
            <Stat label="Columns after" value={cleanResult.columns_after ?? 0} tone="success" />
          </div>

          {cleanResult.changes?.length > 0 && (
            <ul className="mt-4 space-y-1.5">
              {cleanResult.changes.map((c: string, i: number) => (
                <li key={i} className="flex gap-2.5 items-start text-[13px] text-gray-600">
                  <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-green-500" />
                  <span className="text-pretty">{c}</span>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 pt-4 border-t border-gray-200 flex flex-wrap items-center gap-2.5">
            <span className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mr-1">
              Export cleaned data
            </span>
            <Button
              variant="secondary" size="sm" icon={Download}
              onClick={() => handleExportDataset('csv')}
              loading={downloadingDataset === 'csv'}
              disabled={downloadingDataset !== null}
            >
              CSV
            </Button>
            <Button
              variant="secondary" size="sm" icon={Download}
              onClick={() => handleExportDataset('xlsx')}
              loading={downloadingDataset === 'xlsx'}
              disabled={downloadingDataset !== null}
            >
              Excel
            </Button>
          </div>
        </Card>
      )}

      {healthReport && !loading && (
        <div className="space-y-5">
          <DataHealthCard healthReport={healthReport} />

          {/* ── Issue counters ─────────────────────────────── */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 stagger">
            <Stat
              label="Missing values" value={(metrics.missing_total ?? 0).toLocaleString()}
              icon={Eye} tone={metrics.missing_total > 0 ? 'warning' : 'success'}
              hint={metrics.missing_total > 0 ? 'Impute or drop before training' : 'None found'}
            />
            <Stat
              label="Outlier columns" value={metrics.outlier_columns ?? 0}
              icon={BarChart3} tone={metrics.outlier_columns > 0 ? 'warning' : 'success'}
              hint={metrics.outlier_columns > 0 ? 'Review the table below' : 'None found'}
            />
            <Stat
              label="Duplicate rows" value={(metrics.duplicate_rows ?? 0).toLocaleString()}
              icon={Copy} tone={metrics.duplicate_rows > 0 ? 'warning' : 'success'}
              hint={metrics.duplicate_rows > 0 ? 'Conservative clean removes these' : 'None found'}
            />
            <Stat
              label="Total issues" value={metrics.total_issues ?? 0}
              icon={ShieldAlert} tone={metrics.total_issues > 0 ? 'error' : 'success'}
              hint="Across every check"
            />
          </div>

          {/* ── Outliers ───────────────────────────────────── */}
          {outliers && outliers.columns_with_outliers > 0 && (
            <Card padded={false}>
              <div className="px-6 pt-5 pb-4">
                <CardHeader
                  className="mb-0"
                  icon={TriangleAlert}
                  title="Outliers by column"
                  subtitle="IQR and Z-score agree where both counts are high"
                  action={<Badge tone="warning">{outliers.columns_with_outliers} affected</Badge>}
                />
              </div>
              <TableWrap className="rounded-none border-x-0 border-b-0">
                <thead>
                  <tr>
                    <Th>Column</Th>
                    <Th align="right">IQR</Th>
                    <Th align="right">Z-score</Th>
                    <Th align="right">Affected</Th>
                    <Th>Value range</Th>
                    <Th>Safe bounds</Th>
                    <Th>Action</Th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(outliers.details ?? {}).map(([col, d]) => (
                    <tr key={col} className="hover:bg-gray-100/50 transition-colors">
                      <Td className="font-semibold text-gray-900">{col}</Td>
                      <Td align="right" mono>{d.count_iqr}</Td>
                      <Td align="right" mono>{d.count_zscore}</Td>
                      <Td align="right" mono>{d.percentage}</Td>
                      <Td mono className="text-gray-400">{d.range}</Td>
                      <Td mono className="text-gray-400">{d.recommended_bounds}</Td>
                      <Td>
                        <Badge tone={ACTION_TONE[d.action] ?? 'success'}>{d.action}</Badge>
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </TableWrap>
            </Card>
          )}

          {/* ── Label balance ──────────────────────────────── */}
          {imbalance && (
            <Card>
              <CardHeader
                icon={BarChart3}
                title="Label distribution"
                subtitle={`Target column: ${imbalance.target_column}`}
                action={
                  imbalance.is_imbalanced
                    ? <Badge tone={SEVERITY_TONE[imbalance.severity] ?? 'info'}>
                        {imbalance.severity} imbalance
                      </Badge>
                    : <Badge tone="success">Balanced</Badge>
                }
              />
              <div className="space-y-3">
                {Object.entries(imbalance.class_distribution ?? {})
                  .sort(([, a], [, b]) => b - a)
                  .map(([cls, pct]) => (
                    <Progress
                      key={cls}
                      label={cls.trim() || '(blank)'}
                      value={Number(pct)}
                      tone="brand"
                    />
                  ))}
              </div>
              {imbalance.recommendation && (
                <Alert tone="info" className="mt-5">{imbalance.recommendation}</Alert>
              )}
            </Card>
          )}

          {/* ── Type integrity ─────────────────────────────── */}
          {typeIssues && typeIssues.issues_found > 0 && (
            <Card>
              <CardHeader
                icon={ShieldAlert}
                title="Type integrity"
                subtitle={`${typeIssues.issues_found} column${typeIssues.issues_found === 1 ? '' : 's'} whose values do not match their declared type`}
              />
              <ul className="space-y-2">
                {typeIssues.details.map((issue, i) => (
                  <li
                    key={i}
                    className="flex gap-2.5 items-start p-3 rounded-lg bg-gray-100/60 border border-gray-200 text-[13px] text-gray-700"
                  >
                    <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-amber-500" />
                    <span className="text-pretty">
                      {typeof issue === 'string' ? issue : JSON.stringify(issue)}
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {/* ── Recommendations ────────────────────────────── */}
          {recommendations.length > 0 && (
            <Card>
              <CardHeader
                icon={ListChecks}
                title="What to fix"
                subtitle="Ordered by impact on model quality"
              />
              <ol className="space-y-2">
                {recommendations.map((rec, i) => (
                  <li
                    key={i}
                    className="flex gap-3 items-start p-3.5 rounded-lg bg-gray-100/60 border border-gray-200"
                  >
                    <span className="shrink-0 w-5 h-5 rounded-md bg-brand-100 text-brand-700 text-[10px] font-bold flex items-center justify-center tabular">
                      {i + 1}
                    </span>
                    <span className="text-[13.5px] text-gray-700 leading-relaxed text-pretty">{rec}</span>
                  </li>
                ))}
              </ol>
            </Card>
          )}

          {/* ── Auto-clean ─────────────────────────────────── */}
          <Card>
            <CardHeader
              icon={Wand2}
              title="Automatic cleaning"
              subtitle="Creates a new dataset — your original file is never modified"
            />
            <div className="grid md:grid-cols-2 gap-3">
              {([
                {
                  mode: 'conservative' as const,
                  aggressive: false,
                  icon: Sparkles,
                  title: 'Conservative',
                  body: 'Removes duplicate rows and applies simple imputation. Safe for production pipelines.',
                },
                {
                  mode: 'aggressive' as const,
                  aggressive: true,
                  icon: Wand2,
                  title: 'Aggressive',
                  body: 'Also drops high-missing columns and caps outliers. Higher quality, more data lost.',
                },
              ]).map(({ mode, aggressive, icon: Icon, title, body }) => (
                <button
                  key={mode}
                  onClick={() => handleClean(aggressive)}
                  disabled={cleaning !== null}
                  className={cn(
                    'group text-left p-5 rounded-xl border transition-all duration-200',
                    'border-gray-200 hover:border-brand-300 hover:bg-brand-50/40',
                    'disabled:opacity-50 disabled:cursor-not-allowed',
                  )}
                >
                  <span className="flex items-center gap-2.5 mb-2">
                    <span className="w-8 h-8 rounded-lg bg-gray-100 border border-gray-200 flex items-center justify-center group-hover:bg-white transition-colors">
                      {cleaning === mode
                        ? <span className="loading-spinner w-4 h-4" />
                        : <Icon size={15} className="text-gray-500 group-hover:text-brand-600 transition-colors" strokeWidth={2.1} />}
                    </span>
                    <span className="text-[14.5px] font-bold text-gray-900">{title}</span>
                  </span>
                  <span className="block text-[13px] text-gray-500 leading-relaxed">{body}</span>
                </button>
              ))}
            </div>
          </Card>

          <Button size="lg" fullWidth iconRight={ArrowRight} onClick={() => router.push('/explore')}>
            Next: explore the data
          </Button>
        </div>
      )}
    </div>
  )
}
