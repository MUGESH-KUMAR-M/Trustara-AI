'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { dataAPI } from '@/lib/api'
import DataHealthCard from '@/components/DataHealthCard'
import DatasetSelector from '@/components/DatasetSelector'
import {
  Loader2, Activity, AlertTriangle, CheckCircle2, Zap,
  BarChart2, Shield, ChevronRight, RefreshCw, Download,
  Eye, TrendingUp, Copy, AlertCircle
} from 'lucide-react'

export default function HealthPage() {
  const router = useRouter()
  const [loading, setLoading] = useState(false)
  const [healthReport, setHealthReport] = useState<any>(null)
  const [cleaning, setCleaning] = useState(false)
  const [cleanResult, setCleanResult] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)
  const [fileId, setFileId] = useState<string | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [downloadingDataset, setDownloadingDataset] = useState<'csv' | 'xlsx' | null>(null)

  useEffect(() => {
    const storedFileId = localStorage.getItem('currentFileId')
    if (storedFileId) {
      setFileId(storedFileId)
      runHealthCheck(storedFileId)
    }
  }, [])

  const handleDatasetSelect = (id: string) => {
    setFileId(id)
    setCleanResult(null)
    runHealthCheck(id)
  }

  const runHealthCheck = async (id: string, force = false) => {
    setLoading(true)
    setError(null)
    setHealthReport(null)
    try {
      const report = await dataAPI.checkHealth(id, force)
      setHealthReport(report)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to run health check')
    } finally {
      setLoading(false)
    }
  }

  const handleClean = async (aggressive: boolean) => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setCleaning(true)
    setError(null)
    try {
      const result = await dataAPI.cleanData(id, aggressive)
      setCleanResult(result)
      localStorage.setItem('currentFileId', result.cleaned_id)
      setFileId(result.cleaned_id)
      await runHealthCheck(result.cleaned_id)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to clean data')
    } finally {
      setCleaning(false)
    }
  }

  const handleDownloadReport = async () => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setDownloading(true)
    try {
      const blob = await dataAPI.downloadReport(id, 'markdown')
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `health_report_${id}.md`
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (_) {} finally {
      setDownloading(false)
    }
  }

  const handleExportDataset = async (fmt: 'csv' | 'xlsx') => {
    const id = fileId || localStorage.getItem('currentFileId')
    if (!id) return
    setDownloadingDataset(fmt)
    try {
      const blob = await dataAPI.downloadDataset(id, fmt)
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      // If cleanResult has a filename, use it (swapping extension to match fmt)
      const baseName = cleanResult?.clean_filename
        ? cleanResult.clean_filename.replace(/\.[^.]+$/, '')
        : `cleaned_dataset_${id}`
      a.download = `${baseName}.${fmt}`
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (_) {} finally {
      setDownloadingDataset(null)
    }
  }

  const actionColor = (action: string) => {
    if (action === 'CAP/REMOVE') return 'bg-red-100 text-red-700 border-red-200'
    if (action === 'REVIEW') return 'bg-orange-100 text-orange-700 border-orange-200'
    return 'bg-green-100 text-green-700 border-green-200'
  }

  const severityColor = (s: string) => {
    if (s === 'HIGH') return 'bg-red-100 text-red-700'
    if (s === 'MODERATE') return 'bg-orange-100 text-orange-700'
    return 'bg-yellow-100 text-yellow-700'
  }

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-black italic flex items-center gap-3">
            <Activity className="w-9 h-9 text-black" />
            Data Health Centre
          </h1>
          <p className="text-gray-500 mt-1">Comprehensive quality diagnostics &amp; auto-remediation</p>
        </div>
        {healthReport && (
          <div className="flex gap-3">
            <button
              onClick={handleDownloadReport}
              disabled={downloading}
              className="btn-secondary flex items-center gap-2 px-4 py-2 text-sm"
            >
              {downloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
              Export Report
            </button>
            <button
              onClick={() => fileId && runHealthCheck(fileId, true)}
              disabled={loading}
              className="btn-secondary flex items-center gap-2 px-4 py-2 text-sm"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Re-scan
            </button>
          </div>
        )}
      </div>

      {/* Dataset Selector */}
      <div className="card-custom p-5">
        <DatasetSelector onSelect={handleDatasetSelect} currentFileId={fileId || undefined} />
      </div>

      {!fileId && !loading && (
        <div className="py-20 text-center border-2 border-dashed border-gray-200 rounded-xl flex flex-col items-center justify-center">
          <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
            <Activity className="w-8 h-8 text-gray-300" />
          </div>
          <h3 className="text-xl font-black text-black mb-2">No Dataset Selected</h3>
          <p className="text-gray-500 text-sm mb-6 max-w-sm">
            Upload a dataset to run automated quality diagnostics and detect anomalies.
          </p>
          <a href="/upload" className="btn-primary inline-flex items-center gap-2">
            Go to Data Upload
          </a>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm font-medium">
          <AlertTriangle className="w-5 h-5 flex-shrink-0" />
          {error}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center h-64 gap-3 text-gray-500">
          <Loader2 className="w-8 h-8 animate-spin text-black" />
          <span className="text-lg font-medium">Running diagnostics...</span>
        </div>
      )}

      {/* Clean Result Banner */}
      {cleanResult && (
        <div className="p-5 bg-gray-50 border border-gray-200 rounded-xl">
          <div className="flex items-center gap-3 font-black text-black mb-3">
            <CheckCircle2 className="w-5 h-5" />
            <span>
              {cleanResult.clean_type === 'aggressive' ? 'Aggressive' : 'Conservative'} Clean Complete
            </span>
            <span className={`text-[10px] font-black px-2 py-0.5 rounded-full ${
              cleanResult.clean_type === 'aggressive'
                ? 'bg-black text-white'
                : 'bg-gray-200 text-black'
            }`}>
              {cleanResult.clean_type?.toUpperCase()}
            </span>
          </div>
          {cleanResult.clean_filename && (
            <div className="mb-3 flex items-center gap-2 text-xs text-gray-700">
              <span className="font-black uppercase tracking-widest">Saved as:</span>
              <span className="font-mono bg-white border border-gray-200 px-2 py-0.5 rounded">
                {cleanResult.clean_filename}
              </span>
              <span className="ml-auto text-[10px] text-gray-500 font-medium">
                Active dataset updated
              </span>
            </div>
          )}
          <div className="mb-1 text-[10px] font-bold text-gray-600 uppercase tracking-widest">
            ID: <span className="font-mono">{cleanResult.cleaned_id}</span>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
            <Stat label="Rows Before" value={cleanResult.rows_before?.toLocaleString()} />
            <Stat label="Rows After" value={cleanResult.rows_after?.toLocaleString()} highlight />
            <Stat label="Cols Before" value={cleanResult.columns_before} />
            <Stat label="Cols After" value={cleanResult.columns_after} />
          </div>
          {cleanResult.changes?.length > 0 && (
            <ul className="mt-3 space-y-1">
              {cleanResult.changes.map((c: string, i: number) => (
                <li key={i} className="text-xs text-gray-700 flex items-center gap-2">
                  <ChevronRight className="w-3 h-3" />{c}
                </li>
              ))}
            </ul>
          )}

          {/* Export cleaned dataset */}
          <div className="mt-4 pt-4 border-t border-gray-200 flex flex-wrap items-center gap-3">
            <span className="text-xs font-black uppercase tracking-widest text-gray-700">Export Cleaned Dataset:</span>
            <button
              onClick={() => handleExportDataset('csv')}
              disabled={downloadingDataset !== null}
              className="flex items-center gap-2 px-4 py-2 text-xs font-black bg-white border border-gray-300 text-black rounded-lg hover:bg-black hover:text-white transition-all disabled:opacity-50"
            >
              {downloadingDataset === 'csv'
                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                : <Download className="w-3.5 h-3.5" />}
              Download CSV
            </button>
            <button
              onClick={() => handleExportDataset('xlsx')}
              disabled={downloadingDataset !== null}
              className="flex items-center gap-2 px-4 py-2 text-xs font-black bg-white border border-gray-300 text-black rounded-lg hover:bg-black hover:text-white transition-all disabled:opacity-50"
            >
              {downloadingDataset === 'xlsx'
                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                : <Download className="w-3.5 h-3.5" />}
              Download XLSX
            </button>
            <span className="text-[10px] text-gray-500 font-medium ml-auto">
              This cleaned dataset is now active across all modules
            </span>
          </div>
        </div>
      )}

      {healthReport && !loading && (
        <>
          {/* Primary Score Cards */}
          <DataHealthCard healthReport={healthReport} />

          {/* Quality Metrics Summary */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <QualityTile label="Missing Values" value={healthReport.quality_metrics?.missing_total ?? 0} icon={<Eye className="w-5 h-5" />} bad={healthReport.quality_metrics?.missing_total > 0} />
            <QualityTile label="Outlier Columns" value={healthReport.quality_metrics?.outlier_columns ?? 0} icon={<TrendingUp className="w-5 h-5" />} bad={healthReport.quality_metrics?.outlier_columns > 0} />
            <QualityTile label="Duplicate Rows" value={healthReport.quality_metrics?.duplicate_rows ?? 0} icon={<Copy className="w-5 h-5" />} bad={healthReport.quality_metrics?.duplicate_rows > 0} />
            <QualityTile label="Total Issues" value={healthReport.quality_metrics?.total_issues ?? 0} icon={<AlertCircle className="w-5 h-5" />} bad={healthReport.quality_metrics?.total_issues > 0} />
          </div>

          {/* Outlier Intelligence */}
          {healthReport.outliers?.columns_with_outliers > 0 && (
            <div className="card-custom overflow-hidden">
              <div className="px-6 py-4 border-b border-gray-100 flex items-center gap-3">
                <AlertTriangle className="text-black w-5 h-5" />
                <h2 className="font-black uppercase tracking-widest text-sm text-black">Outlier Intelligence</h2>
                <span className="ml-auto text-xs bg-gray-100 text-black px-3 py-0.5 rounded-full font-bold">
                  {healthReport.outliers.columns_with_outliers} columns affected
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="bg-gray-50 text-[10px] uppercase tracking-widest text-gray-400">
                      <th className="px-6 py-3 text-left font-black">Column</th>
                      <th className="px-6 py-3 text-right font-black">IQR Outliers</th>
                      <th className="px-6 py-3 text-right font-black">Z-Score</th>
                      <th className="px-6 py-3 text-right font-black">% Affected</th>
                      <th className="px-6 py-3 text-left font-black">Value Range</th>
                      <th className="px-6 py-3 text-left font-black">Safe Bounds</th>
                      <th className="px-6 py-3 text-left font-black">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-50">
                    {Object.entries(healthReport.outliers.details ?? {}).map(([col, d]: [string, any]) => (
                      <tr key={col} className="hover:bg-gray-50/60 transition-colors">
                        <td className="px-6 py-4 font-bold">{col}</td>
                        <td className="px-6 py-4 text-right font-mono text-gray-600">{d.count_iqr}</td>
                        <td className="px-6 py-4 text-right font-mono text-gray-600">{d.count_zscore}</td>
                        <td className="px-6 py-4 text-right font-mono text-gray-600">{d.percentage}</td>
                        <td className="px-6 py-4 font-mono text-xs text-gray-500">{d.range}</td>
                        <td className="px-6 py-4 font-mono text-xs text-gray-500">{d.recommended_bounds}</td>
                        <td className="px-6 py-4">
                          <span className={`text-[10px] font-black px-2 py-1 rounded-md border ${actionColor(d.action)}`}>
                            {d.action}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Label Imbalance */}
          {healthReport.label_imbalance && (
            <div className="card-custom p-6">
              <div className="flex items-center justify-between mb-6">
                <div className="flex items-center gap-3">
                  <BarChart2 className="text-black w-5 h-5" />
                  <h2 className="font-black uppercase tracking-widest text-sm text-black">Label Distribution</h2>
                  <span className="font-mono text-xs bg-gray-100 text-black px-2 py-0.5 rounded-full">
                    {healthReport.label_imbalance.target_column}
                  </span>
                </div>
                {healthReport.label_imbalance.is_imbalanced && (
                  <span className={`text-[10px] font-black px-3 py-1 rounded-full ${severityColor(healthReport.label_imbalance.severity)}`}>
                    {healthReport.label_imbalance.severity} IMBALANCE
                  </span>
                )}
              </div>
              <div className="space-y-3">
                {Object.entries(healthReport.label_imbalance.class_distribution ?? {})
                  .sort(([, a]: any, [, b]: any) => b - a)
                  .map(([cls, pct]: [string, any]) => (
                    <div key={cls} className="flex items-center gap-4">
                      <div className="w-36 text-xs font-medium text-gray-600 truncate text-right">{cls.trim()}</div>
                      <div className="flex-1 h-6 bg-gray-100 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-black rounded-full transition-all duration-700"
                          style={{ width: `${Math.min(pct, 100).toFixed(1)}%` }}
                        />
                      </div>
                      <div className="w-14 text-xs font-mono text-gray-500 text-right">{pct.toFixed(1)}%</div>
                    </div>
                  ))}
              </div>
              {healthReport.label_imbalance.recommendation && (
                <div className="mt-5 p-4 bg-gray-50 border border-gray-200 rounded-xl text-sm text-black">
                  <strong>Recommendation:</strong> {healthReport.label_imbalance.recommendation}
                </div>
              )}
            </div>
          )}

          {/* Type Issues */}
          {healthReport.type_issues?.issues_found > 0 && (
            <div className="card-custom p-6">
              <div className="flex items-center gap-3 mb-4">
                <Shield className="text-black w-5 h-5" />
                <h2 className="font-black uppercase tracking-widest text-sm text-black">Type Integrity Issues</h2>
              </div>
              <div className="space-y-2">
                {healthReport.type_issues.details.map((issue: any, i: number) => (
                  <div key={i} className="flex items-center gap-3 p-3 bg-gray-50 border border-gray-200 rounded-lg text-sm text-black">
                    <ChevronRight className="w-4 h-4 text-gray-400" />
                    {typeof issue === 'string' ? issue : JSON.stringify(issue)}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recommendations */}
          {healthReport.recommendations?.length > 0 && (
            <div className="card-custom p-6">
              <div className="flex items-center gap-3 mb-5">
                <Zap className="text-black w-5 h-5" />
                <h2 className="font-black uppercase tracking-widest text-sm text-black">Remediation Roadmap</h2>
              </div>
              <div className="space-y-2">
                {healthReport.recommendations
                  .filter((r: string) => r.length > 5 && !r.includes('📋'))
                  .map((rec: string, i: number) => (
                    <div key={i} className="flex items-start gap-3 p-4 bg-gray-50 rounded-xl hover:bg-gray-100/60 transition-colors">
                      <span className="text-[10px] font-black text-gray-300 mt-0.5 w-5 flex-shrink-0">{String(i + 1).padStart(2, '0')}</span>
                      <span className="text-sm text-gray-700 font-medium leading-relaxed">{rec.replace(/^\d+\.\s*/, '')}</span>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {/* Auto-Clean */}
          <div className="card-custom p-6">
            <div className="flex items-center gap-3 mb-5">
              <RefreshCw className="text-black w-5 h-5" />
              <h2 className="font-black uppercase tracking-widest text-sm text-black">Auto-Remediation Engine</h2>
            </div>
            <div className="grid md:grid-cols-2 gap-4">
              <button
                onClick={() => handleClean(false)}
                disabled={cleaning}
                className="group relative btn-secondary p-6 text-left disabled:opacity-50 hover:border-black transition-all"
              >
                <div className="font-black text-base mb-1">Conservative Clean</div>
                <div className="text-sm text-gray-500">Removes duplicates &amp; applies simple imputation — safe for production pipelines</div>
              </button>
              <button
                onClick={() => handleClean(true)}
                disabled={cleaning}
                className="group btn-secondary p-6 text-left disabled:opacity-50 hover:border-black transition-all"
              >
                <div className="font-black text-base mb-1">Aggressive Clean</div>
                <div className="text-sm text-gray-500">Drops high-missing columns, caps outliers &amp; performs deeper remediation</div>
              </button>
            </div>
            {cleaning && (
              <div className="mt-4 flex items-center justify-center gap-2 text-gray-500">
                <Loader2 className="w-5 h-5 animate-spin text-black" />
                <span className="text-sm font-medium">Applying remediation...</span>
              </div>
            )}
          </div>

          <button
            onClick={() => router.push('/explore')}
            className="btn-primary w-full py-4 text-lg font-black flex items-center justify-center gap-2"
          >
            Next: Explore Data
            <ChevronRight className="w-5 h-5" />
          </button>
        </>
      )}
    </div>
  )
}

function Stat({ label, value, highlight }: { label: string; value: string | number; highlight?: boolean }) {
  return (
    <div className={`p-3 rounded-lg border ${highlight ? 'bg-black border-black' : 'bg-white border-gray-100'}`}>
      <div className={`text-[10px] font-black uppercase tracking-widest mb-0.5 ${highlight ? 'text-gray-400' : 'text-gray-400'}`}>{label}</div>
      <div className={`text-xl font-black ${highlight ? 'text-white' : 'text-gray-800'}`}>{value}</div>
    </div>
  )
}

function QualityTile({ label, value, icon, bad }: { label: string; value: number; icon: React.ReactNode; bad: boolean }) {
  return (
    <div className={`card-custom p-5 border-l-4 ${bad ? 'border-l-red-500' : 'border-l-black'}`}>
      <div className="flex items-center justify-between mb-2">
        <div className={bad ? 'text-red-500' : 'text-black'}>{icon}</div>
        <span className={`text-[10px] font-black px-2 py-0.5 rounded-full ${bad ? 'bg-red-50 text-red-600' : 'bg-gray-100 text-black'}`}>
          {bad ? 'ATTENTION' : 'OK'}
        </span>
      </div>
      <div className="text-2xl font-black mb-1 text-black">{value.toLocaleString()}</div>
      <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest">{label}</div>
    </div>
  )
}
