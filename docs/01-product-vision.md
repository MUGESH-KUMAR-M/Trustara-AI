# 01 — Product Vision and Differentiation

> Product name: **Trustara**. Repo: `Trust-AI`. Written 2026-11-20.
> Regulatory and market facts were checked on 2026-11-20. Sources are listed at the end, and anything marked *(verify)* must be re-checked before external use.

---

## 1. The core problem

Organisations increasingly let **tabular ML models make or shape decisions about people**: who gets
a loan, an insurance price, a job interview, a hospital follow-up, a benefit. Three groups suffer
when those models cannot be trusted:

| Who | What hurts today |
|---|---|
| **The person affected** (loan applicant, job seeker, patient) | Gets a "no" with no reason, or a reason in a language or reading level they cannot use. Has no way to check that the decision was fair. Billions of people in India, Africa, Southeast Asia and Latin America are now scored by models built by lenders and platforms with small compliance teams. |
| **The team that builds and deploys the model** (data scientists, risk and compliance officers at banks, NBFCs, fintechs, insurers, HR-tech) | Must show regulators and auditors evidence that the model is accurate, fair, explainable and monitored. Today that evidence is a pile of notebooks, screenshots and Word documents, assembled by hand for each audit, that nobody outside the team can verify. |
| **The checker** (regulator, internal auditor, external auditor, journalist) | Gets PDFs they cannot verify. They cannot tell whether a fairness table was cherry-picked, re-run on different data, or edited after the fact. |

Regulatory pressure is real and dated, but uneven:
* **EU AI Act:** credit scoring and employment are high-risk (Annex III). The original high-risk obligations date is 2 Aug 2026. A **provisional** Digital Omnibus deal (7 May 2026) would defer stand-alone Annex III obligations to **2 Dec 2027** *(verify formal adoption)*.
* **India:** the DPDP Rules 2025 were notified in Nov 2025 with an 18-month phased rollout; most obligations (notices, security safeguards, breach reporting) apply from **13 May 2027** *(verify)*. The RBI FREE-AI Committee report (Aug 2025) sets out 7 "Sutras" and 26 recommendations, including governance, audit, and "Understandable by Design". These are recommendations, not yet binding directions *(verify)*.
* **US:** ECOA/Reg B require specific adverse-action reasons for credit denials; NYC Local Law 144 requires bias audits of automated hiring tools.

**What the existing code already does well** is the analytical half: data health, fairness metrics,
SHAP, model training. **What it lacks** is the half that buyers pay for and that affected people
need: *verifiable evidence* and *understandable explanations delivered to the person*.

---

## 2. Competitive landscape (top 10 and the open-source baseline)

| # | Product | What it does | Main buyer |
|---|---|---|---|
| 1 | **IBM watsonx.governance** (incl. OpenScale lineage) | Enterprise model inventory, risk workflows, fairness/drift monitoring, factsheets. Named a Leader in Gartner's first AI Governance Platforms MQ (Jun 2026). | Large banks, regulated enterprises |
| 2 | **Credo AI** | Governance and policy "packs" mapped to regulations, AI registry, risk assessments, reporting. | Enterprise GRC teams |
| 3 | **Holistic AI** | Governance platform plus bias audits (incl. NYC LL144), risk management, inventory. | Enterprise, HR-tech |
| 4 | **Fiddler AI** | ML/LLM observability, explainability, monitoring, guardrails, governance controls (raised $30M, Q1 2026). | ML platform teams |
| 5 | **Arize AI** (+ Phoenix, open source) | ML and LLM observability, tracing, evals, drift. | ML/AI engineering |
| 6 | **ValidMind** | Model risk management: automated model documentation and validation for banks (SR 11-7 style). | Model risk teams at banks |
| 7 | **Monitaur** | Model governance and assurance for insurance and financial services. | Insurers |
| 8 | **ServiceNow AI Control Tower** / **OneTrust AI Governance** | Governance workflows bolted onto existing GRC/IT platforms. | Enterprises already on those suites |
| 9 | **Giskard** (open core) | Testing and scanning of ML and LLM models for bias, robustness and performance issues. | ML engineers |
| 10 | **Evidently AI** (open core) | Data and ML monitoring reports, test suites, LLM evals. | ML engineers |

