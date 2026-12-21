# 07 — Implementation Plan

> Ordered milestones with task IDs, dependencies, acceptance criteria (AC), and effort.
> Effort = **ideal engineer-days** for one engineer working with an AI coding agent. Add a 30% buffer for calendar planning.
> Rule: a milestone is **done** only when every AC passes **and** `make check` (lint + types + tests) is green in CI.
> Feature IDs (`FR-…`) refer to `02-feature-roadmap.md`.

## 0. Global definitions

* `make check` = `ruff check` + `ruff format --check` + `mypy --strict` (engine, verifier) / `mypy` (backend) + `pytest` + `npm run lint` + `npm run typecheck` + `npm test` (Vitest) once frontend tests exist.
* "Ledger event emitted" means a row exists in `ledger_events` with the given `event_type` and a correct chain link (tested with `assert_chain_valid(org_id)`).
* Every new endpoint must have: Pydantic request/response models, an RBAC permission, an isolation test, and a contract test via schemathesis.
* Every task ends with docs updated in the same commit when behaviour differs from the docs.

## 1. Milestone overview

| Milestone | Theme | Effort (days) | Depends on |
|---|---|---|---|
| **M0** | Stop the bleeding: safety and honesty fixes | 6 | — |
| **M1** | Foundations: repo layout, config, Alembic, logging, CI | 10 | M0 |
| **M2** | Identity: orgs, RBAC, sessions, API keys, RLS | 13.5 | M1 |
| **M3** | Engine package + jobs + object storage; legacy API retired | 16.5 | M1, M2 |
| **M4** | Policies and gated controls (CTS replaced) | 11 | M3 |
| **M5** | Evidence Ledger + packs + verifier | 12 | M2, M4 |
| **M6** | Local Runner (CLI/SDK) | 7 | M4, M5 |
| **M7** | Decision Notices + i18n + accessibility | 13 | M3, M4, M5 |
| **M9** | Autonomous Validation Agent + Autonomous Data Analyst (FR-023/024/025) | 14 | M4, M5, M7 |
| **M8** | Billing, metering, hardening, launch (runs after M9) | 10 | M2–M7, M9 |
| **MVP total** | | **≈ 113 days** (≈ 7 months calendar for one engineer with the 30% buffer; ≈ 4 months for two working in parallel) | |

---

## M0 — Stop the bleeding (no new features)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M0-01 | Remove fabricated visualizations | — | `backend/api/routes/visualizations.py` deleted and unregistered; `visualizationAPI`, `getScatter`, `getCorrelation` deleted from `frontend/lib/api.ts`; `DynamicVisualization.tsx` deleted if unused; Kaleido removed from requirements; tests green | 0.5 |
| M0-02 | Make user feedback real or remove it | — | `POST /api/trust/feedback/{project_id}` inserts into `user_feedback` (validates rating 1–5 and that `prediction_id` belongs to the project), **or** the Trust page feedback UI is removed. Chosen: **persist** it. A test asserts the row exists | 0.5 |
| M0-03 | Remove hardcoded secrets | — | `db_manager.py` has no default credentials (missing `DATABASE_URL` → startup error outside `ENVIRONMENT=test`); `data_service.py` has no `minioadmin` defaults; `k8s/02-secret.yaml` replaced by `02-secret.example.yaml` with empty values + README note; gitleaks run is clean on the working tree | 0.5 |
| M0-04 | Safe error handling | — | The global exception handler returns `{"detail":"Internal server error","request_id":…}` without `str(exc)` and without reflecting `Origin`; the error is logged with a stack trace; test asserts no exception text in the 500 body | 0.5 |
| M0-05 | Rate-limiter client IP | — | `client_key` uses `request.client.host` unless `TRUSTED_PROXY_HOPS>0`, in which case it takes the address that many hops from the right of `X-Forwarded-For`; test: a spoofed XFF does not reset the lockout | 0.5 |
| M0-06 | Upload size guard | — | Size is checked from `Content-Length` and while streaming in chunks; > limit → 413 before full read; test with a 201 MB stream does not allocate more than 210 MB (measured with tracemalloc) | 0.5 |
| M0-07 | Escape HTML reports | — | `report_generator.py` and `trust_auditor` HTML use Jinja2 with `autoescape=True`; test: a column named `<script>alert(1)</script>` appears escaped | 0.5 |
| M0-08 | Fix training leakage | — | Preprocessing is fitted on the train split only (sklearn `Pipeline`/`ColumnTransformer` with `OneHotEncoder(handle_unknown="ignore", max_categories=50)` for nominal features); test: scaler mean equals the train-only mean; existing explainability tests updated and green | 1 |
| M0-09 | Honest labels | — | Temporal UI and API say "data-fraction checkpoints", not "epochs"; Temporal page shows an "Experimental — not validated against PSI baseline" banner; `PROJECT_OBJECTIVE.md` and UI metadata no longer claim "cryptographically immutable" or "fully on-premise"; CTS shows "no evidence" instead of defaulting to 70 (`trust_monitor.calculate_current_trust` passes `None`, and the calculator renormalises weights over available dimensions and returns `coverage`) | 1 |
| M0-10 | Add fairlearn to backend requirements; fix pandas chained assignment at `data_health_checker.py:575` | — | `pip install -r backend/requirements.txt` in a clean venv → active mitigation test runs (not skipped); no FutureWarning in the test run | 0.25 |
| M0-11 | Untrack runtime artifacts | — | `git rm --cached` for `backend/data/processed/`, `backend/models/saved/`, `backend/models/temporal/`, `backend/outputs/`, `backend/database/trustai.db`, `backend/db_dump.txt`, `test_data/*.db`; `.gitignore` covers them; **no history rewrite yet** (M8-09) | 0.25 |
| **M0 exit** | | | All of the above; `pytest` green; frontend lint error count does not increase | |

