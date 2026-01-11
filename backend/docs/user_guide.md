# TrustAI Platform - User Guide

## Table of Contents

1. [Introduction](#introduction)
2. [Getting Started](#getting-started)
3. [Workflow Guide](#workflow-guide)
4. [Features Reference](#features-reference)
5. [Troubleshooting](#troubleshooting)
6. [FAQ](#faq)

---

## Introduction

Welcome to TrustAI Platform! This guide will help you understand and use all features of the platform to build trustworthy AI models.

### Who Is This For?

- **Data Scientists**: Accelerate your workflow with automated insights
- **Business Analysts**: Build models without coding
- **Data Engineers**: Ensure data quality before analysis
- **Compliance Officers**: Audit AI decisions with full transparency

---

## Getting Started

### Installation

#### Prerequisites
- Python 3.8 or higher
- 8GB RAM minimum
- 2GB free disk space

#### Quick Install
```bash
# 1. Download the project
git clone https://github.com/yourusername/trustai-platform.git
cd trustai-platform

# 2. Run setup script
chmod +x setup.sh
./setup.sh

# 3. Activate environment
source venv/bin/activate

# 4. Start application
streamlit run web/app.py
```

Your browser will open automatically at `http://localhost:8501`

---

## Workflow Guide

### Step 1: Upload Data

**Supported Formats:** CSV files up to 200MB

**What Happens:**
- File is validated
- Schema is detected automatically
- Audit trail begins

**Tips:**
- Ensure first row contains column names
- Avoid special characters in column names
- Check file encoding (UTF-8 recommended)

### Step 2: Data Health Check

**What It Checks:**
- ✅ Missing values (location and severity)
- ✅ Outliers (using IQR and Z-score)
- ✅ Duplicates
- ✅ Data type consistency
- ✅ Distribution problems
- ✅ Class imbalance

**Understanding Health Score:**
- **80-100:** Excellent - minimal issues
- **60-79:** Good - some issues to address
- **40-59:** Fair - significant cleaning needed
- **0-39:** Poor - major data quality problems

**Actions You Can Take:**

1. **Conservative Clean:**
   - Removes duplicates
   - Simple imputation
   - Safe for most use cases

2. **Aggressive Clean:**
   - Drops problematic columns
   - Caps outliers
   - More thorough but may lose data

### Step 3: Explore Data

**Auto-Insights:**
The AI automatically generates:
- Pattern detection
- Correlation analysis
- Anomaly identification
- Key drivers

**Ask Questions:**
Type natural language questions:
- "What are the top features correlated with price?"
- "Show me distribution of age"
- "Are there any outliers in sales?"

**Interactive Dashboard:**
- Histograms of numeric features
- Correlation heatmap
- Category distributions
- Scatter plots

### Step 4: Build Model

**Configuration:**

1. **Select Target:** What you want to predict
2. **Select Features:** Which columns to use (or use all)
3. **Test Size:** How much data for testing (default: 20%)
4. **Model Preference:**
   - Interpretable: Simple models (Logistic Regression, Decision Trees)
   - Auto: Balanced performance and interpretability
   - Performance: Best accuracy (Random Forest)

**What You Get:**
- Multiple models trained automatically
- Performance comparison
- Feature importance
- Model card (documentation)
- Complete explanations

### Step 5: Explain Predictions

**Sample Explanations:**
Review how the model made predictions on test data

**New Predictions:**
Enter feature values to get:
- Prediction
- Confidence (if classification)
- Feature contributions
- SHAP values
- Natural language explanation

**Global Explanations:**
- Feature importance for entire model
- Model behavior summary
- Confidence analysis

### Step 6: Audit Trail

**What's Tracked:**
- Every data upload
- All cleaning operations
- Feature engineering steps
- Model training runs
- Predictions made

**Compliance Report:**
Shows whether you've:
- ✅ Cleaned data
- ✅ Checked for bias
- ✅ Documented models
- ✅ Maintained full lineage

**Export Options:**
- HTML (for presentations)
- JSON (for programmatic access)
- Markdown (for documentation)

---

## Features Reference

### Data Health Checks

| Check | What It Does | Action If Failed |
|-------|--------------|------------------|
| Missing Values | Finds NaN/null values | Impute or drop |
| Outliers | Detects extreme values | Cap or investigate |
| Duplicates | Finds identical rows | Remove |
| Data Types | Validates column types | Convert or fix |
| Correlations | Finds multicollinearity | Remove redundant features |
| Class Balance | Checks target distribution | Use SMOTE or class weights |

### Model Types

**Classification:**
- Logistic Regression
- Decision Tree
- Random Forest

**Regression:**
- Linear Regression
- Ridge Regression
- Decision Tree
- Random Forest

### Explanation Methods

**Feature Importance:**
- Shows which features matter most
- Based on model-specific methods
- Always available

**SHAP Values:**
- Shows feature impact on specific predictions
- Based on game theory (Shapley values)
- Available for most models

---

## Troubleshooting

### Common Issues

**Issue: File Upload Fails**
```
Solution:
- Check file is valid CSV
- Ensure size < 200MB
- Verify no special characters in filename
- Try re-encoding as UTF-8
```

**Issue: Training Takes Too Long**
```
Solution:
- Sample your data (use first 10,000 rows)
- Reduce number of features
- Choose "interpretable" model preference
- Close other applications
```

**Issue: Low Model Performance**
```
Solution:
1. Check data health score (should be >70)
2. Review feature importance (are key features included?)
3. Try different model types
4. Increase training data if possible
5. Check for data leakage
```

**Issue: SHAP Computation Fails**
```
Solution:
- This is optional - feature importance still available
- Try with simpler model type
- Reduce sample size
- Skip SHAP for very large datasets
```

---

## FAQ

**Q: Can I use this with my company's data?**
A: Yes! All data stays on your machine. Nothing is sent to cloud.

**Q: What size datasets can it handle?**
A: Comfortably handles up to 100,000 rows. Larger datasets may be slow.

**Q: Do I need coding skills?**
A: No! The web interface is designed for non-technical users.

**Q: Can I export the trained model?**
A: Yes, models can be saved and loaded for production use.

**Q: Is it free?**
A: Yes, this is open-source software (MIT License).

**Q: Does it require GPU?**
A: No, runs on CPU. Works on any modern laptop.

**Q: Can I customize the models?**
A: Advanced users can modify the code to add custom models.

**Q: What about deep learning?**
A: Currently focuses on traditional ML. Deep learning support planned.

**Q: How accurate is the auto-cleaning?**
A: 90-95% effective for common issues. Always review suggestions.

**Q: Can multiple people use it?**
A: Currently single-user. Multi-user support planned.

---

## Getting Help

**Documentation:** See docs/ folder for detailed guides

**Issues:** Report bugs via GitHub issues

**Community:** Join discussions and share experiences

---

**Happy AI Building!** 🚀