# 11 — MVP Launch Checklist

> Every item needs an owner and evidence (a link to a CI run, a document, or a screenshot). Launch only when all **Blocking** items are checked.

## A. Product completeness (Blocking)
- [ ] All M0–M8 exit criteria in `07-implementation-plan.md` met
- [ ] No fabricated, simulated, or stub data reachable via the UI or API (grep for `simulat`, `sample metrics`, `TODO: real` returns nothing in `backend/app` and `frontend/`)
- [ ] Experimental features carry an "Experimental" label (explanation stability)
- [ ] Draft policy templates are labelled "Draft — not legal advice" unless counsel-reviewed
- [ ] Golden flows F-1 to F-8 (`09`, §6) pass in Playwright in en, hi, and ar (RTL) at 360 px and 1280 px
- [ ] Hosted-vs-runner parity test green (M6-04)
- [ ] A pack exported from production verifies offline with the published `trustara-verify`

## B. Quality (Blocking)
- [ ] `make check` green on `main`
- [ ] AI-evaluation gates in `10`, §11 green; results committed
- [ ] Load test targets met (`03`, §10); report committed
- [ ] Notice page: ≤ 30 KB, LCP < 2.5 s on throttled 3G, works with JS disabled
- [ ] Zero serious/critical axe violations; manual screen-reader script executed (NVDA + VoiceOver + TalkBack)

## C. Security (Blocking)
- [ ] Tenant-isolation and RBAC suites cover 100% of `/v1` endpoints
- [ ] Pen test (external or ASVS L2 self-assessment) with no open high/critical findings
- [ ] Secrets: none in the repo or its history (gitleaks on full history after M8-09); production secrets in the platform secret store
- [ ] CSP, HSTS, and security headers verified (grade A)
- [ ] Heavy-worker sandbox verified: no egress except storage, non-root, read-only FS
- [ ] Dependency scans clean (no high/critical); SBOM generated
- [ ] Ledger daily verification job running; alert tested
- [ ] Signing-key backup and rotation runbook tested
- [ ] Rate limits active on auth, notices, and the API

## D. Privacy and legal (Blocking)
- [ ] Terms of Service, privacy notice, cookie notice published
- [ ] DPA template (GDPR Art. 28 + DPDP processor terms) available
- [ ] Sub-processor list published (hosting, email, payments, LLM providers if enabled)
- [ ] Retention job verified (a dataset past retention is deleted; ledger hashes remain)
- [ ] DSAR export and delete tested end-to-end
- [ ] `llm_mode` defaults to `off` in the IN and EU regions; verified
- [ ] COMPAS and other uncertain-licence datasets removed from bundled samples (or licence confirmed in writing)
- [ ] Licence scan of dependencies passes the allowlist; third-party notices file generated
- [ ] Marketing claims reviewed: no "immutable", "compliant", or "certified" claims without qualification; "tamper-evident" and "helps you evidence" wording used instead

## E. Operations (Blocking)
- [ ] Production and staging environments in the IN region; DNS, TLS, CDN configured
- [ ] Backups: PITR enabled; restore drill completed and timed
- [ ] Monitoring dashboards and SLO alerts routed to on-call (phone/SMS)
- [ ] Incident-response runbook, status page, and support email live
- [ ] Billing: Razorpay and Stripe in live mode; test purchase and refund done; GST invoices correct

## F. Go-to-market (Non-blocking but planned)
- [ ] Landing page with the 10x promise, pricing, security page, and docs
- [ ] Docs: quickstart (hosted), runner quickstart, GitHub Action, API reference (from OpenAPI), verifier guide, policy reference
- [ ] 3 public benchmark report cards (Adult, German Credit, Folktables) with downloadable verifiable packs
- [ ] Design-partner case study (with written approval)
- [ ] Launch posts: Product Hunt, Hacker News (Show HN), LinkedIn, Indian fintech communities
- [ ] Analytics (privacy-friendly, cookieless, self-hosted or EU/IN-hosted) for activation-funnel metrics in `08`, §5

## G. Post-launch (first 30 days)
- [ ] Daily review of errors, failed jobs, and faithfulness rejections
- [ ] Weekly design-partner calls
- [ ] Measure time-to-first-signed-pack; fix the top 3 drop-off points
- [ ] Triage V1 backlog order based on usage data
