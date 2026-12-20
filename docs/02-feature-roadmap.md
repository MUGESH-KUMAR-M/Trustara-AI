# 02 — Feature Roadmap (MVP → V1 → V2 → V3)

> Depends on: `00-current-state-analysis.md` (what exists), `01-product-vision.md` (why).
> Feature IDs here (`FR-xxx`) are referenced by task IDs in `07-implementation-plan.md`.
> Status words: **Keep** (exists, keep as is), **Fix** (exists, needs correction), **New**, **Remove**.

---

## 1. Principles that shape every release

1. **Evidence over scores.** Every output carries evidence, confidence, and reasoning (see the Output Contract in §3).
2. **Data stays home by default.** The hosted app accepts data, but the Local Runner is the recommended path for personal data.
3. **No fake features.** Anything incomplete ships behind a feature flag with an "Experimental" or "Not yet available" label.
4. **Low-end first for affected-person surfaces.** The notice page must work on 2G and Android Go. The builder app targets laptops but must be usable on a 360 px phone.
5. **Model-agnostic.** We govern models trained anywhere (scikit-learn, XGBoost, LightGBM, ONNX, or prediction-only CSVs). The LLM used for rephrasing and translation is pluggable and optional.

---

## 2. Disposition of current features

| Current feature | Disposition | Release | Notes |
|---|---|---|---|
| Upload CSV/XLSX | **Fix** | MVP | Stream to object storage via presigned URL; enforce the size limit before reading; add Parquet. |
| Benchmark datasets | Keep | MVP | Becomes "Sample projects" in onboarding. |
| Data health report + auto-clean | **Fix** | MVP | Port to the engine package; fix the pandas-3 chained assignment; health findings become controls. |
| Drift between datasets (`DriftMonitor`) | Keep → Fix | V1 | Becomes the PSI/KS drift controls. |
| Schema validation | Keep | V1 | Becomes a "data contract" control. |
| Smart EDA | Keep | V1 | Move to the worker queue; no event-loop blocking. |
| NL Q&A over data (Ollama) | **Fix** | V1 | Goes through the LLM gateway; grounded answers with cited stats; off by default for personal data. |
| AutoML training | **Fix** | MVP | Fix leakage (fit preprocessing inside a `Pipeline` on train only); one-hot/target encoding instead of label encoding. Positioned as a convenience ("no model yet? build a baseline"). |
| Bring-your-own model | **New** | MVP | Upload a scikit-learn pipeline (`.joblib`), XGBoost/LightGBM native, or ONNX; or **prediction-only** mode (CSV with `y_true`, `y_pred`, `score`, group columns). |
| SHAP explanations | Keep | MVP | Engine package; cached per model version. |
| Fairness analysis | **Fix** | MVP | Group metrics with bootstrap CIs; add fairlearn to requirements; intersectional groups (V1). |
| Counterfactual fairness | Keep | V1 | Becomes the "flip-test" control. |
| Fair feature selection / Pareto | Keep | V1 | Advisory tool, not a control. |
| Active mitigation (ExponentiatedGradient) | Fix | V1 | Behind a flag; results are evidence only, never auto-deployed. |
| Temporal Explainer | **Re-label** | V1 (experimental) | "Explanation stability (experimental)" shown next to PSI; never a gate until validated (`10`, §6). |
| Continuous Trust Score | **Replace** | MVP | Gated controls + policy verdict. The legacy score is shown only beneath the gates, with missing dimensions marked "no evidence" (never defaulted to 70). |
| Trust history / alerts | **Fix** | MVP | Persist in Postgres (`control_results`, `alerts`); Redis only as cache. |
| User feedback | **Fix** | V1 | Actually persist; it feeds the "reviewer confidence" annotation, not a score. |
| Audit trail | **Replace** | MVP | Evidence Ledger (hash chain + signed daily roots). |
| Model export bundle | Keep | MVP | Add a signature and ledger reference to the bundle. |
| `/api/visualizations/*` (fake data) | **Remove** | MVP (M0) | Delete endpoints and the dead `visualizationAPI` client. |
| Celery stub, orphan modules | **Remove** or wire up | M0/M2 | Celery becomes the real worker (M2). Orphans are deleted unless used. |
| Public demo (`demo/`) | Keep → merge | V1 | Its gate + masking logic moves into the engine; the demo becomes a "try it" page backed by the engine. |

---

## 3. The Output Contract (applies to every analytical output)

Every metric, verdict, explanation, or generated text returned by the API or shown in the UI must include:

