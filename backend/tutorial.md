# TrustAI Platform - Complete Tutorial

## Quick Start (5 Minutes)

### Step 1: Installation
```bash
# TrustAI Platform - Complete Tutorial

## Quick Start (5 Minutes)

### Step 1: Installation
```bash
# Clone/download the project
cd trustai-platform

# Run setup script
chmod +x setup.sh
./setup.sh

# Or on Windows:
setup.bat
```

### Step 2: Launch Application
```bash
# Activate virtual environment
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Start the app
streamlit run web/app.py
```

Your browser will open automatically at `http://localhost:8501`

---

## Complete Walkthrough

### 1. Upload Data

**Option A: Use Sample Data**
- Click on one of the sample dataset buttons (Stock, Weather, Sales)

**Option B: Upload Your Own**
- Click "Browse files"
- Select a CSV file
- Review the data preview

✅ **What happens behind the scenes:**
- File validation
- Automatic schema detection
- Audit log created
- Data hash generated for tracking

---

### 2. Check Data Health

After uploading, click "Next: Check Data Health"

**The platform automatically checks:**
- ✓ Missing values (percentage and location)
- ✓ Outliers (using IQR and Z-score)
- ✓ Duplicates
- ✓ Data type inconsistencies
- ✓ Distribution problems
- ✓ Label imbalance

**Example Output:**
```
🏥 DATA HEALTH SUMMARY
══════════════════════════════════════

Overall Health Score: 73/100 ⚠️ GOOD

📈 Dataset Overview:
  Rows: 10,000
  Columns: 15

🔍 Issues Detected:
  Missing Values: 3 columns affected
  Outliers: 5 columns with outliers
  Duplicates: 23 rows

🚨 CRITICAL ISSUES:
  • price: 52.3% missing
  
💡 Next Steps:
  1. Remove duplicate rows
  2. Drop columns with >50% missing values
  3. Impute remaining missing values
  4. Handle outliers (cap or investigate)
  5. Check for class imbalance
```

**Action Options:**

**Conservative Clean:**
- Remove duplicates
- Simple imputation (median for numeric, mode for categorical)
- Keep all columns

**Aggressive Clean:**
- Remove duplicates
- Drop columns with >50% missing
- Cap outliers at 3*IQR
- Advanced imputation

---

### 3. Explore Data (Smart EDA)

**Auto-Insights:**

The AI automatically generates insights like:
```
📊 Your dataset contains 10,000 rows and 15 columns. Here's what I found:

🔍 Key Patterns Discovered:
  1. price is highly right-skewed (skewness: 3.42)
     💡 Consider log transformation for modeling
  
  2. category shows multiple peaks (possible sub-populations)
     💡 Data may contain distinct groups - consider segmentation
  
  3. customer_id has very few unique values (125 out of 10,000)
     💡 Consider if this feature adds value

🔗 Strong Relationships Found:
  1. total_amount and quantity are positively correlated (r=0.892)
     💡 Multicollinearity warning - consider removing one
  
  2. discount and revenue are negatively correlated (r=-0.734)
     💡 Strong relationship detected

🎯 What Drives 'sales':
  1. marketing_spend has positive impact on sales (r=0.678)
  2. season significantly affects sales (χ²=234.56, p=0.0001)
  3. day_of_week has positive impact on sales (r=0.445)

💡 Recommended Next Steps:
  • Apply log transformation to skewed features
  • Address multicollinearity before modeling
  • Focus feature engineering on top drivers
```

**Ask Questions:**

Type natural language questions:
```
Q: "What's the distribution of price?"

A: Distribution of price:
   Mean: 245.67
   Median: 189.50
   Std Dev: 156.23
   Range: [10.00, 999.00]
   Skewness: 3.42 (right-skewed)
```
```
Q: "Are there any outliers in sales?"

A: Outliers detected:
   • sales: 234 outliers (2.34%)
   • revenue: 189 outliers (1.89%)
```

**Interactive Dashboard:**

Automatically generates:
- Distribution histograms
- Correlation heatmap
- Top categories bar chart
- Feature relationships scatter plot

---

### 4. Build Model

**Step-by-step:**

1. **Select Target Variable**
   - Choose what you want to predict
   - Example: `next_day_price`, `churn`, `sales`

2. **Select Features**
   - Leave empty to use all features
   - Or manually select relevant ones

3. **Configure Training**
   - Test size: 20% (default)
   - Model preference:
     - **Interpretable**: Prioritizes simple models (Logistic Regression, Decision Trees)
     - **Auto**: Balances performance and interpretability
     - **Performance**: Selects best performing model

4. **Train**

Click "Train Model" and the platform:
- ✓ Preprocesses data automatically
- ✓ Trains multiple models
- ✓ Selects best model
- ✓ Generates explanations
- ✓ Creates model card

**Example Output:**
```
🤖 MODEL SUMMARY
══════════════════════════════════════

✅ Selected Model: Random Forest
Problem Type: Regression

📊 Performance Metrics:
  • R² Score: 0.8234
  • RMSE: 23.45
  • Cross-validation R²: 0.8156 (±0.0234)

🎯 Top 5 Most Important Features:
  1. marketing_spend: 0.342
  2. day_of_week: 0.198
  3. season: 0.156
  4. price: 0.134
  5. discount: 0.089

💡 Key Insights:
  • Average prediction confidence: 87.3%
  
⚠️ Limitations:
  • High cross-validation variance (±0.0234) - model performance may be unstable

💭 Recommendations:
  • Performance is good - feature selection may improve results
  • Focus on 'marketing_spend' - it's the most important feature
```

---

### 5. Explain Predictions

**Sample Explanations:**

