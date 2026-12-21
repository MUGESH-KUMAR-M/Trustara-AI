/**
 * Response types for the legacy /api endpoints.
 *
 * Derived from real responses captured against the running backend
 * (2026-12-20). Fields the backend omits in some cases are optional.
 */

// ── Shared ──────────────────────────────────────────────────────────
export type Scalar = string | number | boolean | null
export type ScalarRecord = Record<string, Scalar>

// ── /v1 identity ────────────────────────────────────────────────────
export type Role = 'owner' | 'admin' | 'builder' | 'reviewer' | 'viewer'
export type InvitableRole = Exclude<Role, 'owner'>

export interface Membership {
  org_id: string
  org_name?: string | null
  user_id: string
  email: string
  role: Role
  joined_at: string
}

export interface Me {
  id: string
  email: string
  full_name: string | null
  email_verified: boolean
  mfa_enabled: boolean
  locale: string
  memberships: Membership[]
  csrf_token?: string | null
}

export interface Org {
  id: string
  name: string
  slug: string
  region: 'in' | 'eu' | 'us'
  plan: 'free' | 'starter' | 'pro' | 'enterprise'
  default_locale: string
  llm_mode: 'off' | 'local_only' | 'any'
  retention_days: number
  created_at: string
}

export interface ApiKey {
  id: string
  name: string
  prefix: string
  scopes: string[]
  created_by: string | null
  created_at: string
  last_used_at: string | null
  expires_at: string | null
}

// ── Auth / projects ─────────────────────────────────────────────────
export interface User {
  id: number
  email: string
  full_name: string | null
  is_active: boolean
}

export interface RegisterRequest {
  email: string
  password: string
  full_name?: string
}

export interface Project {
  project_id: string
  name: string
  description: string | null
  created_at?: string
  /** Bridge period: the legacy id the analysis pages use */
  legacy_project_id?: string | null
}

// ── Data ────────────────────────────────────────────────────────────
export interface UploadResult {
  file_id: string
  filename: string
  file_type: string
  rows: number
  columns: number
  column_names: string[]
  dtypes: Record<string, string>
  memory_mb: number
  preview: ScalarRecord[]
}

export interface DatasetSummary {
  file_id: string
  filename: string
  rows: number
  columns: number
  uploaded_at: string
  is_cleaned: boolean
}

export interface ColumnInfo {
  name: string
  dtype: string
  non_null: number
  null: number
  unique: number
  sample_values: Scalar[]
}

export interface ColumnsResponse {
  columns: ColumnInfo[]
}

export interface MissingValueRecommendation {
  column: string
  severity: string
  missing_pct: string
  recommended_action: string
  alternative?: string
}

export interface OutlierDetail {
  count_iqr: number
  count_zscore: number
  percentage: string
  range: string
  recommended_bounds: string
  action: string
}

export interface TypeIssue {
  column: string
  issue: string
  recommendation: string
}

export interface DistributionInfo {
  skewness: string
  kurtosis: string
  is_normal: boolean
  recommendation: string
}

export interface HealthReport {
  overall_score: number
  status: string
  quality_metrics?: Record<string, number>
  schema: { total_columns: number; total_rows: number; issues?: string[]; status?: string }
  missing_values: {
    total_missing: number
    missing_percentage: string
    columns_with_missing: number
    critical_columns: string[]
    recommendations: MissingValueRecommendation[]
  }
  outliers?: { columns_with_outliers: number; details: Record<string, OutlierDetail> }
  duplicates: { has_duplicates: boolean; count: number; percentage: string; recommendation: string }
  type_issues?: { issues_found: number; details: TypeIssue[] }
  distributions?: Record<string, DistributionInfo>
  correlations?: { high_correlations_found: number; details: unknown[] }
  label_imbalance?: {
    target_column: string
    class_distribution: Record<string, number>
    is_imbalanced: boolean
    severity: string
    recommendation: string
  }
  critical_issues?: string[]
  recommendations?: string[]
}

export interface CleanResult {
  cleaned_id: string
  clean_type: string
  clean_filename: string
  rows_before: number
  rows_after: number
  columns_before: number
  columns_after: number
  changes: string[]
}

export interface DriftResult {
  test: string
  threshold_p_value: number
  drift_detected: boolean
  drifted_columns: string[]
  columns_compared: number
  /** KS statistic per column, 0 = identical distributions */
  features: Record<string, number>
  details: Record<string, { statistic: number; p_value: number; drift_detected: boolean }>
}

