# 00 — Current State Analysis

> Status: written 2026-11-20 from a full read of the repository on branch `dev`.
> All findings below were verified in code, or by running the tests and linters.
> When a finding comes from reading code rather than from running it, it says so.

---

## 1. What Trust-AI does today, in plain language

Trust-AI, branded **Trustara AI** in the UI, is a web workbench for people who build
**tabular machine-learning models** (spreadsheets of rows and columns, for example loan
applications, patient records, or HR data). A user can:

1. Upload a CSV or Excel file, or load a bundled benchmark dataset (Adult, COMPAS, German Credit, and others).
2. Get a **data health report**: missing values, outliers, duplicates, type problems, label imbalance, and a 0–100 health score. The data can then be auto-cleaned in a conservative or aggressive mode.
3. Run **automatic exploratory analysis** (patterns, correlations, anomalies, key drivers) and ask questions about the data in plain English. Simple questions are answered with regex rules; open-ended ones go to a local LLM through Ollama.
4. **Train a model automatically.** The system tries Logistic Regression, Decision Tree, Random Forest, XGBoost, and LightGBM (or the regression equivalents) and picks the best one.
5. See **explanations**: global feature importance, SHAP values, and per-prediction explanations.
6. Run **fairness analysis**: per-feature bias amplification, "fair feature selection" with a Pareto frontier, a counterfactual-fairness check, and class-imbalance detection.
7. Use the **Temporal Explainer**, which tracks how SHAP feature rankings change across training checkpoints and flags "critical moments" when the ranking shifts (Kendall τ < 0.70).
8. Get a **Continuous Trust Score (CTS)**: a weighted 0–100 average of data quality (25%), model performance (25%), explainability (20%), fairness (15%), and user confidence (15%).
9. View an **audit trail** of uploads, cleaning, training, and predictions, plus a compliance summary.
10. **Export** a trained model as a portable zip containing the scikit-learn estimator, the preprocessing, `predict.py`, and a model card.

The repository is also a **research workspace** for an IEEE paper on explanation drift. `scripts/`, `results/`, `submission/`, `synthetic_benchmark_release/`, `notebooks/`, and `data/` (2.2 GB) hold that work. Research and product code are mixed in one repo.

**What it is not:** it does not verify LLM outputs, check facts, or monitor production traffic in real time. "Trust" here means trust in *tabular model decisions*.

---

## 2. Architecture

```mermaid
flowchart LR
    subgraph Browser
        FE[Next.js 16 app<br/>15 routes, React 19, Tailwind 4<br/>JWT in localStorage]
    end
    subgraph Backend["FastAPI (1 uvicorn worker)"]
        R[Routers: auth, projects, data, eda,<br/>models, fairness, temporal, trust,<br/>audit, visualizations]
        TP[ThreadPool run_cpu_bound<br/>CPU_WORKER_THREADS=4]
        MEM[(In-process state:<br/>auditors dict, trust_monitors dict,<br/>temporal_explainers dict, model_cache)]
        ENG[src/ engine:<br/>health checker, EDA, model builder,<br/>SHAP, fairness, temporal, trust calc]
    end
    PG[(PostgreSQL 16<br/>12 tables declared, 5 used)]
    RD[(Redis 7<br/>trust history, alerts, SHAP list)]
    FS[(Local disk:<br/>outputs/datasets/*.parquet<br/>models/saved/*.joblib<br/>outputs/audit_logs/*.json)]
    S3[(S3/MinIO — optional,<br/>USE_CLOUD_STORAGE=false default)]
    OL[Ollama llama3 — optional]

    FE -->|REST + Bearer JWT| R
    R --> TP --> ENG
    R --> MEM
    R --> PG
    R --> RD
    R --> FS
    R -.-> S3
    ENG -.->|EDA Q&A fallback| OL
```

Deployment assets: `docker-compose.yml` (postgres, redis, backend, frontend, plus an optional
ollama profile), `k8s/` manifests (single replica, ReadWriteOnce PVC, `Recreate` strategy),
Azure overlays in `k8s/azure/`, `deploy.ps1`, `run.ps1`, and a separate unauthenticated
public demo in `demo/` (FastAPI + inline HTML, deployed to AWS Lightsail).

---

## 3. Tech stack and versions (verified)

