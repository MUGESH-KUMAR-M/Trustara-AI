# 04 — Public API Specification (`/v1`)

> The OpenAPI 3.1 document below is the **contract** for MVP endpoints. The backend implementation must match it.
> CI runs `schemathesis` against the running app using this file (exported to `backend/openapi/v1.yaml` in task M1-09).
> The legacy `/api/*` routes stay mounted, marked `deprecated: true` in the generated docs, until milestone M3 removes them (see `07`).

## 1. Conventions (normative)

| Topic | Rule |
|---|---|
| Base URL | `https://api.{region}.trustara.app/v1` (`region` ∈ `in`, `eu`, `us`). Local: `http://localhost:8000/v1`. |
| Auth (browser) | Opaque session token in cookie `__Host-trustara_session` (HttpOnly, Secure, SameSite=Lax, Path=/). Mutating requests must also send header `X-CSRF-Token`. The token is HMAC(server secret, session id): set in the readable cookie `__Host-trustara_csrf` and returned as `csrf_token` by `POST /auth/login` and `GET /me` (a frontend on another subdomain cannot read the API's cookies); the server recomputes and compares it. |
| Auth (machines) | `Authorization: Bearer tsk_{env}_{32 base62}`, an API key bound to one org with scopes. |
| Org context | Session users send `Trustara-Org: {org_id}`; API keys carry their org implicitly. A mismatch → 403. |
| IDs | UUIDv7 rendered as strings with a type prefix: `org_`, `usr_`, `prj_`, `dst_`, `mdl_`, `mdv_`, `pol_`, `plv_`, `run_`, `ctl_`, `pck_`, `evt_`, `job_`, `ntc_`, `key_`. The prefix is validated; a wrong prefix → 404. |
| Time | RFC 3339 UTC (`2026-11-20T10:00:00Z`). |
| Pagination | Cursor based: `?limit=` (1–100, default 25) and `&cursor=`; response `{ "data": [...], "next_cursor": "..." \| null }`. |
| Idempotency | All `POST` endpoints that create resources accept `Idempotency-Key` (≤ 64 chars); the same key + same body within 24h returns the original response; same key + different body → 409. |
| Errors | RFC 9457 `application/problem+json`: `{type, title, status, detail, instance, code, errors?[]}`. `detail` never contains stack traces or internal hostnames. `code` is a stable machine string (list in §3). |
| Rate limits | Headers `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`; 429 with `Retry-After`. Keyed by API key or session user, and by IP for unauthenticated endpoints (client IP taken from the trusted proxy hop only). |
| Async work | Endpoints that start heavy work return `202` with a `Job` and a `Location: /v1/jobs/{id}` header. |
| Versioning | Breaking changes → `/v2`. Additive changes allowed in `/v1`. Policy templates have their own semver. |
| Output Contract | Analytical results follow the `Evidenced*` schemas (value + verdict + confidence + evidence + reasoning), see `02`, §3. |

## 2. RBAC matrix (enforced on every endpoint)

| Permission | Owner | Admin | Builder | Reviewer | Viewer |
|---|---|---|---|---|---|
| Manage billing, delete org | ✅ | ❌ | ❌ | ❌ | ❌ |
| Manage members, API keys, org settings | ✅ | ✅ | ❌ | ❌ | ❌ |
| Create/modify projects, datasets, models, policies; start runs; issue notices | ✅ | ✅ | ✅ | ❌ | ❌ |
| Approve/reject runs, sign off on packs | ✅ | ✅ | ❌ | ✅ | ❌ |
| Read everything in the org | ✅ | ✅ | ✅ | ✅ | ✅ |

API key scopes: `projects:read`, `projects:write`, `datasets:write`, `models:write`, `runs:write`, `runs:read`, `notices:write`, `ledger:read`, `packs:write`. A key cannot exceed the role of the user who created it.

## 3. Error codes

`auth.required`, `auth.invalid_credentials`, `auth.token_invalid` (expired/used email or invitation link), `auth.email_unverified`, `auth.mfa_required`, `auth.csrf_failed`, `org.forbidden`, `org.role_insufficient`, `resource.not_found`, `resource.conflict`, `validation.failed`, `idempotency.mismatch`, `plan.limit_exceeded`, `plan.feature_unavailable`, `upload.too_large`, `upload.unsupported_type`, `dataset.unreadable`, `model.unsupported_format`, `model.feature_mismatch`, `policy.invalid`, `run.not_ready`, `ledger.seal_pending`, `llm.disabled`, `rate.limited`, `internal.error`.

## 4. OpenAPI document

```yaml
openapi: 3.1.0
info:
  title: Trustara API
  version: 1.0.0
  description: Verifiable evidence, gated controls and decision notices for tabular decision models.
  license: { name: Proprietary }
servers:
  - url: https://api.in.trustara.app/v1
  - url: https://api.eu.trustara.app/v1
  - url: https://api.us.trustara.app/v1
  - url: http://localhost:8000/v1
security:
  - session: []
  - apiKey: []
tags:
  - { name: auth } 
  - { name: orgs }
  - { name: projects }
  - { name: datasets }
  - { name: models }
  - { name: policies }
  - { name: runs }
  - { name: jobs }
  - { name: packs }
  - { name: ledger }
  - { name: notices }
  - { name: keys }
  - { name: billing }
  - { name: system }

paths:
  /healthz:
    get:
      tags: [system]
      security: []
      summary: Liveness (process up)
      responses: { '200': { description: OK } }
  /readyz:
    get:
      tags: [system]
      security: []
      summary: Readiness (DB, Redis, storage reachable)
      responses:
        '200': { description: Ready }
        '503': { $ref: '#/components/responses/Problem' }

  # ───────────── Auth ─────────────
  /auth/register:
    post:
      tags: [auth]
      security: []
      summary: Create an account (sends verification email)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [email, password, full_name]
              properties:
                email: { type: string, format: email, maxLength: 254 }
                password: { type: string, minLength: 12, maxLength: 256 }
                full_name: { type: string, minLength: 1, maxLength: 120 }
                locale: { $ref: '#/components/schemas/Locale' }
      responses:
        '202': { description: Accepted; same response whether or not the email exists (no account enumeration) }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /auth/verify-email:
    post:
      tags: [auth]
      security: []
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [token], properties: { token: { type: string } } } } }
      responses: { '204': { description: Verified }, '400': { $ref: '#/components/responses/Problem' } }
  /auth/login:
    post:
      tags: [auth]
      security: []
      summary: Start a session. Sets session + CSRF cookies.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [email, password]
              properties:
                email: { type: string, format: email }
                password: { type: string }
                totp_code: { type: string, pattern: '^[0-9]{6}$' }
      responses:
        '200': { description: Logged in, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }
        '401': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /auth/logout:
    post: { tags: [auth], summary: Revoke current session, responses: { '204': { description: Logged out } } }
  /auth/password-reset/request:
    post:
      tags: [auth]
      security: []
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [email], properties: { email: { type: string, format: email } } } } } }
      responses: { '202': { description: Always 202 } }
  /auth/password-reset/confirm:
    post:
      tags: [auth]
      security: []
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [token, new_password], properties: { token: { type: string }, new_password: { type: string, minLength: 12 } } } } } }
      responses: { '204': { description: Password changed; all sessions revoked }, '400': { $ref: '#/components/responses/Problem' } }
  /auth/totp:
    post: { tags: [auth], summary: Begin TOTP enrolment (returns otpauth URI), responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { otpauth_uri: { type: string } } } } } } } }
  /auth/totp/confirm:
    post:
      tags: [auth]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [code], properties: { code: { type: string } } } } } }
      responses: { '200': { description: Enabled; returns 10 one-time recovery codes, content: { application/json: { schema: { type: object, properties: { recovery_codes: { type: array, items: { type: string } } } } } } } }
  /me:
    get:
      tags: [auth]
      responses: { '200': { description: Current user and memberships, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } } }
    delete:
      tags: [auth]
      summary: Delete my account (DSAR erasure). Fails if sole Owner of an org.
      responses: { '202': { description: Scheduled }, '409': { $ref: '#/components/responses/Problem' } }
  /me/export:
    post: { tags: [auth], summary: DSAR export of my personal data (async), responses: { '202': { $ref: '#/components/responses/JobAccepted' } } }

  # ───────────── Orgs ─────────────
  /orgs:
    get:
      tags: [orgs]
      responses: { '200': { description: Orgs I belong to, content: { application/json: { schema: { $ref: '#/components/schemas/OrgList' } } } } }
    post:
      tags: [orgs]
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name, region]
              properties:
                name: { type: string, minLength: 2, maxLength: 120 }
                region: { type: string, enum: [in, eu, us] }
                default_locale: { $ref: '#/components/schemas/Locale' }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Org' } } } } }
  /orgs/{org_id}:
    parameters: [ { $ref: '#/components/parameters/OrgId' } ]
    get: { tags: [orgs], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Org' } } } } } }
    patch:
      tags: [orgs]
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                name: { type: string }
                default_locale: { $ref: '#/components/schemas/Locale' }
                llm_mode: { type: string, enum: [off, local_only, any] }
                retention_days: { type: integer, minimum: 30, maximum: 3650 }
      responses: { '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Org' } } } } }
  /orgs/{org_id}/members:
    parameters: [ { $ref: '#/components/parameters/OrgId' } ]
    get: { tags: [orgs], responses: { '200': { description: Members, content: { application/json: { schema: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Membership' } }, next_cursor: { type: [string, 'null'] } } } } } } } }
  /orgs/{org_id}/invitations:
    parameters: [ { $ref: '#/components/parameters/OrgId' } ]
    post:
      tags: [orgs]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [email, role], properties: { email: { type: string, format: email }, role: { $ref: '#/components/schemas/Role' } } } } } }
      responses: { '201': { description: Invitation sent (expires in 7 days) } }
  /invitations/{token}:accept:
    post:
      tags: [orgs]
      parameters: [ { name: token, in: path, required: true, schema: { type: string } } ]
      responses: { '200': { description: Joined, content: { application/json: { schema: { $ref: '#/components/schemas/Membership' } } } } }
  /orgs/{org_id}/members/{user_id}:
    parameters: [ { $ref: '#/components/parameters/OrgId' }, { name: user_id, in: path, required: true, schema: { type: string } } ]
    patch:
      tags: [orgs]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [role], properties: { role: { $ref: '#/components/schemas/Role' } } } } } }
      responses: { '200': { description: Updated }, '409': { description: Cannot demote the last Owner } }
    delete: { tags: [orgs], responses: { '204': { description: Removed } } }
  /orgs/{org_id}/signing-keys:
    parameters: [ { $ref: '#/components/parameters/OrgId' } ]
    get:
      tags: [ledger]
      security: []
      summary: Public Ed25519 keys used to sign this org's ledger seals (public, for verifiers)
      responses: { '200': { description: Keys, content: { application/json: { schema: { type: array, items: { $ref: '#/components/schemas/SigningKey' } } } } } }

  # ───────────── Projects ─────────────
  /projects:
    get:
      tags: [projects]
      parameters: [ { $ref: '#/components/parameters/Limit' }, { $ref: '#/components/parameters/Cursor' } ]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ProjectList' } } } } }
    post:
      tags: [projects]
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ProjectCreate' } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Project' } } } } }
  /projects/{project_id}:
    parameters: [ { $ref: '#/components/parameters/ProjectId' } ]
    get: { tags: [projects], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Project' } } } } } }
    patch: { tags: [projects], requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/ProjectCreate' } } } }, responses: { '200': { description: Updated } } }
    delete: { tags: [projects], summary: Soft delete (archived); hard delete after retention, responses: { '204': { description: Archived } } }

  # ───────────── Datasets ─────────────
  /projects/{project_id}/datasets:
    parameters: [ { $ref: '#/components/parameters/ProjectId' } ]
    get:
      tags: [datasets]
      parameters: [ { $ref: '#/components/parameters/Limit' }, { $ref: '#/components/parameters/Cursor' } ]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/DatasetList' } } } } }
    post:
      tags: [datasets]
      summary: Register a dataset and get a presigned upload URL
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [filename, content_type, size_bytes, sha256]
              properties:
                filename: { type: string, maxLength: 255 }
                content_type: { type: string, enum: [text/csv, application/vnd.apache.parquet, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet] }
                size_bytes: { type: integer, minimum: 1 }
                sha256: { type: string, pattern: '^[a-f0-9]{64}$' }
                role: { type: string, enum: [training, evaluation, scoring_batch, baseline], default: evaluation }
                contains_personal_data: { type: boolean, default: true }
      responses:
        '201':
          description: Created; upload with PUT to upload.url (single) or multipart parts
          content:
            application/json:
              schema:
                type: object
                properties:
                  dataset: { $ref: '#/components/schemas/Dataset' }
                  upload: { $ref: '#/components/schemas/PresignedUpload' }
        '413': { $ref: '#/components/responses/Problem' }
  /datasets/{dataset_id}:complete:
    post:
      tags: [datasets]
      summary: Mark upload complete; server verifies size + sha256 and starts profiling
      parameters: [ { $ref: '#/components/parameters/DatasetId' } ]
      responses: { '202': { $ref: '#/components/responses/JobAccepted' }, '422': { $ref: '#/components/responses/Problem' } }
  /datasets/{dataset_id}:
    parameters: [ { $ref: '#/components/parameters/DatasetId' } ]
    get: { tags: [datasets], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Dataset' } } } } } }
    delete: { tags: [datasets], summary: Delete object + crypto-shred; ledger keeps hashes only, responses: { '204': { description: Deleted } } }
  /datasets/{dataset_id}/profile:
    get:
      tags: [datasets]
      summary: Health report (columns, missingness, outliers, duplicates, findings as evidenced controls)
      parameters: [ { $ref: '#/components/parameters/DatasetId' } ]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/DatasetProfile' } } } }, '409': { description: Profiling not finished } }
  /datasets/{dataset_id}:clean:
    post:
      tags: [datasets]
      parameters: [ { $ref: '#/components/parameters/DatasetId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { mode: { type: string, enum: [conservative, aggressive], default: conservative } } } } } }
      responses: { '202': { $ref: '#/components/responses/JobAccepted' } }

  # ───────────── Models ─────────────
  /projects/{project_id}/models:
    parameters: [ { $ref: '#/components/parameters/ProjectId' } ]
    get: { tags: [models], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ModelList' } } } } } }
    post:
      tags: [models]
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name, task]
              properties:
                name: { type: string }
                task: { type: string, enum: [binary_classification, multiclass_classification, regression] }
                decision_description: { type: string, maxLength: 2000, description: "What decision the model supports, e.g. 'personal loan approval'" }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Model' } } } } }
  /models/{model_id}/versions:
    parameters: [ { $ref: '#/components/parameters/ModelId' } ]
    get: { tags: [models], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/ModelVersion' } } } } } } } } }
    post:
      tags: [models]
      summary: Create a version by (a) uploading an artifact, (b) training on a dataset, or (c) prediction-only
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              oneOf:
                - type: object
                  title: UploadArtifact
                  required: [source, format, size_bytes, sha256, feature_schema]
                  properties:
                    source: { const: upload }
                    format: { type: string, enum: [sklearn_joblib, xgboost_json, lightgbm_txt, onnx] }
                    size_bytes: { type: integer }
                    sha256: { type: string }
                    feature_schema: { $ref: '#/components/schemas/FeatureSchema' }
                - type: object
                  title: Train
                  required: [source, dataset_id, target_column]
                  properties:
                    source: { const: train }
                    dataset_id: { type: string }
                    target_column: { type: string }
                    feature_columns: { type: array, items: { type: string } }
                    excluded_columns: { type: array, items: { type: string }, description: Protected attributes excluded from features by default }
                    preference: { type: string, enum: [interpretable, performance, balanced], default: balanced }
                    test_size: { type: number, minimum: 0.1, maximum: 0.5, default: 0.2 }
                - type: object
                  title: PredictionOnly
                  required: [source, feature_schema]
                  properties:
                    source: { const: predictions_only }
                    feature_schema: { $ref: '#/components/schemas/FeatureSchema' }
      responses:
        '201': { description: Version created (upload) – includes presigned URL, content: { application/json: { schema: { type: object, properties: { version: { $ref: '#/components/schemas/ModelVersion' }, upload: { $ref: '#/components/schemas/PresignedUpload' } } } } } }
        '202': { $ref: '#/components/responses/JobAccepted' }
  /model-versions/{version_id}:
    parameters: [ { name: version_id, in: path, required: true, schema: { type: string, pattern: '^mdv_' } } ]
    get: { tags: [models], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ModelVersion' } } } } } }
  /model-versions/{version_id}:complete:
    post:
      tags: [models]
      summary: Mark an artifact upload complete; the heavy worker verifies size + sha256 and validates the model (added M3-07)
      parameters: [ { name: version_id, in: path, required: true, schema: { type: string, pattern: '^mdv_' } } ]
      responses: { '202': { $ref: '#/components/responses/JobAccepted' }, '422': { $ref: '#/components/responses/Problem' } }
  /model-versions/{version_id}:export:
    post:
      tags: [models]
      summary: Build portable export bundle (sklearn + preprocessing + predict.py + model card + ledger ref)
      parameters: [ { name: version_id, in: path, required: true, schema: { type: string } } ]
      responses: { '202': { $ref: '#/components/responses/JobAccepted' } }

  # ───────────── Policies ─────────────
  /policy-templates:
    get:
      tags: [policies]
      responses: { '200': { description: Built-in templates, content: { application/json: { schema: { type: array, items: { $ref: '#/components/schemas/PolicyTemplate' } } } } } }
  /policies:
    get: { tags: [policies], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Policy' } } } } } } } } }
    post:
      tags: [policies]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name]
              properties:
                name: { type: string }
                from_template: { type: string, example: rbi-credit@1.0.0 }
                spec_yaml: { type: string, description: Full policy YAML (see 05 §6); exactly one of from_template/spec_yaml }
      responses: { '201': { description: Created with version 1, content: { application/json: { schema: { $ref: '#/components/schemas/Policy' } } } }, '422': { $ref: '#/components/responses/Problem' } }
  /policies/{policy_id}/versions:
    parameters: [ { name: policy_id, in: path, required: true, schema: { type: string } } ]
    post:
      tags: [policies]
      summary: New immutable version (ledger event policy.versioned)
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [spec_yaml, change_note], properties: { spec_yaml: { type: string }, change_note: { type: string } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/PolicyVersion' } } } } }

  # ───────────── Evidence runs ─────────────
  /evidence-runs:
    get:
      tags: [runs]
      parameters:
        - { $ref: '#/components/parameters/Limit' }
        - { $ref: '#/components/parameters/Cursor' }
        - { name: project_id, in: query, schema: { type: string } }
        - { name: verdict, in: query, schema: { $ref: '#/components/schemas/Verdict' } }
      responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/EvidenceRun' } }, next_cursor: { type: [string, 'null'] } } } } } } }
    post:
      tags: [runs]
      summary: Hosted run (data already in Trustara)
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [model_version_id, dataset_id, policy_version_id, bindings]
              properties:
                model_version_id: { type: string }
                dataset_id: { type: string }
                policy_version_id: { type: string }
                bindings: { $ref: '#/components/schemas/ColumnBindings' }
                baseline_dataset_id: { type: string, description: Required by drift controls }
      responses: { '202': { $ref: '#/components/responses/JobAccepted' } }
  /evidence-runs:ingest:
    post:
      tags: [runs]
      summary: Ingest an evidence bundle computed by the Local Runner. Server recomputes verdicts from metrics.
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/EvidenceBundle' } } }
      responses:
        '201': { description: Ingested, content: { application/json: { schema: { $ref: '#/components/schemas/EvidenceRun' } } } }
        '422': { $ref: '#/components/responses/Problem' }
  /evidence-runs/{run_id}:
    parameters: [ { $ref: '#/components/parameters/RunId' } ]
    get: { tags: [runs], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/EvidenceRun' } } } } } }
  /evidence-runs/{run_id}/controls:
    parameters: [ { $ref: '#/components/parameters/RunId' } ]
    get: { tags: [runs], responses: { '200': { description: Control results, content: { application/json: { schema: { type: array, items: { $ref: '#/components/schemas/ControlResult' } } } } } } }
  /evidence-runs/{run_id}/reviews:
    parameters: [ { $ref: '#/components/parameters/RunId' } ]
    post:
      tags: [runs]
      summary: Reviewer decision (ledger event run.reviewed)
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [decision], properties: { decision: { type: string, enum: [approve, reject, request_changes] }, comment: { type: string, maxLength: 4000 } } } } } }
      responses: { '201': { description: Recorded } }

  # ───────────── Jobs ─────────────
  /jobs/{job_id}:
    parameters: [ { name: job_id, in: path, required: true, schema: { type: string } } ]
    get: { tags: [jobs], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Job' } } } } } }
  /jobs/{job_id}:cancel:
    parameters: [ { name: job_id, in: path, required: true, schema: { type: string } } ]
    post: { tags: [jobs], responses: { '202': { description: Cancellation requested } } }

  # ───────────── Evidence packs ─────────────
  /evidence-packs:
    post:
      tags: [packs]
      summary: Build a pack for one run (forces a ledger seal if needed)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [run_id]
              properties:
                run_id: { type: string }
                locale: { $ref: '#/components/schemas/Locale' }
                formats: { type: array, items: { type: string, enum: [pdf, json] }, default: [pdf, json] }
      responses: { '202': { $ref: '#/components/responses/JobAccepted' } }
  /evidence-packs/{pack_id}:
    parameters: [ { name: pack_id, in: path, required: true, schema: { type: string } } ]
    get: { tags: [packs], responses: { '200': { description: Pack with short-lived download URLs, content: { application/json: { schema: { $ref: '#/components/schemas/EvidencePack' } } } } } }

  # ───────────── Ledger ─────────────
  /ledger/events:
    get:
      tags: [ledger]
      parameters:
        - { $ref: '#/components/parameters/Limit' }
        - { $ref: '#/components/parameters/Cursor' }
        - { name: subject_id, in: query, schema: { type: string } }
        - { name: event_type, in: query, schema: { type: string } }
        - { name: from, in: query, schema: { type: string, format: date-time } }
        - { name: to, in: query, schema: { type: string, format: date-time } }
      responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/LedgerEvent' } }, next_cursor: { type: [string, 'null'] } } } } } } }
  /ledger/events/{seq}/proof:
    get:
      tags: [ledger]
      parameters: [ { name: seq, in: path, required: true, schema: { type: integer } } ]
      responses:
        '200': { description: Inclusion proof, content: { application/json: { schema: { $ref: '#/components/schemas/InclusionProof' } } } }
        '409': { description: 'ledger.seal_pending: event not yet sealed' }
  /ledger/seals:
    get: { tags: [ledger], responses: { '200': { description: Signed daily roots, content: { application/json: { schema: { type: array, items: { $ref: '#/components/schemas/LedgerSeal' } } } } } } }
  /ledger/seals:force:
    post: { tags: [ledger], summary: Seal all unsealed events now (rate-limited 1/min/org), responses: { '202': { $ref: '#/components/responses/JobAccepted' } } }
  /ledger/verify:
    post: { tags: [ledger], summary: Server-side full-chain verification for this org (async), responses: { '202': { $ref: '#/components/responses/JobAccepted' } } }

  # ───────────── Notices ─────────────
  /notices:batch:
    post:
      tags: [notices]
      summary: Issue decision notices for adverse decisions (max 1000 per call)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [model_version_id, policy_version_id, items]
              properties:
                model_version_id: { type: string }
                policy_version_id: { type: string, description: Supplies the reason-code table }
                default_locale: { $ref: '#/components/schemas/Locale' }
                items:
                  type: array
                  maxItems: 1000
                  items:
                    type: object
                    required: [external_ref]
                    properties:
                      external_ref: { type: string, maxLength: 128, description: Lender's own reference; never a name or phone }
                      locale: { $ref: '#/components/schemas/Locale' }
                      features: { type: object, additionalProperties: true, description: Hosted mode only; discarded after reasons are computed }
                      reasons: { type: array, items: { $ref: '#/components/schemas/ReasonClaim' }, description: Runner mode, precomputed }
      responses: { '202': { $ref: '#/components/responses/JobAccepted' } }
  /notices/{notice_id}:
    parameters: [ { name: notice_id, in: path, required: true, schema: { type: string } } ]
    get: { tags: [notices], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Notice' } } } } } }
    delete: { tags: [notices], summary: Revoke link (page shows "withdrawn"), responses: { '204': { description: Revoked } } }
  /public/notices/{token}:
    get:
      tags: [notices]
      security: []
      parameters:
        - { name: token, in: path, required: true, schema: { type: string, pattern: '^[0-9A-Za-z]{22}$' } }
        - { name: locale, in: query, schema: { $ref: '#/components/schemas/Locale' } }
      responses:
        '200': { description: Public notice content (no personal data), content: { application/json: { schema: { $ref: '#/components/schemas/PublicNotice' } } } }
        '404': { description: Unknown or revoked }

  # ───────────── API keys ─────────────
  /api-keys:
    get: { tags: [keys], responses: { '200': { description: Keys (prefix only), content: { application/json: { schema: { type: array, items: { $ref: '#/components/schemas/ApiKey' } } } } } } }
    post:
      tags: [keys]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [name, scopes], properties: { name: { type: string }, scopes: { type: array, items: { type: string } }, expires_at: { type: string, format: date-time } } } } } }
      responses: { '201': { description: Secret shown once, content: { application/json: { schema: { allOf: [ { $ref: '#/components/schemas/ApiKey' }, { type: object, properties: { secret: { type: string } } } ] } } } } }
  /api-keys/{key_id}:
    delete: { tags: [keys], parameters: [ { name: key_id, in: path, required: true, schema: { type: string } } ], responses: { '204': { description: Revoked } } }

  # ───────────── Billing & usage ─────────────
  /usage:
    get:
      tags: [billing]
      parameters: [ { name: period, in: query, schema: { type: string, pattern: '^\d{4}-\d{2}$' } } ]
      responses: { '200': { description: Usage vs plan limits, content: { application/json: { schema: { $ref: '#/components/schemas/Usage' } } } } }
  /billing/checkout:
    post:
      tags: [billing]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [plan, interval], properties: { plan: { type: string, enum: [starter, pro] }, interval: { type: string, enum: [month, year] } } } } } }
      responses: { '200': { description: Provider checkout URL (Razorpay for IN region, Stripe otherwise), content: { application/json: { schema: { type: object, properties: { checkout_url: { type: string, format: uri } } } } } } }
  /billing/webhooks/{provider}:
    post:
      tags: [billing]
      security: []
      summary: Provider webhooks; signature verified (Stripe-Signature / X-Razorpay-Signature)
      parameters: [ { name: provider, in: path, required: true, schema: { type: string, enum: [stripe, razorpay] } } ]
      responses: { '200': { description: Processed (idempotent by provider event id) }, '400': { description: Bad signature } }

components:
  securitySchemes:
    session: { type: apiKey, in: cookie, name: __Host-trustara_session }
    apiKey: { type: http, scheme: bearer, bearerFormat: tsk }
  parameters:
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 64 } }
    Limit: { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 100, default: 25 } }
    Cursor: { name: cursor, in: query, schema: { type: string } }
    OrgId: { name: org_id, in: path, required: true, schema: { type: string, pattern: '^org_' } }
    ProjectId: { name: project_id, in: path, required: true, schema: { type: string, pattern: '^prj_' } }
    DatasetId: { name: dataset_id, in: path, required: true, schema: { type: string, pattern: '^dst_' } }
    ModelId: { name: model_id, in: path, required: true, schema: { type: string, pattern: '^mdl_' } }
    RunId: { name: run_id, in: path, required: true, schema: { type: string, pattern: '^run_' } }
  responses:
    Problem:
      description: Error (RFC 9457)
      content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } }
    JobAccepted:
      description: Accepted; poll the job
      headers: { Location: { schema: { type: string } } }
      content: { application/json: { schema: { $ref: '#/components/schemas/Job' } } }
  schemas:
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string }
        code: { type: string }
        request_id: { type: string }
        errors: { type: array, items: { type: object, properties: { field: { type: string }, message: { type: string } } } }
    Locale:
      type: string
      description: BCP 47. MVP set en, en-IN, hi, ta, bn. V1 adds as, gu, kn, ml, mr, or, pa, te, ur, ks, kok, mai, mni, ne, sa, sat, sd, doi, brx, ar, es, pt, fr, sw, id.
      pattern: '^[a-z]{2,3}(-[A-Z]{2})?$'
    Role: { type: string, enum: [owner, admin, builder, reviewer, viewer] }
    Verdict: { type: string, enum: [PASS, FAIL, INSUFFICIENT_EVIDENCE, NOT_APPLICABLE, ERROR] }
    Me:
      type: object
      properties:
        id: { type: string }
        email: { type: string }
        full_name: { type: string }
        email_verified: { type: boolean }
        mfa_enabled: { type: boolean }
        locale: { $ref: '#/components/schemas/Locale' }
        memberships: { type: array, items: { $ref: '#/components/schemas/Membership' } }
    Org:
      type: object
      properties:
        id: { type: string }
        name: { type: string }
        region: { type: string, enum: [in, eu, us] }
        plan: { type: string, enum: [free, starter, pro, enterprise] }
        default_locale: { $ref: '#/components/schemas/Locale' }
        llm_mode: { type: string, enum: [off, local_only, any] }
        retention_days: { type: integer }
        created_at: { type: string, format: date-time }
    OrgList: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Org' } } } }
    Membership:
      type: object
      properties: { org_id: { type: string }, user_id: { type: string }, email: { type: string }, role: { $ref: '#/components/schemas/Role' }, joined_at: { type: string, format: date-time } }
    SigningKey:
      type: object
      properties: { key_id: { type: string }, algorithm: { const: Ed25519 }, public_key_b64: { type: string }, valid_from: { type: string, format: date-time }, valid_to: { type: [string, 'null'], format: date-time } }
    ProjectCreate:
      type: object
      required: [name]
      properties: { name: { type: string, minLength: 1, maxLength: 120 }, description: { type: string, maxLength: 2000 } }
    Project:
      allOf:
        - $ref: '#/components/schemas/ProjectCreate'
        - type: object
          properties: { id: { type: string }, created_at: { type: string, format: date-time }, archived: { type: boolean } }
    ProjectList: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Project' } }, next_cursor: { type: [string, 'null'] } } }
    PresignedUpload:
      type: object
      properties:
        method: { const: PUT }
        url: { type: string, format: uri }
        headers: { type: object, additionalProperties: { type: string } }
        expires_at: { type: string, format: date-time }
        multipart: { type: [object, 'null'], properties: { upload_id: { type: string }, part_size: { type: integer }, part_urls: { type: array, items: { type: string } } } }
    Dataset:
      type: object
      properties:
        id: { type: string }
        project_id: { type: string }
        filename: { type: string }
        role: { type: string }
        status: { type: string, enum: [pending_upload, uploaded, profiling, ready, failed, deleted] }
        rows: { type: [integer, 'null'] }
        columns: { type: [integer, 'null'] }
        size_bytes: { type: integer }
        sha256: { type: string }
        schema: { type: [array, 'null'], items: { type: object, properties: { name: { type: string }, dtype: { type: string }, semantic_type: { type: string } } } }
        parent_dataset_id: { type: [string, 'null'] }
        created_at: { type: string, format: date-time }
    DatasetList: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Dataset' } }, next_cursor: { type: [string, 'null'] } } }
    DatasetProfile:
      type: object
      properties:
        dataset_id: { type: string }
        health_findings: { type: array, items: { $ref: '#/components/schemas/ControlResult' } }
        columns: { type: array, items: { type: object, additionalProperties: true } }
        legacy_health_score: { type: integer, description: Shown only as secondary summary }
    Model:
      type: object
      properties: { id: { type: string }, project_id: { type: string }, name: { type: string }, task: { type: string }, decision_description: { type: string }, latest_version_id: { type: [string, 'null'] } }
    ModelList: { type: object, properties: { data: { type: array, items: { $ref: '#/components/schemas/Model' } } } }
    FeatureSchema:
      type: array
      items:
        type: object
        required: [name, dtype]
        properties:
          name: { type: string }
          dtype: { type: string, enum: [number, integer, category, boolean, datetime] }
          display_name: { type: object, additionalProperties: { type: string }, description: Locale → label used in notices }
          actionable: { type: boolean, default: true, description: false for immutable features (age, birthplace) }
          monotonic: { type: string, enum: [increasing, decreasing, none], default: none }
    ModelVersion:
      type: object
      properties:
        id: { type: string }
        model_id: { type: string }
        version: { type: integer }
        source: { type: string, enum: [upload, train, predictions_only] }
        format: { type: [string, 'null'] }
        status: { type: string, enum: [pending_upload, validating, training, ready, failed] }
        sha256: { type: [string, 'null'] }
        feature_schema: { $ref: '#/components/schemas/FeatureSchema' }
        metrics: { type: object, additionalProperties: { $ref: '#/components/schemas/EvidencedNumber' } }
        created_at: { type: string, format: date-time }
    PolicyTemplate:
      type: object
      properties: { ref: { type: string, example: rbi-credit@1.0.0 }, title: { type: string }, jurisdiction: { type: string }, review_status: { type: string, enum: [draft, counsel_reviewed] }, controls: { type: integer } }
    Policy:
      type: object
      properties: { id: { type: string }, name: { type: string }, latest_version: { $ref: '#/components/schemas/PolicyVersion' } }
    PolicyVersion:
      type: object
      properties: { id: { type: string }, policy_id: { type: string }, version: { type: integer }, spec_sha256: { type: string }, spec_yaml: { type: string }, change_note: { type: string }, created_at: { type: string, format: date-time } }
    ColumnBindings:
      type: object
      required: [target]
      properties:
        target: { type: string }
        prediction: { type: string, description: Required for predictions_only models }
        score: { type: string }
        protected: { type: array, items: { type: string } }
        group_maps: { type: object, additionalProperties: { type: object, additionalProperties: { type: string } }, description: Optional value → group label mapping per protected column (e.g. age → bands) }
    EvidencedNumber:
      type: object
      properties:
        value: { type: [number, 'null'] }
        confidence: { $ref: '#/components/schemas/Confidence' }
    Confidence:
      type: [object, 'null']
      properties: { method: { type: string, enum: [bootstrap, wilson, exact, none] }, level: { type: number }, low: { type: number }, high: { type: number }, n: { type: integer } }
    EvidenceRef:
      type: object
      properties: { type: { type: string, enum: [metric, chart_data, ledger_event, dataset_fingerprint, model_fingerprint] }, ref: { type: string }, hash: { type: string } }
    ControlResult:
      type: object
      required: [control_id, verdict]
      properties:
        id: { type: string }
        control_id: { type: string, example: FAIR-001 }
        title: { type: string }
        group: { type: [string, 'null'], example: "gender=female vs gender=male" }
        verdict: { $ref: '#/components/schemas/Verdict' }
        value: { type: [number, 'null'] }
        threshold: { type: object, additionalProperties: true }
        confidence: { $ref: '#/components/schemas/Confidence' }
        min_detectable_effect: { type: [number, 'null'] }
        evidence: { type: array, items: { $ref: '#/components/schemas/EvidenceRef' } }
        reasoning: { type: string }
        regulation_refs: { type: array, items: { type: string } }
        severity: { type: string, enum: [blocking, warning, info] }
        experimental: { type: boolean }
    EvidenceRun:
      type: object
      properties:
        id: { type: string }
        project_id: { type: string }
        model_version_id: { type: string }
        dataset_fingerprint: { type: string }
        policy_version_id: { type: string }
        mode: { type: string, enum: [hosted, runner] }
        status: { type: string, enum: [queued, running, completed, failed, cancelled] }
        overall_verdict: { $ref: '#/components/schemas/Verdict' }
        counts: { type: object, additionalProperties: { type: integer } }
        legacy_trust_score: { type: [number, 'null'], description: Secondary only; null when any blocking control is not PASS }
        engine_version: { type: string }
        review_status: { type: string, enum: [pending, approved, rejected, changes_requested] }
        ledger_event_ids: { type: array, items: { type: string } }
        created_at: { type: string, format: date-time }
    EvidenceBundle:
      type: object
      required: [schema_version, engine_version, policy_ref, model_fingerprint, dataset_fingerprint, bindings, metrics, generated_at]
      properties:
        schema_version: { const: '1' }
        engine_version: { type: string }
        policy_ref: { type: string }
        project_id: { type: string }
        model_version_id: { type: string }
        model_fingerprint: { type: string }
        dataset_fingerprint: { type: string }
        dataset_stats: { type: object, properties: { rows: { type: integer }, columns: { type: integer } } }
        bindings: { $ref: '#/components/schemas/ColumnBindings' }
        metrics: { type: array, items: { type: object, required: [metric_id, group, value], properties: { metric_id: { type: string }, group: { type: [string, 'null'] }, value: { type: [number, 'null'] }, confidence: { $ref: '#/components/schemas/Confidence' }, suppressed: { type: boolean } } } }
        chart_data: { type: object, additionalProperties: true }
        generated_at: { type: string, format: date-time }
        client_signature: { type: [string, 'null'], description: Optional Ed25519 signature by a customer-held key (V2) }
    Job:
      type: object
      properties:
        id: { type: string }
        kind: { type: string }
        status: { type: string, enum: [queued, running, succeeded, failed, cancelled] }
        progress: { type: integer, minimum: 0, maximum: 100 }
        stage: { type: string }
        result_ref: { type: [string, 'null'] }
        error: { $ref: '#/components/schemas/Problem' }
        created_at: { type: string, format: date-time }
        finished_at: { type: [string, 'null'], format: date-time }
    EvidencePack:
      type: object
      properties:
        id: { type: string }
        run_id: { type: string }
        status: { type: string, enum: [building, ready, failed] }
        files: { type: array, items: { type: object, properties: { format: { type: string }, url: { type: string, format: uri }, sha256: { type: string }, expires_at: { type: string, format: date-time } } } }
        seal_ids: { type: array, items: { type: string } }
    LedgerEvent:
      type: object
      properties:
        id: { type: string }
        seq: { type: integer }
        event_type: { type: string, example: run.completed }
        subject_type: { type: string }
        subject_id: { type: string }
        actor: { type: string, description: "usr_… | key_… | system" }
        occurred_at: { type: string, format: date-time }
        payload_hash: { type: string }
        prev_hash: { type: string }
        event_hash: { type: string }
        payload: { type: [object, 'null'], description: Omitted if crypto-shredded }
    LedgerSeal:
      type: object
      properties:
        id: { type: string }
        seal_date: { type: string, format: date }
        first_seq: { type: integer }
        last_seq: { type: integer }
        merkle_root: { type: string }
        prev_root: { type: string }
        signature_b64: { type: string }
        key_id: { type: string }
        tsa_token_b64: { type: [string, 'null'] }
    InclusionProof:
      type: object
      properties:
        event: { $ref: '#/components/schemas/LedgerEvent' }
        leaf_index: { type: integer }
        path: { type: array, items: { type: object, properties: { side: { type: string, enum: [L, R] }, hash: { type: string } } } }
        seal: { $ref: '#/components/schemas/LedgerSeal' }
    ReasonClaim:
      type: object
      required: [reason_code, feature, direction, rank]
      properties:
        reason_code: { type: string, example: R-DTI-HIGH }
        feature: { type: string }
        direction: { type: string, enum: [increase, decrease] }
        rank: { type: integer, minimum: 1, maximum: 4 }
    Notice:
      type: object
      properties:
        id: { type: string }
        external_ref: { type: string }
        status: { type: string, enum: [pending, issued, revoked, failed] }
        locale: { $ref: '#/components/schemas/Locale' }
        short_url: { type: string, format: uri }
        reasons: { type: array, items: { $ref: '#/components/schemas/ReasonClaim' } }
        faithfulness: { type: object, properties: { status: { type: string, enum: [verified, template_fallback] }, checks: { type: array, items: { type: string } } } }
        ledger_event_id: { type: string }
        issued_at: { type: string, format: date-time }
    PublicNotice:
      type: object
      properties:
        org_display_name: { type: string }
        decision_title: { type: string }
        reasons_text: { type: array, items: { type: string } }
        next_step_text: { type: [string, 'null'] }
        locale: { $ref: '#/components/schemas/Locale' }
        available_locales: { type: array, items: { $ref: '#/components/schemas/Locale' } }
        audio_url: { type: [string, 'null'] }
        contact_text: { type: string }
        issued_on: { type: string, format: date }
        verification: { type: object, properties: { event_hash: { type: string }, seal_date: { type: [string, 'null'] } } }
    ApiKey:
      type: object
      properties: { id: { type: string }, name: { type: string }, prefix: { type: string, example: tsk_live_Ab12 }, scopes: { type: array, items: { type: string } }, created_by: { type: string }, last_used_at: { type: [string, 'null'], format: date-time }, expires_at: { type: [string, 'null'], format: date-time } }
    Usage:
      type: object
      properties:
        period: { type: string }
        plan: { type: string }
        meters:
          type: array
          items: { type: object, properties: { meter: { type: string, enum: [evidence_runs, notices_issued, rows_processed, llm_tokens, storage_gb] }, used: { type: number }, limit: { type: [number, 'null'] } } }
```
