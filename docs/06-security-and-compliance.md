# 06 — Security, Privacy, and Compliance

> Not legal advice. Every regulatory mapping below must be reviewed by qualified counsel before it is used in sales material or policy templates (tracked as task M8-07 in `07`).

## 1. Assets and trust boundaries

| Asset | Sensitivity | Where it lives |
|---|---|---|
| Customer datasets (may contain personal and financial data) | Critical | Object storage (hosted mode) or never with us (runner mode) |
| Model artifacts (customer IP; pickles can execute code) | High | Object storage; loaded only in sandboxed workers |
| Evidence bundles, control results | High (commercially sensitive) | Postgres + object storage |
| Ledger + signing keys | Critical (integrity is the product) | Postgres; private keys envelope-encrypted |
| Notices | Medium (reasons are personal data about a decision) | Postgres + CDN cache keyed by unguessable token |
| User credentials, sessions, API keys | Critical | Hashed in Postgres |
| Billing data | Medium | Payment providers hold card/UPI data; we store only IDs |

Trust boundaries: browser ↔ CDN ↔ web/API; API ↔ workers (queue); workers ↔ customer-uploaded code (pickles); platform ↔ LLM providers; platform ↔ customer runner; public ↔ notice pages.

## 2. Threat model (STRIDE + OWASP Top 10 2021 + LLM risks)

| # | Threat | Category | Mitigation | Verified by |
|---|---|---|---|---|
| T1 | Tenant A reads tenant B's data by guessing IDs (IDOR) | OWASP A01 | Org from auth context only; Postgres RLS; random UUIDv7 IDs; 404 (not 403) for other tenants | Auto-enumerated isolation test suite (`03`, §10) |
| T2 | Privilege escalation (Viewer approves a run) | A01 | A central `require(permission)` dependency on every route; RBAC matrix test generated from the router | RBAC matrix test |
| T3 | Credential stuffing, brute force | A07 | Argon2id; per-account + per-IP limits in Redis; client IP from the trusted proxy hop only (fixes the current XFF bypass); breached-password check (k-anonymity HIBP range API, optional); TOTP 2FA; lockout notifications | Unit + integration tests |
| T4 | Session theft via XSS | A03/A07 | HttpOnly `__Host-` cookies; strict CSP (`default-src 'self'`; script nonces; no `unsafe-inline` scripts); React escaping; no `dangerouslySetInnerHTML`; reports rendered with autoescaping templates (Jinja2 `autoescape=True`) | CSP test, ZAP baseline |
| T5 | CSRF | A01 | SameSite=Lax + double-submit token on mutating requests | Integration test |
| T6 | Injection (SQL, pandas `query`, formula injection in CSV exports) | A03 | ORM/bound parameters only; remove `DataFrame.query` on user text (replace with a parsed AST → boolean mask builder); CSV export escapes cells starting with `= + - @ \t \r` | Unit tests, bandit |
| T7 | Remote code execution via uploaded pickle (`.joblib`) | A08 | Pickles only in **sandboxed heavy workers**: separate pod, non-root, read-only root FS, no service-account token, egress denied except object storage, seccomp `RuntimeDefault`, gVisor runtime class where available (V1), 4 GiB / 30 min limits. Prefer ONNX/XGBoost JSON/LightGBM text (no code execution). The UI warns that pickles execute code | Pen test, NetworkPolicy test |
| T8 | Memory DoS via huge uploads | A04 | Uploads go directly to object storage with a size-bound presigned URL; workers stream with row caps; per-plan limits | Load test |
| T9 | SSRF via webhooks or URL import | A10 | Webhook URLs: https only, DNS resolution checked against private/link-local ranges at send time, no redirects, 5 s timeout | Unit test |
| T10 | Ledger tampering by an insider or a DB compromise | Integrity | Hash chain + daily signed roots + RFC 3161 timestamps + optional public anchoring of daily roots (V1: publish roots to a public transparency file in a separate bucket/repo); DB role cannot UPDATE/DELETE events | Chain-verification job daily; verifier tests |
| T11 | Signing-key theft | Integrity | Envelope encryption; KMS (V1); keys never leave workers; rotation runbook; customer-held keys (V2) | Key-rotation drill |
| T12 | Forged runner bundles claiming PASS | Integrity | Server recomputes verdicts from metrics; bundle schema validation; engine version allowlist; runs labelled `mode=runner` with "computed by customer environment" in packs; optional customer signature (V2). **Honest limit:** we cannot prove the customer ran on the data they claim; packs say so explicitly | Unit tests |
| T13 | Prompt injection via column names, category values, or feature display names reaching the LLM | LLM01 | LLM inputs are built from **allowlisted fields** (reason codes, sanitised display names ≤ 40 chars, letters/digits/spaces only); system prompt forbids instructions in data; outputs pass the deterministic faithfulness checker; any failure → template fallback; the LLM has no tools and no network access | Prompt-injection test set in `10` |
| T14 | Sensitive data disclosed to LLM providers | LLM06 | `llm_mode` default `off` in IN/EU; never send rows or identifiers; provider DPAs; regional endpoints where available; local Ollama option | Unit test asserting payload contents |
| T15 | Insecure LLM output handling (XSS through generated text) | LLM02 | Generated text is treated as untrusted plain text; rendered escaped; length-capped | Unit test |
| T16 | Notice token enumeration | A01 | 128-bit random tokens; constant-time hash lookup; per-IP rate limit on `/n/*` misses; `noindex` headers; revocation | Unit test |
| T17 | Abuse: using the free tier to mass-generate notices or as free compute | Abuse | Plan limits enforced before enqueue; email verification required before runs; per-org concurrency caps; anomaly alerts on usage spikes | Integration test |
| T18 | Vulnerable dependencies | A06 | Dependabot/Renovate; pip-audit, npm audit, Trivy in CI; pinned lockfiles (`uv.lock`, `package-lock.json`) | CI |
| T19 | Secrets in the repo | A05 | Remove the hardcoded DB password default and committed k8s secret values (M0); gitleaks pre-commit + CI; history purge before the repo goes public | CI |
| T20 | Error messages leak internals | A05 | RFC 9457 problems with generic `detail` for 5xx; full errors only in logs with `request_id`; no Origin reflection | Contract test |
| T21 | Missing security logging | A09 | Security events (login, failed login, role change, key creation, export) → ledger + structured logs; alerting on anomalies | Log review |
| T22 | Supply-chain risk in the published SDK/verifier | A08 | PyPI trusted publishing (OIDC), Sigstore-signed releases, SBOM (CycloneDX) per release | Release checklist |