export interface SchemaValidationResult {
  valid: boolean
  errors: string[]
}

// ── EDA ─────────────────────────────────────────────────────────────
export interface NumericStats {
  count: number
  mean: number
  std: number
  min: number
  '25%': number
  '50%': number
  '75%': number
  max: number
}

export interface CategoricalStats {
  unique_values: number
  top_value: Scalar
  top_frequency?: number
  [key: string]: Scalar | undefined
}

export interface EdaPattern {
  type: string
  column?: string
  description: string
  implication?: string
  skewness?: number
}

export interface EdaCorrelation {
  feature_1: string
  feature_2: string
  correlation: number
  p_value?: number
  strength: string
  direction?: string
  description?: string
  implication?: string
}

export interface EdaAnomaly {
  type: string
  column: string
  count: number
  percentage: number
  description: string
  severity: string
  example_values?: Scalar[]
}

export interface EdaDriver {
  feature: string
  chi2_statistic?: number
  importance?: number
  p_value?: number
  [key: string]: Scalar | undefined
}

export interface EdaAnalysis {
  summary: {
    shape: [number, number]
    memory_usage: string
    numeric_columns: number
    categorical_columns: number
    datetime_columns: number
    numeric_summary: Record<string, NumericStats>
    categorical_summary: Record<string, CategoricalStats>
  }
  patterns: EdaPattern[]
  correlations: EdaCorrelation[]
  anomalies: EdaAnomaly[]
  drivers: { target_column: string; key_drivers: EdaDriver[] } | null
  time_patterns: unknown
  insights: string[]
}

export interface EdaVisualizations {
  correlation: { columns: string[]; values: number[][] }
  distributions: Record<string, number[]>
  categorical_distributions: Record<string, { labels: string[]; values: number[] }>
}

// ── Models ──────────────────────────────────────────────────────────
export type Metrics = Record<string, number>

export interface ModelSummary {
  model_id: string
  project_id: string
  model_type: string
  problem_type: string
  performance: Metrics
  created_at: string
  feature_columns: string[]
  target_column: string
}

export interface TrainRequest {
  file_id: string
  target_column: string
  feature_columns?: string[]
  test_size?: number
  model_preference?: string
  enable_temporal?: boolean
}

export interface TrainResult {
  model_id: string
  model_type: string
  problem_type: string
  performance: Metrics
  feature_importance: Record<string, number>
  feature_columns: string[]
  target_column: string
  summary: string
  temporal_tracking?: { requested: boolean; checkpoints_tracked: number; error: string | null }
}

export interface PredictionResult {
  prediction: Scalar[]
  confidence?: number[]
  feature_contributions?: Record<string, { value: number; importance: number }>
  shap_values?: Record<string, number>
  natural_language?: string
}

// ── Trust ───────────────────────────────────────────────────────────
export interface TrustDimension {
  score: number
  weight: number
  contribution: number
}

export interface TrustScore {
  overall_score: number | null
  grade: string
  breakdown: Record<string, TrustDimension>
  coverage?: number
  missing_dimensions?: string[]
  not_applicable?: string[]
  blocking_dimensions?: string[]
  warnings?: string[]
  timestamp?: string
  recommendations?: string[]
  detailed_breakdown?: Record<string, Record<string, unknown>>
}

export interface TrustTrend {
  trend: string
  average_score: number
  min_score: number
  max_score: number
  current_score: number
  data_points: number
  history: TrustScore[]
}

export interface TrustAlert {
  id: string
  timestamp: string
  type: string
  severity?: 'high' | 'medium'
  message: string
  read: boolean
}

// ── Fairness ────────────────────────────────────────────────────────
export interface FeatureFairness {
  feature: string
  correlation_with_target: number
  correlation_with_sensitive: number
  bias_amplification: number
  fairness_score: number
  recommendation: string
}

export interface FeatureAnalysisResult {
  total_analyzed: number
  features: FeatureFairness[]
  high_bias_features: string[]
}

export interface BiasResult {
  is_imbalanced: boolean
  ratio: number
  distribution: Record<string, number>
  severity: string
}

export interface ParetoPoint {
  feature: string
  utility: number
  bias: number
}

export interface FairFeatureSelection {
  selected_features: string[]
  rejected_features: { feature: string; reason: string }[]
  pareto_frontier: ParetoPoint[]
  summary: {
    total_analyzed?: number
    selected?: number
    rejected?: number
    average_bias_reduction?: number
    skipped_due_to_small_n?: boolean
  }
}

