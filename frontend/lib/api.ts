import axios, { AxiosError } from 'axios'
import { auth } from './auth'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 300000,
})

// Request interceptor for API calls
api.interceptors.request.use(
  (config) => {
    const token = auth.getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }

    // Attach active project ID if available
    if (typeof window !== 'undefined') {
      const activeProjectId = localStorage.getItem('active_project_id')
      if (activeProjectId) {
        config.headers['X-Project-Id'] = activeProjectId
      }
    }

    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor for API calls
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      // Auto logout on 401
      auth.removeToken()
      if (typeof window !== 'undefined' && !window.location.pathname.includes('/login')) {
        window.location.href = '/login'
      }
    }
    console.error('API Error:', error.response?.data || error.message)
    throw error
  }
)

// Auth endpoints
export const authAPI = {
  login: async (formData: FormData) => {
    // Convert FormData to URLSearchParams for x-www-form-urlencoded
    const params = new URLSearchParams()
    formData.forEach((value, key) => {
      params.append(key, value as string)
    })

    const response = await api.post('/api/auth/login', params, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    })
    return response.data
  },

  register: async (userData: any) => {
    const response = await api.post('/api/auth/register', userData)
    return response.data
  },

  getCurrentUser: async () => {
    const response = await api.get('/api/auth/me')
    return response.data
  }
}

// Project endpoints
export const projectAPI = {
  list: async () => {
    const response = await api.get('/api/projects/')
    return response.data
  },
  create: async (name: string, description?: string) => {
    const response = await api.post('/api/projects/', null, {
      params: { name, description }
    })
    return response.data
  }
}

