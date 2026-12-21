# 03 — System Architecture and Technical Design

> Depends on `02-feature-roadmap.md`. API details are in `04-api-spec.md`, tables in `05-data-model.md`, and the threat model in `06-security-and-compliance.md`.

---

## 1. Design goals and constraints

| Goal | Concrete target |
|---|---|
| Stateless API | Zero request-relevant state in process memory; any replica can serve any request |
| Horizontal scale | API and workers scale independently; Postgres is the system of record |
| Data minimisation | Raw customer rows live only in object storage (hosted mode) or never reach us (runner mode) |
| Verifiability | Every evidence artefact is reachable from a signed ledger root |
| Cheap start | Under $300/month for the first 1K users (§9) |
| Portable | Runs on any Kubernetes or a single VM with Docker Compose; S3-compatible storage; no proprietary managed service required |

---

## 2. Stack decisions: what we reuse and what we change

| Area | Current | Decision | Justification |
|---|---|---|---|
| Web framework | Next.js 16 App Router, React 19, Tailwind 4 | **Keep** | Modern, already working; SSR suits the low-bandwidth notice pages. |
| Charts | Recharts **and** Plotly | **Keep Recharts, remove Plotly** | Plotly adds about 1 MB to the client and Kaleido needs server-side rendering; one library halves the chart code. |
| i18n | none | **Add next-intl** (MIT) | App Router support, ICU plurals, RSC-friendly. |
| API | FastAPI + Pydantic 2 | **Keep** | Team knows it; async; OpenAPI generation. |
| ORM / DB access | Raw SQL strings via SQLAlchemy `text()` | **SQLAlchemy 2.0 ORM models + Alembic** | Migrations, typed models, no hand-written SQL splitter. |
| DB | PostgreSQL 16 | **Keep** | JSONB, RLS, SKIP LOCKED, mature managed offerings everywhere. |
| Cache / broker | Redis 7 (barely used) | **Keep** (Valkey-compatible) | Celery broker, rate limits, idempotency keys, short-lived caches. |
| Background jobs | ThreadPool inside the API; Celery stub | **Celery 5 workers** (separate deployment) | Already a dependency; retries, time limits, queues per job class. The API must not run CPU work. |
| Storage | Local disk, optional S3 | **S3 API only** (R2 / DO Spaces / S3 / GCS-interop / Azure via MinIO gateway or native SDK adapter) | Stateless pods, multi-cloud. |
| ML | sklearn, xgboost, lightgbm, shap, fairlearn | **Keep, move to `engine/` package** | Same code in hosted workers and in the customer's runner. |
| Auth | python-jose JWT in localStorage | **Server sessions in httpOnly cookies** for the web app; **scoped API keys** for machines; **PyJWT** for OIDC id-token validation | localStorage tokens are XSS-exfiltratable; python-jose is lightly maintained. |
| Password hashing | passlib + bcrypt (72-byte truncation) | **argon2-cffi (Argon2id)** directly, bcrypt hashes verified and rehashed on login | Removes truncation; passlib is unmaintained. |
| Signing | none | **Ed25519 via `cryptography`** (Apache/BSD) | Fast, small signatures, widely verifiable. |
| LLM | Ollama only | **LLM gateway module** (own thin adapter; no heavy framework) | Model-agnostic with fallback; we need only a few call shapes. |
| Logging | `print` | **structlog** JSON logs + **OpenTelemetry** traces/metrics | Observability across API and workers. |
| Repo | backend/ + frontend/ + research mixed | Add `engine/`, `verifier/`, `runner` CLI inside engine; move research to `research/` | Clear boundaries; research reproducibility protected. |

---

## 3. Target repository layout

