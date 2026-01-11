# TrustAI Platform - Technical Architecture

## System Overview

TrustAI Platform is a Python-based application that provides end-to-end trustworthy AI capabilities. This document describes the technical architecture and design decisions.

---

## Architecture Layers
```
┌─────────────────────────────────────────────┐
│         Presentation Layer                   │
│         (Streamlit Web UI)                   │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│         Application Layer                    │
│    (Core ML Pipeline & Orchestration)        │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│         Business Logic Layer                 │
│  (Health Check, EDA, Models, Audit)         │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│         Data Layer                           │
│    (File System, Session State, Cache)      │
└─────────────────────────────────────────────┘
```

---

## Core Components

### 1. Data Health Checker

**File:** `src/core/data_health_checker.py`

**Responsibilities:**
- Analyze data quality across 15+ dimensions
- Generate health scores
- Provide actionable recommendations
- Perform automated cleaning

**Key Algorithms:**

**Outlier Detection:**
```python
# IQR Method
Q1 = df[col].quantile(0.25)
Q3 = df[col].quantile(0.75)
IQR = Q3 - Q1
lower_bound = Q1 - 3 * IQR
upper_bound = Q3 + 3 * IQR

# Z-Score Method
z_scores = np.abs(stats.zscore(df[col]))
outliers = z_scores > 3
```

**Missing Value Strategy:**
- <5% missing: Safe to drop rows or simple imputation
- 5-20%: Median/mode imputation
- 20-50%: Advanced imputation (KNN, MICE)
- >50%: Consider dropping column

**Health Score Calculation:**
```python
score = 100
score -= min(missing_pct, 30)  # Missing values penalty
score -= len(critical_issues) * 15  # Critical issues penalty
score -= min(duplicate_pct, 20)  # Duplicates penalty
return max(0, score)
```

### 2. Smart EDA Engine

**File:** `src/core/smart_eda_engine.py`

**Responsibilities:**
- Automatic insight generation
- Natural language query processing
- Interactive visualizations
- Pattern detection

**Pattern Detection Algorithms:**

**Skewed Distribution Detection:**
```python
skewness = df[col].skew()
if abs(skewness) > 2:
    # Highly skewed
    recommend_transformation()
```

**Bimodal Distribution:**
```python
hist, edges = np.histogram(df[col], bins=50)
peaks = find_peaks(hist, distance=10)
if len(peaks) >= 2:
    # Multiple modes detected
```

**Natural Language Processing:**
- Pattern matching for intent classification
- Entity extraction for column names
- Template-based response generation

### 3. Explainable Model Builder

**File:** `src/core/explainable_model_builder.py`

**Responsibilities:**
- Train multiple model types
- Generate explanations automatically
- Create model cards
- Compare model performance

**Model Selection Logic:**
```python
if preference == 'interpretable':
    priority = ['Logistic Regression', 'Decision Tree']
elif preference == 'performance':
    return max_by_performance()
else:  # auto
    # Balance performance and interpretability
    if top_two_within_2_percent():
        return simpler_model()
```

**Explanation Generation:**

**Feature Importance:**
- Tree models: Use built-in feature_importances_
- Linear models: Use coefficient magnitudes
- Normalize to sum to 1

**SHAP Values:**
```python
explainer = shap.Explainer(model, X_train)
shap_values = explainer(X_sample)

Returns impact of each feature on prediction

### 4. Trust Auditor

**File:** `src/core/trust_auditor.py`

**Responsibilities:**
- Log all operations
- Track data lineage
- Maintain model versions
- Generate audit reports

**Data Versioning:**
```python
# Hash-based versioning
def compute_hash(df):
    sample = df.head(1000)
    data_str = pd.util.hash_pandas_object(sample).sum()
    return hashlib.md5(str(data_str).encode()).hexdigest()[:16]
```

**Lineage Tracking:**
original_data (hash_1)
↓ [cleaning operation]
cleaned_data (hash_2)
↓ [feature engineering]
engineered_data (hash_3)
↓ [training]
model_v1 (model_hash_1)
---

## Data Flow

### Upload to Prediction Flow
User Upload
↓
File Validation
↓
Schema Detection
↓
Health Analysis
↓
Data Cleaning (optional)
↓
EDA & Insights
↓
Feature Engineering
↓
Model Training
↓
Explanation Generation
↓
Prediction & Logging

### State Management

**Streamlit Session State:**
```python
st.session_state = {
    'data': DataFrame,              # Original data
    'cleaned_data': DataFrame,      # Cleaned version
    'health_report': dict,          # Health analysis
    'eda_results': dict,            # EDA findings
    'model_results': dict,          # Trained models
    'auditor': TrustAuditor         # Audit tracker
}
```

---

## Performance Optimizations

### 1. Sampling Strategy
```python
# For large datasets
if len(df) > 100000:
    # Sample for EDA
    df_sample = df.sample(n=10000, random_state=42)
    
    # Full data for training
    # (with train_test_split for efficiency)