> **M0 status (2026-12-20): done.** Deviations: M0-07 escapes with `html.escape` on every interpolated value instead of Jinja2 (same guarantee, tested); M0-08 keeps per-column label encoding fitted on the training split only (no leakage, tested) and moves one-hot encoding to the engine's train API (M3-02); the gitleaks run moves to CI (M1-08) because the binary is not installed locally — a pattern scan of the working tree was clean. Found during the M0 end-to-end run and fixed: `pyarrow<20` and `xgboost<3.1` pins (uploads and SHAP-on-XGBoost failed), training with temporal tracking called a missing method, EDA count/aggregate questions are now computed.

## M1 — Foundations

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M1-01 | Move research to `research/` | M0 | `scripts/`, `results/`, `submission/`, `synthetic_benchmark_release/`, `notebooks/`, `data/`, `docx/`, paper docs (`docs/IEEE_*`, `docs/*Chapter*`, `docs/paper.md`, `docs/research_paper.md`, `docs/report.md`, etc.), root scratch scripts and `requirements.txt` moved with `git mv`; `research/README.md` explains reproduction; `REPRODUCE.md` paths updated; scripts still run (`python research/scripts/evaluate_drift_detection.py --help` works) | 1 |
| M1-02 | Backend restructure to `backend/app/` | M0 | Package layout as in `03`, §3; no `sys.path.append`; `uvicorn app.main:app` starts; legacy routers mounted under `/api` from `app/api/legacy/`; all existing tests pass | 2 |
| M1-03 | Typed config | M1-02 | `app/config.py` with `pydantic-settings`; every env var documented in `.env.example` with a description; startup fails fast on missing required vars in `production` | 0.5 |
| M1-04 | Structured logging + request IDs | M1-02 | structlog JSON; `X-Request-ID` accepted or generated and echoed; no `print(` left in `backend/app` (enforced by a ruff rule) | 1 |
| M1-05 | Alembic | M1-02 | `alembic upgrade head` on an empty DB creates the legacy schema (baseline migration `0000_legacy` = current `schema.sql`); `init_db()` SQL splitter removed | 1 |
| M1-06 | Python tooling | M1-02 | `uv` with `pyproject.toml` + `uv.lock` for backend and engine; ruff + mypy configured; `make check` target | 1 |
| M1-07 | Frontend tooling | — | Fix the 137 ESLint errors (`no-explicit-any` → real types); Vitest set up with one component test; Playwright set up with one smoke test (login page renders) | 2 |
| M1-08 | CI pipeline | M1-06, M1-07 | `.github/workflows/ci.yml`: backend (Postgres 16 + Redis 7 service containers) lint/type/test; frontend lint/type/test/build; gitleaks; pip-audit; npm audit (high); licence check with the allowlist from `03`, §10; runs in under 15 min | 1 |
| M1-09 | OpenAPI export | M1-02 | `make openapi` writes `backend/openapi/v1.yaml`; CI fails if it is out of date | 0.5 |
> **M1 exit, compose part (2026-12-21): verified.** `docker compose up --build` brings up postgres, redis, minio (+ bucket init), backend, worker-heavy, worker-light, beat and frontend, all healthy; the 4 Playwright journeys pass against it; the heavy worker runs as uid 1000 on a read-only FS; `--scale worker-heavy=2` passes. Fixes found: MinIO images and binaries are no longer published (built from source in `deploy/minio/`), the backend bind mount was refused by Docker Desktop and hid the image code (moved to `docker-compose.dev.yml`), workers/beat inherited an HTTP health check (now Celery ping / none), host ports are configurable.