| Layer | Technology | Version (installed / pinned) |
|---|---|---|
| Frontend | Next.js (App Router, `output: standalone`) | 16.1.1 |
| | React / React DOM | 19.2.3 |
| | TypeScript | ^5 (typecheck passes) |
| | Tailwind CSS | ^4 |
| | Charts | **both** Recharts ^3.6 and Plotly (`plotly.js-basic-dist-min` ^3.3) |
| | HTTP | axios ^1.13 |
| | Node (local) | 24.21 (Docker image uses node:20-alpine) |
| Backend | Python | 3.12 local venv, 3.11 in Docker |
| | FastAPI / Uvicorn | 0.129.1 / 0.41.0 |
| | Pydantic | 2.12.5 |
| | SQLAlchemy (async) + asyncpg | 2.0.46 / 0.31.0 |
| | pandas / numpy | 2.3.3 / 1.26.4 (pinned `<3`, `<2`) |
| | scikit-learn / xgboost / lightgbm | 1.9.0 / 3.2.0 / 4.6.0 |
| | shap | 0.49.1 |
| | fairlearn | 0.14.0 in local venv, **missing from `backend/requirements.txt`** |
| | Auth | python-jose 3.5, passlib 1.7.4 + bcrypt 4.0.1 |
| | Redis client / Celery | 8.0.1 / 5.6.3 (Celery configured, **never used**) |
| | Plotly + Kaleido (server-side PNG) | 6.5.2 |
| Data | PostgreSQL | 16-alpine |
| | Redis | 7-alpine |
| LLM | Ollama (`llama3`) | optional compose profile |
| Research | torch, fairlearn, pandas 3.x | root `requirements.txt`, which conflicts with the backend pins |

---

## 4. Feature inventory

Legend: ✅ implemented and works · 🟡 partial or limited · 🔴 stub, fake, or broken · ⚫ dead code (not reachable from the UI)