```
Trust-AI/
├── CLAUDE.md                 # rules for AI agents
├── AGENTS.md                 # pointer to CLAUDE.md
├── README.md
├── docs/                     # 00–11 blueprint docs (+ legacy paper docs moved to research/)
├── engine/                   # Python package `trustara-engine` (Apache-2.0 candidate, decision D-1)
│   ├── pyproject.toml
│   ├── src/trustara_engine/
│   │   ├── data/             # loading, health checks, cleaning, schema contracts
│   │   ├── models/           # model adapters: sklearn, xgb, lgbm, onnx, prediction-only; automl
│   │   ├── explain/          # SHAP, reason codes, counterfactuals
│   │   ├── fairness/         # group metrics, bootstrap CIs, intersectional
│   │   ├── drift/            # PSI, KS, explanation stability (experimental)
│   │   ├── policy/           # policy schema, control registry, evaluator
│   │   ├── evidence/         # bundle builder, canonical JSON, hashing, signing helpers
│   │   ├── notices/          # reason templates, faithfulness checker
│   │   └── cli/              # `trustara` CLI (runner)
│   └── tests/
├── verifier/                 # `trustara-verify` (Apache-2.0), depends only on `cryptography`
├── backend/                  # FastAPI app (hosted control plane)
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py         # pydantic-settings; all env vars documented
│   │   ├── api/v1/           # routers per resource
│   │   ├── api/legacy/       # current /api/* routes, deprecated until M3 ends
│   │   ├── auth/             # sessions, API keys, OIDC, RBAC
│   │   ├── db/               # SQLAlchemy models, session, RLS helpers
│   │   ├── services/         # business logic (no HTTP types)
│   │   ├── ledger/           # append, seal, proofs
│   │   ├── llm/              # gateway + providers
│   │   ├── billing/          # metering, Razorpay, Stripe
│   │   ├── storage/          # S3 abstraction
│   │   └── workers/          # Celery app + tasks
│   ├── alembic/
│   └── tests/
├── frontend/                 # Next.js app
│   ├── app/[locale]/(app)/…  # builder app routes
│   ├── app/[locale]/n/[token]/  # notice pages (public, no JS required)
│   ├── messages/{locale}.json
│   └── tests/ (Playwright)
├── dev/                      # local stack without Docker (systemd user services), run.ps1
├── deploy/
│   ├── aws-demo/             # standalone public demo app
│   ├── compose/              # (planned) single-VM prod compose; dev compose stays at the root
│   ├── helm/trustara/        # Helm chart (replaces raw k8s/ in V1)
│   └── k8s/                  # current manifests (kept until Helm lands)
├── research/                 # scripts/, results/, submission/, notebooks/, synthetic_benchmark_release/, data/ (moved unchanged)
└── .github/workflows/
```

---

## 4. Runtime architecture

```mermaid
flowchart TB
    subgraph Edge["Cloudflare (free plan → Pro)"]
        CDN[CDN + WAF + DDoS<br/>caches /n/* notice pages & static assets]
    end
    subgraph Customer["Customer environment (optional)"]
        RUN[trustara CLI / SDK<br/>Local Runner]
        CI[GitHub Action / GitLab CI]
    end
    subgraph Region["One region per residency zone: IN / EU / US"]
        WEB[Next.js web<br/>2+ replicas, stateless]
        API[FastAPI API<br/>2+ replicas, stateless]
        WK1[Celery workers: heavy<br/>training, SHAP, evidence runs]
        WK2[Celery workers: light<br/>ledger sealing, notices, emails, webhooks]
        BEAT[Celery beat<br/>daily seal, scheduled runs, retention]
        PG[(PostgreSQL 16<br/>primary + replica<br/>RLS by org_id)]
        RD[(Redis/Valkey<br/>broker, cache, rate limits)]
        OBJ[(S3-compatible object storage<br/>datasets, models, packs, audio)]
        KMS[KMS / sealed secret<br/>org signing keys wrapped]
    end
    subgraph External
        LLM[LLM providers via gateway:<br/>Ollama local, Anthropic, OpenAI-compatible, Google]
        TSA[RFC 3161 Timestamp Authority]
        PAY[Razorpay / Stripe]
        MAIL[Email provider]
        OTEL[Grafana Cloud free / self-host<br/>logs, metrics, traces]
    end
    User((Builder / Reviewer)) --> CDN --> WEB --> API
    Person((Affected person on 2G)) --> CDN
    RUN -->|evidence bundles only, API key| API
    CI --> RUN
    API --> PG & RD & OBJ
    API -->|enqueue| RD --> WK1 & WK2
    WK1 & WK2 --> PG & OBJ
    BEAT --> RD
    WK2 --> TSA & MAIL
    WK1 & WK2 -.-> LLM
    API --> PAY
    WK2 --> KMS
    API & WK1 & WK2 & WEB --> OTEL
```