## 3. Security controls by layer

### 3.1 Edge
Cloudflare WAF managed rules, bot fight mode, rate limits on `/v1/auth/*` and `/n/*`; TLS 1.2+ only; HSTS (preload after launch).

### 3.2 Web app headers (Next.js middleware)
`Content-Security-Policy` (nonce-based), `Strict-Transport-Security: max-age=63072000; includeSubDomains`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `frame-ancestors 'none'`. Notice pages add `X-Robots-Tag: noindex`.

### 3.3 API
* CORS: exact allowlist from `ALLOWED_ORIGINS` only; no regex in production; errors never reflect Origin.
* Request size limit: 1 MB for JSON (uploads bypass the API).
* All inputs validated by Pydantic models with `extra="forbid"`.
* Structured audit of privileged actions → ledger.

### 3.4 Workers
Heavy worker sandbox as in T7. Light and LLM workers have no access to dataset buckets except the specific prefixes they need (IAM policy per worker type).

### 3.5 Data protection
* **In transit:** TLS everywhere, including Postgres (`sslmode=verify-full`) and Redis (TLS on managed services).
* **At rest:** provider encryption (AES-256) for disks, DB, and buckets, **plus** application-level envelope encryption for dataset objects and ledger payloads with per-object data keys (`data_keys` table) to enable crypto-shredding.
* **Key management:** MVP: a master key from a sealed secret (`APP_MASTER_KEY`, 32 bytes base64), rotated yearly. V1: cloud KMS per region.
* **Secrets:** env vars injected from the platform secret store; never in images or git; `.env` only for local dev.

## 4. Privacy by design