| Feature | Status | Evidence / notes |
|---|---|---|
| Register / login / me (JWT) | ✅ | `api/routes/auth.py`. No email verification, password reset, refresh tokens, or revocation. |
| Login rate limiting | 🟡 | In-process (`src/core/rate_limit.py`), so it does not work across replicas. It **trusts `X-Forwarded-For`**, so a client can rotate the header and bypass lockout. |
| Projects (create/list) | 🟡 | Single owner only. No rename, delete, sharing, or teams. Uploads auto-create projects. |
| Upload CSV/XLSX, max 200 MB | ✅ | Reads the whole file into memory *before* checking size. No Parquet upload despite `config.yaml`. |
| Benchmark loader | ✅ | `src/utils/benchmark_datasets.py`. |
| Data health report + cache | ✅ | `DataHealthChecker`; reports cached in `data_health_reports`. |
| Auto-clean (conservative/aggressive) | ✅ | Creates a child dataset with `parent_file_id`. A pandas chained-assignment FutureWarning at `data_health_checker.py:575` will silently stop working under pandas 3. |
| Drift between two datasets | ✅ | `DriftMonitor` (statistical tests). |
| Schema validation vs another dataset | ✅ | `SchemaValidator`. |
| Data quality report download (MD/HTML) | 🟡 | HTML is built with f-strings and **no escaping**: a column name containing `<script>` produces stored XSS in the downloaded file. |
| Automated EDA | 🟡 | Works, but `/api/eda/analyze` runs **on the event loop** (no `run_cpu_bound`), so a large file freezes the API for every user. |
| Natural-language data Q&A | 🟡 | Regex intents plus an Ollama fallback. Ollama errors are returned verbatim to the user, including the internal URL. |
| AutoML training (5 classifiers / 4 regressors) | 🟡 | Works. **Data leakage:** encoders, medians, and the scaler are fitted on the full dataset *before* the train/test split (`explainable_model_builder.py:163-229`). Categorical features are label-encoded, which imposes a false ordinal order. The classification/regression heuristic is `nunique < 20`. |
| Prediction with explanation | ✅ | SHAP per prediction. Logs raw inputs into the audit JSON (PII risk). |
| Model export bundle | ✅ | Well done: portable, no custom pickles, includes a model card. |
| Fairness: feature analysis, Pareto selection, counterfactual | ✅ | `FairFeatureEngineer`. |
| Fairness: active mitigation (ExponentiatedGradient) | 🟡 | Requires fairlearn, which is **not in `backend/requirements.txt`**, so it is silently unavailable in Docker and k8s. |
| Temporal Explainer | 🟡 | In-app "epochs" are **refits on 20/40/60/80/100% data subsets**, not training epochs. The critical-moment threshold τ<0.70 is not the benchmark's best threshold (0.90). See §8 for the research verdict. |
| Continuous Trust Score | 🟡 | Computes, but is methodologically weak (§8): any missing dimension defaults to **70/100**, and the weighted average **masks fairness failures**. |
| Trust history, trend, alerts | 🟡 | Stored in Redis, falling back to **process memory**. Not in Postgres; the `trust_scores` and `alerts` tables are unused. |
| User feedback on predictions | 🔴 | `POST /api/trust/feedback/{project_id}` returns `"Feedback recorded"` and **discards the input** (`api/routes/trust.py`). The Trust page UI shows a success message, so this is a user-visible fake. |
| Audit trail / lineage / compliance | 🟡 | `TrustAuditor` keeps state in an in-memory dict per process and **overwrites** one JSON file per project on every event. Not append-only, not hash-chained, not signed. The "cryptographically immutable audit trails" claim in `PROJECT_OBJECTIVE.md` and the UI metadata is **false**. The data hash covers only the first 1,000 rows. The compliance score is a count of booleans. |
| `/api/visualizations/*` (7 endpoints) | 🔴⚫ | `temporal-shap` **always returns random numbers** labelled with Adult-dataset feature names. `trust-radar` returns **hardcoded** scores (85/78/82/76/80) and skips the project access check. `trust-breakdown` invents "model performance" from column counts. The frontend `visualizationAPI` exists but **no page uses it**, so this is reachable only through the API. |
| Frontend `getScatter` / `getCorrelation` | 🔴⚫ | Call `/api/data/visualization/*`, which does not exist (404). |
| Celery task queue | ⚫ | `src/core/celery_app.py` is configured; no tasks are defined. |
| S3 storage | 🟡 | Code path exists. Default credentials are `minioadmin`. Off by default. |
| Orphan modules | ⚫ | `pipeline_orchestrator.py`, `utils/version_control.py`, `models/model_cards.py`, `models/baseline_models.py`, `utils/repair_learner.py`, `core/nlp_interface.py`, `preprocessing/auto_cleaner.py`, plus `utils/trust_metrics.py` and `utils/trust_monitor.py` (re-export shims). Not reachable from the API. |
| `ModelService.delete_model` | 🔴 | Calls async methods without `await` (`model_service.py`). It would never work, and nothing calls it. |
| Public demo (`demo/`) | ✅ | Separate app. Notably it already has a **"fairness gate + composite masking warning"**, which is more honest than the main app's CTS. |
| i18n / RTL | 🔴 | None. English only; `lang`/`dir` are not managed. |
| Accessibility | 🟡 | About 40 `aria-*` attributes in total. Not audited. Plotly charts have no text alternatives. |
| Mobile | 🟡 | `viewport` set; layouts not verified on small screens. |
| Billing, orgs, RBAC, SSO, API keys, webhooks | 🔴 | Absent. |
| CI/CD | 🔴 | No `.github/` or any pipeline. |

---

## 5. Data flow (current)

```mermaid
sequenceDiagram
    participant U as User (browser)
    participant A as FastAPI
    participant P as Postgres
    participant D as Local disk
    participant M as Memory/Redis
    U->>A: POST /api/data/upload (multipart)
    A->>A: read whole file, pandas parse
    A->>D: write outputs/datasets/{project}/{id}.parquet
    A->>P: INSERT datasets (+ auto-create project)
    A->>M: TrustAuditor.log_data_upload → rewrite {project}_audit.json
    U->>A: GET /api/data/health/{id}
    A->>D: read parquet
    A->>A: DataHealthChecker (thread pool)
    A->>P: INSERT data_health_reports
    U->>A: POST /api/models/train
    A->>A: auto_build (thread pool) → SHAP
    A->>D: joblib.dump(builder) → models/saved/{id}.joblib
    A->>P: INSERT models
    U->>A: POST /api/trust/calculate
    A->>M: ContinuousTrustMonitor (Redis list or process memory)
```

---

## 6. API list (current, all under `/api`, all except register/login need a Bearer JWT)