**Open-source building blocks** (libraries, not products): Fairlearn (MIT), AIF360 (Apache-2.0),
SHAP (MIT), Microsoft Responsible AI Toolbox (MIT), Aequitas, DiCE (MIT, counterfactuals).
**Vertical players:** Zest AI and FICO produce adverse-action reasons, but only for their own credit models.
**Consolidation:** Snowflake bought TruEra, Cisco bought Robust Intelligence, and Palo Alto Networks bought Protect AI. The large platforms are absorbing generic observability.

### Gaps they leave (where we can win)
1. **Evidence nobody outside the vendor can verify.** Every platform stores audit logs in its own database. An auditor must trust the vendor's database and screenshots.
2. **Built for the bank, not for the borrower.** None deliver explanations *to the affected person*, in their language and at their reading level, on a cheap phone.
3. **Data must be uploaded to the vendor.** SaaS governance platforms ingest data or predictions. Many lenders in India and the EU cannot or will not send personal data to a foreign SaaS.
4. **Priced and designed for enterprises.** Six-figure contracts and multi-month implementations. An NBFC with a 3-person risk team, a credit union, or a 50-person fintech is unserved.
5. **Point metrics, not decisions.** Tools show a disparate-impact ratio of 0.78 but rarely say "with 41 people in this group, we cannot tell", which is exactly the case that small lenders and small subgroups hit.

---

## 3. Differentiated features (original designs)

HARD RULE applied: none of these copies a competitor's product or feature set. For each, we state what exists,
what is different, and why it is hard to copy. Where the moat is thin, we say so.

### F1. Evidence Ledger (verifiable, append-only, independently checkable)
* **What exists:** audit logs in vendor databases; PDF factsheets; some platforms export JSON.
* **Ours:** every action (upload, cleaning, training, evaluation, approval, notice) becomes a ledger event. Each event is canonicalised (RFC 8785 JSON), hashed with SHA-256, and **chained** to the previous event. Each day's events are sealed in a Merkle root **signed with the organisation's Ed25519 key** and optionally timestamped by an RFC 3161 Timestamp Authority. Evidence packs embed inclusion proofs. An **open-source offline verifier** (`trustara-verify`, Apache-2.0) lets any auditor or regulator confirm, without an account and without trusting us, that a fairness table in a PDF matches what was computed and has not been edited since.
* **Moat:** hash chains are easy to copy. The moat is (a) an **open, documented evidence format** that auditors adopt, which gives a standard-setting advantage; (b) accumulated history: a customer's chain becomes more valuable the longer it runs, and switching means breaking continuity; (c) the auditor-side network (F7). **Honest:** this moat is moderate and depends on adoption, not technology.

### F2. Gated Controls with "insufficient evidence" as a first-class verdict (replaces the weighted CTS)
* **What exists:** dashboards of metrics with thresholds; composite scores (including our own CTS, which masks failures).
* **Ours:** a **Trust Policy** is a versioned set of controls (for example "approval-rate ratio between groups ≥ 0.80 for every protected group with at least 200 members"). Each control returns **PASS / FAIL / INSUFFICIENT_EVIDENCE / NOT_APPLICABLE / ERROR**, with a bootstrap confidence interval, the sample size, and the **minimum detectable effect**. The overall status is the *worst gate*, so nothing can be averaged away. The legacy 0–100 score remains only as a secondary summary and is **never shown without its gates**. Policies ship as **jurisdiction templates** (RBI FREE-AI, EU AI Act Annex IV technical documentation, ECOA adverse-action, NYC LL144 impact ratios), each control linked to the clause it evidences.
* **Moat:** statistics are copyable. The defensible parts are the **curated, versioned, lawyer-reviewed control library per jurisdiction**, plus the empirical calibration of thresholds on our evaluation sets (`10-ai-evaluation.md`). Moderate moat; it grows with each jurisdiction.

