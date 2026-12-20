# 08 — Business Plan

> Assumptions are labelled **[A]** and must be validated in the first 8 weeks of customer discovery (§7). Prices are proposals, not commitments.

## 1. Business model

**Open-core B2B SaaS + usage pricing, with a free consumer-facing surface.**

| Layer | Who pays | What they pay for |
|---|---|---|
| Free and open source | Nobody | `trustara-verify` (always free, Apache-2.0); `trustara` CLI with local reports (no ledger, no packs) |
| Hosted plans | Lenders, fintechs, consultancies | Ledger, signed evidence packs, policy templates, review workflow, notices, team features |
| Usage | Same | Notices beyond the plan quota; evidence runs beyond the quota |
| Enterprise | Banks, large NBFCs, regulated multinationals | Private deployment, SSO/SCIM, customer-held keys, data residency guarantees, SLAs, support |
| Services (year 1 only, capped at 25% of revenue) | Early customers | Policy-template configuration and first-audit support. These pay for discovery; not a long-term business |

Affected people (notice recipients) never pay and never need an account.

## 2. Pricing (proposal)

| | **Free** | **Starter** | **Pro** | **Enterprise** |
|---|---|---|---|---|
| Price (global) | $0 | $149 / org / month | $799 / org / month | from $25,000 / year |
| Price (India, PPP) | ₹0 | ₹7,999 / month + GST | ₹49,999 / month + GST | from ₹15 lakh / year |
| Seats | 3 | 10 | 30 | Unlimited |
| Projects | 1 | 5 | Unlimited | Unlimited |
| Evidence runs / month | 10 (no pack signing) | 100 | 1,000 | Custom |
| Signed evidence packs | — (watermarked preview) | ✅ | ✅ | ✅ |
| Policy templates | generic-fairness | + 1 jurisdiction | All | All + custom (with our help) |
| Notices / month included | 100 | 5,000 | 50,000 | Custom |
| Extra notices | — | $0.004 each (₹0.25) | $0.002 each (₹0.12) | Custom |
| Languages | en + 1 | 5 | All | All + custom glossary |
| Local Runner + CI gate | ✅ | ✅ | ✅ | ✅ |
| SSO | — | — | OIDC | OIDC + SAML + SCIM |
| Data residency | Shared region | Choose region | Choose region | Dedicated / private deployment |
| Support | Community | Email, 2 business days | Email + chat, 1 business day | Named contact, SLA |

**Why these numbers [A]:** a manual fairness and explainability review for one credit model costs a small lender roughly 2–4 person-weeks of analyst time plus consultant fees. Starter at about $1.8K/year must be an obvious "yes" for a 50-person fintech. Pro is priced below one month of a data scientist's salary in India. Enterprise is priced at 10–20% of incumbent governance contracts (incumbent six-figure pricing is an assumption from public market commentary, to be validated).

**Discounts:** 2 months free on annual plans; 50% off for registered non-profits, microfinance institutions with fewer than 100K borrowers, and academic institutions (Free tier upgraded to Starter features for teaching).

## 3. Go-to-market

### Phase 1 (months 0–6): founder-led discovery and design partners (India)
* **Target list:** 150 Indian NBFCs and digital lenders (RBI-registered NBFCs with digital lending partnerships), 50 fintech lending startups, 20 analytics consultancies serving them **[A: list built from public RBI registries and startup databases]**.
* **Offer:** 5 **design partners** get free Pro for 12 months in exchange for weekly feedback, a case study, and permission to use their (anonymised) evidence-pack structure.
* **Message:** "Show the RBI and your borrowers *why* your model said no, in their language, with evidence anyone can verify. Your data never leaves your servers."
* **Channels:** LinkedIn founder content (weekly teardowns of public benchmark models such as COMPAS and German Credit with full evidence packs); fintech meetups in Bengaluru, Mumbai, and Gurugram; digital-lending industry associations; webinars on DPDP obligations ahead of May 2027.

### Phase 2 (months 6–12): product-led funnel + partner channel
* **Developer funnel:** the open-source verifier and the CLI on PyPI; the GitHub Action on the Marketplace; "fairness CI in 5 minutes" tutorials; a free tier for consultants.
* **Partner channel:** chartered-accountant and IS-audit firms that already audit NBFCs get a partner programme (20% revenue share, auditor workspace in V2).
* **International:** EU (credit unions, BNPL fintechs) via the EU region and the EU AI Act Annex IV template; US credit unions via the ECOA template. English-language content only; no outbound sales outside India in year 1.

### Ideal customer profile (ICP)
NBFC or fintech lender, 20–500 employees, at least 1 in-house credit model in production, a risk/compliance head who reports to the board, issuing more than 1,000 adverse decisions per month, with borrowers in non-English-dominant regions.

## 4. Growth loops