// Data endpoints
export const dataAPI = {
  uploadFile: async (file: File, projectId?: string) => {
    const formData = new FormData()
    formData.append('file', file)
    if (projectId) {
      formData.append('project_id', projectId)
    }

    const response = await api.post('/api/data/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  checkHealth: async (fileId: string, force: boolean = false) => {
    const response = await api.get(`/api/data/health/${fileId}`, { params: force ? { force: true } : {} })
    return response.data
  },

  loadBenchmark: async (datasetName: string, projectId?: string) => {
    const response = await api.post(`/api/data/load-benchmark/${datasetName}`, null, {
      params: projectId ? { project_id: projectId } : {}
    })
    return response.data
  },

  cleanData: async (fileId: string, aggressive: boolean = false) => {
    const response = await api.post(`/api/data/clean/${fileId}`, null, {
      params: { aggressive },
    })
    return response.data
  },

  getColumns: async (fileId: string) => {
    const response = await api.get(`/api/data/columns/${fileId}`)
    return response.data
  },

  listDatasets: async (projectId: string) => {
    const response = await api.get(`/api/data/datasets/${projectId}`)
    return response.data.datasets
  },

  getSummary: async (fileId: string) => {
    const response = await api.get(`/api/data/summary/${fileId}`)
    return response.data
  },

  getScatterMatrix: async (fileId: string) => {
    const response = await api.get(`/api/data/visualization/scatter/${fileId}`)
    return response.data
  },

  getCorrelationHeatmap: async (fileId: string) => {
    const response = await api.get(`/api/data/visualization/correlation/${fileId}`)
    return response.data
  },

  checkDrift: async (fileId: string, baselineId: string) => {
    const response = await api.get(`/api/data/drift/${fileId}/${baselineId}`)
    return response.data
  },

  downloadReport: async (fileId: string, format: string = 'markdown') => {
    const response = await api.get(`/api/data/report/${fileId}`, {
      params: { format },
      responseType: 'blob'
    })
    return response.data
  },

  validateSchema: async (fileId: string, schemaId: string) => {
    const response = await api.post(`/api/data/validate/${fileId}/${schemaId}`)
    return response.data
  },

  downloadDataset: async (fileId: string, fmt: 'csv' | 'xlsx' = 'csv') => {
    const response = await api.get(`/api/data/download/${fileId}`, {
      params: { fmt },
      responseType: 'blob',
    })
    return response.data
  },
}

// EDA endpoints
export const edaAPI = {
  analyze: async (fileId: string) => {
    const response = await api.get(`/api/eda/analyze/${fileId}`)
    return response.data
  },

  askQuestion: async (fileId: string, question: string) => {
    const response = await api.post(`/api/eda/question/${fileId}`, null, {
      params: { question },
    })
    return response.data
  },

  getVisualizations: async (fileId: string) => {
    const response = await api.get(`/api/eda/visualizations/${fileId}`)
    return response.data
  },

  getPatterns: async (fileId: string) => {
    const response = await api.get(`/api/eda/patterns/${fileId}`)
    return response.data
  },
}

// Model endpoints
export const modelAPI = {
  train: async (request: {
    file_id: string
    target_column: string
    feature_columns?: string[]
    test_size?: number
    model_preference?: string
    enable_temporal?: boolean
  }) => {
    const response = await api.post('/api/models/train', request)
    return response.data
  },

  predict: async (modelId: string, features: Record<string, any>) => {
    const response = await api.post('/api/models/predict', {
      model_id: modelId,
      features,
    })
    return response.data
  },

  listModels: async () => {
    const response = await api.get('/api/models/models')
    return response.data.models
  },

  getModelInfo: async (modelId: string) => {
    const response = await api.get(`/api/models/model/${modelId}`)
    return response.data
  },
}

// Trust endpoints
export const trustAPI = {
  calculate: async (request: {
    project_id: string
    file_id?: string
    model_id?: string
    user_feedback?: Array<{ [key: string]: any }>
  }) => {
    const response = await api.post('/api/trust/calculate', request)
    return response.data
  },

  getScore: async (projectId: string) => {
    const response = await api.get(`/api/trust/score/${projectId}`)
    return response.data
  },

  getTrend: async (projectId: string, days: number = 7) => {
    const response = await api.get(`/api/trust/trend/${projectId}`, {
      params: { days }
    })
    return response.data
  },

  getAlerts: async (projectId: string, unread_only: boolean = false) => {
    const response = await api.get(`/api/trust/alerts/${projectId}`, {
      params: { unread_only }
    })
    return response.data
  },

  markAlertRead: async (projectId: string, alertId: string) => {
    const response = await api.post(`/api/trust/alerts/${projectId}/${alertId}/read`)
    return response.data
  },

  getDashboard: async (projectId: string) => {
    const response = await api.get(`/api/trust/visualization/dashboard/${projectId}`)
    return response.data
  },

  submitFeedback: async (projectId: string, feedback: {
    prediction_id: string
    rating: number
    comment?: string
  }) => {
    const response = await api.post(`/api/trust/feedback/${projectId}`, feedback)
    return response.data
  }
}

// Fairness endpoints
export const fairnessAPI = {
  analyzeFeatures: async (request: {
    file_id: string
    target_column: string
    sensitive_attribute: string
    features_to_analyze?: string[]
  }) => {
    const response = await api.post('/api/fairness/analyze-features', request)
    return response.data
  },

  detectBias: async (fileId: string, targetColumn: string) => {
    const response = await api.post('/api/fairness/detect-bias', null, {
      params: { file_id: fileId, target_column: targetColumn }
    })
    return response.data
  },

  selectFairFeatures: async (request: {
    file_id: string
    target_column: string
    sensitive_attribute: string
    max_bias_threshold?: number
    min_utility_threshold?: number
  }) => {
    const response = await api.post('/api/fairness/select-fair-features', request)
    return response.data
  },

  checkCounterfactual: async (request: {
    model_id: string
    file_id: string
    sensitive_attribute: string
    sample_size?: number
  }) => {
    const response = await api.post('/api/fairness/counterfactual-fairness', request)
    return response.data
  },

  getReport: async (fileId: string, target: string, sensitive: string) => {
    const response = await api.get(`/api/fairness/fairness-report/${fileId}`, {
      params: { target, sensitive_attr: sensitive }
    })
    return response.data
  }
}

// Temporal endpoints
export const temporalAPI = {
  trackEpoch: async (modelId: string, epoch: number, fileId: string, sampleSize: number = 100) => {
    const response = await api.post(`/api/temporal/track/${modelId}/${epoch}`, {
      model_id: modelId,
      file_id: fileId,
      sample_size: sampleSize,
    })
    return response.data
  },

  getEvolution: async (modelId: string) => {
    const response = await api.get(`/api/temporal/evolution/${modelId}`)
    return response.data
  },

  getCriticalMoments: async (modelId: string) => {
    const response = await api.get(`/api/temporal/critical-moments/${modelId}`)
    return response.data
  },

  getConsistency: async (modelId: string) => {
    const response = await api.get(`/api/temporal/consistency/${modelId}`)
    return response.data
  }
}

// Audit endpoints
export const auditAPI = {
  getReport: async (projectId: string) => {
    const response = await api.get(`/api/audit/report/${projectId}`)
    return response.data
  },

  getTimeline: async (projectId: string) => {
    const response = await api.get(`/api/audit/timeline/${projectId}`)
    return response.data
  },

  getCompliance: async (projectId: string) => {
    const response = await api.get(`/api/audit/compliance/${projectId}`)
    return response.data
  },

  getDataLineage: async (projectId: string, dataHash: string) => {
    const response = await api.get(`/api/audit/lineage/data/${projectId}/${dataHash}`)
    return response.data
  },

  getModelLineage: async (projectId: string, modelHash: string) => {
    const response = await api.get(`/api/audit/lineage/model/${projectId}/${modelHash}`)
    return response.data
  },
}

// Visualization endpoints
export const visualizationAPI = {
  getArchitectureDiagram: async (format: 'png' | 'base64' | 'html' = 'base64') => {
    if (format === 'png') {
      const response = await api.get('/api/visualizations/architecture-diagram', {
        params: { format },
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get('/api/visualizations/architecture-diagram', {
        params: { format }
      })
      return response.data
    }
  },

  getTrustBreakdown: async (fileId: string, format: 'png' | 'base64' | 'json' = 'base64') => {
    if (format === 'png') {
      const response = await api.get(`/api/visualizations/trust-breakdown/${fileId}`, {
        params: { format },
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/trust-breakdown/${fileId}`, {
        params: { format }
      })
      return response.data
    }
  },

  getFeatureImportance: async (fileId: string, targetColumn?: string, format: 'png' | 'base64' | 'json' = 'base64') => {
    const params: any = { format }
    if (targetColumn) params.target_column = targetColumn

    if (format === 'png') {
      const response = await api.get(`/api/visualizations/feature-importance/${fileId}`, {
        params,
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/feature-importance/${fileId}`, {
        params
      })
      return response.data
    }
  },

  getMLPipeline: async (fileId: string, format: 'png' | 'base64' | 'json' = 'base64') => {
    if (format === 'png') {
      const response = await api.get(`/api/visualizations/ml-pipeline/${fileId}`, {
        params: { format },
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/ml-pipeline/${fileId}`, {
        params: { format }
      })
      return response.data
    }
  },

  getTemporalShap: async (modelId: string, epochs: number = 10, format: 'png' | 'base64' | 'json' = 'base64') => {
    if (format === 'png') {
      const response = await api.get(`/api/visualizations/temporal-shap/${modelId}`, {
        params: { format, epochs },
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/temporal-shap/${modelId}`, {
        params: { format, epochs }
      })
      return response.data
    }
  },

  getFairnessAnalysis: async (fileId: string, targetColumn: string, sensitiveAttribute: string, format: 'png' | 'base64' | 'json' = 'base64') => {
    const params = { format, target_column: targetColumn, sensitive_attribute: sensitiveAttribute }

    if (format === 'png') {
      const response = await api.get(`/api/visualizations/fairness-analysis/${fileId}`, {
        params,
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/fairness-analysis/${fileId}`, {
        params
      })
      return response.data
    }
  },

  getTrustRadar: async (projectId: string, format: 'png' | 'base64' | 'json' = 'base64') => {
    if (format === 'png') {
      const response = await api.get(`/api/visualizations/trust-radar/${projectId}`, {
        params: { format },
        responseType: 'blob'
      })
      return response.data
    } else {
      const response = await api.get(`/api/visualizations/trust-radar/${projectId}`, {
        params: { format }
      })
      return response.data
    }
  }
}

export default api