### F3. Local-First Evidence Runner (data never leaves the customer)
* **What exists:** open-source test libraries run locally but produce no governed or verifiable evidence; SaaS platforms require data or predictions to be sent to them.
* **Ours:** `pip install trustara`, then `trustara run --policy rbi-credit-v1 --data apps.parquet --model model.pkl`. All computation happens in the customer's environment (laptop, VPC, or CI). Only **evidence bundles** leave: metrics, intervals, hashes, and charts' aggregate data, with small-cell suppression (k ≥ 10) and optional differential-privacy noise on group counts. The bundles are signed and appended to the hosted ledger. The same engine powers the hosted app, so results are identical. A GitHub Action / GitLab CI template **blocks a model release** when a gate fails.
* **Moat:** solves data-residency rules (DPDP, GDPR, bank secrecy) by architecture rather than by contract. It is hard for upload-centric incumbents to retrofit without re-architecting. Strong for our wedge.

### F4. Decision Notices for affected people ("your reasons, in your language")
* **What exists:** credit bureaus and vertical lenders produce English reason codes for their own models; explanation tools produce charts for data scientists, not for the person.
* **Ours:** for each adverse decision, Trustara turns the model's SHAP attribution into **2–4 plain-language principal reasons and one actionable step** (from a feasibility-constrained counterfactual, F6). It renders them in **22 Indian scheduled languages plus major world languages**, at a target reading level of about grade 6, with **read-aloud audio** for low-literacy users. Delivery is a ≤ 30 KB page reachable via SMS/WhatsApp link that works on 2G and on Android Go devices. Every notice is a ledger event, so the lender can prove *what* was told to *whom* and *when*. Text is **template-first** (deterministic slots filled from numbers). An LLM may only rephrase, and an automatic **faithfulness check** rejects any rephrasing that changes a feature, direction, or number.
* **Moat:** strongest of the set. (a) Human-validated multilingual reason-phrase corpora per domain take years to build; (b) regulator-acceptable templates per jurisdiction; (c) a low-bandwidth delivery stack that enterprise competitors do not prioritise; (d) it creates **consumer-facing reach** (millions of notice views), which no governance competitor has.

### F5. Explanation Stability Watch (honest version of the Temporal Explainer)
* **What exists:** drift monitors on input distributions (PSI, KS) and on performance.
* **Ours:** keeps the existing Temporal Explainer research, but **only as an experimental signal next to PSI**, with an explicit label. It is promoted to a gate **only after** it beats PSI on held-out real data per `10-ai-evaluation.md`. Today's evidence says it does not (see `00`, §8.2).
* **Moat:** none yet. Kept because of sunk research value and because the research culture is a brand asset. **Not marketed as a differentiator.**

### F6. Recourse Audit
* **What exists:** counterfactual libraries (DiCE) for data scientists; rarely shipped as a governance control.
* **Ours:** a control that asks, for rejected people: *is there a feasible, actionable change (respecting immutable features such as age, and plausible ranges) that would flip the decision?* It reports the share of rejected applicants with **no** feasible recourse, broken down by protected group. The same counterfactual feeds the "one step you can take" line in F4.
* **Moat:** moderate. The value is in the domain constraint libraries (what is actionable in Indian lending vs US mortgages).

### F7. Independent Attestation Workflow (V2)
* **What exists:** audit firms working over email; NYC LL144 audits delivered as PDFs.
* **Ours:** an org invites an external auditor with scoped, time-boxed read access. The auditor re-runs the verifier, adds findings, and **co-signs** the evidence pack with their own key. A public registry lets anyone check that a pack was attested by firm X.
* **Moat:** two-sided network effects (auditors and organisations). Hardest to build and slowest, which is why it is V2.

### F8. Autonomous Validation Agent (AVA) — replaces the routine validator and analyst workload
*Added 2026-11-20 at the founder's direction: the product should replace the work of the roles it touches, not just assist them.*

**Roles targeted and how much of each we replace**