| Group | Endpoints |
|---|---|
| auth | `POST /auth/register`, `POST /auth/login` (form, `username`=email), `GET /auth/me` |
| projects | `GET /projects/`, `POST /projects/?name=&description=` |
| data | `POST /data/load-benchmark/{name}`, `POST /data/upload`, `GET /data/health/{file_id}?force=`, `POST /data/clean/{file_id}?aggressive=`, `GET /data/columns/{file_id}`, `GET /data/datasets/{project_id}?cleaned_only=`, `GET /data/summary/{file_id}`, `GET /data/drift/{file_id}/{baseline_id}`, `GET /data/report/{file_id}?format=`, `GET /data/download/{file_id}?fmt=`, `POST /data/validate/{file_id}/{schema_id}` |
| eda | `GET /eda/analyze/{file_id}`, `POST /eda/question/{file_id}?question=`, `GET /eda/visualizations/{file_id}`, `GET /eda/patterns/{file_id}` |
| models | `POST /models/train`, `POST /models/predict`, `GET /models/models?project_id=`, `GET /models/model/{model_id}`, `GET /models/export/{model_id}` |
| fairness | `POST /fairness/analyze-features`, `POST /fairness/select-fair-features`, `POST /fairness/counterfactual-fairness`, `GET /fairness/fairness-report/{file_id}?target=&sensitive_attr=`, `POST /fairness/detect-bias?file_id=&target_column=` |
| temporal | `POST /temporal/track/{model_id}/{epoch}`, `GET /temporal/evolution/{model_id}`, `GET /temporal/critical-moments/{model_id}`, `GET /temporal/consistency/{model_id}` |
| trust | `POST /trust/calculate`, `GET /trust/score/{project_id}`, `GET /trust/trend/{project_id}?days=`, `GET /trust/alerts/{project_id}`, `POST /trust/alerts/{project_id}/{alert_id}/read`, `POST /trust/feedback/{project_id}` (stub), `GET /trust/visualization/dashboard/{project_id}` |
| audit | `GET /audit/report/{project_id}`, `GET /audit/timeline/{project_id}`, `GET /audit/compliance/{project_id}`, `GET /audit/lineage/data/{project_id}/{hash}`, `GET /audit/lineage/model/{project_id}/{hash}` |
| visualizations | 7 endpoints, see §4 (fake data) |
| misc | `GET /` (banner), `GET /health` (DB readiness) |

Inconsistencies: no API versioning; IDs travel in paths, query strings, and bodies
inconsistently; errors use three shapes (`{"detail"}`, `{"error","detail"}`, and plain strings).

---

## 7. Database schema (current)

Declared in `backend/database/schema.sql` and applied at startup by a hand-written SQL
splitter that swallows errors as warnings. No migration tool.

| Table | Used by code? | Key columns |
|---|---|---|
| `users` | ✅ | id serial, email unique, hashed_password, full_name, is_active, is_superuser |
| `projects` | ✅ | project_id varchar(50) unique, user_id FK, name, description |
| `datasets` | ✅ | file_id varchar(50) (8 hex chars in practice), project_id FK, file_path (`local://` or `s3://`), rows, columns, size_bytes, column_names/dtypes/preview JSONB, cleaning metadata |
| `data_health_reports` | ✅ | file_id FK, overall_score, report_data JSONB |
| `models` | ✅ | model_id (8 hex), project_id FK, file_id FK (never set), model_type, problem_type, target_column, feature_columns/performance_metrics JSONB, model_path |
| `predictions`, `trust_scores`, `audit_logs`, `shap_history`, `fairness_metrics`, `user_feedback`, `alerts` | ❌ | Declared, never written |

Problems: one owner per project (no tenancy model); `TIMESTAMP` without time zone; 8-char
random IDs from `uuid4()[:8]` (birthday collision expected at about 65K objects; a collision
would fail the insert *after* the file is written); `migration_add_cleaning_metadata.sql`
duplicates logic already in `schema.sql`; `trustai.db` (SQLite) and `db_dump.txt` are
committed to git.

---

## 8. Honest assessment of the core "innovations"

