# 09 — Design System, UX Principles, and Key Flows

> Applies to `frontend/`. Tokens live in `frontend/app/globals.css` (Tailwind 4 `@theme`) and are the only allowed source of colour, spacing, and type values.

## 1. UX principles

1. **Verdicts before numbers.** Every screen leads with the gate verdict (PASS / FAIL / INSUFFICIENT EVIDENCE), then the number, then the confidence interval, then the evidence. Never the reverse.
2. **"We can't tell" is an honest answer.** INSUFFICIENT_EVIDENCE has its own colour, icon, and explanation ("Only 41 people in this group; we need 200 to detect a 10-point gap"). It is never shown as a soft pass.
3. **No orphan scores.** The legacy 0–100 score appears only beneath its gates, with "coverage" (how many dimensions had evidence).
4. **Show what leaves.** Anywhere data could leave the customer's environment or go to an LLM, the UI says so in plain words before it happens.
5. **Plain language first, detail on demand.** A one-sentence summary in plain language; "Show the maths" expands into the formula, n, and CI method.
6. **Same experience everywhere.** It works at 360 px width, on keyboard alone, with a screen reader, in RTL, and in Indian scripts. These are acceptance criteria, not polish.
7. **Calm, not alarming.** FAIL is clear but not red-screen panic. The tone is factual: "Approval rates differ more than your policy allows."

## 2. Design tokens

### 2.1 Colour (light / dark)
| Token | Light | Dark | Use |
|---|---|---|---|
| `--color-bg` | `#FFFFFF` | `#0F1420` | Page background |
| `--color-surface` | `#F6F7F9` | `#171D2B` | Cards, panels |
| `--color-border` | `#D7DCE3` | `#2A3346` | Dividers (3:1 against surface for UI components) |
| `--color-text` | `#141A26` | `#EEF1F6` | Body text (≥ 12:1) |
| `--color-text-muted` | `#4A5568` | `#A9B3C4` | Secondary text (≥ 4.5:1) |
| `--color-brand` | `#1F4FD8` | `#7EA2FF` | Primary actions, links |
| `--color-pass` | `#146C43` | `#5CD39A` | PASS |
| `--color-fail` | `#B42318` | `#FF8A80` | FAIL |
| `--color-insufficient` | `#8A5A00` | `#F5C25B` | INSUFFICIENT_EVIDENCE |
| `--color-na` | `#5B6474` | `#9AA3B2` | NOT_APPLICABLE |
| `--color-error` | `#6B21A8` | `#C9A3F5` | ERROR (system failure, distinct from FAIL) |
| `--color-focus` | `#1F4FD8` | `#FFD166` | 3 px focus ring, offset 2 px |

All text pairs must meet WCAG 2.2 AA (4.5:1 normal, 3:1 large). Verdict colours are **always** paired with an icon and a text label (never colour alone). The existing dark theme (`themeColor #131a2e`) maps onto these tokens.

### 2.2 Typography
* UI: system font stack (`system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif`), which keeps the bytes at zero.
* Indic and Arabic scripts: Noto Sans {Devanagari, Tamil, Bengali, Telugu, Kannada, Malayalam, Gujarati, Gurmukhi, Oriya}, Noto Naskh Arabic, Noto Nastaliq Urdu. Loaded **only** for the active locale, subset, `font-display: swap`.
* Scale (rem): 0.875 / 1 / 1.125 / 1.25 / 1.5 / 2. Body 1 rem, line-height 1.6 (1.8 for Indic scripts, whose tall glyphs need it).
* Numbers: `font-variant-numeric: tabular-nums` in tables and metrics; locale-aware formatting via `Intl.NumberFormat` (en-IN lakh grouping).

### 2.3 Spacing, radius, motion
* Spacing scale 4 px base: 4, 8, 12, 16, 24, 32, 48, 64.
* Radius 6 px (controls), 10 px (cards).
* Motion ≤ 200 ms, ease-out; everything disabled under `prefers-reduced-motion`. Framer Motion stays only for non-essential transitions; the notice page uses no animation library.
* Minimum target size: 24×24 CSS px (WCAG 2.5.8); 44×44 on the notice page.

## 3. Components (in `frontend/components/ui/`)

| Component | Purpose | Key a11y requirements |
|---|---|---|
| `VerdictBadge` | PASS/FAIL/INSUFFICIENT/NA/ERROR with icon + label | Text label always visible; `aria-label` includes the control title |
| `GateCard` | One control result: title, verdict, value, threshold, CI bar, reasoning, regulation refs, evidence link | Heading level 3; expandable "Show the maths" (`<details>`/button with `aria-expanded`) |
| `CIBar` | Point estimate + interval + threshold line | Visual only; always accompanied by a sentence ("0.83, 95% CI 0.79–0.87, threshold 0.80") and available in the data table |
| `GroupTable` | Per-group metrics with n, suppressed groups shown as "< 10 (hidden)" | Real `<table>` with `<th scope>`; sortable headers are buttons |
| `RunSummary` | Overall verdict + counts + legacy score (secondary) + coverage | Live region announces completion of running jobs |
| `JobProgress` | Queued/running/progress/stage/cancel | `role="progressbar"` with `aria-valuenow`; polite live region for stage changes |
| `UploadDropzone` | Presigned upload, resumable, size and type checks | Keyboard-operable file button; drag-and-drop optional (never the only way) |
| `DataLeavesNotice` | Explains exactly what will be uploaded or sent to an LLM | Shown before confirm; requires an explicit checkbox for personal data |
| `LedgerEventRow` | Event type, actor, time, hash (copyable), seal status | Copy button with announced confirmation |
| `PolicyEditor` | YAML editor with schema validation (CodeMirror 6, MIT) + form view | The form view is the accessible primary; YAML is the advanced view |
| `OrgSwitcher`, `LocaleSwitcher` | Context switching | Native `<select>` or an accessible listbox; locale names in their own script ("हिन्दी", "தமிழ்") |
| `EmptyState`, `ErrorState` | Guidance; errors include `request_id` | — |
| `Chart` (Recharts wrapper) | Bar/line/scatter | Requires `title`, `description`, and a `table` prop; renders a visually hidden table + "View as table" toggle |

