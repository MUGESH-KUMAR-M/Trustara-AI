# 05 — Data Model

> Postgres 16. Managed by **Alembic** (`backend/alembic/`). SQLAlchemy 2.0 models in `backend/app/db/models/`.
> This document is normative: the column names, types, and constraints below are what migration `0001_v1_core` must create.

## 1. Conventions

* **Primary keys:** `id UUID` holding a UUIDv7, generated in the application (`uuid_utils.uuid7()`). The API renders it as `{prefix}_{base32(uuid)}` (prefixes in `04`, §1); the DB stores the raw UUID.
* **Time:** every timestamp is `timestamptz`, default `now()`. Columns: `created_at`, `updated_at` (trigger), `deleted_at` (soft delete where noted).
* **Tenancy:** every tenant-owned table has `org_id UUID NOT NULL REFERENCES orgs(id)`, an index whose leading column is `org_id`, and an RLS policy (§4).
* **JSON:** `jsonb` only for genuinely schemaless data (policy specs, metric payloads). Never for things we filter on.
* **Enums:** Postgres `text` + `CHECK` constraint (easier migrations than native enums).
* **Money:** `bigint` minor units + `currency char(3)`.
* **Secrets:** never stored in plaintext. Tokens and API keys are stored as `sha256(secret)`, compared in constant time.

## 2. Entity-relationship overview

```mermaid
erDiagram
    users ||--o{ memberships : has
    orgs ||--o{ memberships : has
    orgs ||--o{ projects : owns
    orgs ||--o{ api_keys : owns
    orgs ||--o{ signing_keys : owns
    orgs ||--|| ledger_heads : has
    orgs ||--o{ ledger_events : appends
    orgs ||--o{ ledger_seals : seals
    projects ||--o{ datasets : contains
    projects ||--o{ models : contains
    models ||--o{ model_versions : versions
    orgs ||--o{ policies : defines
    policies ||--o{ policy_versions : versions
    model_versions ||--o{ evidence_runs : evaluated_in
    policy_versions ||--o{ evidence_runs : applied_in
    datasets |o--o{ evidence_runs : used_by
    evidence_runs ||--o{ control_results : produces
    evidence_runs ||--o{ run_reviews : reviewed_by
    evidence_runs ||--o{ evidence_packs : exported_as
    model_versions ||--o{ notices : explains
    orgs ||--o{ jobs : runs
    orgs ||--o{ usage_events : meters
    orgs ||--o{ subscriptions : pays
    orgs ||--o{ alerts : receives
```

## 3. Tables

### 3.1 Identity and tenancy
**users**
| column | type | constraints |
|---|---|---|
| id | uuid | PK |
| email | citext | UNIQUE NOT NULL |
| email_verified_at | timestamptz | NULL |
| password_hash | text | NULL (NULL for SSO-only users); Argon2id PHC string |
| full_name | text | NOT NULL, ≤ 120 |
| locale | text | NOT NULL default `'en'` |
| mfa_totp_secret_enc | bytea | NULL; AES-GCM encrypted with the app data key |
| mfa_recovery_hashes | text[] | NULL |
| is_platform_admin | boolean | NOT NULL default false |
| last_login_at | timestamptz | |
| created_at, updated_at, deleted_at | timestamptz | |

**sessions**: id uuid PK, user_id FK users ON DELETE CASCADE, token_hash bytea UNIQUE, csrf_hash bytea, created_at, last_seen_at, expires_at (absolute 7 days), idle_expires_at (12h sliding), ip inet, user_agent text, revoked_at. Index `(user_id)`.

**email_tokens**: id, user_id FK, purpose CHECK in (`verify_email`, `password_reset`, `invitation`), token_hash bytea UNIQUE, expires_at, used_at.

**orgs**
| column | type | constraints |
|---|---|---|
| id | uuid | PK |
| name | text | NOT NULL |
| slug | citext | UNIQUE NOT NULL |
| region | text | CHECK in (`in`,`eu`,`us`); immutable after creation (trigger) |
| plan | text | CHECK in (`free`,`starter`,`pro`,`enterprise`) default `free` |
| default_locale | text | default `'en'` |
| llm_mode | text | CHECK in (`off`,`local_only`,`any`) default `off` |
| retention_days | int | default 730, CHECK 30–3650 |
| settings | jsonb | default `{}` (feature flags, branding for notices) |
| created_at, updated_at, deleted_at | timestamptz | |

