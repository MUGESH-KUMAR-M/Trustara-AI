# CLAUDE.md — Rules for AI agents working on Trust-AI (Trustara)

Read this file fully before changing anything. Then read the doc relevant to your task in `docs/`.

## 1. What this project is
Trustara produces **verifiable evidence, gated controls, and plain-language decision notices** for tabular decision models (first market: credit/lending, India-first). It is **not** an LLM-evaluation or chatbot-safety tool.

The blueprint is in `docs/`:
| Doc | Use it when |
|---|---|
| `00-current-state-analysis.md` | You need to know what exists and what is broken |
| `01-product-vision.md` | You are unsure whether a feature fits |
| `02-feature-roadmap.md` | You need feature IDs (`FR-…`) and release scope |
| `03-architecture.md` | You touch structure, queues, storage, the ledger, or the LLM gateway |
| `04-api-spec.md` | You add or change any `/v1` endpoint (the spec is the contract) |
| `05-data-model.md` | You touch tables, migrations, RLS, or the policy YAML |
| `06-security-and-compliance.md` | Always, for auth, uploads, pickles, the LLM, or personal data |
| `07-implementation-plan.md` | You pick up work. Tasks have IDs (`M3-04`) and acceptance criteria |
| `09-design-system.md` | You touch the UI |
| `10-ai-evaluation.md` | You touch metrics, explanations, notices, or LLM calls |

## 2. Current phase
Phases 0–4 are written. On 2026-11-20 the founder approved starting Phase 5 and set the direction that the product should **replace the routine work of related roles** (validator, analyst; see `01` F8 and milestone M9). Work milestone by milestone in `07`: M0 → M7, then M9, then M8 (launch). Final sign-off on a model always stays human (legal requirement); never remove the approval step.

## 3. Hard rules
1. **No fake features.** Never return simulated, hardcoded, or placeholder data from an endpoint or UI as if it were real. Incomplete things are hidden behind a flag or labelled "Experimental" / "Not yet available".
2. **Never claim compliance.** Use "helps you evidence…" and "tamper-evident", not "compliant", "certified", or "immutable".
3. **No secrets in code**, defaults, tests, or docs. Config comes from env via `app/config.py`. `.env` is never committed.
4. **Tenant isolation is sacred.** The org comes from the auth context only, never from the request body. Every new endpoint gets an RBAC permission, an isolation test, and a contract test.
5. **No CPU-heavy work in the API process.** Over 200 ms of CPU → a Celery job.
6. **Ledger events are append-only.** Never write UPDATE/DELETE on `ledger_events` except through the sanctioned sealing and shredding functions.
7. **Pickles execute code.** Load `.joblib`/`.pkl` only inside the sandboxed heavy worker.
8. **LLMs never see raw rows or identifiers.** Only reason codes, sanitised display names, and aggregates. All LLM text passes the faithfulness checker or falls back to templates.
9. **Verdicts:** INSUFFICIENT_EVIDENCE and ERROR must never be shown or computed as PASS. Missing evidence must never default to a numeric score.
10. **Do not modify `research/`** except to move it. Paper reproducibility depends on it. (M1-01 done 2026-12-21: scripts, results, data, notebooks, paper drafts and root scratch files live there; `research/backend` links to `../backend`.)
11. **Licences:** only MIT, BSD, Apache-2.0, ISC, MPL-2.0, PSF, or Unlicense dependencies in shipped code. Check before adding. No copied code from other products.
12. **Docs in sync:** if behaviour diverges from `docs/`, update the doc in the same commit.
13. Use the Output Contract (`02`, §3) for any analytical result: value + verdict + confidence + evidence + reasoning.

## 4. Engineering conventions
* **Python:** 3.11+ (Docker), type hints everywhere, `ruff` + `mypy`, `structlog` logging (never `print`), Pydantic v2 models with `extra="forbid"`, SQLAlchemy 2.0 ORM, Alembic migrations only (never edit a released migration).
* **IDs:** UUIDv7 in the DB, prefixed strings in the API (`04`, §1).
* **Errors:** RFC 9457 problem+json with stable `code` values; never include exception text in 5xx responses.
* **Engine (`engine/`):** pure, seeded, no I/O in core functions, no FastAPI/SQLAlchemy imports.
* **Frontend:** Next.js App Router, TypeScript strict, no `any`, only design tokens, only logical CSS properties (RTL), all strings via next-intl, every chart paired with a data table, Recharts only (no Plotly).
* **Tests:** a new behaviour needs a test. Bug fixes need a regression test. Isolation tests are auto-enumerated; do not bypass them.
* **Commits:** small, imperative subject (`ledger: add daily seal task`), referencing the task ID (`M5-05`). Commit only when the user asks or when the approved phase plan says to. Never commit `.env`, data, models, or outputs.