| Role (from the AI-roles list) | Work AVA does with no human | Work that legally or practically stays human |
|---|---|---|
| Model Validator / Model Risk Analyst | All of it except sign-off: column mapping, data checks, metric computation, root-cause analysis, mitigation trials, the validation report | Final approve/reject (one click) |
| Data Analyst (on governance datasets) | Profiling, cleaning proposals, EDA, Q&A with cited numbers, data-quality report | Deciding whether a proposed cleaning step is acceptable for the business |
| AI Governance Specialist | Evidence collection, regulation mapping, audit trail, drafting the governance memo | Choosing policy thresholds, talking to the regulator |
| AI Auditor (external) | Re-verification of packs (F1, F7) | Independent opinion and signature |
| Data Scientist / MLOps (governance part only) | Fairness and explainability checks, release gating in CI | Building and deploying the model |

* **What exists:** governance platforms compute metrics and dashboards; a human analyst still decides which columns are protected, interprets failures, tries fixes, and writes the report. General "AI data analyst" chat tools (ChatGPT data analysis, Julius, Databricks Assistant) answer questions but produce no verifiable evidence and know nothing about fairness policy.
* **Ours:** a deterministic-first agent that runs the full validation playbook:
  1. **Map:** infer target, prediction, score, and protected or proxy attributes (name/value heuristics plus association tests); low-confidence mappings are flagged, never guessed silently.
  2. **Check:** run data-health controls and the policy.
  3. **Diagnose:** for every FAIL or INSUFFICIENT_EVIDENCE, find the cause: which features act as proxies (association with the protected attribute × SHAP contribution), which subgroups drive the gap, and whether it is a data problem (label imbalance, missingness by group) or a model problem.
  4. **Try fixes:** re-run with candidate mitigations (reweighing, group-aware thresholds, ExponentiatedGradient, proxy-feature removal) and report the fairness/accuracy trade-off of each as evidence. **Nothing is deployed automatically.**
  5. **Write:** a validation report in which every sentence cites a control result or ledger event; the LLM writes prose only, and a citation checker rejects any uncited number.
  6. **Recommend** a decision (approve / reject / approve with conditions) with reasons. The human clicks once.
* **Moat:** the playbook encodes validator expertise per jurisdiction (what a credit validator in India checks first), every step is evidence-backed and ledgered (a chat assistant cannot do this), and recommendation quality is measured against human validators (`10`, §12). The playbooks and the measured agreement data accumulate over time.
* **Honest limits:** (1) EU AI Act Art. 14 and RBI FREE-AI expect human accountability, so the final sign-off stays human; we sell it as "one validator does the work of a team", not "no humans". (2) "Replace" claims in marketing must be backed by the agreement metric in `10`, §12; until that bar is met the agent is labelled "Assistant mode".

### Ideas from the brief we are rejecting or reshaping (blunt)
| Brief item | Verdict | Replacement |
|---|---|---|
| React Native mobile app | **Weak for MVP/V1.** Builders work on laptops, and affected people need a link, not an install. | A responsive web app plus an installable **PWA** for reviewers (approvals, alerts). The notice page *is* the mobile product. React Native only in V3 if data shows reviewers need native push. |
| Browser extension | **Weak.** There is no browsing workflow in model governance. | **CI/CD gate** (GitHub Action, GitLab template) and Slack/Teams approval cards. |
| Voice support | Voice *commands* are a gimmick here. | **Read-aloud audio of notices** in local languages for low-literacy users (real need), plus full screen-reader support. |
| "Verify safety of AI outputs" / LLM evaluation | **Red ocean** (Arize Phoenix, Langfuse, Braintrust, Promptfoo, DeepEval, Galileo, Patronus…) and not what the code does. | Stay with **decision models**. V2 extends gated controls to *LLM-based classifiers that make decisions* (for example an LLM that triages loan applications), which reuses our fairness and notice stack. LLMs are used *inside* the product for rephrasing and translation, behind faithfulness checks. |
| Offline-first / on-device inference | Reframed. | The **Local-First Runner** (F3) is the meaningful version: compute where the data is. The notice page works offline after first load (service worker). |
| A single 0–100 trust score as the headline | **Harmful** (masks failures). | Gated controls (F2). |

---

## 4. Target users

