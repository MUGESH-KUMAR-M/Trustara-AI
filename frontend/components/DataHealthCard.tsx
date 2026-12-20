'use client'

import {
  AlertTriangle, CheckCircle2, Columns3, Copy, Rows3,
  ScatterChart, TriangleAlert,
} from 'lucide-react'
import { Card, CardHeader, ScoreRing, Stat, Badge } from '@/components/ui'
import { cn } from '@/lib/utils'

interface DataHealthCardProps {
  healthReport: {
    overall_score: number
    schema: {
      total_rows: number
      total_columns: number
    }
    missing_values: {
      total_missing: number
      columns_with_missing: number
      missing_percentage: string
    }
    duplicates: {
      count: number
      percentage: string
    }
    outliers?: {
      columns_with_outliers: number
      details: Record<string, unknown>
    }
    distributions?: Record<string, {
      skewness: string
      kurtosis: string
      is_normal: boolean
      recommendation: string
    }>
    critical_issues?: string[]
  }
}

function verdict(score: number) {
  if (score >= 80) return { label: 'Ready to model', tone: 'success' as const, icon: CheckCircle2 }
  if (score >= 50) return { label: 'Usable with cleaning', tone: 'warning' as const, icon: AlertTriangle }
  return { label: 'Cleaning required', tone: 'error' as const, icon: TriangleAlert }
}

export default function DataHealthCard({ healthReport }: DataHealthCardProps) {
  const score = healthReport?.overall_score ?? 0
  const v = verdict(score)

  const rows = healthReport?.schema?.total_rows ?? 0
  const cols = healthReport?.schema?.total_columns ?? 0
  const missing = healthReport?.missing_values?.total_missing ?? 0
  const missingCols = healthReport?.missing_values?.columns_with_missing ?? 0
  const dupes = healthReport?.duplicates?.count ?? 0

  const distributions = Object.entries(healthReport?.distributions ?? {})
  const issues = healthReport?.critical_issues ?? []

  return (
    <div className="space-y-5">
      {/* ── Score + headline metrics ─────────────────────────── */}
      <div className="grid lg:grid-cols-3 gap-5">
        <Card className="lg:col-span-1 flex flex-col items-center justify-center py-8">
          <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-gray-400 mb-5">
            Data health score
          </p>
          <ScoreRing score={score} size={160} label="out of 100" />
          <span className={cn('badge mt-5', `badge-${v.tone}`)}>
            <v.icon size={12} strokeWidth={2.5} />
            {v.label}
          </span>
        </Card>

        <div className="lg:col-span-2 grid grid-cols-2 gap-4 stagger">
          <Stat
            label="Rows" value={rows.toLocaleString()} icon={Rows3} tone="brand"
            hint="Total records in the dataset"
          />
          <Stat
            label="Columns" value={cols} icon={Columns3} tone="brand"
            hint="Feature columns detected"
          />
          <Stat
            label="Missing values"
            value={missing.toLocaleString()}
            icon={ScatterChart}
            tone={missing > 0 ? 'warning' : 'success'}
            hint={`${healthReport?.missing_values?.missing_percentage ?? '0%'} of cells · ${missingCols} column${missingCols === 1 ? '' : 's'} affected`}
          />
          <Stat
            label="Duplicate rows"
            value={dupes.toLocaleString()}
            icon={Copy}
            tone={dupes > 0 ? 'warning' : 'success'}
            hint={`${healthReport?.duplicates?.percentage ?? '0%'} of all rows`}
          />
        </div>
      </div>

      {/* ── Critical issues ──────────────────────────────────── */}
      {issues.length > 0 && (
        <Card className="border-red-200 bg-red-50/40">
          <CardHeader
            title={`${issues.length} critical issue${issues.length === 1 ? '' : 's'}`}
            subtitle="These will materially affect model quality if left unaddressed"
            icon={TriangleAlert}
          />
          <ul className="grid md:grid-cols-2 gap-2.5">
            {issues.map((issue, i) => (
              <li
                key={i}
                className="flex gap-2.5 items-start p-3 rounded-lg bg-white border border-red-200"
              >
                <span className="shrink-0 w-5 h-5 rounded-md bg-red-100 text-red-700 text-[10px] font-bold flex items-center justify-center tabular">
                  {i + 1}
                </span>
                <span className="text-[13px] text-gray-700 leading-snug text-pretty">{issue}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {/* ── Distribution analysis ────────────────────────────── */}
      {distributions.length > 0 && (
        <Card>
          <CardHeader
            title="Distribution analysis"
            subtitle={`${distributions.length} numeric column${distributions.length === 1 ? '' : 's'} profiled for skew and normality`}
            icon={ScatterChart}
          />
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {distributions.map(([col, data]) => (
              <div
                key={col}
                className="p-4 rounded-xl border border-gray-200 bg-gray-100/40 hover:border-gray-300 transition-colors"
              >
                <p className="text-[12px] font-bold text-gray-700 truncate mb-2.5" title={col}>
                  {col}
                </p>
                <div className="flex items-end justify-between gap-2 mb-3">
                  <span>
                    <span className="block text-[10px] font-bold uppercase tracking-[0.1em] text-gray-400">
                      Skewness
                    </span>
                    <span className="block text-xl font-extrabold text-gray-900 tabular mt-0.5">
                      {data.skewness}
                    </span>
                  </span>
                  <Badge tone={data.is_normal ? 'success' : 'warning'}>
                    {data.is_normal ? 'Normal' : 'Skewed'}
                  </Badge>
                </div>
                <p className="text-[11.5px] text-gray-500 leading-snug border-t border-gray-200 pt-2.5 text-pretty">
                  {data.recommendation}
                </p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