**memberships**: (org_id, user_id) PK, role CHECK in (`owner`,`admin`,`builder`,`reviewer`,`viewer`), invited_by uuid, created_at. A DB trigger prevents removing or demoting the last `owner`.

**invitations**: id, org_id, email citext, role, token_hash, invited_by, expires_at, accepted_at.

**api_keys**: id, org_id, created_by FK users, name, prefix text (first 12 chars, shown in the UI), secret_hash bytea UNIQUE, scopes text[] NOT NULL, last_used_at, expires_at, revoked_at.

### 3.2 Projects, data, models
> Implementation note (M3-05, 2026-12-20): the tables in §3.2 and jobs/usage/alerts/data_keys live in Postgres schema `core` (`core.projects`, …) so they coexist with the legacy `public` tables until M3-08. `model_versions.format` uses `lightgbm_text` (matches the engine adapter names).

**projects**: id, org_id, name, description, created_by, created_at, updated_at, archived_at. UNIQUE `(org_id, name) WHERE archived_at IS NULL`.

**datasets**
| column | type | notes |
|---|---|---|
| id | uuid | PK |
| org_id, project_id | uuid | FKs |
| filename | text | |
| role | text | CHECK in (`training`,`evaluation`,`scoring_batch`,`baseline`) |
| status | text | CHECK in (`pending_upload`,`uploaded`,`profiling`,`ready`,`failed`,`deleted`) |
| storage_key | text | `org/{org_id}/datasets/{id}/source.{ext}`; NULL after deletion |
| content_type | text | |
| size_bytes | bigint | |
| sha256 | bytea | client-declared, verified server-side on complete |
| fingerprint | bytea | SHA-256 of canonical Parquet (engine-defined) |
| rows, columns | int | NULL until profiled |
| schema | jsonb | `[{name, dtype, semantic_type}]` |
| contains_personal_data | boolean | default true |
| parent_dataset_id | uuid | FK datasets (cleaned child) |
| cleaning | jsonb | mode + applied fixes |
| data_key_id | uuid | FK data_keys (crypto-shredding) |
| created_by, created_at, updated_at, deleted_at | | |

**dataset_profiles**: id, org_id, dataset_id FK UNIQUE, engine_version, profile jsonb (column stats, findings), legacy_health_score int, created_at.

**models**: id, org_id, project_id, name, task CHECK in (`binary_classification`,`multiclass_classification`,`regression`), decision_description text, created_by, created_at, archived_at.

**model_versions**
| column | type | notes |
|---|---|---|
| id | uuid | PK |
| org_id, model_id | uuid | |
| version | int | UNIQUE (model_id, version) |
| source | text | CHECK in (`upload`,`train`,`predictions_only`) |
| format | text | CHECK in (`sklearn_joblib`,`xgboost_json`,`lightgbm_txt`,`onnx`,`trustara_pipeline`) NULL for predictions_only |
| status | text | CHECK in (`pending_upload`,`validating`,`training`,`ready`,`failed`) |
| storage_key | text | NULL for predictions_only |
| sha256 | bytea | |
| feature_schema | jsonb | see `04` FeatureSchema |
| training_dataset_id | uuid | FK datasets NULL |
| metrics | jsonb | Evidenced numbers (value + CI) |
| explain_cache_key | text | storage key of cached global SHAP |
| created_by, created_at | | |

**Security note:** uploaded `sklearn_joblib` artifacts are pickles. They are **only** loaded inside the sandboxed heavy worker (`06`, §3.4 and threat T7), never in the API process.

### 3.3 Policies and runs
**policies**: id, org_id, name, template_ref text NULL, created_by, created_at, archived_at.

**policy_versions**: id, org_id, policy_id, version int, spec jsonb (parsed YAML), spec_yaml text, spec_sha256 bytea, change_note, created_by, created_at. UNIQUE (policy_id, version). Immutable (no UPDATE grant).