### 8.1 Continuous Trust Score — weak as designed
* Fixed, arbitrary weights (25/25/20/15/15) with no empirical basis.
* **Missing evidence scores as 70, not "unknown".** A project with no data and no model still gets about 70 (Good).
* **Masking:** a model can fail fairness badly and still score "Good". The repo's own `demo/README.md` documents this (COMPAS, 24.2% racial gap, overall 76.8 = Good).
* Explainability gives 20 "benefit of doubt" points when no history exists, and rewards "top-3 features explain >70%", which measures concentration, not explainability.
* User confidence comes from feedback that the backend never stores.

**Verdict:** keep the *idea* of one summary signal, but replace the weighted average with
**gated controls** (pass / fail / insufficient evidence), where any failed gate dominates.
See `01-product-vision.md`.

### 8.2 Temporal Explainer (Kendall-τ explanation drift) — unvalidated as a detector
In the repo's own benchmark (`results/drift_detection_summary.json`, 225 runs = 15 streams × 3 architectures × 5 seeds):
* At the F1-best threshold (τ=0.90), recall is 1.0, but **all 75 negative-control runs are flagged** (TN=0). It fires on everything.
* The summary's own verdict: **"PSI significantly outperforms Kendall-tau"** (Wilcoxon p=0.031).
* Production uses τ<0.70, a threshold the benchmark shows has much lower recall.
* `submission/README.md` itself says real-data checkpoints "do not pass provenance/chronology checks".

**Verdict:** an interesting research signal, but **not** a product differentiator yet. It must be
re-labelled as "explanation stability (experimental)" and must not drive any verdict until
it beats a PSI baseline on held-out real data.

### 8.3 What is genuinely strong
* A broad, working end-to-end pipeline for tabular ML, larger than most student or early-startup projects.
* Thoughtful security fixes are already in place: IDOR scoping by `user_id` on every data and model read, project-ID path sanitisation, CPU work moved off the event loop, the portable model export, and tests for tenant isolation and CORS.
* An honest research culture: the repo openly records negative results. That is an asset for a trust product.
* The demo's "fairness gate + masking warning" is the right product instinct.

### 8.4 What is weak
* No tenancy, roles, or orgs. Single process with in-memory state, so the app **cannot scale beyond one replica**: audit, trust monitors, the temporal cache, rate limits, and the model cache all live in process memory.
* Audit integrity claims are not backed by the implementation.
* Several fabricated or stub endpoints (§4).
* Model-quality issues (leakage, label encoding) make reported metrics optimistic.
* The repo mixes a product with about 2.2 GB of research data and artifacts. Runtime artifacts are committed (94 `.joblib`, 158 `.parquet`, SQLite DBs, and 41 files under `backend/outputs/`).
* No CI, no migrations, no structured logging (`print` everywhere), no observability.

---

## 9. Bugs, security gaps, tech debt, scalability limits

### 9.1 Security (ordered by severity)
| # | Issue | Where | Severity |
|---|---|---|---|
| S1 | Hardcoded DB password in the default `DATABASE_URL` (`postgres:mugesh@localhost`) | `backend/database/db_manager.py:14-17` | High (credential leak) |
| S2 | k8s Secret committed with values; plaintext in a comment (`trustai_pass`, `change-this-super-secret-jwt-key-256bit`) | `k8s/02-secret.yaml` | High if ever applied unchanged |
| S3 | Global exception handler returns `str(exc)` to clients and **reflects any `Origin`** on error responses | `backend/api/main.py` | Medium (info leak; CORS bypass on errors, mitigated because credentials are not allowed there) |
| S4 | Rate limiter trusts a client-supplied `X-Forwarded-For` | `src/core/rate_limit.py:client_key` | Medium (lockout bypass) |
| S5 | JWT in `localStorage` (XSS-exfiltratable), 24h lifetime, no revocation or refresh | `frontend/lib/auth.ts`, compose `ACCESS_TOKEN_EXPIRE_MINUTES=1440` | Medium |
| S6 | Unescaped HTML reports (stored XSS in downloaded HTML via column names) | `src/utils/report_generator.py`, `src/core/trust_auditor.py:604` | Medium |
| S7 | `joblib.load` of server-side pickles: anyone who can write to the models volume gets RCE | `model_service.py`, `temporal.py` | Medium (needs storage access) |
| S8 | Raw prediction inputs (possible personal data) written into audit JSON forever | `trust_auditor.log_prediction` | Medium (privacy/DPDP/GDPR) |
| S9 | Upload reads the full body before the size check (memory DoS) | `routes/data.py:upload_file` | Medium |
| S10 | Default S3 credentials `minioadmin` | `data_service.py` | Low |
| S11 | Hardcoded Azure IPs in the CORS allowlist | `middleware/cors.py` | Low |
| S12 | Passwords silently truncated to 72 bytes; no strength policy | `src/core/security.py` | Low |
| S13 | No security headers (CSP, HSTS, frame-ancestors) on the frontend | `next.config.ts` | Low |
| S14 | `trust-radar` endpoint has no project access check (it returns constants today) | `routes/visualizations.py` | Low |