| Segment | Role | Why they would use it | Priority |
|---|---|---|---|
| **Small and mid-size lenders**: Indian NBFCs and fintech lenders, credit unions, microfinance, BNPL | Head of risk, credit-model data scientist, compliance officer | Need regulator-ready evidence without an enterprise budget; need borrower-facing reasons; cannot ship data abroad | **Wedge** |
| Affected individuals (borrowers) | End users of notices | Understand and act on a decision, in their language | Reached through the wedge (free to them) |
| Model developers / ML consultancies | Data scientist | Local runner + CI gate: "pytest for fairness and explainability" | Bottom-up funnel (free tier) |
| External auditors and audit firms | Auditor | Verifier + attestation workflow | V1/V2 channel partners |
| Regulators and public-sector bodies | Supervisor | Free verifier; supervisory sandboxes | Influence, not revenue |
| Insurers, HR-tech (LL144), healthcare risk models | Same roles as the wedge | Same engine, different policy templates | V2 expansion |
| Education | Students, professors | Free academic tier; course material from the research | Community, low priority |
| Large enterprises | GRC teams | Will buy IBM/Credo/ServiceNow | **Not targeted** before year 2 |

### The sharpest wedge
**"Fair-lending evidence pack + borrower reason notices for credit models, for small and mid-size
lenders in India, built to also satisfy EU AI Act Annex IV and US adverse-action requirements."**

Why this wedge: (1) the existing code is already strongest on tabular classification, fairness and SHAP; (2) RBI FREE-AI plus DPDP create a 2026–27 deadline; (3) data-residency concerns favour the local runner; (4) multilingual notices are a visible, demo-able differentiator; (5) small lenders are ignored by enterprise vendors; (6) the same pack sells to EU and US lenders with a policy-template change.

**Risk we accept:** FREE-AI is guidance, not binding; buyers may delay until RBI issues directions.
Mitigation: lead with DPDP notices and borrower-communication value (complaints, customer trust), and use the bottom-up runner as a funnel independent of regulation.

---

## 5. The 10x promise

> **Turn any credit or decision model into a regulator-ready, independently verifiable evidence pack — and plain-language reasons each affected person can read in their own language — in under one hour, without your data ever leaving your environment.**

Baseline for "10x": a manual fairness and explainability write-up for one model takes a small team about 2–4 weeks (assumption; to be validated in customer interviews, see `08`).

---

## 6. Non-goals (for the next 12 months)
* Real-time production traffic monitoring at high scale (Arize/Fiddler territory).
* LLM tracing, prompt management, or chatbot evaluation.
* Deep-learning model training (we govern models; we do not try to be an AutoML vendor). The existing AutoML stays as a convenience for users without their own model.
* Replacing GRC suites (risk registers, vendor management).

---

### Sources (accessed 2026-11-20)
- EU Digital Omnibus provisional agreement: [Hogan Lovells](https://www.hoganlovells.com/en/publications/eu-legislators-agree-to-delay-for-highrisk-ai-rules), [Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-), [CMS](https://cms.law/en/gbr/publication/The-EU-s-Digital-Omnibus-on-AI-What-the-Provisional-Agreement-Really-Changes), [Taylor Wessing](https://taylorwessing.com/en/insights-and-events/insights/2026/05/the-eu-digital-omnibus-on-ai-what-the-political-deal-means)
- India DPDP Rules 2025: [PIB document](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), [AZB Partners](https://www.azbpartners.com/bank/indias-digital-personal-data-protection-act-phased-rollout-and-key-compliance-milestones/), [YourStory](https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months)
- RBI FREE-AI: [RBI report page](https://rbi.org.in/scripts/PublicationReportDetails.aspx?ID=1306), [KPMG summary](https://kpmg.com/in/en/insights/2025/08/rbi-free-ai-committee-report-on-framework-for-responsible-and-ethical-enablement-of-artificial-intelligence.html)
- Market: [Gartner press release, Feb 2026](https://gartner.com/en/newsroom/press-releases/2026-02-17-gartner-global-ai-regulations-fuel-billion-dollar-market-for-ai-governance-platforms), [Kovrr comparison](https://www.kovrr.com/blog-post/top-ai-governance-platforms-2026-comparison-guide), [funding roundup](https://newmarketpitch.com/blogs/news/ai-governance-list-deals)
