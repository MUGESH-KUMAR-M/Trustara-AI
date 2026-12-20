-- TrustAI Platform - PostgreSQL Database Schema

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    is_superuser BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Projects table
CREATE TABLE IF NOT EXISTS projects (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(50) UNIQUE NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create index for projects user lookup
CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);

-- Datasets table
CREATE TABLE IF NOT EXISTS datasets (
    id SERIAL PRIMARY KEY,
    file_id VARCHAR(50) UNIQUE NOT NULL,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    filename VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    rows INTEGER NOT NULL,
    columns INTEGER NOT NULL,
    size_bytes BIGINT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    column_names JSONB,
    dtypes JSONB,
    preview JSONB,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    -- Cleaning metadata. These are written by every INSERT in data_service.py,
    -- so they must exist in the base schema: a fresh install that only ran the
    -- CREATE TABLE above could not accept a single upload.
    is_cleaned BOOLEAN DEFAULT FALSE,
    clean_type VARCHAR(20) DEFAULT NULL,
    parent_file_id VARCHAR(50) DEFAULT NULL,
    cleaning_details JSONB DEFAULT NULL,
    cleaned_at TIMESTAMP DEFAULT NULL
);

-- Idempotent top-ups for databases created before the columns above existed.
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS is_cleaned BOOLEAN DEFAULT FALSE;
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS clean_type VARCHAR(20) DEFAULT NULL;
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS parent_file_id VARCHAR(50) DEFAULT NULL;
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS cleaning_details JSONB DEFAULT NULL;
ALTER TABLE datasets ADD COLUMN IF NOT EXISTS cleaned_at TIMESTAMP DEFAULT NULL;

CREATE INDEX IF NOT EXISTS idx_datasets_is_cleaned ON datasets(is_cleaned);
CREATE INDEX IF NOT EXISTS idx_datasets_parent_id ON datasets(parent_file_id);

-- Data health reports table
CREATE TABLE IF NOT EXISTS data_health_reports (
    id SERIAL PRIMARY KEY,
    file_id VARCHAR(50) REFERENCES datasets(file_id) ON DELETE CASCADE,
    overall_score FLOAT NOT NULL,
    report_data JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Models table
CREATE TABLE IF NOT EXISTS models (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) UNIQUE NOT NULL,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    file_id VARCHAR(50) REFERENCES datasets(file_id) ON DELETE SET NULL,
    model_type VARCHAR(100) NOT NULL,
    problem_type VARCHAR(50) NOT NULL,
    target_column VARCHAR(255) NOT NULL,
    feature_columns JSONB NOT NULL,
    performance_metrics JSONB NOT NULL,
    model_path TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Migration: add updated_at to models if it was created without it
ALTER TABLE models ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Predictions table
CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    prediction_id VARCHAR(50) UNIQUE NOT NULL,
    model_id VARCHAR(50) REFERENCES models(model_id) ON DELETE CASCADE,
    input_features JSONB NOT NULL,
    prediction_value JSONB NOT NULL,
    confidence JSONB,
    shap_values JSONB,
    explanation_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Trust scores table
CREATE TABLE IF NOT EXISTS trust_scores (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    overall_score FLOAT NOT NULL,
    data_quality_score FLOAT,
    model_performance_score FLOAT,
    explainability_score FLOAT,
    fairness_score FLOAT,
    user_confidence_score FLOAT,
    breakdown JSONB NOT NULL,
    recommendations JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Audit logs table
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    action VARCHAR(255) NOT NULL,
    description TEXT,
    actor VARCHAR(100) DEFAULT 'system',
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- SHAP history table (for Temporal Explainer)
CREATE TABLE IF NOT EXISTS shap_history (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) REFERENCES models(model_id) ON DELETE CASCADE,
    epoch INTEGER NOT NULL,
    shap_values JSONB NOT NULL,
    feature_importance JSONB NOT NULL,
    sample_predictions JSONB,
    narrative TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Fairness metrics table
CREATE TABLE IF NOT EXISTS fairness_metrics (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) REFERENCES models(model_id) ON DELETE CASCADE,
    dataset_id VARCHAR(50) REFERENCES datasets(file_id) ON DELETE CASCADE,
    sensitive_attributes JSONB NOT NULL,
    demographic_parity JSONB,
    equal_opportunity JSONB,
    bias_amplification JSONB,
    counterfactual_fairness JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User feedback table
CREATE TABLE IF NOT EXISTS user_feedback (
    id SERIAL PRIMARY KEY,
    prediction_id VARCHAR(50) REFERENCES predictions(prediction_id) ON DELETE CASCADE,
    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Project-level expert feedback (M0-02). The Trust page collects a 1-5 rating
-- about the project's model, not about a stored prediction, so it cannot use
-- user_feedback (whose prediction_id must reference a predictions row).
CREATE TABLE IF NOT EXISTS project_feedback (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    subject_ref VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_project_feedback_project_id ON project_feedback(project_id);

-- Alerts table
CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    alert_id VARCHAR(50) UNIQUE NOT NULL,
    project_id VARCHAR(50) REFERENCES projects(project_id) ON DELETE CASCADE,
    severity VARCHAR(20) NOT NULL,
    message TEXT NOT NULL,
    recommendations JSONB,
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_datasets_project_id ON datasets(project_id);
CREATE INDEX IF NOT EXISTS idx_datasets_file_id ON datasets(file_id);
CREATE INDEX IF NOT EXISTS idx_models_project_id ON models(project_id);
CREATE INDEX IF NOT EXISTS idx_models_model_id ON models(model_id);
CREATE INDEX IF NOT EXISTS idx_models_updated_at ON models(updated_at);
CREATE INDEX IF NOT EXISTS idx_predictions_model_id ON predictions(model_id);
CREATE INDEX IF NOT EXISTS idx_trust_scores_project_id ON trust_scores(project_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_project_id ON audit_logs(project_id);
CREATE INDEX IF NOT EXISTS idx_shap_history_model_id ON shap_history(model_id);
CREATE INDEX IF NOT EXISTS idx_alerts_project_id ON alerts(project_id);
CREATE INDEX IF NOT EXISTS idx_alerts_unread ON alerts(project_id, is_read);

-- Create updated_at trigger function (if not exists)
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Add triggers to tables
DROP TRIGGER IF EXISTS update_projects_updated_at ON projects;
CREATE TRIGGER update_projects_updated_at 
    BEFORE UPDATE ON projects
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_datasets_updated_at ON datasets;
CREATE TRIGGER update_datasets_updated_at 
    BEFORE UPDATE ON datasets
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_models_updated_at ON models;
CREATE TRIGGER update_models_updated_at 
    BEFORE UPDATE ON models
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