### 9.2 Correctness bugs
* B1 Preprocessing leakage before the train/test split (`explainable_model_builder.py:163-229`).
* B2 8-char IDs: collision risk; the file is written before the DB insert can fail.
* B3 `store_model` returns a model_id even if the DB insert failed (the error is only printed), leaving an orphaned file and a broken ID.
* B4 `delete_model` is broken (missing `await`).
* B5 Trust feedback is discarded while the UI reports success.
* B6 Simulated and hardcoded visualization data.
* B7 Temporal tracking labels data-fraction refits as "epochs".
* B8 Audit "data hash" covers only the first 1,000 rows, so two different datasets can share a lineage hash.
* B9 Default 70 scores for missing evidence inflate the CTS.
* B10 fairlearn is missing from the backend requirements, so active mitigation is silently disabled in containers.
* B11 `TrustAuditor` keeps state per process, so two workers overwrite each other's audit JSON (lost updates).
* B12 The frontend calls nonexistent `/api/data/visualization/*` endpoints.
* B13 `/api/eda/analyze` and `/api/eda/patterns` block the event loop.

### 9.3 Tech debt
* `sys.path.append` hacks in every router; duplicated imports; `print` instead of logging.
* Three error formats; no response models on most endpoints.
* Schema applied by a hand-rolled SQL splitter; no Alembic.
* Plotly and Kaleido server-side image generation, plus two chart libraries on the client.
* 137 ESLint errors in the frontend (mostly `no-explicit-any`). `tsc` passes.
* Research and product code share one repo and two conflicting `requirements.txt` files (pandas 3 vs pandas<3).
* About 200 committed runtime artifacts.

### 9.4 Scalability limits
* **Hard limit: one replica.** In-process dicts hold audit, trust monitors, temporal explainers, rate limits, and the model cache; the k8s PVC is ReadWriteOnce with the `Recreate` strategy.
* CPU jobs run in the API process (4 threads). One large training job degrades the API; there is no queue, retry, or cancellation.
* Whole datasets are loaded into pandas memory for every request (no column projection, no sampling policy). The pod has a 4 Gi limit.
* An unbounded `model_cache` grows until OOM.

### 9.5 Tests (verified 2026-11-20)
* Backend: `pytest` → **92 passed, 1 skipped, 63 warnings in 59.8s**. Mostly unit tests of the engine plus isolation and CORS tests. The only end-to-end workflow test is skipped ("requires live database").
* Frontend: no test runner configured. `tsc --noEmit` passes; `eslint` reports **137 errors**.
* No load tests, no e2e (Playwright), no AI-quality regression suite, no CI.

---

## 10. Open questions (and the decision taken meanwhile)

| # | Question | Decision taken for planning, with reason |
|---|---|---|
| Q1 | Is the research paper still active, and must `scripts/` and `results/` stay byte-stable? | Assume yes. Plan to **move research to `research/`** (or a separate repo) without modifying it, so product work cannot break reproducibility. |
| Q2 | Product name: Trust-AI or Trustara? | Use **Trustara** for the product (already the UI brand); keep `Trust-AI` as the repo name. |
| Q3 | Is the Azure/Lightsail deployment live for real users? | Assume no production users, so breaking API changes are acceptable behind `/v1`. Keep `/api/*` working until M3. |
| Q4 | Is committed `backend/outputs/` data personal data? | Treat it as possibly personal. Plan to untrack it (`git rm --cached`) and purge it from history before going public. |
| Q5 | Team size and budget? | Assume **1–2 engineers with AI agents and under $300/month infrastructure** for the first 6 months. Estimates in `07` use this. |
| Q6 | Target market? | Proposed in `01`: **credit/lending decision models, India-first, globally portable**. Needs your confirmation. |