export interface CounterfactualExample {
  index: number
  original_prediction: Scalar
  counterfactual_prediction: Scalar
  original_sensitive_value: Scalar
  counterfactual_sensitive_value: Scalar
}

export interface CounterfactualResult {
  total_tested: number
  fairness_violations: number
  violation_rate: number
  examples: CounterfactualExample[]
  interpretation: string
}

export interface FairnessReport {
  report: string
  feature_scores: Record<string, FeatureFairness>
  pareto_frontier: ParetoPoint[]
}

// ── Temporal ────────────────────────────────────────────────────────
export interface Contributor {
  feature: string
  shap_value: number
  value?: Scalar
  [key: string]: Scalar | undefined
}

export interface SamplePrediction {
  index: number
  base_value: number
  prediction?: number
  top_contributors: Contributor[]
}

export interface TrackResult {
  epoch: number
  timestamp: string
  shap_values: Record<string, number>
  feature_importance: Record<string, number>
  sample_predictions: SamplePrediction[]
  top_features: string[]
  error?: string
}

export interface FeatureEvolutionPoint {
  epoch: number
  importance: number
  [key: string]: Scalar
}

export interface CriticalMoment {
  epoch: number
  previous_epoch: number
  change_type: string
  tau: number
  p_value: number
  previous_top_features: string[]
  new_top_features: string[]
  description: string
}

export interface EvolutionSummary {
  total_epochs: number
  critical_moments: CriticalMoment[]
  feature_evolution: Record<string, FeatureEvolutionPoint[]>
  narrative: string
  initial_top_feature: string
  final_top_feature: string
}

export interface ConsistencyResult {
  consistency_score: number
  interpretation: string
  total_epochs: number
}

// ── Audit ───────────────────────────────────────────────────────────
export interface TimelineEvent {
  timestamp: string
  action: string
  description: string
  data_hash?: string
  model_hash?: string
}

export interface ComplianceChecks {
  compliance_score: number
  status: string
  [check: string]: boolean | number | string
}

export interface LineageStage {
  hash: string
  timestamp: string
  parent_hash?: string
  shape?: number[]
  operations?: string[]
}

export interface ModelVersion {
  version: number
  model_hash: string
  timestamp: string
  performance: Metrics
}

export interface AuditReport {
  project_name: string
  session_id: string
  report_generated: string
  summary: Record<string, number>
  timeline: TimelineEvent[]
  data_lineage: Record<string, LineageStage>
  model_versions: ModelVersion[]
  compliance: ComplianceChecks
}

export interface LineageStep {
  stage: string
  hash: string
  timestamp: string
  parent?: string | null
  operations?: string[]
  features_added?: string[]
}

export interface DataLineage {
  target_hash: string
  lineage_chain: LineageStep[]
  total_transformations: number
  error?: undefined
}

export interface ModelLineage {
  model_hash: string
  model_type: string
  trained_at: string
  performance: Metrics
  training_data_lineage: DataLineage
  related_events: Record<string, unknown>[]
  error?: undefined
}

export interface LineageError {
  error: string
}

export type LineageResult = DataLineage | ModelLineage | LineageError

// ── /v1 data resources (M3-07) ──────────────────────────────────────
export interface V1Project {
  id: string
  name: string
  description: string | null
  legacy_project_id: string | null
  created_at: string
  updated_at: string
}

export interface V1Dataset {
  id: string
  project_id: string
  filename: string
  role: string
  status: 'pending_upload' | 'uploaded' | 'profiling' | 'ready' | 'failed' | 'deleted'
  content_type: string | null
  size_bytes: number | null
  rows: number | null
  columns: number | null
  schema: { name: string; dtype: string; semantic_type: string }[] | null
  fingerprint: string | null
  legacy_file_id: string | null
  contains_personal_data: boolean
  error: { code: string; message: string } | null
  created_at: string
}

export interface V1Job {
  id: string
  kind: string
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'
  progress: number
  stage: string | null
  result: Record<string, unknown> | null
  error: { code: string; message: string } | null
  ref: { type: string; id: string } | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface V1ColumnProfile {
  name: string
  dtype: string
  kind: 'numeric' | 'categorical'
  missing: number
  missing_ratio: number
  unique: number
  stats?: { mean: number; std: number; min: number; max: number }
  top?: { value: string; count: number }[]
}

export interface V1Profile {
  dataset_id: string
  rows: number
  columns: number
  duplicate_rows: number
  fingerprint: string
  health_score: number | null
  column_profiles: V1ColumnProfile[]
}