**evidence_runs**
| column | type | notes |
|---|---|---|
| id | uuid | PK |
| org_id, project_id | uuid | |
| model_version_id | uuid | FK |
| policy_version_id | uuid | FK |
| dataset_id | uuid | FK NULL (runner mode has no hosted dataset) |
| baseline_dataset_id | uuid | NULL |
| dataset_fingerprint | bytea | NOT NULL |
| mode | text | CHECK in (`hosted`,`runner`) |
| status | text | CHECK in (`queued`,`running`,`completed`,`failed`,`cancelled`) |
| overall_verdict | text | CHECK in verdict set; NULL until completed |
| counts | jsonb | `{PASS: n, FAIL: n, …}` |
| legacy_trust_score | numeric(5,2) | NULL if any blocking control ≠ PASS |
| bindings | jsonb | ColumnBindings |
| engine_version | text | |
| bundle_storage_key | text | evidence bundle JSON |
| bundle_sha256 | bytea | |
| review_status | text | CHECK in (`pending`,`approved`,`rejected`,`changes_requested`) default `pending` |
| job_id | uuid | FK jobs NULL |
| created_by | uuid | user or NULL |
| api_key_id | uuid | NULL |
| created_at, completed_at | timestamptz | |

Index: `(org_id, project_id, created_at DESC)`, `(org_id, overall_verdict)`.

**control_results**: id, org_id, run_id FK ON DELETE CASCADE, control_id text, title text, group_label text NULL, verdict text CHECK, severity CHECK in (`blocking`,`warning`,`info`), value double precision NULL, threshold jsonb, ci_method text, ci_level real, ci_low double, ci_high double, n int, min_detectable_effect double NULL, reasoning text, regulation_refs text[], evidence jsonb, experimental boolean default false, created_at. Index `(org_id, run_id)`.

**run_reviews**: id, org_id, run_id, reviewer_id FK users, decision CHECK in (`approve`,`reject`,`request_changes`), comment, created_at, ledger_event_id.

**evidence_packs**: id, org_id, run_id, status, locale, files jsonb `[{format, storage_key, sha256}]`, seal_ids uuid[], created_by, created_at.

**alerts**: id, org_id, project_id NULL, kind (`run_failed_gate`, `drift_detected`, `seal_failed`, `plan_limit`), severity, message, ref_type, ref_id, read_by uuid[] default `{}`, created_at.

### 3.4 Ledger
**ledger_heads**: org_id PK, last_seq bigint NOT NULL default 0, last_hash bytea NOT NULL (32 zero bytes at genesis), updated_at.

**ledger_events** (partitioned by RANGE(occurred_at) monthly from Stage B; a plain table in MVP)
| column | type | notes |
|---|---|---|
| id | uuid | |
| org_id | uuid | |
| seq | bigint | UNIQUE (org_id, seq); PK (org_id, seq) |
| event_type | text | dotted, e.g. `dataset.uploaded`, `run.completed`, `notice.issued`, `member.role_changed`, `apikey.created` |
| subject_type | text | |
| subject_id | uuid | |
| actor_type | text | CHECK in (`user`,`api_key`,`system`) |
| actor_id | uuid | NULL for system |
| occurred_at | timestamptz | |
| payload | jsonb | NULL if crypto-shredded or stored externally |
| payload_storage_key | text | for payloads > 64 KB, encrypted object |
| payload_hash | bytea | sha256(JCS(payload)) |
| prev_hash | bytea | |
| event_hash | bytea | sha256(JCS({org_id, seq, event_type, subject_type, subject_id, actor_type, actor_id, occurred_at, payload_hash, prev_hash})) |
| seal_id | uuid | NULL until sealed |

Grants: app role has `INSERT, SELECT` only, plus `UPDATE (seal_id, payload, payload_storage_key)` via a `SECURITY DEFINER` function used only by sealing and shredding. A trigger rejects any other UPDATE and every DELETE.

**ledger_seals**: id, org_id, seal_date date, first_seq, last_seq, merkle_root bytea, prev_root bytea, signing_key_id FK, signature bytea, tsa_token bytea NULL, created_at. UNIQUE (org_id, seal_date, first_seq).

**signing_keys**: id, org_id, algorithm `Ed25519`, public_key bytea, private_key_enc bytea (envelope-encrypted; NULL for customer-held keys), kms_key_ref text, valid_from, valid_to, created_at.

**data_keys** (crypto-shredding): id, org_id, wrapped_key bytea, kms_key_ref, created_at, destroyed_at.

### 3.5 Notices
**notices**
| column | type | notes |
|---|---|---|
| id | uuid | |
| org_id | uuid | |
| model_version_id, policy_version_id | uuid | |
| external_ref | text | lender's reference; uniqueness not enforced |
| token_hash | bytea | UNIQUE; the token is shown once in the API response and lives in the link only |
| status | text | `pending`,`issued`,`revoked`,`failed` |
| default_locale | text | |
| reasons | jsonb | ReasonClaim[] (codes, no raw values) |
| rendered | jsonb | `{locale: {reasons_text[], next_step_text, faithfulness}}` |
| audio_keys | jsonb | `{locale: storage_key}` |
| ledger_event_id | uuid | |
| expires_at | timestamptz | default issued_at + 365 days |
| issued_at, revoked_at | timestamptz | |
| view_count | int | default 0 (no per-view personal data logged) |

