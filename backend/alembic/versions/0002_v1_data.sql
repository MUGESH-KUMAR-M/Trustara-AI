-- 0002_v1_data: projects, datasets, profiles, models, versions, jobs, data keys,
-- usage, alerts (docs/05 §3.2–3.6, task M3-05).
--
-- Created in schema `core` so they can live beside the legacy public.projects /
-- datasets / models / alerts tables until M3-08 retires those.

CREATE SCHEMA IF NOT EXISTS core;
GRANT USAGE ON SCHEMA core TO trustara_app;

CREATE TABLE core.projects (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    description text CHECK (char_length(description) <= 2000),
    legacy_id text,                         -- public.projects.project_id during the backfill
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    archived_at timestamptz
);
CREATE UNIQUE INDEX ux_core_projects_name ON core.projects (org_id, lower(name)) WHERE archived_at IS NULL;
CREATE INDEX ix_core_projects_org ON core.projects (org_id, created_at DESC);

CREATE TABLE core.data_keys (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    wrapped_key bytea,                      -- NULL once destroyed (crypto-shredding)
    kms_key_ref text NOT NULL DEFAULT 'app-master-key',
    created_at timestamptz NOT NULL DEFAULT now(),
    destroyed_at timestamptz
);

CREATE TABLE core.datasets (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    project_id uuid NOT NULL REFERENCES core.projects(id) ON DELETE CASCADE,
    filename text NOT NULL CHECK (char_length(filename) BETWEEN 1 AND 255),
    role text NOT NULL DEFAULT 'training' CHECK (role IN ('training', 'evaluation', 'scoring_batch', 'baseline')),
    status text NOT NULL CHECK (status IN ('pending_upload', 'uploaded', 'profiling', 'ready', 'failed', 'deleted')),
    storage_key text,
    content_type text,
    size_bytes bigint CHECK (size_bytes >= 0),
    sha256 bytea,
    fingerprint text,
    rows integer,
    columns integer,
    schema jsonb,
    contains_personal_data boolean NOT NULL DEFAULT true,
    parent_dataset_id uuid REFERENCES core.datasets(id) ON DELETE SET NULL,
    cleaning jsonb,
    data_key_id uuid REFERENCES core.data_keys(id) ON DELETE SET NULL,
    error jsonb,
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz
);
CREATE INDEX ix_core_datasets_project ON core.datasets (org_id, project_id, created_at DESC);

CREATE TABLE core.dataset_profiles (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    dataset_id uuid NOT NULL UNIQUE REFERENCES core.datasets(id) ON DELETE CASCADE,
    engine_version text NOT NULL,
    profile jsonb NOT NULL,
    legacy_health_score integer,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE core.models (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    project_id uuid NOT NULL REFERENCES core.projects(id) ON DELETE CASCADE,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    task text NOT NULL CHECK (task IN ('binary_classification', 'multiclass_classification', 'regression')),
    decision_description text,
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    archived_at timestamptz
);
CREATE INDEX ix_core_models_project ON core.models (org_id, project_id, created_at DESC);

CREATE TABLE core.model_versions (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    model_id uuid NOT NULL REFERENCES core.models(id) ON DELETE CASCADE,
    version integer NOT NULL CHECK (version >= 1),
    source text NOT NULL CHECK (source IN ('upload', 'train', 'predictions_only')),
    format text CHECK (format IN ('sklearn_joblib', 'xgboost_json', 'lightgbm_text', 'onnx', 'trustara_pipeline')),
    status text NOT NULL CHECK (status IN ('pending_upload', 'validating', 'training', 'ready', 'failed')),
    storage_key text,
    sha256 bytea,
    feature_schema jsonb,
    training_dataset_id uuid REFERENCES core.datasets(id) ON DELETE SET NULL,
    metrics jsonb,
    explain_cache_key text,
    error jsonb,
    data_key_id uuid REFERENCES core.data_keys(id) ON DELETE SET NULL,
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (model_id, version),
    CHECK ((source = 'predictions_only') = (format IS NULL))
);

CREATE TABLE core.jobs (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    kind text NOT NULL,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
    progress smallint NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    stage text,
    params jsonb NOT NULL DEFAULT '{}'::jsonb,
    result_ref text,
    result jsonb,
    error jsonb,
    attempts smallint NOT NULL DEFAULT 0,
    celery_task_id text,
    cancel_requested boolean NOT NULL DEFAULT false,
    idempotency_key text,
    ref_type text,
    ref_id uuid,
    created_by integer REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz
);
CREATE UNIQUE INDEX ux_core_jobs_idem ON core.jobs (org_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX ix_core_jobs_org ON core.jobs (org_id, created_at DESC);

CREATE TABLE core.usage_events (
    id bigserial PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    meter text NOT NULL CHECK (meter IN ('evidence_runs', 'notices_issued', 'rows_processed', 'llm_tokens', 'storage_gb')),
    quantity numeric NOT NULL CHECK (quantity >= 0),
    ref_type text,
    ref_id uuid,
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_core_usage ON core.usage_events (org_id, meter, occurred_at);

CREATE TABLE core.alerts (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    project_id uuid REFERENCES core.projects(id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('run_failed_gate', 'drift_detected', 'seal_failed', 'plan_limit', 'job_failed')),
    severity text NOT NULL CHECK (severity IN ('info', 'warning', 'critical')),
    message text NOT NULL,
    ref_type text,
    ref_id uuid,
    read_by integer[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_core_alerts_org ON core.alerts (org_id, created_at DESC);

-- updated_at maintenance
CREATE FUNCTION core.touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END;
$$;
CREATE TRIGGER trg_core_projects_touch BEFORE UPDATE ON core.projects FOR EACH ROW EXECUTE FUNCTION core.touch_updated_at();
CREATE TRIGGER trg_core_datasets_touch BEFORE UPDATE ON core.datasets FOR EACH ROW EXECUTE FUNCTION core.touch_updated_at();

-- Row-level security: every row belongs to exactly one org.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['projects', 'data_keys', 'datasets', 'dataset_profiles', 'models', 'model_versions',
                             'jobs', 'usage_events', 'alerts'] LOOP
        EXECUTE format('ALTER TABLE core.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('CREATE POLICY %I ON core.%I USING (org_id = app_current_org()) WITH CHECK (org_id = app_current_org())',
                       t || '_tenant', t);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON core.%I TO trustara_app', t);
    END LOOP;
END;
$$;
GRANT USAGE ON SEQUENCE core.usage_events_id_seq TO trustara_app;