### 4.1 Request rules
* The API never runs a function that can take more than **200 ms of CPU**. Anything heavier becomes a **Job** (`jobs` table + Celery task) and the client polls `GET /v1/jobs/{id}` or receives a webhook or SSE event.
* All reads and writes are scoped by `org_id` derived from the session or API key (never from the request body), and **Postgres RLS** enforces it as defence in depth (`05`, §4).
* Datasets are never loaded into API memory. Uploads go **directly to object storage via presigned PUT**; workers stream from storage with column projection (`pyarrow`).

### 4.2 Celery queues
| Queue | Tasks | Concurrency | Time limit |
|---|---|---|---|
| `heavy` | `train_model`, `compute_explanations`, `run_evidence` (hosted mode), `profile_dataset` | 1 task per vCPU; memory limit 4 GiB per worker process | soft 20 min, hard 30 min |
| `light` | `seal_ledger_day`, `render_pack_pdf`, `render_notices`, `send_email`, `deliver_webhook`, `tts_audio` | 8 per pod | 2 min |
| `llm` | `rephrase_notice`, `translate_phrases`, `answer_question` | 4 per pod (I/O-bound) | 60 s, 2 retries with provider fallback |

Every task is **idempotent**, keyed by `job_id`, and writes progress to `jobs.progress` (0–100) and `jobs.stage`.

---

## 5. Key flows

### 5.1 Hosted evidence run
```mermaid
sequenceDiagram
    participant UI as Web UI
    participant API
    participant S3 as Object storage
    participant Q as Redis queue
    participant W as Worker (heavy)
    participant L as Ledger
    UI->>API: POST /v1/datasets (metadata) → presigned PUT URL
    UI->>S3: PUT file (direct, resumable for >100 MB)
    UI->>API: POST /v1/datasets/{id}/complete
    API->>Q: profile_dataset job
    UI->>API: POST /v1/models (upload model or train)
    UI->>API: POST /v1/evidence-runs {model_version_id, dataset_id, policy_version_id}
    API->>Q: run_evidence job
    W->>S3: stream data + model
    W->>W: engine.evaluate(policy) → control results + evidence bundle
    W->>S3: store bundle (JSON + chart data)
    W->>L: append events (run.started, control.evaluated ×N, run.completed)
    W->>API: (DB) status=completed
    UI->>API: GET /v1/evidence-runs/{id} → gates + verdict
    UI->>API: POST /v1/evidence-packs {run_id} → PDF + JSON with inclusion proofs (after daily seal or forced seal)
```

### 5.2 Local Runner (data never leaves)
1. `trustara login` stores an org API key (scope `runs:write`) in the OS keychain.
2. `trustara run --policy rbi-credit@1 --data apps.parquet --model model.joblib --target approved --protected gender,age_band`
3. The engine computes locally and builds an **Evidence Bundle**: metrics, CIs, aggregate chart data, dataset fingerprint (SHA-256 of the canonical Parquet bytes + schema hash), model fingerprint, and engine version. Small-cell suppression applies to any group with n < 10.
4. The CLI shows the bundle locally (`--dry-run` prints exactly what will be uploaded).
5. Upload: `POST /v1/evidence-runs:ingest`. The server validates the schema, re-checks the verdict logic from the uploaded metrics (verdicts are recomputed server-side to prevent a tampered client from claiming PASS), and appends to the ledger.
6. Exit code: `0` all PASS, `1` any FAIL, `2` any INSUFFICIENT_EVIDENCE with policy `strict`, `3` error. CI uses this to gate releases.