1. **Verification loop:** every signed pack sent to a regulator, auditor, or partner bank invites the recipient to run `trustara-verify` (free). Recipients see the format, auditors ask other clients to use it, and new orgs sign up.
2. **Notice loop:** each notice page carries an unobtrusive "Explanation verified by Trustara" footer (removable on Pro+). Borrowers who also work in lending see it, which brings brand reach at near-zero cost. Millions of views mean consumer-level awareness for a B2B product.
3. **CI loop:** the GitHub Action posts gate results on PRs. Every collaborator on a customer's repo sees Trustara, and data scientists bring it to their next employer.
4. **Content loop:** public evidence packs for public benchmark models (open data only), shared as "report cards". They demonstrate the product and attract inbound interest.

## 5. Key metrics

| Stage | Metric | Target at month 12 [A] |
|---|---|---|
| Acquisition | New orgs/month (all plans) | 120 |
| Activation | % of new orgs producing a first evidence run within 7 days | ≥ 40% |
| Activation (aha) | Time from signup to first signed pack (median) | < 60 minutes (the 10x promise) |
| Engagement | Weekly active orgs / total paying orgs | ≥ 60% |
| Revenue | MRR | $25K (≈ ₹21 lakh) |
| Revenue | Paying orgs | 60 (40 Starter, 18 Pro, 2 Enterprise) |
| Retention | Logo churn (monthly, paying) | < 3% |
| Expansion | Net revenue retention | ≥ 110% |
| Reach | Notice views/month | 500K |
| Quality | Faithfulness rejections that reached a borrower | 0 |
| Trust | Packs verified by third parties (verifier telemetry is opt-in, so this is self-reported) | 200 cumulative |

**North-star metric:** *signed evidence packs delivered to a third party per month*. It captures product value (evidence) and the growth loop (verification).

## 6. Unit economics (Starter, India) [A]
* ARPA ≈ ₹8,000/month (~$95).
* Infra cost per Starter org ≈ $3–5/month (Stage A shared costs ÷ 50 orgs + usage), so gross margin ≈ 90%+.
* CAC (founder-led, months 0–12) ≈ $600–1,200, giving a payback of about 7–13 months. Acceptable only if churn is below 3% monthly; the product-led funnel must bring blended CAC under $400 by month 18.

## 7. Customer discovery plan (before writing code beyond M0–M2)
* 25 interviews in 8 weeks: 10 heads of risk/compliance at NBFCs, 5 fintech data scientists, 5 IS auditors, 3 EU/US credit-union analysts, 2 former regulators/supervisors.
* Validate: (1) the hours spent per model review today; (2) whether "verifiable" evidence matters to auditors or only "presentable" evidence; (3) appetite for borrower notices and the languages needed; (4) whether data residency blocks SaaS; (5) willingness to pay at Starter and Pro.
* **Kill/pivot criteria:** if fewer than 6 of 10 risk heads would pay at least ₹5,000/month for the MVP scope, pivot the wedge to consultancies and auditors (tooling for people who produce reviews), keeping the same engine.

## 8. Competition response
| If… | Then… |
|---|---|
| An incumbent adds signed audit logs | Our moat is the open verifier format, borrower notices, and local-first operation. Double down on notices and auditor partnerships |
| A low-cost local competitor clones the CLI | Compete on templates (counsel-reviewed), language quality, and the ledger history customers have accumulated |
| RBI issues binding AI directions | Release a template update within 30 days; webinar; outbound campaign |
| RBI stays at recommendations only | Lead with DPDP notices, borrower trust, and complaint reduction; keep the developer funnel |

## 9. 12-month roadmap (business + product)

| Month | Product (from `07`) | Business |
|---|---|---|
| 1 | M0, M1 | 10 discovery interviews; design-partner pitch deck; company registration, GST |
| 2 | M2 | 15 more interviews; sign 2 design partners |
| 3 | M3 | Sign 5 design partners; counsel engaged for the `rbi-credit` template review |
| 4 | M4, M5 (start) | Design partners run on their own models (runner, local only) |
| 5 | M5, M6 | First public benchmark report card; verifier published on PyPI |
| 6 | M7, M8 → **MVP launch** | Pricing live; first 3 paying orgs; launch on Product Hunt and Hacker News |
| 7 | V1: CI gate hardening, OIDC SSO | 10 paying orgs; partner programme with 2 audit firms |
| 8 | V1: Slack/Teams, drift controls | Webinar series on the DPDP May 2027 deadline |
| 9 | V1: notices in 30+ languages | 25 paying orgs; first EU design partner |
| 10 | V1: LLM gateway, EU region | SOC 2 Type I readiness |
| 11 | V1: EU/US templates, webhooks | 40 paying orgs; first enterprise pilot |
| 12 | V1 complete; V2 planning (attestation) | 60 paying orgs, $25K MRR; seed fundraising based on traction (if desired) |

## 10. Funding and team (minimal path)
* Bootstrap to MVP with 1–2 engineers plus AI agents and under $300/month infrastructure.
* First hires (after first revenue): (1) a part-time compliance/legal advisor (Indian fintech regulation); (2) a full-stack engineer; (3) language reviewers on contract per language (≈ ₹15–25K per language for initial catalog review **[A]**).
* Raise only if design partners convert and month-9 MRR exceeds $10K.