```json
{
  "value": 0.83,
  "verdict": "PASS | FAIL | INSUFFICIENT_EVIDENCE | NOT_APPLICABLE | ERROR",
  "confidence": { "method": "bootstrap", "level": 0.95, "low": 0.79, "high": 0.87, "n": 4210 },
  "evidence": [{ "type": "metric|chart_data|ledger_event|dataset_slice", "ref": "evt_…", "hash": "sha256:…" }],
  "reasoning": "Approval-rate ratio for 'female' vs 'male' is 0.83 (95% CI 0.79–0.87); threshold ≥ 0.80; lower bound 0.79 < 0.80 so verdict uses policy rule 'ci_lower'.",
  "engine_version": "trustara-engine 0.4.0",
  "policy_ref": "rbi-credit@1.2.0#FAIR-001"
}
```

Generated natural-language text (notices, summaries) additionally carries `"faithfulness": {"status": "verified|rejected", "checks": [...]}`.

---

## 4. Release plan

### MVP (≈ 99 engineer-days, see `07`) — "Evidence pack for one credit model"
Goal: a lender can register a model, run the RBI-credit policy, get a verifiable evidence pack, and send borrower notices in English plus 3 Indian languages.

| ID | Feature | Status |
|---|---|---|
| FR-001 | M0 safety fixes: remove fake endpoints, persist or remove the feedback stub, fix secrets/CORS/error leakage, untrack artifacts | Fix |
| FR-002 | Organizations, memberships, roles (Owner, Admin, Builder, Reviewer, Viewer), invitations | New |
| FR-003 | Auth hardening: httpOnly cookie sessions, refresh rotation, email verification, password reset, TOTP 2FA | Fix |
| FR-004 | Alembic migrations; UUIDv7 IDs; timestamptz | Fix |
| FR-005 | Engine package `trustara-engine` extracted from `backend/src` (one implementation for hosted + runner) | New |
| FR-006 | Job queue (Celery + Redis): training, health, evidence runs; progress, cancel, retry | New |
| FR-007 | Object storage for datasets, models, packs (S3 API: R2 / Spaces / MinIO); presigned upload | Fix |
| FR-008 | Bring-your-own model + prediction-only mode | New |
| FR-009 | AutoML leakage fix + proper categorical encoding | Fix |
| FR-010 | Trust Policies (YAML) + Gated Controls with CIs and INSUFFICIENT_EVIDENCE | New |
| FR-011 | Policy template `rbi-credit` v1 (draft, to be reviewed by counsel) + `generic-fairness` v1 | New |
| FR-012 | Evidence Ledger: hash-chained events, per-org Ed25519 key, daily signed Merkle root | New |
| FR-013 | Evidence Pack export: PDF + JSON bundle with inclusion proofs | New |
| FR-014 | `trustara-verify` open-source CLI (Apache-2.0) | New |
| FR-015 | Decision Notices v1: template-first reasons from SHAP, en + hi + ta + bn, read-aloud via browser TTS, ≤ 30 KB page | New |
| FR-016 | i18n framework (next-intl), locale-aware number/date formats, logical CSS for RTL readiness | New |
| FR-017 | WCAG 2.2 AA baseline for all MVP screens (automated axe checks in CI + manual keyboard and screen-reader pass) | New |
| FR-018 | Public REST API `/v1` + API keys (scoped) + OpenAPI docs | New |
| FR-019 | Python SDK + CLI (`trustara`) with **Local Runner** (offline compute, upload of evidence only) | New |
| FR-020 | Usage metering (evidence runs, notices, rows) + plan limits; Free and Starter plans; Razorpay + Stripe checkout | New |
| FR-021 | Structured logging, OpenTelemetry traces, Sentry-compatible error reporting, `/healthz` + `/readyz` | New |
| FR-022 | CI: lint, type check, unit, integration (Postgres in service container), e2e smoke (Playwright), axe, dependency licence scan | New |
| FR-023 | **Autonomous Validation Agent (AVA)**: runs the whole model-validation workflow end to end with no analyst in the loop (column mapping, data checks, policy run, root-cause analysis of failures, mitigation trials, validation report). A human only approves or rejects (see `01`, F8) | New |
| FR-024 | **Autonomous Data Analyst**: on upload, profiles, cleans (proposed, never silent), explores, and answers questions with cited evidence; replaces the routine analyst work on governance datasets | New |
| FR-025 | Minimal LLM gateway (moved forward from FR-111): Ollama + one hosted provider, fallback to templates, `llm_mode` respected. Required by FR-023/024 for narrative only | New |