Existing components to migrate: `TrustScoreCard` → `RunSummary`; `TrustDashboard` → Evidence page; `DataHealthCard` → `GateCard` list for health findings; `DatasetSelector`, `SchemaValidationModal`, `DriftAnalysisModal` restyled to tokens; `PasswordField` kept (add a strength meter and the 12-char minimum).

## 4. Information architecture (builder app)

```
[Org switcher]                                   [Locale] [Account]
Overview          – org-wide: latest runs, failing gates, alerts, usage
Projects
  └ Project
      ├ Data          – datasets, profiles (health findings as gates), cleaning
      ├ Models        – models, versions, train / upload / prediction-only
      ├ Evidence      – runs, gates, review, packs
      ├ Notices       – batches, previews per language, revocation
      └ Settings
Policies          – templates, org policies, versions, YAML/form editor
Ledger            – events, seals, verify, public keys
Settings          – members, API keys, billing & usage, data & privacy (retention, LLM mode, region)
Developers        – CLI install, GitHub Action, API docs link
```
The legacy routes (`/explore`, `/explain`, `/fairness`, `/temporal`, `/health`, `/trust`, `/audit`) are folded into Data, Models, and Evidence during M3–M4. The temporal view becomes a tab "Explanation stability (experimental)" inside a model version.

## 5. Notice page (affected person)

Constraints: ≤ 30 KB compressed, no JS required, readable at 320 px, grade-6 language, works offline after first load.

```
┌────────────────────────────────────┐
│ [Lender name]            [भाषा ▾] │
│                                    │
│ Your loan application: decision    │
│ We could not approve your          │
│ application on 12 Nov 2026.        │
│                                    │
│ Main reasons                       │
│ 1. Your monthly loan payments are  │
│    high compared to your income.   │
│ 2. Your credit history is short.   │
│                                    │
│ What could help                    │
│ • Reducing existing loan payments  │
│   could improve a future decision. │
│                                    │
│ [▶ Listen]                         │
│                                    │
│ Questions? Contact: [lender text]  │
│ ─────────────────────────────────  │
│ Verify this notice: 3f9a…c21 ⧉     │
└────────────────────────────────────┘
```
Rules: no scores or probabilities shown to the person (they are not meaningful without context, and they could be misread as a credit score); no protected attributes ever named as a reason; the "What could help" line appears only when a feasible, actionable step exists; the lender's grievance contact is mandatory (configured per org).

## 6. Key user flows (each is a Playwright e2e test)

**F-1 First evidence pack (hosted)**: sign up → verify email → create org (choose region) → "Start with a sample" (German Credit) **or** upload CSV → profile shown (health gates) → choose "Train a baseline" or "Upload my model" → choose policy template → map columns (target, protected attributes) → run → gates → reviewer approves → export the signed pack → "Verify it yourself" panel shows the CLI command. *Target: under 15 minutes with the sample.*

**F-2 Local Runner**: Developers page → copy `pip install trustara` → `trustara login` (device-code flow opens the browser) → `trustara run … --dry-run` (shows payload) → run → the UI shows the run with a `Runner` badge.

**F-3 CI gate**: Developers → GitHub Action snippet with the API-key secret name → PR shows the summary comment → a FAIL blocks the merge → a reviewer approves the run in the UI (recorded in the ledger).

**F-4 Notices**: Model version → Notices → choose policy (reason codes) → preview per language with faithfulness status → upload adverse decisions (CSV with `external_ref`) or call the API → batch job → download a CSV of `external_ref → short_url` → the lender sends the links via its SMS/WhatsApp provider.

**F-5 Recipient**: open the link on a low-end phone → read in their language (default from the `Accept-Language` header or the lender's choice) → switch language → listen → note the verification hash.

**F-6 Auditor verification**: receive the pack zip → `pip install trustara-verify` → `trustara-verify pack.zip` → green report (or a precise tamper finding).

**F-7 Team admin**: invite a reviewer → set the role → create an API key with scopes → view usage → upgrade plan (Razorpay in IN, Stripe elsewhere).

**F-8 Privacy**: Settings → Data & privacy → set retention, LLM mode → delete a dataset (confirmation explains that ledger hashes remain while content is erased) → DSAR export for a user.

## 7. Content style
* Sentence case for headings and buttons. Buttons start with verbs ("Run policy", "Export pack").
* Avoid jargon in primary text: "approval rates differ between groups" first, "selection-rate ratio" in the detail.
* Numbers: 2 significant decimals for ratios, percentages to 1 decimal, always with n.
* Translations: ICU message syntax; no string concatenation; plurals and gender via ICU; translator notes in `messages/_context.json`.