> **M1-01 (2026-12-21): done.** Research moved to `research/` with pure git renames (uncommitted research edits kept in the working tree); scripts unchanged — they resolve `ROOT=research/` and reach the backend through the `research/backend` link. Root scratch files → `research/scratch/`; deployment → `deploy/`; `run.ps1` → `dev/`; `PROJECT_OBJECTIVE.md` → `docs/`.

| **M1 exit** | | | CI green on `dev`; `docker compose up` works with the new layout | |

> **M1 status (2026-12-20): done except M1-01, and two exit checks pending.** Done: M1-02 (`backend/app/`, legacy routes in `app/api/legacy/`, no `sys.path` hacks), M1-03 (`app/config.py`), M1-04 (structlog JSON + `X-Request-ID`; ruff T20 bans `print` in `app/`), M1-05 (Alembic baseline `0000_legacy` on asyncpg, applied at startup under an advisory lock; the SQL splitter and the Postgres init-script mounts are gone), M1-06 (`pyproject.toml`, ruff, strict mypy on new modules, `make check`), M1-07 (0 ESLint errors via typed API responses in `frontend/lib/types.ts`; Vitest + Playwright smoke), M1-08 (`.github/workflows/ci.yml`), M1-09 (`make openapi`). Deviations: pip + `requirements*.txt` instead of `uv` (uv is not installed on the dev machine); `ruff format --check` not enforced yet (reformatting the legacy code would bury real diffs). **M1-01 is blocked**: `scripts/`, `results/`, `data/` and the paper docs have uncommitted research changes (including deleted benchmark CSVs) that the owner must commit or discard before the `git mv`. **Pending exit checks**: CI has not run yet (no GitHub remote for this repo is configured besides the backup), and `docker compose up` was not run (Docker is not running on the dev machine). Also done while here: Plotly replaced by Recharts (CLAUDE.md rule), every chart has a data table, dependency audit clean (NumPy 2, pyarrow 23, PyJWT), licence allowlist enforced in CI.

## M2 — Identity and tenancy (FR-002, FR-003, FR-018 keys)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M2-01 | Migration `0001_v1_core` (identity tables) | M1-05 | Tables `users`(new columns), `sessions`, `email_tokens`, `orgs`, `memberships`, `invitations`, `api_keys`, `idempotency_records` exactly as in `05`, §3.1; last-owner trigger tested | 1.5 |
| M2-02 | ID encoding | M2-01 | `app/core/ids.py`: uuid7 generation; `encode(prefix, uuid)` / `decode(prefix, str)`; wrong prefix → `resource.not_found`; property tests (hypothesis) round-trip | 0.5 |
| M2-03 | Password hashing | M2-01 | Argon2id (`argon2-cffi`, m=64 MiB, t=3, p=1); bcrypt legacy hashes verified then rehashed; minimum length 12; no truncation | 0.5 |
| M2-04 | Sessions + CSRF | M2-01 | `/v1/auth/login`, `/logout`, `/me` per spec; `__Host-` cookies; idle 12h, absolute 7d; rotation of the token every 1h of activity; CSRF double-submit on mutating requests; tests for expiry, rotation, CSRF failure | 2 |
| M2-05 | Registration, email verification, password reset | M2-04 | Endpoints per spec; responses identical for existing and new emails; email via a pluggable `Mailer` (console in dev, SMTP/provider in prod); tokens single-use and expiring (24h verify, 1h reset); a password reset revokes all sessions | 1.5 |
| M2-06 | TOTP 2FA | M2-04 | `pyotp`; enrolment + confirm + login with code; 10 recovery codes (hashed); tests | 1 |
| M2-07 | Orgs, memberships, invitations, RBAC | M2-04 | Endpoints per spec; `require(permission)` dependency; RBAC matrix test auto-generated from the router; first login of a legacy user creates a personal org (also done by the backfill) | 2 |
| M2-08 | RLS | M2-07 | RLS on all tenant tables; `SET LOCAL app.org_id` per transaction; test: a raw query without the setting returns 0 rows; a test with the wrong org returns 0 rows | 1 |
| M2-09 | API keys | M2-07 | Create/list/revoke; `tsk_live_…`/`tsk_test_…` format; SHA-256 stored; scopes enforced; `last_used_at` updated at most once per minute | 1 |
| M2-10 | Redis rate limits | M2-04 | Replace the in-process limiter with a Redis sliding window shared across replicas; limits per `04`, §1; `RateLimit-*` headers | 0.5 |
| M2-11 | Frontend auth migration | M2-04, M2-07 | Remove `localStorage` tokens; axios `withCredentials`, CSRF header; org switcher in the sidebar; invitation accept page; 2FA settings page; Playwright: register → verify (dev mail catcher) → login → create org → invite | 2 |
| **M2 exit** | | | Isolation + RBAC suites green; two orgs in one DB cannot see each other through any endpoint | |