```

### 2. Caching
```python
@st.cache_data
def load_data(filepath):
    return pd.read_csv(filepath)

@st.cache_resource
def train_model(X, y):
    return model.fit(X, y)
```

### 3. Lazy Computation
- SHAP values computed on sample (100 instances)
- Visualizations rendered on-demand
- Audit logs written incrementally

---

## Security Considerations

### Data Privacy
- All processing happens locally
- No data sent to external services
- No telemetry or tracking

### Input Validation
```python
# File size check
if file.size > 200 * 1024 * 1024:
    raise ValueError("File too large")

# Column name sanitization
df.columns = [re.sub(r'[^\w\s]', '', col) for col in df.columns]

# SQL injection prevention
# (Not applicable - no database queries)
```

---

## Extensibility

### Adding New Models
```python
# In src/models/baseline_models.py

@staticmethod
def get_classifier(model_type: str):
    models = {
        'logistic': LogisticRegression(),
        'decision_tree': DecisionTreeClassifier(),
        'random_forest': RandomForestClassifier(),
        # Add new model here:
        'svm': SVC(),
        'xgboost': XGBClassifier()
    }
    return models.get(model_type)
```

### Adding New Visualizations
```python
# In src/visualization/

def create_custom_plot(df):
    fig = go.Figure(...)
    return fig
```

---

## Testing Strategy

### Unit Tests
- Individual component testing
- Mock data generation
- Edge case coverage

### Integration Tests
- End-to-end workflow testing
- Component interaction verification

### Performance Tests
- Large dataset handling
- Memory usage profiling
- Speed benchmarks

---

## Deployment Options

### Local Development
```bash
streamlit run web/app.py
```

### Docker Container
```bash
docker build -t trustai .
docker run -p 8501:8501 trustai
```

### Cloud Deployment
- AWS EC2
- Google Cloud Run
- Azure Container Instances

---

## Future Architecture Improvements

1. **Database Integration**
   - PostgreSQL for persistent storage
   - Redis for caching

2. **API Layer**
   - REST API for programmatic access
   - Batch prediction endpoints

3. **Distributed Computing**
   - Dask for larger datasets
   - Ray for parallel training

4. **Advanced Features**
   - Real-time model monitoring
   - A/B testing framework
   - AutoML integration

---

## Dependencies

### Core Libraries

| Library | Version | Purpose |
|---------|---------|---------|
| pandas | 2.0.3 | Data manipulation |
| numpy | 1.24.3 | Numerical computing |
| scikit-learn | 1.3.0 | Machine learning |
| lightgbm | 4.0.0 | Gradient boosting |
| shap | 0.42.1 | Explainability |
| streamlit | 1.28.0 | Web interface |
| plotly | 5.15.0 | Visualizations |

### Why These Choices?

- **Pandas**: Industry standard for data analysis
- **Scikit-learn**: Comprehensive, well-documented ML library
- **LightGBM**: Fast, accurate gradient boosting
- **SHAP**: State-of-the-art explanations
- **Streamlit**: Rapid development, Python-native
- **Plotly**: Interactive, publication-quality plots

---

## Performance Benchmarks

**Typical Performance (MacBook Pro M1):**

| Operation | 10K rows | 100K rows | 1M rows |
|-----------|----------|-----------|---------|
| Health Check | <1s | ~5s | ~30s |
| EDA | ~2s | ~10s | ~60s |
| Model Training | ~5s | ~30s | ~5min |
| SHAP Computation | ~10s | ~30s | ~2min |

---

## Monitoring & Logging

### Audit Logging
```python
{
    'timestamp': '2026-01-07T10:30:00',
    'action': 'MODEL_TRAINING',
    'model_type': 'Random Forest',
    'performance': {'r2': 0.85},
    'data_hash': 'abc123'
}
```

### Error Handling
```python
try:
    results = train_model(X, y)
except Exception as e:
    logger.error(f"Training failed: {e}")
    st.error("Model training failed. Please check your data.")
```

---

**For implementation details, see source code in `src/` directory.**