import axios, { AxiosError } from 'axios'
import { session } from './session'
import type {
  AuditReport, BiasResult, CleanResult, ColumnsResponse, ComplianceChecks, ConsistencyResult,
  CounterfactualResult, CriticalMoment, DatasetSummary, DriftResult, EdaAnalysis, EdaPattern,
  EdaVisualizations, EvolutionSummary, FairFeatureSelection, FairnessReport, FeatureAnalysisResult,
  HealthReport, LineageResult, ModelSummary, PredictionResult, Project, RegisterRequest,
  Scalar, SchemaValidationResult, TimelineEvent, TrackResult, TrainResult, TrustAlert, TrustScore,
  TrustTrend, UploadResult, Me, Org, Membership, Role, InvitableRole, ApiKey,
  V1Dataset, V1Job, V1Profile, V1Project,
} from './types'

/**
 * Where the browser reaches the API.
 *
 * NEXT_PUBLIC_API_URL always wins — Docker and Kubernetes both set it at
 * build time. Only when it is unset do we derive the host, so that opening
 * the dev server at the machine's LAN address (or from a phone on the same
 * network) talks to that machine's backend instead of the viewing device's
 * own localhost, which is nothing.
 */
function resolveApiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL
  if (configured) return configured.replace(/\/$/, '')

  if (typeof window !== 'undefined') {
    const { protocol, hostname } = window.location
    return `${protocol}//${hostname}:8000`
  }

  return 'http://localhost:8000'
}

const API_BASE_URL = resolveApiBase()

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 300000,
  // The session is an HttpOnly cookie set by the API (M2-11)
  withCredentials: true,
})

const MUTATING = new Set(['post', 'put', 'patch', 'delete'])