| Principle | Implementation |
|---|---|
| Data minimisation | Runner mode by default in onboarding for personal data; notices store reason codes, not features; `features` in hosted notice requests are discarded after the job |
| Purpose limitation | Customer data is used only to provide the service; **never** used to train our models or shared across tenants. The V3 benchmark consortium is opt-in and uses only aggregated metrics |
| Storage limitation | `orgs.retention_days` (default 730); a nightly job deletes expired datasets, notices, and job params, and crypto-shreds ledger payloads (hashes remain) |
| Small-cell protection | Groups with n < 10 are suppressed in all outputs; optional Laplace noise (ε configurable, default off) on group counts in bundles |
| Transparency | Public sub-processor list, DPA template, privacy notice, and a "what leaves your environment" view in the CLI (`--dry-run`) |
| Data subject rights | `/v1/me/export`, `DELETE /v1/me`; org-level DSAR tooling for notice recipients (lookup by `external_ref`; delete/revoke) |
| Data residency | Region chosen at org creation and immutable; all data, backups, and logs stay in-region; the global directory stores only email → region and billing IDs |

### 4.1 Regulation mapping (to be counsel-reviewed)

| Regulation | Our role | Key obligations we must meet | Status |
|---|---|---|---|
| **India DPDP Act 2023 + DPDP Rules 2025** | Data Processor for customer data; Data Fiduciary for account data | Processor contract (DPA) with fiduciary customers; reasonable security safeguards; breach notification to the customer without delay; deletion on contract end; Indian-region hosting option. Most Rules obligations apply from 13 May 2027 *(verify)* | Design complete; DPA template M8 |
| **GDPR / UK GDPR** | Processor (customer data), controller (account data) | Art. 28 DPA, SCCs for transfers (avoided by EU region), records of processing, DPIA support for customers, 72h breach notice to customers | Design complete |
| **EU AI Act** | Provider of a governance tool (not itself high-risk); our **customers** are providers or deployers of high-risk systems | Evidence pack maps to Annex IV technical-documentation headings, Art. 10 data governance, Art. 13 transparency, Art. 14 human oversight (review workflow), Art. 12 record-keeping (ledger). High-risk dates may move to Dec 2027 if the Omnibus is formally adopted *(verify)* | Template `eu-ai-act-annex-iv` in V1 |
| **RBI FREE-AI** (recommendations) | Supports regulated entities | Board AI policy evidence, model audits, explainability, consumer communication, incident logging | Template `rbi-credit` draft in MVP |
| **US ECOA / Reg B** | Supports creditors | Specific principal reasons for adverse action; our notices supply reasons, and the creditor remains responsible for the legal notice | Template V1 |
| **NYC LL144** | Supports employers/auditors | Impact ratios by sex and race/ethnicity categories; independent auditor (F7) | Template V1, attestation V2 |
| **SOC 2 (Type I → II)** | Service organisation | Readiness programme below | Start month 6 |
| **ISO/IEC 42001** (AI management system) | Optional later | Our own AI usage (LLM rephrasing) documented | V2 consideration |

### 4.2 SOC 2 readiness plan
| Month | Activity |
|---|---|
| 0–3 (MVP) | Policies written (security, access, change management, incident response, vendor, BCP/DR); MFA enforced for staff; CI-enforced code review; centralised logging; asset inventory |
| 4–6 | Quarterly access reviews; vulnerability management SLAs (critical 7 days, high 30 days); a backup restore test documented; a tabletop incident exercise; an external pen test |
| 6–9 | Evaluate compliance-automation tooling only once revenue justifies it (≈ $8–15K/yr); Type I audit window |
| 9–15 | Type II observation period (≥ 3 months) |

## 5. Incident response
* Severity levels: SEV1 (data exposure, ledger integrity failure, outage > 1h), SEV2, SEV3.
* SEV1: incident commander assigned within 15 min; customer notification within 24h of confirmation (sooner where a contract or law requires); regulator notifications handled by the customer as fiduciary/controller, with our support.
* **Ledger integrity failure** (verification job finds a mismatch): freeze appends for the org, page on-call, preserve DB snapshots, notify the customer, publish a post-mortem.
* Runbooks live in `deploy/runbooks/` (created in M8).

## 6. Security testing cadence
| Activity | Frequency |
|---|---|
| SAST (bandit, eslint security rules), dependency audit, secret scan, image scan | Every PR |
| Tenant-isolation + RBAC suites | Every PR |
| DAST (ZAP baseline) against staging | Weekly |
| Ledger full-chain verification | Daily per org |
| External penetration test | Before public launch, then yearly |
| Restore drill | Monthly |
| Prompt-injection regression set | Every PR touching `app/llm` or `engine/notices` |