### V1 (≈ 3 months after MVP launch) — "Team-ready and integrated"
| ID | Feature |
|---|---|
| FR-101 | GitHub Action / GitLab CI template: run policy on PR, block on FAIL, comment the report |
| FR-102 | Slack + Microsoft Teams apps: alerts, approval requests (approve/reject recorded in the ledger) |
| FR-103 | SSO via OIDC (Google, Microsoft Entra ID, GitHub); SAML via a broker (enterprise plan) |
| FR-104 | Notices in all 22 Indian scheduled languages + ar, ur (RTL), es, pt, fr, sw, id; pre-generated audio (server TTS) for 2G users |
| FR-105 | Notice delivery: signed short links for SMS/WhatsApp (lender sends via their own provider; we never store phone numbers by default) |
| FR-106 | Recourse audit control (feasible counterfactuals with immutable-feature constraints) |
| FR-107 | Drift controls (PSI/KS) between a baseline and new scoring batches; scheduled runs |
| FR-108 | Explanation Stability (experimental) next to PSI |
| FR-109 | Intersectional fairness (2-way groups) with small-cell suppression |
| FR-110 | Policy templates: `eu-ai-act-annex-iv` (documentation checklist + evidence mapping), `us-ecoa-adverse-action`, `nyc-ll144` |
| FR-111 | LLM gateway: providers (Ollama, OpenAI-compatible, Anthropic, Google), fallback, cost-aware routing, per-org "LLM off / local only" |
| FR-112 | Grounded NL Q&A over evidence ("why did FAIR-001 fail?") with citations to ledger events |
| FR-113 | Data residency: region selection at org creation (IN, EU, US); all data and backups pinned |
| FR-114 | Webhooks (signed, retried) |
| FR-115 | PWA for reviewers (installable, push for approvals) |
| FR-116 | Google Workspace / Microsoft 365: export the evidence pack to Docs/Word; Drive/OneDrive file pickers for upload |
| FR-117 | Pro plan, annual billing, invoices with GST/VAT |