Raw `features` sent in hosted mode are **never persisted**; they live only in the job's memory.

### 3.6 Jobs, usage, billing
**jobs**: id, org_id, kind text, status, progress smallint, stage text, params jsonb, result_ref text, error jsonb, attempts smallint, celery_task_id text, idempotency_key text, created_by, created_at, started_at, finished_at. UNIQUE (org_id, idempotency_key) WHERE idempotency_key IS NOT NULL.

**idempotency_records**: (org_id, key) PK, request_hash bytea, response_status int, response_body jsonb, created_at (TTL 24h via cleanup task).

**usage_events**: id, org_id, meter text CHECK in (`evidence_runs`,`notices_issued`,`rows_processed`,`llm_tokens`,`storage_gb`), quantity numeric, ref_type, ref_id, occurred_at. Index `(org_id, meter, occurred_at)`. Monthly partitions from Stage B.

**subscriptions**: id, org_id UNIQUE, provider CHECK in (`stripe`,`razorpay`,`manual`), provider_customer_id, provider_subscription_id, plan, interval, status (`trialing`,`active`,`past_due`,`canceled`), current_period_end, created_at, updated_at.

**billing_events**: provider, provider_event_id (UNIQUE together), payload jsonb, processed_at.

**webhook_endpoints** (V1): id, org_id, url, secret_enc, events text[], active. **webhook_deliveries**: id, endpoint_id, event_type, payload_hash, status, attempts, next_attempt_at.

## 4. Row-Level Security

Every tenant table:
```sql
ALTER TABLE <t> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <t> FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON <t>
  USING (org_id = current_setting('app.org_id', true)::uuid)
  WITH CHECK (org_id = current_setting('app.org_id', true)::uuid);
```
The API sets `SET LOCAL app.org_id = '<uuid>'` at the start of every transaction (SQLAlchemy `after_begin` event), using the org from the authenticated context. Workers set it from the job's `org_id`. A separate `trustara_admin` role with `BYPASSRLS` is used **only** by migrations and the platform-admin console. Tests assert that a query without `app.org_id` returns zero rows.

## 5. Object storage layout

```
s3://trustara-{region}/
  org/{org_id}/datasets/{dataset_id}/source.{csv|parquet|xlsx}       # SSE + per-dataset data key
  org/{org_id}/datasets/{dataset_id}/canonical.parquet
  org/{org_id}/models/{version_id}/artifact.{joblib|json|txt|onnx}
  org/{org_id}/models/{version_id}/explain/global_shap.json
  org/{org_id}/runs/{run_id}/bundle.json
  org/{org_id}/packs/{pack_id}/pack.{pdf|zip}
  org/{org_id}/ledger/payloads/{event_id}.json.enc
  org/{org_id}/notices/{notice_id}/{locale}.mp3
```
Lifecycle rules: incomplete multipart uploads aborted after 1 day; deleted-org prefixes purged after 30 days.

## 6. Policy specification (YAML, version 1)

