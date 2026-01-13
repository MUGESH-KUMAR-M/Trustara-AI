'use client'

import { useEffect, useState } from 'react'
import { Shield, TrendingUp, TrendingDown, Minus } from 'lucide-react'
import { trustAPI } from '@/lib/api'

interface TrustScoreCardProps {
  projectId: string
  showDetails?: boolean
}

export default function TrustScoreCard({ projectId, showDetails = false }: TrustScoreCardProps) {
  const [trustData, setTrustData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchTrustScore()
  }, [projectId])

  const fetchTrustScore = async () => {
    try {
      const data = await trustAPI.getScore(projectId)
      setTrustData(data)
    } catch (error) {
      console.error('Error fetching trust score:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="card-custom p-6 animate-pulse">
        <div className="h-8 bg-gray-200 rounded w-1/3 mb-4"></div>
        <div className="h-24 bg-gray-200 rounded"></div>
      </div>
    )
  }

  if (!trustData) {
    return (
      <div className="card-custom p-6">
        <div className="text-center text-gray-500">
          No trust data available yet
        </div>
      </div>
    )
  }

  const score = trustData?.overall_score
  const grade = trustData?.grade

  const getScoreColor = (score: number) => {
    if (score >= 80) return 'text-green-600'
    if (score >= 60) return 'text-yellow-600'
    if (score >= 40) return 'text-orange-600'
    return 'text-red-600'
  }

  const getScoreBgColor = (score: number) => {
    if (score >= 80) return 'bg-green-50 border-green-200'
    if (score >= 60) return 'bg-yellow-50 border-yellow-200'
    if (score >= 40) return 'bg-orange-50 border-orange-200'
    return 'bg-red-50 border-red-200'
  }

  return (
    <div className="card-custom p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <Shield className="w-8 h-8 text-black" />
          <h2 className="text-2xl font-bold">Trust Score</h2>
        </div>
        <button
          onClick={fetchTrustScore}
          className="text-sm text-gray-600 hover:text-black"
        >
          Refresh
        </button>
      </div>

      {/* Score Display */}
      <div className={`p-6 rounded-lg border-2 ${getScoreBgColor(score)} mb-6`}>
        <div className="text-center">
          <div className={`text-6xl font-bold ${getScoreColor(score)}`}>
            {score?.toFixed(1) ?? 'N/A'}
          </div>
          <div className="text-2xl font-semibold text-gray-700 mt-2">
            {grade}
          </div>
          <div className="text-sm text-gray-600 mt-1">
            Overall Trust Score
          </div>
        </div>
      </div>

      {/* Breakdown */}
      {showDetails && trustData.breakdown && (
        <div className="space-y-3">
          <h3 className="font-semibold text-lg mb-4">Score Breakdown</h3>

          {Object.entries(trustData.breakdown).map(([key, value]: [string, any]) => (
            <div key={key} className="space-y-1">
              <div className="flex justify-between text-sm">
                <span className="font-medium capitalize">
                  {key.replace(/_/g, ' ')}
                </span>
                <span className="text-gray-600">
                  {value?.score?.toFixed(1) ?? 'N/A'} ({(value?.weight * 100)?.toFixed(0) ?? '0'}%)
                </span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className={`h-2 rounded-full ${value.score >= 80 ? 'bg-green-500' :
                    value.score >= 60 ? 'bg-yellow-500' :
                      value.score >= 40 ? 'bg-orange-500' :
                        'bg-red-500'
                    }`}
                  style={{ width: `${value.score}%` }}
                ></div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Recommendations */}
      {trustData.recommendations && trustData.recommendations.length > 0 && (
        <div className="mt-6 pt-6 border-t border-gray-200">
          <h3 className="font-semibold text-lg mb-3">Recommendations</h3>
          <div className="space-y-2">
            {trustData.recommendations.map((rec: string, i: number) => (
              <div key={i} className="text-sm text-gray-700 flex items-start gap-2">
                <span className="text-gray-400">•</span>
                <span>{rec}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}