For each prediction, you get:
```
Prediction #1:
True Value: 145.50
Predicted: 142.30

Key factors:
  • marketing_spend = 500.00 (importance: 0.342)
  • day_of_week = 5.00 (importance: 0.198)
  • season = 2.00 (importance: 0.156)

Explanation:
This prediction was influenced most by marketing_spend being above 
average (500 vs. mean 350). The day_of_week (Friday) and season 
(Spring) also contributed positively.
```

**Feature Importance Visualization:**

Interactive bar chart showing which features matter most.

**Model Card:**
```
MODEL CARD

Model Details:
  • Name: Random Forest
  • Version: 1.0
  • Type: regression
  • Framework: scikit-learn
  • Date Created: 2026-01-07

Performance:
  • R² Score: 0.8234
  • RMSE: 23.45
  • MAE: 18.67

Limitations:
  ⚠️ 12.3% of predictions have low confidence (<70%) - 
      model may be uncertain on many cases

Recommendations:
  💡 Focus on 'marketing_spend' - it's the most important feature
  💡 Performance is good - feature selection may improve results
```

---

### 6. Audit Trail

**Complete Transparency:**

View every action taken:
```
📋 Summary
  Total Actions: 12
  Data Transformations: 3
  Models Trained: 1
  Predictions Made: 0

✅ Compliance Status
  Status: COMPLIANT (Score: 100%)
  
  ✅ Data cleaning performed
  ✅ Models documented
  ✅ Full lineage available

📅 Timeline
  2026-01-07T10:23:45: Uploaded dataset: 10,000 rows, 15 columns
  2026-01-07T10:24:12: Cleaned data: removed 23 rows, 1 columns
  2026-01-07T10:26:34: Trained Random Forest model (R²: 0.823)
```

**Export Options:**
- HTML report (for presentations)
- JSON (for programmatic access)
- Markdown (for documentation)

---

## Advanced Features

### Natural Language Queries

Ask complex questions:
```
Q: "What factors most influence customer churn?"

A: Top factors correlated with churn:
   1. days_since_last_purchase: 0.678 (positive)
   2. total_complaints: 0.534 (positive)
   3. satisfaction_score: -0.612 (negative)
   
   Customers who haven't purchased recently and have complaints 
   are more likely to churn.
```

### Bias Detection

The platform automatically checks for:
- Class imbalance
- Demographic disparities (if applicable)
- Prediction bias across groups

### Drift Monitoring

Detects when new data differs from training data:
```
⚠️ DRIFT DETECTED

Statistical Tests:
  • Kolmogorov-Smirnov: p=0.002 (significant)
  • Population Stability Index: 0.34 (moderate drift)

Columns with drift:
  • price: Distribution shifted right (+15%)
  • category: New categories appeared

Recommendation: Retrain model with recent data
```

---

## Tips & Best Practices

### Data Preparation

✅ **DO:**
- Start with data health check
- Address critical issues first
- Review auto-cleaning suggestions before applying
- Keep original data backups

❌ **DON'T:**
- Skip data cleaning
- Use aggressive cleaning without understanding impact
- Ignore critical warnings

### Feature Engineering

✅ **DO:**
- Focus on features with high importance
- Consider domain knowledge
- Test multiple feature combinations
- Document your decisions

❌ **DON'T:**
- Use all features blindly
- Ignore multicollinearity warnings
- Over-engineer (add too many features)

### Model Selection

✅ **DO:**
- Start with interpretable models
- Use cross-validation for stability
- Review model limitations
- Test on holdout data

❌ **DON'T:**
- Choose complex models without reason
- Ignore low confidence predictions
- Deploy without validation

### Explainability

✅ **DO:**
- Review feature importance
- Understand top drivers
- Check sample predictions
- Use model cards for documentation

❌ **DON'T:**
- Trust model blindly
- Ignore explanations
- Skip validation of model logic

---

## Troubleshooting

### Common Issues

**Issue: File upload fails**
```
Solution:
- Check file is valid CSV
- Ensure file size < 200MB
- Verify no special characters in column names
```

**Issue: Training takes too long**
```
Solution:
- Reduce dataset size (sample rows)
- Use fewer features
- Choose simpler model (Logistic Regression, Decision Tree)
```

**Issue: Poor model performance**
```
Solution:
- Check data quality score (should be >70)
- Review feature importance (are important features included?)
- Try different model types
- Increase training data if possible
```

**Issue: SHAP computation fails**
```
Solution:
- This is optional and may fail for complex models
- Feature importance is still available
- Try with simpler model type
```

---

## Performance Optimization

### For Large Datasets (>1M rows)

1. **Sample for EDA:**
```python
# In the code, modify:
sample_size = 100000
df_sample = df.sample(n=sample_size, random_state=42)
```

2. **Use simpler models:**
- Linear Regression instead of Random Forest
- Decision Trees with max_depth limit

3. **Feature selection:**
- Keep only top 20 features by importance
- Remove highly correlated features

### For Slow Computers

1. **Reduce generations** (if using TempoCraft):
```python
generations = 20  # instead of 50
population_size = 50  # instead of 100
```

2. **Limit visualizations:**
- Show top 10 features instead of all
- Sample data for plots

---

## Next Steps

After completing this tutorial, you can:

1. **Experiment with your own data**
   - Upload real-world datasets
   - Apply learnings from tutorial

2. **Extend the platform**
   - Add custom cleaning rules
   - Implement new model types
   - Create custom visualizations

3. **Deploy to production**
   - Use Docker (see deployment guide)
   - Set up monitoring
   - Implement API endpoints

4. **Share with team**
   - Export audit reports
   - Document findings
   - Collaborate on improvements

---

## Support

**Documentation:** See `docs/` folder for detailed guides

**Issues:** Report bugs or request features via GitHub issues

**Community:** Join discussions and share experiences

---

**Happy AI Building! 🚀**