### V2 (≈ 6 months after V1) — "Ecosystem and attestation"
| ID | Feature |
|---|---|
| FR-201 | Independent Attestation: auditor accounts, scoped invites, co-signing, public attestation registry |
| FR-202 | Plugin SDK: custom controls as Python entry points, signed and versioned; private plugin registry per org |
| FR-203 | Integrations: Databricks, Snowflake, BigQuery (read-only connectors running *inside* the customer's warehouse via the runner), MLflow model registry import |
| FR-204 | LLM-based decision systems: govern LLM classifiers (fairness, stability, reason notices) |
| FR-205 | Enterprise: SCIM, custom roles, customer-managed keys (KMS), private deployment (Helm chart), audit-log streaming to SIEM |
| FR-206 | Insurance and hiring policy packs; healthcare risk-model pack (research partnership) |
| FR-207 | On-device notice translation pack (offline language models for lenders who cannot call external APIs) |
| FR-208 | Public "fairness report cards" (opt-in) for lenders who publish their attested results |

### V3 (after V2) — "Category leadership"
| ID | Feature |
|---|---|
| FR-301 | React Native reviewer app (only if PWA usage data shows the need) |
| FR-302 | Regulator workspace: supervisors receive and verify packs from many institutions |
| FR-303 | Benchmark consortium: anonymised, aggregated fairness baselines per sector and country |
| FR-304 | Continuous-monitoring agent for high-volume scoring (streaming), still evidence-only egress |
| FR-305 | Formal verification of simple models (monotonicity constraints proven, not just tested) |

---

## 5. How each "worldwide" requirement is met

| Requirement | Approach | Release |
|---|---|---|
| Multilingual, multi-script incl. Indian languages | next-intl message catalogs (ICU); Noto font families subset per script; notice reason phrases human-reviewed per language; machine translation only for phrasing with back-translation checks | MVP (4 langs) → V1 (30+) |
| RTL | Logical CSS properties only (`ms-`, `me-`, `start`, `end`); `dir` set from locale; mirrored icons where directional; RTL visual tests in Playwright (ar, ur) | MVP readiness, V1 languages |
| Localization | Locale-aware numbers (lakh/crore grouping for en-IN), dates, currency; per-org default locale; notices in the recipient's locale | MVP |
| Low-end devices, slow networks | Notice page: server-rendered static HTML, no JS required, ≤ 30 KB compressed, system fonts plus one subset font, service worker for offline re-open; builder app: route-level code splitting, one chart library (Recharts), no Plotly | MVP |
| Offline / edge / on-device | Local Runner (compute in the customer environment); notice audio pre-generated; offline translation packs (V2) | MVP / V1 / V2 |
| WCAG 2.2 AA | Design tokens with ≥ 4.5:1 contrast; focus visible; 24×24 px minimum targets; no drag-only interactions; charts always paired with data tables; axe in CI; manual NVDA/VoiceOver/TalkBack pass per release | MVP |
| Voice & screen reader | ARIA landmarks, live regions for job progress; read-aloud of notices (Web Speech API, with server-generated audio fallback) | MVP / V1 |
| Web, mobile, extension, API, SDKs | Web (MVP), responsive + PWA (V1), RN app (V3, conditional), **no browser extension** (replaced by CI gate, see `01`, §3), public REST API (MVP), Python SDK (MVP), TypeScript SDK generated from OpenAPI (V1) | — |
| Teams, orgs, RBAC, SSO, audit logs | Orgs + 5 roles (MVP); OIDC SSO (V1); SAML/SCIM (V2); every privileged action is a ledger event (MVP) | — |
| Privacy by design, GDPR, DPDP, SOC 2 readiness | Data minimisation (evidence-only egress), retention policies per org, DSAR export/delete endpoints, encryption at rest and in transit, region pinning, sub-processor list, DPA template, SOC 2 control mapping (see `06`) | MVP → V1 |
| Explainability everywhere | Output Contract (§3) | MVP |
| Integrations | GitHub/GitLab (V1), Slack/Teams (V1), Google Workspace/M365 (V1), warehouses (V2), plugin SDK (V2) | — |
| Free tier, plans, metering, billing | Meter events in Postgres; Razorpay (India, UPI) + Stripe (rest of world) | MVP |
| Model-agnostic, multiple providers, local models | ML: sklearn/XGB/LGBM/ONNX/prediction-only; LLM gateway with local Ollama, fallback, and cost-aware routing | MVP (ML) / V1 (LLM) |

---

## 6. Prioritisation (RICE)

Reach = organisations affected per quarter (estimate for months 1–6). Impact: 3 = massive, 2 = high, 1 = medium, 0.5 = low.
Confidence: 0–100%. Effort = engineer-weeks. RICE = R × I × C ÷ E.

| ID | Feature | Reach | Impact | Conf. | Effort (wk) | RICE | Release |
|---|---|---|---|---|---|---|---|
| FR-001 | Safety fixes (M0) | 100 | 2 | 100% | 1 | 200 | MVP |
| FR-010 | Gated controls + CIs | 100 | 3 | 80% | 2 | 120 | MVP |
| FR-019 | Local Runner + SDK/CLI | 150 | 3 | 60% | 3 | 90 | MVP |
| FR-012 | Evidence Ledger | 100 | 2 | 80% | 2 | 80 | MVP |
| FR-013 | Evidence Pack export | 100 | 3 | 70% | 3 | 70 | MVP |
| FR-008 | Bring-your-own model | 100 | 2 | 80% | 2 | 80 | MVP |
| FR-015 | Notices v1 (4 langs) | 60 | 3 | 60% | 3 | 36 | MVP |
| FR-005/006/007 | Engine package, queue, object storage | 100 | 2 | 90% | 4 | 45 | MVP (foundation) |
| FR-002/003 | Orgs, RBAC, auth hardening | 100 | 2 | 90% | 3 | 60 | MVP |
| FR-014 | Open-source verifier | 80 | 2 | 70% | 1 | 112 | MVP |
| FR-009 | AutoML leakage fix | 40 | 1 | 100% | 0.5 | 80 | MVP |
| FR-020 | Billing + metering | 100 | 1 | 80% | 2 | 40 | MVP |
| FR-017 | WCAG baseline | 100 | 1 | 90% | 1.5 | 60 | MVP |
| FR-101 | CI gate (GitHub Action) | 120 | 2 | 70% | 1 | 168 | V1 (first) |
| FR-104 | Notices: 30+ languages | 60 | 2 | 50% | 4 | 15 | V1 |
| FR-102 | Slack/Teams | 60 | 1 | 70% | 2 | 21 | V1 |
| FR-103 | OIDC SSO | 40 | 1 | 90% | 1 | 36 | V1 |
| FR-106 | Recourse audit | 50 | 2 | 50% | 3 | 17 | V1 |
| FR-111 | LLM gateway + routing | 50 | 1 | 70% | 2 | 18 | V1 |
| FR-113 | Data residency regions | 30 | 2 | 80% | 3 | 16 | V1 |
| FR-201 | Attestation | 30 | 3 | 40% | 6 | 6 | V2 |
| FR-301 | React Native app | 10 | 0.5 | 30% | 8 | 0.2 | V3 (conditional) |

Interpretation: build the foundation (FR-005/006/007) first because everything depends on it, even though its RICE is not the highest. After that, follow RICE order within each release. The CI gate (FR-101) scores highest of all but depends on FR-019, so it leads V1.
