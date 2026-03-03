# Trust-AI — ML Workflow & Algorithm Analysis

> A deep-dive into every stage of the machine learning pipeline powering Trust-AI:
> how data flows, which algorithms run, and how the trust score is produced.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [End-to-End Pipeline Flow](#2-end-to-end-pipeline-flow)
3. [Stage 1 — Data Ingestion & Health Check](#3-stage-1--data-ingestion--health-check)
4. [Stage 2 — Automated EDA (Smart EDA Engine)](#4-stage-2--automated-eda-smart-eda-engine)
5. [Stage 3 — Preprocessing & Feature Engineering](#5-stage-3--preprocessing--feature-engineering)
6. [Stage 4 — Model Training (Baseline Models)](#6-stage-4--model-training-baseline-models)
7. [Stage 5 — Explainability (SHAP)](#7-stage-5--explainability-shap)
8. [Stage 6 — Temporal Explainer (SHAP Evolution)](#8-stage-6--temporal-explainer-shap-evolution)
9. [Stage 7 — Bias & Fairness Detection](#9-stage-7--bias--fairness-detection)
10. [Stage 8 — Data Drift Monitoring](#10-stage-8--data-drift-monitoring)
11. [Stage 9 — Trust Score Calculation](#11-stage-9--trust-score-calculation)
12. [Stage 10 — Audit & Lineage Tracking](#12-stage-10--audit--lineage-tracking)
13. [Algorithm Reference Table](#13-algorithm-reference-table)
14. [Data Flow Diagram](#14-data-flow-diagram)

---

## 1. System Overview

Trust-AI is an **end-to-end responsible ML platform**. Its core mission is to make every
model decision traceable, explainable, fair, and scored for trustworthiness.

The system is composed of three main layers:

| Layer | Location | Role |
|---|---|---|
| **Backend Core** | `backend/src/core/` | ML intelligence, scoring, auditing |
| **Preprocessing** | `backend/src/preprocessing/` | Cleaning, bias, drift |
| **API** | `backend/api/routes/` | REST endpoints consumed by the frontend |

The master coordinator of the ML workflow is:

```
backend/src/pipeline_orchestrator.py  →  PipelineOrchestrator.run_complete_pipeline()
```

---

## 2. End-to-End Pipeline Flow

```
User uploads CSV
        │
        ▼
┌─────────────────────┐
│  Stage 1            │
│  Data Health Check  │  ← schema, nulls, outliers, duplicates, distributions
└────────┬────────────┘
         │  health_score < 70  ──► Auto-Clean (auto_cleaner.py)
         ▼
┌─────────────────────┐
│  Stage 2            │
│  Smart EDA Engine   │  ← statistics, patterns, correlations, anomalies, NLP insights
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 3            │
│  Preprocessing      │  ← LabelEncoder, StandardScaler, fair feature engineering
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 4            │
│  Model Training     │  ← trains & compares multiple algorithms, selects best
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 5            │
│  SHAP Explainability│  ← global feature importance + per-prediction explanation
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 6            │
│  Temporal Explainer │  ← tracks SHAP evolution across training epochs
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 7            │
│  Bias & Fairness    │  ← class imbalance, demographic parity, equal opportunity
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 8            │
│  Drift Monitoring   │  ← KS-test compares live data vs. baseline
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 9            │
│  Trust Score        │  ← weighted 5-dimension score (0–100)
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  Stage 10           │
│  Audit & Lineage    │  ← MD5-hashed audit trail of every operation
└─────────────────────┘
```

---

## 3. Stage 1 — Data Ingestion & Health Check

**File:** `backend/src/core/data_health_checker.py`  
**Class:** `DataHealthChecker`

### What It Does

When a CSV is uploaded, a full quality audit runs automatically before any model is touched.

### Checks Performed

| Check | Method | What Is Detected |
|---|---|---|
| **Schema** | `_check_schema()` | Unnamed columns, duplicate column names, fully-empty columns |
| **Missing Values** | `_analyze_missing_values()` | Per-column null %, severity bucketed as CRITICAL(>50%), HIGH(>20%), MODERATE(>5%), LOW |
| **Outliers** | `_detect_outliers()` | IQR-based outlier detection per numeric column |
| **Duplicates** | `_check_duplicates()` | Exact row duplicates |
| **Data Types** | `_check_data_types()` | Numbers stored as text, mixed types |
| **Distributions** | `_analyze_distributions()` | Heavy skew (|skewness| > 2), uni/bimodal detection |
| **Correlations** | `_check_correlations()` | Near-perfect correlations (feature redundancy) |
| **Label Imbalance** | `_check_label_imbalance()` | Target class imbalance ratio |

### Health Score Formula

```
health_score = 100 - Σ(penalty_per_issue × severity_weight)

Thresholds:
  ≥ 80  →  Status: OK
  40–79 →  Status: WARNING
  < 40  →  Status: CRITICAL  → triggers Auto-Clean
```

### Auto-Clean (triggered when score < 70)

File: `backend/src/preprocessing/auto_cleaner.py`

- Drops columns with > 60% nulls
- Imputes remaining nulls (median for numeric, mode for categorical)
- Removes exact duplicate rows
- Clips outliers at ±3σ

---

## 4. Stage 2 — Automated EDA (Smart EDA Engine)

**File:** `backend/src/core/smart_eda_engine.py`  
**Class:** `SmartEDAEngine`

### What It Does

Runs statistical and pattern discovery automatically — no user queries needed.

### Sub-analyses

| Sub-analysis | Algorithm / Method | Output |
|---|---|---|
| **Summary Statistics** | `describe()`, value counts | Mean, std, quartiles, cardinality |
| **Skewed Distributions** | `skew()` — flags `|skew| > 2` | Log-transform suggestion |
| **Strong Correlations** | Pearson r — flags `|r| > 0.8` | Feature redundancy alerts |
| **Statistical Anomalies** | Z-score > 3σ detection | Anomalous data points |
| **Key Drivers** | Correlation with target column | Top predictive features |
| **Time Series Patterns** | Trend + seasonality check on datetime cols | Temporal patterns |
| **NLP Insights** | Calls `OllamaClient` (local LLM) | Natural language insight narration |

The Ollama integration means insights are phrased in plain English, e.g.  
> *"Column 'income' is highly right-skewed. Consider log transformation before modeling."*

---

## 5. Stage 3 — Preprocessing & Feature Engineering

**Files:** `backend/src/preprocessing/`

### Steps (inside `ExplainableModelBuilder._preprocess_data()`)

```
Categorical columns  →  LabelEncoder  →  integer codes
Numeric columns      →  StandardScaler →  zero-mean / unit-variance
Target (if str)      →  LabelEncoder
Train/Test split     →  80/20, stratified for classification, random_state=42
```

### Fair Feature Engineering

**File:** `backend/src/preprocessing/fair_feature_engineer.py`

- Identifies sensitive/protected attributes (age, gender, race proxies)
- Can suppress direct use of sensitive attributes in training
- Logs which features were considered sensitive

### Schema Validation

**File:** `backend/src/preprocessing/schema_validator.py`

- Validates expected dtypes, required columns, value ranges before feeding data to models

---

## 6. Stage 4 — Model Training (Baseline Models)

**Files:**  
- `backend/src/core/explainable_model_builder.py` — `ExplainableModelBuilder`  
- `backend/src/models/baseline_models.py` — `BaselineModels`

### Auto-Problem Detection

```python
if y.dtype == 'object' or y.nunique() < 20:
    problem_type = 'classification'
else:
    problem_type = 'regression'
```

### Models Trained & Compared

#### Classification

| Model | scikit-learn Class | Key Hyperparameters |
|---|---|---|
| **Logistic Regression** | `LogisticRegression` | `max_iter=1000` |
| **Decision Tree** | `DecisionTreeClassifier` | `max_depth=5` |
| **Random Forest** | `RandomForestClassifier` | `n_estimators=100` |
| **Naive Bayes** | `GaussianNB` | — |

#### Regression

| Model | scikit-learn Class | Key Hyperparameters |
|---|---|---|
| **Linear Regression** | `LinearRegression` | — |
| **Ridge Regression** | `Ridge` | — |
| **Decision Tree** | `DecisionTreeRegressor` | `max_depth=5` |
| **Random Forest** | `RandomForestRegressor` | `n_estimators=100` |

### Evaluation Metrics

**Classification:**
```
Accuracy, Precision (weighted), Recall (weighted), F1 (weighted),
Confusion Matrix, Classification Report
```

**Regression:**
```
RMSE (Root Mean Square Error)
MAE  (Mean Absolute Error)
R²   (Coefficient of Determination)
```

### Model Selection Logic

```python
def _select_best_model(results, preference):
    if preference == 'interpretable':
        # Prefer Decision Tree or Logistic Regression
    elif preference == 'performance':
        # Pick highest F1 / R²
    else:
        # Auto: balance accuracy vs. interpretability using Pareto scoring
```

**`backend/src/utils/pareto_optimizer.py`** implements multi-objective Pareto
optimization to balance accuracy vs. model complexity when no explicit preference is set.

---

## 7. Stage 5 — Explainability (SHAP)

**Files:**  
- `backend/src/models/explainer.py` — `ModelExplainer`  
- `backend/src/core/explainable_model_builder.py` — `_generate_explanations()`

### SHAP (SHapley Additive exPlanations)

SHAP decomposes each prediction into per-feature contributions based on
game-theory (Shapley values):

$$\hat{f}(x) = \phi_0 + \sum_{i=1}^{M} \phi_i$$

Where:
- $\phi_0$ = base value (average prediction)
- $\phi_i$ = SHAP contribution of feature $i$
- $\hat{f}(x)$ = final model prediction

### Explainer Selection (Auto)

```
Tree models (RF, DT)      →  shap.TreeExplainer    (fast, exact)
Linear models (LR, Ridge) →  shap.LinearExplainer  (fast, exact)
Any other model           →  shap.KernelExplainer  (model-agnostic, slower)
```

### What Is Generated

| Output | Description |
|---|---|
| **Global Feature Importance** | Mean absolute SHAP per feature across training set |
| **Per-Prediction Explanation** | SHAP waterfall showing how each feature pushed a single prediction up/down |
| **Summary Plot** | Beeswarm plot of SHAP values across all test samples |

---

## 8. Stage 6 — Temporal Explainer (SHAP Evolution)

**File:** `backend/src/core/temporal_explainer.py`  
**Class:** `TemporalExplainer`

### Unique Innovation

Most platforms explain a *final* model. Trust-AI tracks how SHAP values **evolve
across training epochs**, revealing *when* the model learns critical patterns.

### How It Works

```
For each training epoch:
  1. Snapshot the model weights
  2. Run SHAP on a 100-row sample
  3. Record per-feature mean |SHAP| at this epoch
  4. Store in shap_history[]

Post-training:
  5. Run Kendall's τ (rank correlation) on SHAP trajectories
  6. Detect "critical moments" — epochs where top feature rankings flip
  7. Generate narrative: "At epoch 45, 'income' overtook 'age' as the top predictor"
```

### Critical Moment Detection

Uses **Kendall's τ** rank correlation between consecutive epoch snapshots:

$$\tau = \frac{(C - D)}{\frac{1}{2}n(n-1)}$$

- $C$ = concordant pairs, $D$ = discordant pairs
- A sharp drop in $\tau$ between epochs flags a behavioral shift in the model

---

## 9. Stage 7 — Bias & Fairness Detection

**File:** `backend/src/preprocessing/bias_detector.py`  
**Class:** `BiasDetector`

### Check 1 — Class Imbalance

```
imbalance_ratio = max_class_% / min_class_%

Severity:
  ratio > 10  →  HIGH
  ratio > 3   →  MODERATE
  ratio ≤ 3   →  LOW (acceptable)
```

### Check 2 — Demographic Parity

For each sensitive group $g$:

$$P(\hat{Y}=1 \mid G=g)$$

Fairness criterion: the positive prediction rate should not differ by more than **10%** across groups.

```
max_disparity = max(positive_rate_per_group) - min(positive_rate_per_group)
is_fair = max_disparity < 0.10
```

### Check 3 — Equal Opportunity (in API route)

Checks that **True Positive Rate** is equal across groups:

$$TPR_g = P(\hat{Y}=1 \mid Y=1, G=g)$$

### API Route

`backend/api/routes/fairness.py` exposes these checks as REST endpoints so the
frontend Fairness dashboard can display live results.

---

## 10. Stage 8 — Data Drift Monitoring

**File:** `backend/src/preprocessing/drift_monitor.py`  
**Class:** `DriftMonitor`

### Algorithm — Kolmogorov-Smirnov (KS) Two-Sample Test

Compares the distribution of each numeric feature between the **baseline dataset**
and the **current (live) dataset**:

$$D = \sup_x |F_{\text{baseline}}(x) - F_{\text{current}}(x)|$$

- $D$ = KS statistic (maximum absolute difference in CDFs)
- $p\text{-value} < 0.05$ → **drift detected**

### Usage Pattern

```
Phase 1 (training):    drift_monitor.set_baseline(training_df)
Phase 2 (production):  drift_monitor.detect_drift(incoming_df, threshold=0.05)
```

Returns per-column: `{ statistic, p_value, drift_detected: bool }`

---

## 11. Stage 9 — Trust Score Calculation

**File:** `backend/src/core/trust_calculator.py`  
**Class:** `TrustCalculator`

### The Trust Score (0–100)

Five independent dimension scores are combined into one unified score:

$$\text{TrustScore} = \sum_{d \in D} w_d \times s_d$$

| Dimension | Weight | Source |
|---|---|---|
| **Data Quality** | 25% | Health Check score |
| **Model Performance** | 25% | F1 / R² normalized to 0–100 |
| **Explainability Consistency** | 20% | SHAP stability across samples |
| **Fairness** | 15% | Bias Detector results |
| **User Confidence** | 15% | Manual or inferred confidence signals |

### Grade Thresholds

| Score Range | Grade |
|---|---|
| ≥ 80 | **Excellent** |
| 60 – 79 | **Good** |
| 40 – 59 | **Fair** |
| 0 – 39 | **Poor** |

### Output Structure

```json
{
  "overall_score": 74.5,
  "grade": "Good",
  "breakdown": {
    "data_quality":       { "score": 82, "weight": 0.25, "contribution": 20.5 },
    "model_performance":  { "score": 79, "weight": 0.25, "contribution": 19.75 },
    "explainability":     { "score": 71, "weight": 0.20, "contribution": 14.2 },
    "fairness":           { "score": 65, "weight": 0.15, "contribution": 9.75 },
    "user_confidence":    { "score": 68, "weight": 0.15, "contribution": 10.2 }
  },
  "recommendations": ["Improve missing value handling in column X", ...],
  "timestamp": "2026-02-24T12:00:00"
}
```

---

## 12. Stage 10 — Audit & Lineage Tracking

**File:** `backend/src/core/trust_auditor.py`  
**Class:** `TrustAuditor`

### Purpose

Every operation on data or a model is logged with a **MD5 hash fingerprint**, creating
an immutable, traceable record.

### Logged Events

| Event | What Is Recorded |
|---|---|
| `DATA_UPLOAD` | File path, shape, column names, dtypes, MD5 hash, memory |
| `DATA_CLEANING` | Before/after hashes, rows/cols removed, operations applied |
| `FEATURE_ENGINEERING` | New feature names, engineering method, before/after hash |
| `MODEL_TRAINING` | Algorithm, hyperparameters, metrics, model hash |
| `PREDICTION` | Input hash, output, SHAP values, timestamp |

### Hash Chain (Lineage)

```
original_data (hash_A)
        │
        ▼  cleaning operations
cleaned_data (hash_B)  ← parent: hash_A
        │
        ▼  feature engineering
engineered_data (hash_C)  ← parent: hash_B
        │
        ▼  training
model_v1 (hash_D)  ← trained on hash_C
```

This chain allows full reconstruction of *why* any prediction was made.

---

## 13. Algorithm Reference Table

| Algorithm | Type | Used For | File |
|---|---|---|---|
| **IQR Outlier Detection** | Statistical | Data quality | `data_health_checker.py` |
| **Z-score Anomaly** | Statistical | EDA anomaly detection | `smart_eda_engine.py` |
| **Pearson Correlation** | Statistical | Feature redundancy | `smart_eda_engine.py` |
| **Logistic Regression** | Linear Model | Binary/multi-class | `baseline_models.py` |
| **Linear / Ridge Regression** | Linear Model | Continuous targets | `baseline_models.py` |
| **Decision Tree** | Tree | Classification & Regression | `baseline_models.py` |
| **Random Forest** | Ensemble (Bagging) | Classification & Regression | `baseline_models.py` |
| **Naive Bayes (Gaussian)** | Probabilistic | Classification | `baseline_models.py` |
| **SHAP TreeExplainer** | Explainability | Tree/ensemble models | `explainer.py` |
| **SHAP LinearExplainer** | Explainability | Linear models | `explainer.py` |
| **SHAP KernelExplainer** | Explainability | Any model | `explainer.py` |
| **Kendall's τ** | Rank Correlation | Temporal SHAP drift | `temporal_explainer.py` |
| **KS Two-Sample Test** | Statistical Test | Data drift | `drift_monitor.py` |
| **Demographic Parity** | Fairness Metric | Group bias | `bias_detector.py` |
| **Equal Opportunity** | Fairness Metric | TPR parity | `fairness.py` (route) |
| **Pareto Optimization** | Multi-objective | Model selection | `pareto_optimizer.py` |
| **MD5 Hashing** | Cryptographic | Data lineage | `trust_auditor.py` |
| **Weighted Average** | Aggregation | Trust score | `trust_calculator.py` |

---

## 14. Data Flow Diagram

```
                        ┌──────────────┐
                        │  CSV Upload  │
                        └──────┬───────┘
                               │
              ┌────────────────▼────────────────┐
              │       DataHealthChecker          │
              │  Schema │ Nulls │ Outliers │ IQR │
              └────────────────┬────────────────┘
                               │ score < 70
                    ┌──────────▼──────────┐
                    │     AutoCleaner     │
                    └──────────┬──────────┘
                               │
              ┌────────────────▼────────────────┐
              │        SmartEDAEngine            │
              │  Stats │ Patterns │ Correlations │
              │  Anomalies │ Drivers │ NLP (LLM) │
              └────────────────┬────────────────┘
                               │
              ┌────────────────▼────────────────┐
              │     Preprocessing Pipeline       │
              │  LabelEncode → Scale → Split     │
              └────────────────┬────────────────┘
                               │
              ┌────────────────▼────────────────┐
              │     ExplainableModelBuilder      │
              │  LR │ DT │ RF │ NB │ Ridge       │
              │  → Compare → Pareto → Best Model │
              └────┬──────────────────┬──────────┘
                   │                  │
        ┌──────────▼───┐    ┌────────▼────────┐
        │ SHAP Explainer│    │TemporalExplainer│
        │ global+local  │    │ epoch tracking  │
        └──────────┬───┘    └────────┬────────┘
                   │                  │
              ┌────▼──────────────────▼──────────┐
              │       Bias & Fairness             │
              │  ClassImbalance │ DemoParity │ EO │
              └────────────────┬─────────────────┘
                               │
              ┌────────────────▼────────────────┐
              │       DriftMonitor (KS-test)     │
              └────────────────┬────────────────┘
                               │
              ┌────────────────▼────────────────┐
              │       TrustCalculator            │
              │  Quality(25%) + Perf(25%) +      │
              │  Explain(20%) + Fair(15%) +      │
              │  Confidence(15%) = Score 0–100   │
              └────────────────┬────────────────┘
                               │
              ┌────────────────▼────────────────┐
              │       TrustAuditor               │
              │  MD5 Hash Chain + JSON Audit Log │
              └─────────────────────────────────┘
```

---

*Generated: February 24, 2026 | Trust-AI Platform*



Total: 25 ML algorithms actually used

Classification Models (5)
Logistic Regression
Decision Tree Classifier
Random Forest Classifier
XGBoost Classifier
LightGBM Classifier
Regression Models (5)
Linear Regression
Ridge Regression
Decision Tree Regressor
Random Forest Regressor
XGBoost Regressor
LightGBM Regressor
(if counting classifier+regressor variants separately → 11 models, 6 unique algorithms)

Explainability (4)
SHAP
TreeExplainer
LinearExplainer
KernelExplainer
Statistical / Quality (5)
IQR Outlier Detection
Z-score Outlier Detection
Kendall's Tau Rank Correlation
Pearson Correlation
5-Fold Cross-Validation
Fairness (2)
Pareto Frontier Optimization
Counterfactual Fairness Analysis
Preprocessing (3)
StandardScaler
LabelEncoder
Stratified Train-Test Split
Total = 25 algorithms confirmed in code