'use client'

import { useCallback, useEffect, useState } from 'react'
import { Lightbulb, RefreshCw, Shield } from 'lucide-react'
import { trustAPI } from '@/lib/api'
import { Card, CardHeader, EmptyState, Progress, ScoreRing, Skeleton } from '@/components/ui'
import { cn } from '@/lib/utils'
import type { TrustScore } from '@/lib/types'

interface TrustScoreCardProps {
  projectId: string
  showDetails?: boolean
}

/** Pillar values arrive either as a plain number or as { score, weight }. */
function normalisePillar(raw: unknown): { score: number; weight: number } {
  if (typeof raw === 'number') return { score: raw <= 1 ? raw * 100 : raw, weight: 0 }
  const v = raw as { score?: number; weight?: number } | null
  const score = Number(v?.score ?? 0)
  return { score: Number.isFinite(score) ? score : 0, weight: Number(v?.weight ?? 0) }
}

/** Same bands as ScoreRing, so the ring colour and the label never disagree. */
function gradeFor(score: number): { label: string; tone: string } {
  if (score >= 90) return { label: 'Excellent', tone: 'text-green-700' }
  if (score >= 80) return { label: 'Good', tone: 'text-green-600' }
  if (score >= 50) return { label: 'Fair', tone: 'text-amber-600' }
  if (score > 0) return { label: 'Needs attention', tone: 'text-red-600' }
  return { label: 'Not scored', tone: 'text-gray-400' }
}

export default function TrustScoreCard({ projectId, showDetails = false }: TrustScoreCardProps) {
  const [trustData, setTrustData] = useState<TrustScore | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)

  const fetchTrustScore = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true)
    try {
      setTrustData(await trustAPI.getScore(projectId))
    } catch {
      /* interceptor handles auth; leave the previous value on screen */
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [projectId])

  useEffect(() => {
    let cancelled = false
    trustAPI.getScore(projectId)          // `loading` starts true
      .then((score) => { if (!cancelled) setTrustData(score) })
      .catch(() => { /* interceptor handles auth */ })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [projectId])

  if (loading) {
    return (
      <Card>
        <Skeleton className="h-4 w-28 mb-5" />
        <div className="flex justify-center py-2">
          <Skeleton className="h-36 w-36 rounded-full" />
        </div>
      </Card>
    )
  }

  const score = Number(trustData?.overall_score ?? 0)
  const scored = Number.isFinite(score) && score > 0
  const grade = trustData?.grade || gradeFor(score).label
  const gradeTone = gradeFor(score).tone
  const pillars = Object.entries(trustData?.breakdown ?? {})
  const recommendations: string[] = trustData?.recommendations ?? []

  return (
    <Card>
      <CardHeader
        title="Continuous Trust Score"
        subtitle="Aggregated across five pillars"
        icon={Shield}
        action={
          <button
            onClick={() => fetchTrustScore(true)}
            title="Refresh"
            aria-label="Refresh trust score"
            className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
          >
            <RefreshCw size={15} className={cn(refreshing && 'animate-spin')} strokeWidth={2.2} />
          </button>
        }
      />

      {!scored ? (
        <EmptyState
          icon={Shield}
          title="No trust score yet"
          description="Run a data health check and train a model — the score is computed from both."
        />
      ) : (
        <>
          <div className="flex flex-col items-center py-1">
            <ScoreRing score={score} size={158} label="out of 100" />
            <p className={cn('mt-3 text-[13px] font-bold', gradeTone)}>{grade}</p>
          </div>

          {showDetails && pillars.length > 0 && (
            <div className="mt-6 pt-5 border-t border-gray-200 space-y-3.5">
              <h3 className="text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400">
                Score breakdown
              </h3>
              {pillars.map(([key, raw]) => {
                const { score: s, weight } = normalisePillar(raw)
                return (
                  <Progress
                    key={key}
                    label={
                      key.replace(/_/g, ' ').replace(/\b\w/g, (c: string) => c.toUpperCase()) +
                      (weight > 0 ? `  ·  ${(weight * 100).toFixed(0)}% weight` : '')
                    }
                    value={s}
                  />
                )
              })}
            </div>
          )}

          {recommendations.length > 0 && (
            <div className="mt-6 pt-5 border-t border-gray-200">
              <h3 className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.11em] text-gray-400 mb-3">
                <Lightbulb size={12} strokeWidth={2.4} />
                Recommendations
              </h3>
              <ul className="space-y-2">
                {recommendations.map((rec, i) => (
                  <li key={i} className="flex gap-2.5 text-[13px] text-gray-600 leading-relaxed">
                    <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-brand-400" />
                    <span className="text-pretty">{rec}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </Card>
  )
}
