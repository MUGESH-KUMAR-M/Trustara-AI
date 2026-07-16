'use client'

import { useState, useEffect } from 'react'
import { visualizationAPI } from '@/lib/api'
import { Loader2, RefreshCw, Download, AlertCircle } from 'lucide-react'

interface DynamicVisualizationProps {
  type: 'architecture' | 'trust-breakdown' | 'feature-importance' | 'ml-pipeline' | 'temporal-shap' | 'fairness-analysis' | 'trust-radar'
  fileId?: string
  modelId?: string
  projectId?: string
  targetColumn?: string
  sensitiveAttribute?: string
  epochs?: number
  width?: number
  height?: number
  className?: string
  title?: string
}

export default function DynamicVisualization({
  type,
  fileId,
  modelId,
  projectId,
  targetColumn,
  sensitiveAttribute,
  epochs = 10,
  width = 800,
  height = 600,
  className = '',
  title
}: DynamicVisualizationProps) {
  const [imageData, setImageData] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const generateVisualization = async () => {
    setLoading(true)
    setError(null)

    try {
      let response: any

      switch (type) {
        case 'architecture':
          response = await visualizationAPI.getArchitectureDiagram('base64')
          break

        case 'trust-breakdown':
          if (!fileId) throw new Error('fileId required for trust breakdown')
          response = await visualizationAPI.getTrustBreakdown(fileId, 'base64')
          break

        case 'feature-importance':
          if (!fileId) throw new Error('fileId required for feature importance')
          response = await visualizationAPI.getFeatureImportance(fileId, targetColumn, 'base64')
          break

        case 'ml-pipeline':
          if (!fileId) throw new Error('fileId required for ML pipeline')
          response = await visualizationAPI.getMLPipeline(fileId, 'base64')
          break

        case 'temporal-shap':
          if (!modelId) throw new Error('modelId required for temporal SHAP')
          response = await visualizationAPI.getTemporalShap(modelId, epochs, 'base64')
          break

        case 'fairness-analysis':
          if (!fileId || !targetColumn || !sensitiveAttribute) {
            throw new Error('fileId, targetColumn, and sensitiveAttribute required for fairness analysis')
          }
          response = await visualizationAPI.getFairnessAnalysis(fileId, targetColumn, sensitiveAttribute, 'base64')
          break

        case 'trust-radar':
          if (!projectId) throw new Error('projectId required for trust radar')
          response = await visualizationAPI.getTrustRadar(projectId, 'base64')
          break

        default:
          throw new Error(`Unknown visualization type: ${type}`)
      }

      if (response?.image) {
        setImageData(response.image)
      } else {
        throw new Error('No image data received')
      }

    } catch (err: any) {
      console.error('Visualization generation error:', err)
      setError(err.message || 'Failed to generate visualization')
    } finally {
      setLoading(false)
    }
  }

  const downloadImage = async () => {
    if (!imageData) return

    try {
      // Convert base64 to blob
      const base64Data = imageData.split(',')[1]
      const binaryString = atob(base64Data)
      const bytes = new Uint8Array(binaryString.length)
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i)
      }
      const blob = new Blob([bytes], { type: 'image/png' })

      // Create download link
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${type}-visualization-${Date.now()}.png`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Download failed:', err)
    }
  }

  useEffect(() => {
    generateVisualization()
  }, [type, fileId, modelId, projectId, targetColumn, sensitiveAttribute, epochs])

  return (
    <div className={`relative ${className}`}>
      {title && (
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-bold text-gray-900">{title}</h3>
          <div className="flex items-center gap-2">
            <button
              onClick={generateVisualization}
              disabled={loading}
              className="flex items-center gap-2 px-3 py-1 text-sm font-medium text-gray-600 hover:text-gray-900 transition-colors"
              title="Refresh visualization"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            {imageData && (
              <button
                onClick={downloadImage}
                className="flex items-center gap-2 px-3 py-1 text-sm font-medium text-gray-600 hover:text-gray-900 transition-colors"
                title="Download image"
              >
                <Download className="w-4 h-4" />
                Download
              </button>
            )}
          </div>
        </div>
      )}

      <div
        className="bg-white border border-gray-200 rounded-lg overflow-hidden"
        style={{ width, height }}
      >
        {loading && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <Loader2 className="w-8 h-8 animate-spin text-blue-500 mx-auto mb-2" />
              <p className="text-sm text-gray-500">Generating visualization...</p>
            </div>
          </div>
        )}

        {error && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center text-red-600">
              <AlertCircle className="w-8 h-8 mx-auto mb-2" />
              <p className="text-sm">{error}</p>
              <button
                onClick={generateVisualization}
                className="mt-2 text-xs text-blue-600 hover:text-blue-800"
              >
                Try Again
              </button>
            </div>
          </div>
        )}

        {imageData && !loading && !error && (
          <img
            src={imageData}
            alt={`${type} visualization`}
            className="w-full h-full object-contain"
            style={{ maxWidth: width, maxHeight: height }}
          />
        )}
      </div>
    </div>
  )
}