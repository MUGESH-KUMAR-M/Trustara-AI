'use client'

import { useState, useEffect } from 'react'
import { visualizationAPI } from '@/lib/api'
import DynamicVisualization from '@/components/DynamicVisualization'
import DatasetSelector from '@/components/DatasetSelector'
import {
  BarChart3,
  Cpu,
  TrendingUp,
  Shield,
  Radar,
  GitBranch,
  Clock,
  Target,
  Zap,
  Eye
} from 'lucide-react'

export default function VisualizationShowcase() {
  const [fileId, setFileId] = useState<string>('')
  const [modelId, setModelId] = useState<string>('sample_model_123')
  const [projectId, setProjectId] = useState<string>('')
  const [targetColumn, setTargetColumn] = useState<string>('income')
  const [sensitiveAttribute, setSensitiveAttribute] = useState<string>('sex')

  useEffect(() => {
    // Get project ID from localStorage
    const activeProjectId = localStorage.getItem('active_project_id') || 'default_1'
    setProjectId(activeProjectId)

    // Get current file ID from localStorage
    const currentFileId = localStorage.getItem('currentFileId')
    if (currentFileId) {
      setFileId(currentFileId)
    }
  }, [])

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-black text-black italic flex items-center gap-3">
          <Eye className="w-9 h-9 text-blue-500" />
          Dynamic Visualization Engine
        </h1>
        <p className="text-gray-500 mt-1">Backend-generated charts and analysis instead of static notebook images</p>
      </div>

      {/* Dataset Selection */}
      <div className="card-custom p-5">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Target className="w-5 h-5 text-green-500" />
          Data Selection
        </h2>
        <div className="grid md:grid-cols-2 gap-6">
          <div>
            <label className="block text-sm font-bold mb-2">Select Dataset</label>
            <DatasetSelector onSelect={setFileId} currentFileId={fileId} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold mb-2">Target Column</label>
              <input
                type="text"
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                className="input-custom w-full"
                placeholder="e.g., income"
              />
            </div>
            <div>
              <label className="block text-sm font-bold mb-2">Sensitive Attribute</label>
              <input
                type="text"
                value={sensitiveAttribute}
                onChange={(e) => setSensitiveAttribute(e.target.value)}
                className="input-custom w-full"
                placeholder="e.g., sex"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Architecture Diagram */}
      <div className="card-custom p-6">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Cpu className="w-5 h-5 text-purple-500" />
          Platform Architecture
        </h2>
        <p className="text-gray-600 mb-4">
          Dynamically generated Trustara platform architecture diagram
        </p>
        <DynamicVisualization
          type="architecture"
          width={800}
          height={500}
          title="Trustara AI Platform Architecture"
        />
      </div>

      {/* Data Analysis Visualizations */}
      {fileId && (
        <div className="grid lg:grid-cols-2 gap-6">
          {/* Trust Breakdown */}
          <div className="card-custom p-6">
            <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
              <Shield className="w-5 h-5 text-green-500" />
              Trust Breakdown Analysis
            </h2>
            <p className="text-gray-600 mb-4">
              Trust metrics calculated from actual data quality analysis
            </p>
            <DynamicVisualization
              type="trust-breakdown"
              fileId={fileId}
              width={400}
              height={300}
            />
          </div>

          {/* Feature Importance */}
          <div className="card-custom p-6">
            <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-blue-500" />
              Feature Importance
            </h2>
            <p className="text-gray-600 mb-4">
              Dynamic feature analysis based on correlation or variance
            </p>
            <DynamicVisualization
              type="feature-importance"
              fileId={fileId}
              targetColumn={targetColumn}
              width={400}
              height={400}
            />
          </div>

          {/* ML Pipeline */}
          <div className="card-custom p-6">
            <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
              <GitBranch className="w-5 h-5 text-orange-500" />
              ML Pipeline Design
            </h2>
            <p className="text-gray-600 mb-4">
              Recommended pipeline based on data characteristics
            </p>
            <DynamicVisualization
              type="ml-pipeline"
              fileId={fileId}
              width={600}
              height={300}
            />
          </div>

          {/* Fairness Analysis */}
          <div className="card-custom p-6">
            <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-red-500" />
              Fairness Analysis
            </h2>
            <p className="text-gray-600 mb-4">
              Bias detection across demographic groups
            </p>
            <DynamicVisualization
              type="fairness-analysis"
              fileId={fileId}
              targetColumn={targetColumn}
              sensitiveAttribute={sensitiveAttribute}
              width={400}
              height={400}
            />
          </div>
        </div>
      )}

      {/* Advanced Visualizations */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Temporal SHAP */}
        <div className="card-custom p-6">
          <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
            <Clock className="w-5 h-5 text-indigo-500" />
            Temporal SHAP Evolution
          </h2>
          <p className="text-gray-600 mb-4">
            Feature importance evolution during model training
          </p>
          <DynamicVisualization
            type="temporal-shap"
            modelId={modelId}
            epochs={10}
            width={500}
            height={400}
          />
        </div>

        {/* Trust Radar */}
        <div className="card-custom p-6">
          <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
            <Radar className="w-5 h-5 text-teal-500" />
            Trust Radar Chart
          </h2>
          <p className="text-gray-600 mb-4">
            Multi-dimensional trust assessment for project
          </p>
          <DynamicVisualization
            type="trust-radar"
            projectId={projectId}
            width={400}
            height={400}
          />
        </div>
      </div>

      {/* API Usage Guide */}
      <div className="card-custom p-6">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Zap className="w-5 h-5 text-yellow-500" />
          API Usage
        </h2>
        <div className="bg-gray-50 rounded-lg p-4">
          <h3 className="font-bold mb-2">Frontend Implementation:</h3>
          <pre className="text-sm text-gray-700 overflow-x-auto">
{`import { visualizationAPI } from '@/lib/api'
import DynamicVisualization from '@/components/DynamicVisualization'

// Use the component
<DynamicVisualization
  type="feature-importance"
  fileId="your-file-id"
  targetColumn="income"
  width={800}
  height={600}
/>

// Or call API directly
const response = await visualizationAPI.getFeatureImportance(
  'file-id',
  'target-column',
  'base64'
)`}
          </pre>
        </div>

        <div className="bg-blue-50 rounded-lg p-4 mt-4">
          <h3 className="font-bold mb-2">Available Endpoints:</h3>
          <ul className="text-sm text-blue-800 space-y-1">
            <li>• <code>GET /api/visualizations/architecture-diagram</code></li>
            <li>• <code>GET /api/visualizations/trust-breakdown/{`{file_id}`}</code></li>
            <li>• <code>GET /api/visualizations/feature-importance/{`{file_id}`}</code></li>
            <li>• <code>GET /api/visualizations/ml-pipeline/{`{file_id}`}</code></li>
            <li>• <code>GET /api/visualizations/temporal-shap/{`{model_id}`}</code></li>
            <li>• <code>GET /api/visualizations/fairness-analysis/{`{file_id}`}</code></li>
            <li>• <code>GET /api/visualizations/trust-radar/{`{project_id}`}</code></li>
          </ul>
        </div>

        <div className="bg-green-50 rounded-lg p-4 mt-4">
          <h3 className="font-bold mb-2">Benefits:</h3>
          <ul className="text-sm text-green-800 space-y-1">
            <li>✅ <strong>Dynamic:</strong> Generated from real data analysis</li>
            <li>✅ <strong>Interactive:</strong> Refresh and download capabilities</li>
            <li>✅ <strong>Scalable:</strong> No static image storage needed</li>
            <li>✅ <strong>Accurate:</strong> Always reflects current data state</li>
            <li>✅ <strong>Customizable:</strong> Parameters for different use cases</li>
          </ul>
        </div>
      </div>
    </div>
  )
}