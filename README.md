# Trustara (Trust-AI)

**Verifiable evidence and plain-language reasons for decision-making ML models.**

Trustara helps teams that use tabular machine-learning models to make decisions about people (credit, insurance, hiring) answer three questions with evidence anyone can check:

1. **Is the data fit for purpose?** Data-health checks for missingness, duplicates, outliers, leakage, and imbalance.
2. **Is the model accurate, explainable, and fair, and are we sure?** Gated controls that return PASS / FAIL / **INSUFFICIENT EVIDENCE**, with confidence intervals.
3. **Can the affected person understand the decision?** Plain-language reasons in their own language (*planned*).

> **Status (2026-11-20):** working research prototype, being evolved into a product.
> The blueprint for that evolution is in [`docs/`](docs/) and is **awaiting approval**. This README separates what works **today** from what is **planned**.

---

## What works today

| Area | Capability |
|---|---|
| Data | Upload CSV/XLSX or load benchmark datasets; health report; conservative or aggressive auto-clean; drift and schema comparison between datasets |
| Exploration | Automated EDA (patterns, correlations, anomalies, drivers); natural-language questions (rule-based, with an optional local LLM via Ollama) |
| Models | Automatic training of interpretable baselines (Logistic Regression, Decision Tree, Random Forest, XGBoost, LightGBM); SHAP explanations; portable model export (scikit-learn bundle + model card) |
| Fairness | Per-feature bias analysis, fair feature selection (Pareto), counterfactual flip test, class-imbalance detection |
| Monitoring (experimental) | Temporal explanation tracking across data-fraction checkpoints; Continuous Trust Score |
| Platform | FastAPI backend, Next.js frontend, PostgreSQL, Redis, Docker Compose, Kubernetes manifests |

**Known limitations** (full list in [`docs/00-current-state-analysis.md`](docs/00-current-state-analysis.md)):
* Single-user projects (no organisations or roles yet); the app runs as a single replica because some state lives in process memory.
* The audit trail is a plain JSON log; it is **not** tamper-evident yet.
* The Continuous Trust Score is a weighted average that can mask fairness failures; it is being replaced by gated controls.
* Some `/api/visualizations/*` endpoints return simulated data and are scheduled for removal.
* English only.

## What is planned (MVP)
See [`docs/02-feature-roadmap.md`](docs/02-feature-roadmap.md) and [`docs/07-implementation-plan.md`](docs/07-implementation-plan.md).
* **Gated controls** driven by versioned policies (an RBI-aligned credit template first), with confidence intervals and an honest "insufficient evidence" verdict.
* **Evidence Ledger:** hash-chained, daily-signed events, plus an open-source offline verifier (`trustara-verify`).
* **Local Runner:** `pip install trustara`; compute evidence where your data lives and upload only metrics.
* **Decision notices** for affected people in English, Hindi, Tamil, and Bengali, readable on low-end phones.
* **Autonomous Validation Agent:** one click runs the whole model-validation workflow (column mapping, checks, root-cause analysis, mitigation trials, cited report, recommendation). A human only approves or rejects.
* Organisations, roles, API keys, billing.

---

## Architecture (today)

```mermaid
flowchart LR
    FE[Next.js 16 frontend] -->|REST + JWT| API[FastAPI backend]
    API --> PG[(PostgreSQL 16)]
    API --> RD[(Redis 7)]
    API --> FS[(Local disk / optional S3)]
    API -.-> OL[Ollama, optional]
```
Target architecture: [`docs/03-architecture.md`](docs/03-architecture.md).

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI app (`api/`), analysis engine (`src/`), DB schema (`database/`), tests (`tests/`) |
| `frontend/` | Next.js app (`app/`, `components/`, `lib/`) |
| `k8s/` | Kubernetes manifests (+ Azure overlays) |
| `demo/` | Standalone public demo app |
| `docs/` | Product blueprint (`00`–`11`) and research papers |
| `scripts/`, `results/`, `submission/`, `synthetic_benchmark_release/`, `notebooks/`, `data/` | Research code and data for the explanation-drift paper (to be moved under `research/`) |

## Quick start

### Option A: Docker Compose
```bash
cp .env.example .env
# set SECRET_KEY:  python -c "import secrets; print(secrets.token_urlsafe(64))"
docker compose up --build
# Frontend: http://localhost:3000   API docs: http://localhost:8000/docs
# Optional local LLM:  docker compose --profile llm up --build
```

### Option B: local development (Windows PowerShell)
```powershell
# Prerequisites: Python 3.11+, Node 20+, PostgreSQL 16 running locally
cd backend
python -m venv venv
venv\Scripts\pip install -r requirements.txt
$env:DATABASE_URL = "postgresql://<user>:<password>@localhost:5432/trustai_db"
cd ..
.\run.ps1          # starts backend (8000) and frontend (3000); creates .env with a SECRET_KEY if missing
```

### Tests and checks
```bash
cd backend && venv/Scripts/python -m pytest -q     # backend tests
cd frontend && npm run typecheck && npm run lint   # frontend checks
```

## Research
The repository also contains the reproducible experiments behind the explanation-drift study. See [`REPRODUCE.md`](REPRODUCE.md) and [`README_PUBLISH.md`](README_PUBLISH.md). Our own benchmark currently shows that the Kendall-τ explanation-drift signal **does not outperform a PSI baseline**, so the product treats it as experimental.

## Contributing
Read [`CLAUDE.md`](CLAUDE.md) (rules for humans and AI agents alike) and pick a task from [`docs/07-implementation-plan.md`](docs/07-implementation-plan.md).

## Licence
Proprietary for now. The planned `trustara-verify` verifier will be released under Apache-2.0 (see decision D-1 in `docs/07-implementation-plan.md`).