// Request interceptor for API calls
api.interceptors.request.use(
  (config) => {
    const csrf = session.getCsrf()
    if (csrf && MUTATING.has((config.method ?? 'get').toLowerCase())) {
      config.headers['X-CSRF-Token'] = csrf
    }
    const org = session.getOrg()
    if (org) {
      config.headers['Trustara-Org'] = org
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

/**
 * Pull a readable message out of an axios error.
 *
 * `error.response.data` is often `{}` — and an empty object is truthy, so
 * the old `data || message` fallback printed a bare "{}" and never reached
 * the real message.
 */
function describeError(error: AxiosError): string {
  const status = error.response?.status
  const method = error.config?.method?.toUpperCase() ?? 'REQUEST'
  const url = error.config?.url ?? 'unknown'

  const data = error.response?.data as { detail?: unknown; error?: unknown } | undefined
  const detail =
    (typeof data?.detail === 'string' && data.detail) ||
    (typeof data?.error === 'string' && data.error) ||
    (data && Object.keys(data).length > 0 && JSON.stringify(data)) ||
    error.message ||
    'no further detail'

  return status
    ? `${method} ${url} → ${status}: ${detail}`
    : `${method} ${url} → no response (${detail})`
}

// Response interceptor for API calls
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status

    if (status === 401) {
      session.clear()
      const path = typeof window !== 'undefined' ? window.location.pathname : ''
      const isPublic = ['/login', '/register', '/verify-email', '/reset-password'].some((p) => path.startsWith(p))
      if (typeof window !== 'undefined' && !isPublic) {
        const next = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.href = `/login?next=${next}`
      }
    }

    // Only surface genuinely unexpected failures. Every call site catches its
    // own errors and shows a message, so logging handled 4xx responses (a 404
    // for a dataset with no history, say) just produced red console noise for
    // something the UI had already dealt with.
    const handledByCaller = status !== undefined && status >= 400 && status < 500
    if (handledByCaller) {
      // Visible under verbose logging, but not as a red error
      console.debug('[api]', describeError(error))
    } else {
      console.error('[api]', describeError(error))
    }

    return Promise.reject(error)
  }
)

// ── /v1 identity (sessions, orgs, API keys) ─────────────────────────
export const v1Auth = {
  login: async (email: string, password: string, totpCode?: string) => {
    const response = await api.post<Me>('/v1/auth/login', { email, password, ...(totpCode ? { totp_code: totpCode } : {}) })
    session.setCsrf(response.data.csrf_token ?? null)
    return response.data
  },
  register: async (body: RegisterRequest) => {
    await api.post('/v1/auth/register', body)
  },
  verifyEmail: async (token: string) => {
    await api.post('/v1/auth/verify-email', { token })
  },
  requestPasswordReset: async (email: string) => {
    await api.post('/v1/auth/password-reset/request', { email })
  },
  confirmPasswordReset: async (token: string, newPassword: string) => {
    await api.post('/v1/auth/password-reset/confirm', { token, new_password: newPassword })
  },
  logout: async () => {
    try {
      await api.post('/v1/auth/logout')
    } finally {
      session.clear()
    }
  },
  /** Current user; also refreshes the in-memory CSRF token. */
  me: async () => {
    const response = await api.get<Me>('/v1/me')
    session.setCsrf(response.data.csrf_token ?? null)
    return response.data
  },
  totpBegin: async () => (await api.post<{ otpauth_uri: string; secret: string }>('/v1/auth/totp')).data,
  totpConfirm: async (code: string) =>
    (await api.post<{ recovery_codes: string[] }>('/v1/auth/totp/confirm', { code })).data,
}

export const orgAPI = {
  list: async () => (await api.get<{ data: Org[] }>('/v1/orgs')).data.data,
  create: async (name: string, region: 'in' | 'eu' | 'us' = 'in') =>
    (await api.post<Org>('/v1/orgs', { name, region })).data,
  update: async (orgId: string, body: Partial<Pick<Org, 'name' | 'default_locale' | 'llm_mode' | 'retention_days'>>) =>
    (await api.patch<Org>(`/v1/orgs/${orgId}`, body)).data,
  members: async (orgId: string) =>
    (await api.get<{ data: Membership[]; next_cursor: string | null }>(`/v1/orgs/${orgId}/members`, { params: { limit: 100 } })).data.data,
  invite: async (orgId: string, email: string, role: InvitableRole) =>
    (await api.post<{ id: string; email: string; role: Role; expires_at: string }>(`/v1/orgs/${orgId}/invitations`, { email, role })).data,
  changeRole: async (orgId: string, userId: string, role: Role) =>
    (await api.patch<Membership>(`/v1/orgs/${orgId}/members/${userId}`, { role })).data,
  removeMember: async (orgId: string, userId: string) => {
    await api.delete(`/v1/orgs/${orgId}/members/${userId}`)
  },
  acceptInvitation: async (token: string) =>
    (await api.post<Membership>(`/v1/invitations/${encodeURIComponent(token)}:accept`)).data,
}

export const apiKeyAPI = {
  list: async () => (await api.get<ApiKey[]>('/v1/api-keys')).data,
  create: async (name: string, scopes: string[]) =>
    (await api.post<ApiKey & { secret: string }>('/v1/api-keys', { name, scopes })).data,
  revoke: async (keyId: string) => {
    await api.delete(`/v1/api-keys/${keyId}`)
  },
}

// Project endpoints
export const projectAPI = {
  list: async () => {
    const response = await api.get<Project[]>('/api/projects/')
    return response.data
  },
  create: async (name: string, description?: string) => {
    const response = await api.post<Project>('/api/projects/', null, {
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

    const response = await api.post<UploadResult>('/api/data/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  checkHealth: async (fileId: string, force: boolean = false) => {
    const response = await api.get<HealthReport>(`/api/data/health/${fileId}`, { params: force ? { force: true } : {} })
    return response.data
  },

  loadBenchmark: async (datasetName: string, projectId?: string) => {
    const response = await api.post<UploadResult>(`/api/data/load-benchmark/${datasetName}`, null, {
      params: projectId ? { project_id: projectId } : {}
    })
    return response.data
  },

  cleanData: async (fileId: string, aggressive: boolean = false) => {
    const response = await api.post<CleanResult>(`/api/data/clean/${fileId}`, null, {
      params: { aggressive },
    })
    return response.data
  },

  getColumns: async (fileId: string) => {
    const response = await api.get<ColumnsResponse>(`/api/data/columns/${fileId}`)
    return response.data
  },

  listDatasets: async (projectId: string) => {
    const response = await api.get<{ datasets: DatasetSummary[] }>(`/api/data/datasets/${projectId}`)
    return response.data.datasets
  },

  getSummary: async (fileId: string) => {
    const response = await api.get<Pick<EdaAnalysis["summary"], "numeric_summary" | "categorical_summary">>(`/api/data/summary/${fileId}`)
    return response.data
  },

  checkDrift: async (fileId: string, baselineId: string) => {
    const response = await api.get<DriftResult>(`/api/data/drift/${fileId}/${baselineId}`)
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
    const response = await api.post<SchemaValidationResult>(`/api/data/validate/${fileId}/${schemaId}`)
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
    const response = await api.get<EdaAnalysis>(`/api/eda/analyze/${fileId}`)
    return response.data
  },

  askQuestion: async (fileId: string, question: string) => {
    const response = await api.post<{ answer: string }>(`/api/eda/question/${fileId}`, null, {
      params: { question },
    })
    return response.data
  },

  getVisualizations: async (fileId: string) => {
    const response = await api.get<EdaVisualizations>(`/api/eda/visualizations/${fileId}`)
    return response.data
  },

  getPatterns: async (fileId: string) => {
    const response = await api.get<{ patterns: EdaPattern[] }>(`/api/eda/patterns/${fileId}`)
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
    const response = await api.post<TrainResult>('/api/models/train', request)
    return response.data
  },

  predict: async (modelId: string, features: Record<string, Scalar>) => {
    const response = await api.post<PredictionResult>('/api/models/predict', {
      model_id: modelId,
      features,
    })
    return response.data
  },

  listModels: async () => {
    const response = await api.get<{ models: ModelSummary[] }>('/api/models/models')
    return response.data.models
  },

  getModelInfo: async (modelId: string) => {
    const response = await api.get<ModelSummary>(`/api/models/model/${modelId}`)
    return response.data
  },

  /** Returns a zip bundle: the fitted model, a scoring script and a model card. */
  exportModel: async (modelId: string) => {
    const response = await api.get(`/api/models/export/${modelId}`, {
      responseType: 'blob',
    })
    return response.data as Blob
  },
}

// Trust endpoints
export const trustAPI = {
  calculate: async (request: {
    project_id: string
    file_id?: string
    model_id?: string
  }) => {
    const response = await api.post<TrustScore>('/api/trust/calculate', request)
    return response.data
  },

  getScore: async (projectId: string) => {
    const response = await api.get<TrustScore>(`/api/trust/score/${projectId}`)
    return response.data
  },

  getTrend: async (projectId: string, days: number = 7) => {
    const response = await api.get<TrustTrend>(`/api/trust/trend/${projectId}`, {
      params: { days }
    })
    return response.data
  },

  getAlerts: async (projectId: string, unread_only: boolean = false) => {
    const response = await api.get<{ alerts: TrustAlert[] }>(`/api/trust/alerts/${projectId}`, {
      params: { unread_only }
    })
    return response.data
  },

  markAlertRead: async (projectId: string, alertId: string) => {
    const response = await api.post(`/api/trust/alerts/${projectId}/${alertId}/read`)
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
    const response = await api.post<FeatureAnalysisResult>('/api/fairness/analyze-features', request)
    return response.data
  },

  detectBias: async (fileId: string, targetColumn: string) => {
    const response = await api.post<BiasResult>('/api/fairness/detect-bias', null, {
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
    const response = await api.post<FairFeatureSelection>('/api/fairness/select-fair-features', request)
    return response.data
  },

  checkCounterfactual: async (request: {
    model_id: string
    file_id: string
    sensitive_attribute: string
    sample_size?: number
  }) => {
    const response = await api.post<CounterfactualResult>('/api/fairness/counterfactual-fairness', request)
    return response.data
  },

  getReport: async (fileId: string, target: string, sensitive: string) => {
    const response = await api.get<FairnessReport>(`/api/fairness/fairness-report/${fileId}`, {
      params: { target, sensitive_attr: sensitive }
    })
    return response.data
  }
}

// Temporal endpoints
export const temporalAPI = {
  trackEpoch: async (modelId: string, epoch: number, fileId: string, sampleSize: number = 100) => {
    const response = await api.post<TrackResult>(`/api/temporal/track/${modelId}/${epoch}`, {
      model_id: modelId,
      file_id: fileId,
      sample_size: sampleSize,
    })
    return response.data
  },

  getEvolution: async (modelId: string) => {
    const response = await api.get<EvolutionSummary>(`/api/temporal/evolution/${modelId}`)
    return response.data
  },

  getCriticalMoments: async (modelId: string) => {
    const response = await api.get<{ critical_moments: CriticalMoment[]; count: number }>(`/api/temporal/critical-moments/${modelId}`)
    return response.data
  },

  getConsistency: async (modelId: string) => {
    const response = await api.get<ConsistencyResult>(`/api/temporal/consistency/${modelId}`)
    return response.data
  }
}

// Audit endpoints
export const auditAPI = {
  getReport: async (projectId: string) => {
    const response = await api.get<AuditReport>(`/api/audit/report/${projectId}`)
    return response.data
  },

  getTimeline: async (projectId: string) => {
    const response = await api.get<{ timeline: TimelineEvent[] }>(`/api/audit/timeline/${projectId}`)
    return response.data
  },

  getCompliance: async (projectId: string) => {
    const response = await api.get<ComplianceChecks>(`/api/audit/compliance/${projectId}`)
    return response.data
  },

  getDataLineage: async (projectId: string, dataHash: string) => {
    const response = await api.get<LineageResult>(`/api/audit/lineage/data/${projectId}/${dataHash}`)
    return response.data
  },

  getModelLineage: async (projectId: string, modelHash: string) => {
    const response = await api.get<LineageResult>(`/api/audit/lineage/model/${projectId}/${modelHash}`)
    return response.data
  },
}

export default api
// ── /v1 data resources (M3-07) ──────────────────────────────────────
const CONTENT_TYPES: Record<string, string> = {
  csv: 'text/csv',
  parquet: 'application/vnd.apache.parquet',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
}

export const projectsV1 = {
  list: async () => (await api.get<{ data: V1Project[]; next_cursor: string | null }>('/v1/projects', { params: { limit: 100 } })).data.data,
  create: async (name: string, description?: string) =>
    (await api.post<V1Project>('/v1/projects', { name, ...(description ? { description } : {}) })).data,
  archive: async (projectId: string) => {
    await api.delete(`/v1/projects/${projectId}`)
  },
}

export const jobsV1 = {
  get: async (jobId: string) => (await api.get<V1Job>(`/v1/jobs/${jobId}`)).data,
  cancel: async (jobId: string) => (await api.post<V1Job>(`/v1/jobs/${jobId}:cancel`)).data,
  /** Poll until the job ends; reports progress through `onUpdate`. */
  wait: async (jobId: string, onUpdate?: (job: V1Job) => void, timeoutMs = 10 * 60_000) => {
    const deadline = Date.now() + timeoutMs
    for (;;) {
      const job = await jobsV1.get(jobId)
      onUpdate?.(job)
      if (job.status === 'succeeded' || job.status === 'failed' || job.status === 'cancelled') return job
      if (Date.now() > deadline) throw new Error('The job is taking longer than expected; check back later.')
      await new Promise((r) => setTimeout(r, 800))
    }
  },
}

async function sha256Hex(file: Blob): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

export const datasetsV1 = {
  list: async (projectId: string) =>
    (await api.get<{ data: V1Dataset[]; next_cursor: string | null }>(`/v1/projects/${projectId}/datasets`, { params: { limit: 100 } })).data.data,
  get: async (datasetId: string) => (await api.get<V1Dataset>(`/v1/datasets/${datasetId}`)).data,
  profile: async (datasetId: string) => (await api.get<V1Profile>(`/v1/datasets/${datasetId}/profile`)).data,
  remove: async (datasetId: string) => {
    await api.delete(`/v1/datasets/${datasetId}`)
  },
  /**
   * Full upload: hash in the browser, register, PUT straight to storage
   * (presigned URL; never through the API), mark complete, wait for profiling.
   */
  upload: async (file: File, projectId: string, onStage: (stage: string, percent: number) => void) => {
    const ext = (file.name.split('.').pop() || '').toLowerCase()
    const contentType = CONTENT_TYPES[ext]
    if (!contentType) throw new Error('Use a CSV, Parquet or .xlsx file.')
    onStage('Checking the file', 5)
    const sha256 = await sha256Hex(file)
    const created = (await api.post<{ dataset: V1Dataset; upload: { url: string; method: string; headers: Record<string, string> } }>(
      `/v1/projects/${projectId}/datasets`,
      { filename: file.name, content_type: contentType, size_bytes: file.size, sha256, role: 'training' },
    )).data
    onStage('Uploading', 20)
    const put = await fetch(created.upload.url, { method: created.upload.method, headers: created.upload.headers, body: file })
    if (!put.ok) throw new Error(`The upload was rejected (${put.status}).`)
    onStage('Starting analysis', 45)
    const job = (await api.post<V1Job>(`/v1/datasets/${created.dataset.id}:complete`)).data
    const done = await jobsV1.wait(job.id, (j) => onStage(j.stage ? `Analysing: ${j.stage}` : 'Analysing', 45 + Math.round(j.progress * 0.5)))
    if (done.status !== 'succeeded') throw new Error(done.error?.message ?? 'The analysis did not finish.')
    onStage('Done', 100)
    return datasetsV1.get(created.dataset.id)
  },
}

/** The active /v1 project (created on first use), with its legacy mirror id for the bridge pages. */
export async function ensureActiveProject(): Promise<V1Project> {
  const projects = await projectsV1.list()
  const saved = typeof window !== 'undefined' ? localStorage.getItem('active_core_project_id') : null
  const project = projects.find((p) => p.id === saved) ?? projects[0] ?? (await projectsV1.create('My first project'))
  if (typeof window !== 'undefined') {
    localStorage.setItem('active_core_project_id', project.id)
    if (project.legacy_project_id) localStorage.setItem('active_project_id', project.legacy_project_id)
  }
  return project
}