```yaml
apiVersion: trustara/v1
kind: Policy
metadata:
  name: rbi-credit
  version: 1.0.0
  jurisdiction: IN
  review_status: draft          # draft | counsel_reviewed
  description: Evidence controls for retail credit decision models (aligned with RBI FREE-AI recommendations; not legal advice).
settings:
  confidence_level: 0.95
  verdict_rule: ci_lower        # point | ci_lower | ci_upper  (how CIs map to PASS/FAIL)
  min_group_size: 200           # below → INSUFFICIENT_EVIDENCE
  suppress_below: 10            # groups smaller than this never appear in outputs
  bootstrap_iterations: 1000
  random_seed: 20261120
controls:
  - id: DATA-001
    title: Missing values in model features below 5%
    metric: data.missing_rate
    scope: per_feature
    threshold: { op: "<=", value: 0.05 }
    severity: warning
    regulation_refs: ["RBI-FREE-AI:Safety-Resilience", "EU-AIA:Art10(3)"]
  - id: PERF-001
    title: Discrimination (AUC) on evaluation data
    metric: performance.roc_auc
    threshold: { op: ">=", value: 0.70 }
    severity: blocking
  - id: FAIR-001
    title: Approval-rate ratio across protected groups (four-fifths rule)
    metric: fairness.selection_rate_ratio
    scope: per_protected_attribute
    reference_group: most_favoured
    threshold: { op: ">=", value: 0.80 }
    severity: blocking
    regulation_refs: ["RBI-FREE-AI:Fairness-Equity", "US-ECOA", "NYC-LL144:impact-ratio"]
  - id: FAIR-002
    title: True-positive-rate gap (equal opportunity)
    metric: fairness.tpr_difference
    scope: per_protected_attribute
    threshold: { op: "<=", value: 0.10 }
    severity: blocking
  - id: EXPL-001
    title: Global explanation available and stable across bootstrap resamples
    metric: explain.top5_rank_stability     # Kendall-τ of top-5 features across resamples
    threshold: { op: ">=", value: 0.6 }
    severity: warning
  - id: EXPL-002
    title: Protected attributes are not among the top-5 drivers
    metric: explain.protected_in_topk
    params: { k: 5 }
    threshold: { op: "==", value: 0 }
    severity: blocking
  - id: RECOURSE-001
    title: Share of rejected applicants with a feasible recourse
    metric: recourse.feasible_share
    scope: per_protected_attribute
    threshold: { op: ">=", value: 0.70 }
    severity: warning
    availability: v1
reason_codes:
  - code: R-DTI-HIGH
    feature: debt_to_income
    direction: increase           # the feature value pushed towards rejection by being high
    template_key: reason.dti_high # message key in notices catalog
  - code: R-HIST-SHORT
    feature: credit_history_months
    direction: decrease
    template_key: reason.history_short
```

**Metric registry (MVP):** `data.missing_rate`, `data.duplicate_rate`, `data.label_imbalance`, `performance.{roc_auc, accuracy, f1, precision, recall, brier, r2, rmse, mae}`, `fairness.{selection_rate_ratio, selection_rate_difference, tpr_difference, fpr_difference, equalized_odds_difference}`, `explain.{top5_rank_stability, protected_in_topk}`, `drift.{psi, ks_pvalue}` (V1), `drift.explanation_stability` (V1, `experimental: true` forced), `recourse.feasible_share` (V1). Each metric declares: inputs required (`y_true`, `y_pred`, `score`, `groups`, `model`), CI method, and the verdict mapping. The registry lives in `engine/src/trustara_engine/policy/metrics.py`.

**Verdict algorithm (normative):**
1. If a required input is missing → `NOT_APPLICABLE` (with reasoning naming the missing input).
2. If any compared group has n < `min_group_size` → `INSUFFICIENT_EVIDENCE` (report n and the minimum detectable effect at 80% power).
3. Compute the point estimate and CI. With `verdict_rule: ci_lower` and op `>=`: PASS if `ci_low >= value`; FAIL if `ci_high < value`; otherwise `INSUFFICIENT_EVIDENCE`. Mirror the logic for `<=`. With `point`: compare the point estimate only.
4. Exceptions → `ERROR` (never PASS).
5. **Overall verdict** = the worst verdict among `blocking` controls in the order `ERROR > FAIL > INSUFFICIENT_EVIDENCE > PASS`; NOT_APPLICABLE is ignored unless every control is NOT_APPLICABLE. Warnings never change the overall verdict but are listed.

## 7. Migration from the current schema

Migration `0001_v1_core` creates the new tables alongside the legacy ones. Migration `0002_backfill_legacy`:
1. For each legacy `users` row → `users` (bcrypt hash kept; marked for Argon2 rehash on next login) and a personal org `"{full_name}'s workspace"` (region `in`) with the user as `owner`.
2. Legacy `projects` → `projects` in that org (`project_id` string kept in `settings.legacy_id`).
3. Legacy `datasets` → `datasets` (files under `outputs/datasets` copied to object storage by a one-off task; missing files → status `failed`).
4. Legacy `models` → `models` + `model_versions` (format `trustara_pipeline`, loaded only in the sandboxed worker).
5. Legacy audit JSON files → **not** imported into the ledger (they were never tamper-evident). They are archived to `org/{org_id}/legacy/audit/` and referenced by a single `legacy.imported` ledger event with their hash.
6. Legacy tables are dropped in migration `0003` after M3 sign-off.