> **M2 status (2026-12-20): done.** Migration `0001_v1_core` (identity tables, last-owner trigger, immutable region, RLS under role `trustara_app` with SECURITY DEFINER token lookups); `/v1` auth, me, orgs, members, invitations, API keys, healthz/readyz; Argon2id with bcrypt upgrade; cookie sessions (12 h idle, 7 d absolute, hourly rotation) with HMAC CSRF tokens; TOTP + 10 recovery codes; Redis sliding-window limits with in-memory fallback; idempotent `POST /v1/orgs`. Frontend: no tokens in localStorage, cookie + CSRF + `Trustara-Org`, org switcher, Settings (2FA, members, invitations, API keys, new org), verify-email / reset-password / invitation pages; Playwright journey register → verify → login → create org → invite passes. The legacy JWT `/api/auth/*` was removed (it bypassed verification and 2FA); legacy `/api` routes now use the session cookie. Deviations: users keep the integer PK until the M3-08 backfill (`users.uid` is the public `usr_` id); the app still connects as the table owner, so RLS is enforced only when deployed with a `trustara_app` member role (documented; tested with `SET ROLE`); personal-org backfill for legacy users happens at first login, the bulk backfill is in M3-08.

## M3 — Engine package, jobs, object storage (FR-005/006/007/008/009)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M3-01 | Create `engine/` package | M1-06 | `trustara-engine` installable (`uv pip install -e engine`); modules moved from `backend/src` per `03`, §3 with imports updated; backend depends on the engine; orphan modules (list in `00`, §4) deleted unless used; engine has **no** FastAPI/SQLAlchemy imports (import-linter contract) | 3 |
| M3-02 | Deterministic core API | M3-01 | `engine.profile(df, config)`, `engine.train(df, spec)`, `engine.explain(model, df)`, `engine.fairness(y_true, y_pred, groups, config)` are pure, seeded, and documented; golden-file tests on the Adult and German Credit samples produce byte-identical JSON across two runs | 2 |
| M3-03 | Model adapters | M3-01 | Load sklearn joblib (sandbox only), XGBoost JSON, LightGBM text, ONNX (`onnxruntime`), and prediction-only frames behind one `ModelAdapter` protocol (`predict`, `predict_proba`, `feature_names`, `explain`); tests per format with fixture models | 2 |
| M3-04 | Storage abstraction | M1-03 | `StorageBackend` with `s3` (boto3) and `local` (dev/test) implementations; presigned PUT/GET; multipart for > 100 MB; MinIO in docker-compose; per-object envelope encryption helper (`data_keys`) | 1.5 |
| M3-05 | Migration `0002_v1_data` | M2-01 | `projects`, `datasets`, `dataset_profiles`, `models`, `model_versions`, `jobs`, `data_keys`, `usage_events`, `alerts` per `05` | 1 |
| M3-06 | Celery workers | M3-05 | `app/workers/celery_app.py` with queues `heavy`, `light`, `llm`; `jobs` lifecycle (queued → running → succeeded/failed/cancelled), progress updates, cancellation via revoke + cooperative check; compose services `worker-heavy`, `worker-light`, `beat`; heavy-worker container runs as non-root with a read-only FS | 2 |
| M3-07 | `/v1` projects, datasets, models, jobs endpoints | M3-04, M3-06 | Per `04`; upload flow end-to-end (presign → PUT → complete → profile job → profile endpoint); BYO model upload and train flows; Playwright e2e for upload + profile | 3 |
| M3-08 | Legacy backfill + retire `/api/*` | M3-07 | Migration `0003_backfill_legacy` per `05`, §7, run against a copy of the dev DB; the frontend uses only `/v1`; legacy routers deleted; legacy tables dropped in `0004`; in-memory dicts (`auditors`, `trust_monitors`, `temporal_explainers`, `model_cache`) gone (grep test) | 2 |
> **M3-01 (2026-12-20): done.** `engine/src/trustara_engine/{data,models,explain,fairness,drift,trust}` + `serialization`; installed with `pip install -e engine` and copied into the backend image (build context = repo root). App-side modules moved to `backend/app` (legacy auditor/monitor/report generator, concurrency, Ollama client). Orphans deleted (celery_app, nlp_interface, baseline_models, explainer, model_cards, auto_cleaner, trust_metrics, utils/trust_monitor, version_control, visualization/*). The EDA assistant takes an injected LLM callable instead of calling Ollama. Purity is enforced by an AST test rather than import-linter (one dependency fewer). Deviation: `backend/src/` keeps research-only modules and alias stubs so `scripts/` reproduce unchanged (rule 10) until M1-01.

> **M3-02 … M3-07 (2026-12-21): done.** M3-02 `trustara_engine.api` (profile/train/explain/fairness, canonical JSON, golden + rerun tests). M3-03 `models/adapters.py` (sklearn joblib behind `allow_pickle`, XGBoost JSON, LightGBM text, ONNX, prediction frames). M3-04 `app/storage` (local + S3/MinIO, presigned PUT/GET, multipart, envelope encryption; MinIO in compose). M3-05 migrations `0002_v1_data` (schema `core`) + `0003_model_version_size`. M3-06 `app/workers` + `app/jobs` (queues heavy/light/llm, lifecycle in `core.jobs`, revoke + cooperative cancel, compose `worker-heavy` read-only non-root, `worker-light`, `beat`). M3-07 `/v1` projects, datasets (presign → PUT → `:complete` → profile job → `/profile`), models, versions (upload → `:complete` → validate job; train job; predictions-only), jobs. SHA-256 verification runs in the worker (rule 5). Not yet: `:clean`, `:export` (they stay on the legacy API until M3-08), Playwright upload e2e (comes with the frontend move in M3-08).

> **M3-08 (2026-12-21): done as a bridge (founder decision 2026-12-21).** The analysis pages (Explore, Build Model, Explain, Temporal, Fairness, Trust, Audit) have no /v1 replacement until M4–M7, so the legacy `/api` stays mounted for them instead of being deleted. Done: migration `0004_backfill_legacy` (personal orgs for legacy users; legacy projects → `core.projects.legacy_id`); `app/services/bridge.py` mirrors every /v1 project into `public.projects` and registers every profiled /v1 dataset in `public.datasets` with `file_path = core://<storage key>` (the legacy loader reads it from object storage — no copies); the four per-process caches are gone (grep test); the frontend Projects page, header project switcher and Upload page use /v1 (presigned upload, profiling job, column summary). **Exit check:** two API replicas + two Celery workers on one Postgres/Redis/storage, every request alternating replicas — register → verify → login → project → upload → profile job → train job → legacy pages on the bridged dataset — all pass (run as processes; `docker compose --scale` not run because Docker is unavailable on the dev machine). Still legacy: `:clean`, `:export`, benchmark loading; legacy tables are dropped (`0005`) once M4–M7 replace the analysis pages. Bridge limitation: legacy pages see a bridged dataset only for its uploader (legacy ownership is per user).

| **M3 exit** | | | Two API replicas + two workers behind compose work correctly with no sticky sessions (e2e run against `--scale api=2`) | |

## M4 — Policies and gated controls (FR-010, FR-011)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M4-01 | Policy schema + parser | M3-01 | Pydantic models for the YAML in `05`, §6; JSON Schema exported to `engine/schemas/policy-v1.json`; invalid specs return precise errors (path + message) | 1.5 |
| M4-02 | Metric registry with CIs | M4-01 | All MVP metrics from `05`, §6; bootstrap (seeded) and Wilson intervals; fairness metrics match fairlearn's reference values to 1e-9 on fixtures; minimum-detectable-effect calculation for ratio and difference metrics | 3 |
| M4-03 | Verdict engine | M4-02 | The normative algorithm in `05`, §6 implemented; table-driven tests covering every branch (≥ 30 cases), including small groups → INSUFFICIENT_EVIDENCE and exceptions → ERROR | 1.5 |
| M4-04 | Templates `generic-fairness@1.0.0`, `rbi-credit@1.0.0` (draft) | M4-01 | Stored in `engine/policies/`; each control has `regulation_refs`; marked `review_status: draft` and labelled "Draft – not legal advice" in the UI | 1 |
| M4-05 | Migration `0003_v1_runs` + `/v1/policies`, `/v1/evidence-runs` (hosted) | M4-03, M3-06 | Endpoints per `04`; `run_evidence` task; results in `control_results`; overall verdict; `legacy_trust_score` only when all blocking controls pass | 2 |
| M4-06 | Runs UI | M4-05 | New "Evidence" page: gates list grouped by verdict, CI bars with accessible data tables, reasoning text, regulation refs; the old Trust page replaced; review (approve/reject) for the Reviewer role | 2 |
| **M4 exit** | | | COMPAS sample with `generic-fairness` → FAIR-001 FAIL for race (matches `demo/` expectations); a 40-row subgroup → INSUFFICIENT_EVIDENCE; e2e green | |

## M5 — Evidence Ledger, packs, verifier (FR-012/013/014)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M5-01 | Canonical JSON + hashing | M3-01 | RFC 8785 implementation in `engine/evidence/jcs.py` passing the RFC test vectors; SHA-256 helpers | 1 |
| M5-02 | Ledger tables + append service | M2-08 | Migration for `ledger_heads`, `ledger_events`, `ledger_seals`, `signing_keys`; `ledger.append(org_id, event)` serialised per org; DB trigger blocks UPDATE/DELETE (tested); 1,000 concurrent appends from 10 threads produce a gap-free valid chain | 2 |
| M5-03 | Emit events everywhere | M5-02 | Events for: user login, member/role change, API key create/revoke, dataset uploaded/deleted, model version created, policy versioned, run started/completed, control evaluated, run reviewed, pack exported, notice issued/revoked; a test lists the expected event types per e2e flow | 1.5 |
| M5-04 | Org signing keys | M5-02 | Ed25519 key generated at org creation; private key envelope-encrypted with `APP_MASTER_KEY`; `/v1/orgs/{id}/signing-keys`; rotation command `trustara-admin rotate-key --org` | 1 |
| M5-05 | Sealing | M5-04 | Celery beat daily seal + `/v1/ledger/seals:force`; Merkle tree (RFC 6962 style, domain-separated leaf/node hashes); optional RFC 3161 TSA (`TSA_URL` env, off by default in dev); inclusion proof endpoint | 2 |
| M5-06 | Evidence pack builder | M5-05, M4-05 | PDF (WeasyPrint, BSD) + JSON zip: run summary, gates, CIs, charts as tables, model card, dataset/model fingerprints, inclusion proofs, seals, public keys; locale-aware; deterministic JSON part (same inputs → same bytes) | 2.5 |
| M5-07 | `trustara-verify` | M5-06 | Separate package in `verifier/` (Apache-2.0); `trustara-verify pack.zip` checks hashes, chain links, Merkle paths, signatures, TSA token; exit 0/1; tests with tampered packs (edited metric, removed event, wrong key) each fail with a clear message; works offline | 1.5 |
| M5-08 | Daily chain verification job | M5-05 | Beat task verifies each org's chain incrementally; mismatch → SEV1 alert + appends frozen for that org | 0.5 |
| **M5 exit** | | | A pack downloaded from the UI verifies offline on a clean machine with only `pip install trustara-verify` | |

## M6 — Local Runner (FR-019)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M6-01 | CLI skeleton | M4-03 | `trustara` entry point (Typer); commands `login`, `run`, `notices`, `verify` (delegates to the verifier), `policy validate`; API key stored with `keyring` | 1 |
| M6-02 | `trustara run` | M6-01, M5-01 | Reads CSV/Parquet + model (adapters) + policy (template ref or file); computes the bundle per `04` `EvidenceBundle`; `--dry-run` prints the exact JSON that would be uploaded; small-cell suppression applied; exit codes 0/1/2/3 per `03`, §5.2 | 2 |
| M6-03 | Ingest endpoint | M6-02, M5-03 | `/v1/evidence-runs:ingest` validates, **recomputes verdicts server-side**, stores, and emits events; a tampered bundle with a falsified verdict is corrected to the true verdict; test | 1.5 |
| M6-04 | Parity test | M6-03 | The same data + model + policy via hosted and runner produce identical control results (bit-for-bit metric values) | 1 |
| M6-05 | Packaging | M6-02 | `pip install trustara` works on Linux/macOS/Windows with Python 3.10–3.13; wheels built in CI; docs page "Run locally in 5 minutes" | 1 |
| M6-06 | GitHub Action (early FR-101) | M6-05 | `trustara/run-policy@v1` composite action; posts a summary to the PR; fails the job on FAIL; example workflow in docs | 0.5 |
| **M6 exit** | | | A fresh laptop: install → login → run on the German Credit sample → run visible in the UI with `mode=runner` | |

## M7 — Decision Notices, i18n, accessibility (FR-015/016/017)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M7-01 | next-intl setup | M2-11 | `app/[locale]/…` routing; locales `en`, `en-IN`, `hi`, `ta`, `bn`, `ar` (`ar` for RTL testing only in MVP); all UI strings extracted (lint rule forbids raw JSX text); locale-aware number formats (en-IN lakh grouping) | 2 |
| M7-02 | RTL readiness | M7-01 | Only logical Tailwind utilities (`ms-/me-/ps-/pe-/start/end`), enforced by a lint rule; `dir` set from the locale; Playwright screenshot tests for `ar` on 3 key pages | 1 |
| M7-03 | Reason-code engine | M4-01, M3-03 | Per-row SHAP → top-k negative contributors → map to `reason_codes` from the policy; unmapped features → generic "other factors" code; immutable features never produce a "next step" | 1.5 |
| M7-04 | Notice templates + catalogs | M7-03 | ICU message catalogs `notices/{locale}.json` for en, hi, ta, bn covering all `rbi-credit` reason codes + the page chrome; **human-reviewed** by one native speaker per language (review recorded in `notices/REVIEW.md` with date and reviewer initials); reading-level check for en (Flesch-Kincaid grade ≤ 8) | 2.5 |
| M7-05 | Faithfulness checker | M7-03 | Implements `03`, §7.3 checks a–d (e in V1); unit tests with adversarial rephrasings (swapped direction, added number, dropped feature) all rejected | 1.5 |
| M7-06 | Notices API + jobs | M7-05, M5-03 | `/v1/notices:batch`, `/v1/notices/{id}`, revoke, `/v1/public/notices/{token}`; features discarded after the job (test asserts not persisted); ledger event per notice | 1.5 |
| M7-07 | Notice page | M7-06 | `app/[locale]/n/[token]/page.tsx`: server-rendered, works with JS disabled, ≤ 30 KB transferred (Lighthouse CI budget), language switcher, "Listen" via the Web Speech API with graceful absence, "Verify this notice" shows the event hash; revoked → "withdrawn" page | 1.5 |
| M7-08 | WCAG 2.2 AA pass | M7-01 | axe-core in Playwright on every MVP page (0 serious/critical); keyboard-only run of the golden flows; NVDA + VoiceOver manual script in `docs/a11y-test-script.md` executed and results recorded; charts have table alternatives | 1.5 |
| **M7 exit** | | | Notices generated for 100 rejected German Credit rows in 4 languages; all pass faithfulness; page budget met on a throttled 2G profile | |

## M9 — Autonomous Validation Agent and Data Analyst (FR-023/024/025)

Design rule: the agent is a **deterministic pipeline of engine steps**; the LLM is used only to write prose and to suggest column mappings, and every LLM output is checked. The agent must work with `llm_mode=off` (template prose).

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M9-01 | Minimal LLM gateway | M1-03 | `app/llm/` with `LLMProvider` protocol, `ollama` + `anthropic` providers, timeout/retry, fallback to template, per-org `llm_mode` enforced (test: `off` → zero HTTP calls), input sanitiser (allowlisted fields only), usage metering of tokens | 2 |
| M9-02 | Auto column mapping | M4-01 | `engine.agent.map_columns(df)` returns target/prediction/score/protected candidates with confidence; protected detection by name lexicon (en + Indian terms: gender, caste, religion, age, state, marital status…) **plus** proxy detection (Cramér's V / mutual information ≥ 0.5 with a known protected attribute); on 10 fixture datasets: target found in 10/10, protected attributes recall ≥ 0.9; confidence < 0.7 → flagged for confirmation in the UI | 2 |
| M9-03 | Failure diagnosis | M4-03, M3-03 | For each FAIL/INSUFFICIENT control: proxy ranking (association × mean |SHAP|), subgroup contribution to the gap, data-vs-model attribution (gap in labels vs gap in predictions); output as evidenced findings; synthetic fixture with a planted proxy → proxy ranked #1 in ≥ 95% of seeds | 2.5 |
| M9-04 | Mitigation trials | M9-03 | Candidates: reweighing, group thresholds (post-processing), ExponentiatedGradient, drop-top-proxy; each re-evaluated under the same policy; results table (fairness, AUC, verdicts) with CIs; trials never overwrite the original model version; time-boxed (≤ 10 min per run, configurable) | 2.5 |
| M9-05 | Recommendation engine | M9-04 | Rules: any blocking FAIL with no passing mitigation → `reject`; FAIL fixed by a mitigation with ≤ 2 pt AUC loss → `approve_with_conditions` (condition = adopt mitigation); all PASS → `approve`; any INSUFFICIENT → `request_more_data`; each recommendation lists its reasons as control IDs | 1 |
| M9-06 | Validation report writer | M9-05, M9-01, M5-06 | Report sections: scope, data, performance, fairness, explainability, findings, mitigations, recommendation; template prose by default; optional LLM prose with a **citation checker** (every number and claim must reference an existing control result/ledger event and match its value; otherwise the sentence is replaced by template text); included in the evidence pack | 2 |
| M9-07 | Autonomous Data Analyst | M3-07, M9-01 | On dataset `ready`: profile + EDA + proposed cleaning plan (never applied without approval) + 5 auto-generated insights with cited statistics; `POST /v1/datasets/{id}/questions` answers with citations (numbers recomputed by the engine; LLM only phrases) | 1.5 |
| M9-08 | Agent API + UI | M9-06 | `POST /v1/agent-runs {model_version_id, dataset_id, policy_version_id?}` (202 + job; stages streamed: map → check → diagnose → mitigate → write → recommend); "Validate automatically" button; reviewer sees the recommendation and approves/rejects in one click; every stage emits a ledger event; OpenAPI updated in `04` | 1.5 |
| M9-09 | Agent evaluation harness | M9-05 | `10`, §12 implemented as `make eval-agent`; results committed; UI shows "Assistant mode" label until the agreement bar is met | 1 |
| **M9 exit** | | | On German Credit, Adult, and the synthetic India-credit set, one click produces a complete, verifiable validation report and recommendation in under 15 minutes with `llm_mode=off` | |

## M8 — Billing, hardening, launch (FR-020/021/022)

| ID | Task | Deps | Acceptance criteria | Effort |
|---|---|---|---|---|
| M8-01 | Metering | M4-05, M7-06 | `usage_events` written for runs, notices, rows processed, storage; `/v1/usage`; plan limits from `08` enforced before enqueue (`plan.limit_exceeded`) | 1.5 |
| M8-02 | Razorpay + Stripe | M8-01 | Checkout for Starter/Pro; webhooks verified and idempotent; subscription state machine; downgrade at period end; test mode e2e | 2.5 |
| M8-03 | Observability | M1-04 | OpenTelemetry traces API → Celery → DB; dashboards (API RED, queue depth, job failures, ledger seal status); alert rules for SLOs | 1.5 |
| M8-04 | Security headers + CSP | M7-07 | Middleware per `06`, §3.2; securityheaders.com grade A on staging | 0.5 |
| M8-05 | Load + performance tests | M8-03 | k6 scripts in `deploy/load/`; targets in `03`, §10 met on Stage A hardware; report committed | 1 |
| M8-06 | Deployment | M8-03 | `deploy/compose/prod.yml` for a single VM per region + managed PG; Caddy or Traefik for TLS; backup and restore runbook tested; staging + production environments | 1.5 |
| M8-07 | Legal pack | — | Terms, privacy notice, DPA template, sub-processor list, cookie notice; policy templates reviewed by counsel (or labelled draft); **external task, not engineering effort** | (external) |
| M8-08 | Pen test fixes | M8-06 | External or structured self pen test against the OWASP ASVS L2 checklist; all high/critical fixed | 1 |
| M8-09 | Repo history purge + publish OSS parts | M0-11 | `git filter-repo` removes artifacts and secrets from history (after a backup and a user confirmation); `engine/` (if D-1 = open) and `verifier/` published to PyPI with Sigstore signing | 0.5 |
| **M8 exit = MVP launch** | | | `11-launch-checklist.md` all checked | |

---

## 2. V1 backlog (ordered; detailed ACs written at the start of V1)

1. FR-101 CI gate hardening (GitLab template) · 2. FR-103 OIDC SSO · 3. FR-102 Slack/Teams approvals · 4. FR-107 drift controls (PSI/KS) + scheduled runs · 5. FR-104 notices in 30+ languages with server TTS · 6. FR-106 recourse audit · 7. FR-111 LLM gateway + FR-112 grounded Q&A · 8. FR-113 regions EU/US · 9. FR-110 EU/US/NYC templates · 10. FR-114 webhooks · 11. FR-108 explanation stability (experimental) · 12. FR-115 PWA · 13. FR-116 Workspace/M365 export · 14. FR-117 Pro annual + GST/VAT invoices · 15. Helm chart replacing `k8s/`.

## 3. Decisions log (to be confirmed by the founder; defaults applied until then)

| ID | Decision | Default |
|---|---|---|
| D-1 | Open-source `engine/` (Apache-2.0) or keep it proprietary? | **Open-source the verifier now; decide on the engine at M6** (open core helps adoption and trust, but gives away analytics) |
| D-2 | First region | India (DigitalOcean BLR1) |
| D-3 | Wedge vertical | Credit/lending |
| D-4 | Move research into `research/` in this repo vs a separate repo | Same repo, `research/` folder |
| D-5 | Keep in-house auth vs adopt an IdP (Keycloak/Ory) | In-house for MVP (simpler, cheaper); OIDC broker in V1 |