### 5.3 Decision Notices
1. The lender calls `POST /v1/notices:batch` with `model_version_id` and rows of **features for adverse decisions only** (or runs `trustara notices` locally and uploads only the rendered reasons, which is the default for the runner).
2. Engine: SHAP for each row → map top negative contributors to **reason codes** (from the policy's reason-code table) → fill templates per locale → optional LLM rephrase (`llm` queue) → **faithfulness check** (§7.3) → store the notice (reasons, locale, no raw features) → ledger event `notice.issued` (hash of content).
3. The response returns `notice_id` and a short link `https://n.trustara.app/{token}` (token = 128-bit random, base62). The lender delivers the link through their own SMS or WhatsApp provider.
4. The recipient opens the page: server-rendered static HTML, cached at the CDN by token (`Cache-Control: private` off, `s-maxage` 1 day; the token is the capability), language switcher, "Listen" button.

---

## 6. Evidence Ledger design

* **Event:** `{org_id, seq, event_type, subject_type, subject_id, actor, occurred_at, payload_hash, payload_ref, prev_hash}`.
  * `payload_hash = sha256(JCS(payload))`, where JCS is RFC 8785 canonical JSON.
  * `event_hash = sha256(JCS(event without event_hash))`.
  * `prev_hash` = `event_hash` of `seq-1` in the same org (genesis = 32 zero bytes).
* **Append:** a single SQL transaction with `SELECT … FOR UPDATE` on `ledger_heads(org_id)` serialises appends per org (thousands of events per second per org are not needed; this is simple and correct). Throughput target: 200 appends/s per org.
* **Seal:** daily at 00:05 UTC, and on demand before pack export. A Merkle tree over `event_hash` values for the day's events gives `root`. Sign `JCS({org_id, date, first_seq, last_seq, root, prev_root})` with the org's Ed25519 key → `ledger_seals`. Optionally obtain an RFC 3161 token over the root.
* **Keys:** a per-org Ed25519 key is generated server-side and its private key wrapped with a KMS key (V1: cloud KMS; MVP: an envelope key from env/sealed secret). Public keys are published at `GET /v1/orgs/{id}/keys` and embedded in packs. Rotation adds a new key; old seals stay verifiable. **Enterprise (V2):** customer-held keys, where the runner signs and we only verify.
* **Proof:** an evidence pack includes, for each referenced event, the event, its Merkle path to the sealed root, the signed seal, and the public key. `trustara-verify pack.zip` checks all of these offline.
* **Immutability:** the app DB role has no UPDATE or DELETE on `ledger_events` (enforced by `GRANT` + trigger). Deletion for privacy works by **crypto-shredding payloads**: payloads live in object storage encrypted with a per-subject data key, and deleting the key leaves the hash chain intact (see `06`, §3.5).

---

## 7. AI components

### 7.1 Engine (deterministic ML)
Pure functions with explicit seeds: `evaluate(policy, dataset, model, config) -> RunResult`. No global state and no I/O inside the core functions; adapters handle I/O. This makes hosted and runner results byte-identical for identical inputs, which is required by the acceptance tests in `07`.

### 7.2 LLM gateway
```python
class LLMProvider(Protocol):
    name: str
    async def complete(self, req: LLMRequest) -> LLMResponse: ...
    def estimate_cost(self, req: LLMRequest) -> Decimal: ...
```
* Providers: `ollama` (local), `openai_compatible` (covers vLLM, OpenRouter, Groq, Together, Azure OpenAI), `anthropic`, `google`.
* **Routing policy** per task: an ordered list of `(provider, model)` with constraints `max_cost_usd`, `max_latency_ms`, and `data_class` (`public | aggregated | personal`).
  * Default for `rephrase_notice`: `ollama/llama-3.x-8b-instruct` → `anthropic/claude-haiku-5-5` → template only (no LLM).
  * Default for `answer_question` (evidence Q&A): `anthropic/claude-sonnet-5-5` → `openai_compatible/<configured>` → "LLM unavailable" message.
* **Fallback triggers:** timeout, 5xx, rate limit, or failed faithfulness check (max 2 attempts; then fall back to the template output, which is always valid).
* **Cost control:** per-org monthly LLM budget, enforced before the call (`estimate_cost`); usage recorded in `usage_events`.
* **Org settings:** `llm_mode = off | local_only | any`. Default `off` for orgs in the IN and EU regions until the customer opts in.
* **Never sent to an LLM:** raw rows, names, IDs, contact details. Only reason codes, feature *display names*, directions, and aggregated statistics.

### 7.3 Faithfulness checker (deterministic)
For each generated notice text in each locale:
1. The template produces a **claims list**: `[(feature_code, direction, rank)]`.
2. The rephrased text is checked by (a) a slot-preservation check (every feature's localized display name appears exactly once); (b) a direction-lexicon check (per-locale lists of "increase"/"decrease" words must match the direction); (c) number preservation (no new digits); (d) a length and readability bound; (e) for translations, back-translation to English with the same checks.
3. Any failure → reject → fall back to the template text. The template text in each language is human-reviewed (see `10`, §5).

---

## 8. Scalability and reliability

| Concern | Design |
|---|---|
| Stateless services | Sessions in Postgres (hashed token) with a Redis cache; no in-process dicts; model cache = LRU bounded by bytes per worker process |
| Horizontal scale | HPA on API (CPU 60%) and workers (queue depth via KEDA, V1); web on CPU |
| Queues | Celery + Redis; heavy jobs isolated per queue; dead-letter via `jobs.status=failed` + retries |
| Caching | CDN for notice pages and static assets; Redis for org settings, policy versions (immutable, cache forever), and rate-limit counters |
| DB | Connection pooling (PgBouncer in transaction mode from 100K users); read replica for reports; partition `ledger_events` and `usage_events` by month (from 100K users) |
| Large files | Multipart presigned uploads up to 5 GB (Enterprise), 200 MB (Starter); workers stream with pyarrow, column projection, and a row cap per plan with an explicit sampling note in the evidence |
| Multi-region | One independent stack per residency region (IN, EU, US). A global control plane holds only the account directory (email → region) and billing. No personal data crosses regions |
| Availability targets | MVP 99.5% (single region, single AZ ok); V1 99.9% (multi-AZ DB) |
| Backups | Postgres PITR (managed service), daily logical dump to a separate bucket, object storage versioning; restore drill monthly |
| Observability | OpenTelemetry SDK in API and workers; RED metrics per route; queue depth, job duration, and job failure rate; SLO alerts; structured logs with `request_id`, `org_id` (hashed), `job_id` |

---

## 9. Deployment paths and cost estimates

"Users" means registered builder or reviewer seats. Notice recipients are counted separately as
"notice views" because they are a different load profile (static, cached).
Prices are list-price estimates as of Nov 2026 *(verify at purchase)*; LLM costs are assumptions based on
template-first generation where under 20% of notices use an LLM.

### Stage A — up to 1K users (≈ 100 orgs, ≈ 50K notice views/month)
**Path:** single VM per region with Docker Compose, plus managed Postgres. Recommended provider: **DigitalOcean BLR1 (Bangalore)** for IN (also has FRA1 and NYC regions).

| Item | Spec | $/month |
|---|---|---|
| App VM (web + API + 2 workers) | 4 vCPU / 8 GB droplet | 48 |
| Worker VM (heavy queue) | 4 vCPU / 8 GB, can be stopped off-hours | 48 |
| Managed Postgres | 1 GB / 1 vCPU + backups | 15–30 |
| Managed Valkey/Redis | 1 GB | 15 |
| Object storage | Spaces 250 GB | 5 |
| Cloudflare | Free plan | 0 |
| Email | Free tier (≤ 3K/mo) | 0 |
| Observability | Grafana Cloud free tier | 0 |
| LLM | ≈ 10K rephrases × ≈ 600 tokens, mostly local Ollama on the worker VM | 0–20 |
| Domain, misc | | 5 |
| **Total** | | **≈ $140–175** |

### Stage B — 100K users (≈ 5K orgs, ≈ 10M notice views/month)
**Path:** managed Kubernetes (DOKS, EKS, GKE, or AKS) via the Helm chart; 2 regions (IN, EU) + US optional.

| Item (per region, ×2) | Spec | $/month (both regions) |
|---|---|---|
| K8s nodes | 6 × 8 vCPU/16 GB (web 3, API 4, light workers 4, heavy workers autoscale 2–10) | 2,000–3,000 |
| Postgres HA + read replica | 8 vCPU / 32 GB | 1,200 |
| Redis HA | 4 GB | 200 |
| Object storage + egress | 5 TB | 300 |
| CDN | Cloudflare Pro/Business (notices mostly cached) | 50–250 |
| Observability | Grafana Cloud Pro or self-hosted LGTM | 300–600 |
| LLM | ≈ 2M rephrases/month at 20% LLM use with small hosted models | 500–1,500 |
| Email, SMS (lender-paid), misc | | 200 |
| **Total** | | **≈ $4,800–7,300** |

### Stage C — 1M users (≈ 50K orgs, ≈ 100M notice views/month)
**Path:** 3 regions, multi-AZ, PgBouncer, partitioned ledger, KEDA-scaled workers, possible Citus or sharding by `org_id` for usage tables.

| Item | $/month |
|---|---|
| Compute (3 regions, ≈ 60–100 nodes total incl. autoscaled heavy workers) | 20,000–35,000 |
| Databases (3 HA clusters + replicas) | 8,000–12,000 |
| Storage + egress (≈ 60 TB) | 2,000–4,000 |
| CDN/WAF (enterprise contract) | 2,000–5,000 |
| Observability | 2,000–4,000 |
| LLM | 4,000–10,000 |
| Security tooling (SIEM, scanning, pen tests amortised) | 2,000–4,000 |
| **Total** | **≈ $40,000–74,000** |

**Blunt note:** for a B2B governance product, 1M *seats* is unlikely within 3 years. The realistic 1M-scale load is **notice views**, which are cheap because they are CDN-cached static pages. The architecture handles that without Stage C compute.

### Multi-cloud mapping
| Concern | AWS | GCP | Azure | DigitalOcean / cheap |
|---|---|---|---|---|
| K8s | EKS | GKE | AKS | DOKS |
| Postgres | RDS / Aurora PG | Cloud SQL | Azure DB for PostgreSQL Flexible | DO Managed PG |
| Redis | ElastiCache (Valkey) | Memorystore | Azure Cache for Redis | DO Managed Valkey |
| Object storage | S3 | GCS (S3 interop / native adapter) | Blob (native adapter) | Spaces / Cloudflare R2 |
| KMS | AWS KMS | Cloud KMS | Key Vault | Sealed secret + envelope key (MVP) |
| India region | ap-south-1 Mumbai | asia-south1 Mumbai | Central India (Pune) | BLR1 Bangalore |

The storage layer has a `StorageBackend` interface with `s3` (default; covers S3, R2, Spaces, MinIO, and GCS interop) and `azure_blob` implementations. Nothing else is cloud-specific.

---

## 10. Testing strategy

| Level | Tooling | Scope | Gate |
|---|---|---|---|
| Unit (engine) | pytest, hypothesis | Metrics vs reference implementations (fairlearn, sklearn), canonical JSON, Merkle proofs, policy evaluator, faithfulness checker | ≥ 90% line coverage for `engine/` |
| Unit (backend) | pytest | Services, RBAC matrix, rate limiter, billing calculators | ≥ 80% |
| Integration | pytest + testcontainers (Postgres 16, Redis 7, MinIO) | API + DB + RLS + queue (Celery eager mode **and** a real worker in a nightly job) | All pass |
| Contract | schemathesis against the OpenAPI spec | Every `/v1` endpoint: schema conformance, 4xx/5xx behaviour | No 5xx |
| Tenant isolation | Dedicated suite | Every resource endpoint called as a user of org B with org A's IDs → 404 | 100% of endpoints (auto-enumerated from the router) |
| E2E | Playwright | Golden flows (`09`, §6) in en, hi, ar (RTL) at 360 px and 1280 px; axe-core on every page | Pass |
| Accessibility | axe-core in Playwright + manual screen-reader script per release | WCAG 2.2 AA | 0 serious/critical violations |
| Performance / load | k6 | API p95 < 300 ms at 200 RPS (Stage A target); notice page p95 TTFB < 200 ms from CDN; 1,000 concurrent queued jobs drain without loss | Pass before each release |
| Notice page budget | Lighthouse CI (mobile, slow 4G, Moto G4 profile) | ≤ 30 KB transfer, LCP < 2.5 s, works without JS | Pass |
| AI evaluation | See `10-ai-evaluation.md` | Metric correctness, CI coverage, faithfulness, translation quality, drift detector benchmark | Thresholds in `10` |
| Security | bandit, pip-audit, npm audit, gitleaks, Trivy (images), ZAP baseline (weekly) | — | No high/critical |
| Licence | pip-licenses, license-checker | Allowlist: MIT, BSD, Apache-2.0, ISC, MPL-2.0, PSF, Unlicense; deny GPL/AGPL/SSPL in shipped code | Pass |
| Reproducibility | Golden-file test | Same inputs → byte-identical evidence bundle in hosted and runner modes | Pass |