## 5. Commands (current layout; updated as milestones land)
```bash
# Everything (from the repo root) — lint + types + tests, backend and frontend
make check PYTHON=path/to/python           # green as of 2026-12-20
make openapi                               # regenerate backend/openapi/v1.yaml (CI fails if stale)
make migrate                               # alembic upgrade head (the API also runs it at startup)

# Engine (engine/) — `trustara-engine`: pure, seeded analytics. No web/DB/network/app imports (engine/tests/test_purity.py)
pip install -e engine && pytest -q engine/tests

# Backend (from backend/) — package is app/ (legacy /api routes in app/api/legacy/). backend/src/ only holds
# research-only modules and aliases to the engine so research/scripts reproduce unchanged; product code never imports src.
pip install -r requirements-dev.txt        # Linux: conda create -n trustai python=3.11 first
pytest -q                                  # 132 pass, 24 skip without a DB (2026-12-20)
DATABASE_URL=postgresql+asyncpg://trustai@localhost:5433/trustai_test pytest -q   # + live-DB e2e and identity suites (155 pass)
uvicorn app.main:app --reload --port 8000  # needs DATABASE_URL (or POSTGRES_*) and SECRET_KEY; see .env.example
alembic revision -m "..."                  # new migration; never edit a released one

# Frontend (from frontend/)
npm ci
npm run dev
npm run lint && npm run typecheck && npm test   # all clean (0 lint errors)
npm run test:e2e                                # Playwright; PW_CHANNEL=chrome to use an installed Chrome

# Local stack without Docker (data + secrets in ~/trustara-dev, systemd user services, starts at login)
dev/local-stack.sh setup|start|stop|restart|status|logs [svc]|build   # MinIO 9000/9001, API 8000, app 3000
dev/use-system-services.sh        # switch from the private conda Postgres 5433/Redis 6380 to the system 5432/6379

# Containers (api, worker-heavy, worker-light, beat, postgres, redis, minio, frontend)
docker compose up --build        # needs SECRET_KEY, POSTGRES_PASSWORD and MINIO_ROOT_PASSWORD in .env (verified 2026-12-21)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up   # + hot reload of backend/ (share the repo folder in Docker Desktop)
# Host ports are configurable (POSTGRES_HOST_PORT, API_HOST_PORT, FRONTEND_HOST_PORT, …; see .env.example)
.\dev\run.ps1                     # Windows: backend + frontend dev
```

## 6. Known traps (verified)
* Bridge period (M3-08 → M7): /v1 owns projects, uploads and profiling; the analysis pages still call the legacy `/api`. `app/services/bridge.py` mirrors /v1 projects into `public.projects` and profiled datasets into `public.datasets` (`file_path = core://…`). Remove the bridge with the legacy API.
* /v1 uploads and training need a Celery worker: `celery -A app.workers.celery_app worker -Q heavy,light -c 2` (same env as the API). Without one, jobs stay `queued`.
* New tables live in Postgres schema `core` (`core.projects`, `core.datasets`, …); `public.*` are the legacy tables.
* Auth is the `/v1` session cookie only (M2). Tests needing a signed-in user: register → read the link from `app.auth.mailer.console_outbox()` → verify → login, with `TestClient(base_url="https://testserver")` (cookies are Secure) and extra clients sharing `client.portal` (one event loop).
* RLS is real only for a DB role that is a member of `trustara_app`; the table owner bypasses it.
* State in process memory (`audit_service.auditors`, `trust.trust_monitors`, `temporal.temporal_explainers`, `ModelService.model_cache`) breaks with more than one replica.
* `TrustAuditor` audit JSON is not tamper-evident despite older docs claiming it is.
* The Kendall-τ drift detector underperforms PSI in our own benchmark; keep it experimental.
* Dependency pins that matter: `xgboost-cpu<3.1` (3.1+ stores `base_score` as a vector that shap 0.49 cannot parse, so SHAP on XGBoost fails; the `-cpu` wheel avoids the proprietary NCCL dependency). NumPy 2 + `pyarrow>=23.0.1` (security fix). JWTs use PyJWT (python-jose has unfixed advisories). Migrations run on asyncpg (no LGPL psycopg2).
* Config comes only from `app/config.py` (`get_settings()`); `tests/test_foundations.py` fails if `.env.example` misses a setting.
* Legacy routes raise `HTTPException(500, f"...{e}")`; `app/main.py` replaces any 5xx detail with a generic message. Do not rely on 5xx details reaching the client.
* Fixed in M0 (2026-12-20), kept here so nobody reintroduces them: fabricated `visualizations.py` (deleted), discarded feedback (now persisted), training preprocessing leakage (fit on train split only), missing `fairlearn`.
