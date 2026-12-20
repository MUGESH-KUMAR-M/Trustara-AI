"""
Smart Exploratory Data Analysis Engine
Addresses: "Insight generation buried in dashboards" problem
Features: Natural language queries, auto-insights, interactive visualizations
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Dict, List, Optional, Tuple
from scipy import stats
import warnings
warnings.filterwarnings('ignore')
from .ollama_client import ollama_client


class SmartEDAEngine:
    """
    Intelligent EDA with natural language understanding
    """
    
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.insights = []
        self.visualizations = {}
        self.summary_stats = {}
        
    def auto_analyze(self) -> Dict:
        """
        Automatically generate insights without user intervention
        """
        
        print("🔍 Running Automated EDA Analysis...")
        print("=" * 60)
        
        # 1. Basic statistics
        self.summary_stats = self._compute_summary_stats()
        
        # 2. Auto-detect interesting patterns
        patterns = self._detect_interesting_patterns()
        
        # 3. Find correlations
        correlations = self._find_strong_correlations()
        
        # 4. Detect anomalies
        anomalies = self._detect_statistical_anomalies()
        
        # 5. Identify key drivers (if target exists)
        drivers = self._identify_key_drivers()
        
        # 6. Time series patterns (if date column exists)
        time_patterns = self._detect_time_patterns()
        
        # Generate natural language insights
        self._generate_natural_language_insights(
            patterns, correlations, anomalies, drivers, time_patterns
        )
        
        return {
            'summary': self.summary_stats,
            'patterns': patterns,
            'correlations': correlations,
            'anomalies': anomalies,
            'drivers': drivers,
            'time_patterns': time_patterns,
            'insights': self.insights
        }
    
    def _compute_summary_stats(self) -> Dict:
        """Comprehensive summary statistics"""
        
        stats_dict = {
            'shape': self.df.shape,
            'memory_usage': f"{self.df.memory_usage(deep=True).sum() / 1024**2:.2f} MB",
            'numeric_columns': len(self.df.select_dtypes(include=[np.number]).columns),
            'categorical_columns': len(self.df.select_dtypes(include=['object', 'category', 'string']).columns),
            'datetime_columns': len(self.df.select_dtypes(include=['datetime64']).columns)
        }
        
        # Numeric summaries
        numeric_df = self.df.select_dtypes(include=[np.number])
        if not numeric_df.empty:
            stats_dict['numeric_summary'] = numeric_df.describe().to_dict()
        
        # Categorical summaries
        cat_df = self.df.select_dtypes(include=['object', 'category', 'string'])
        if not cat_df.empty:
            cat_summary = {}
            for col in cat_df.columns:
                cat_summary[col] = {
                    'unique_values': self.df[col].nunique(),
                    'top_value': self.df[col].mode()[0] if len(self.df[col].mode()) > 0 else None,
                    'top_frequency': self.df[col].value_counts().iloc[0]
                }
            stats_dict['categorical_summary'] = cat_summary
        
        return stats_dict
    
    def _detect_interesting_patterns(self) -> List[Dict]:
        """
        Auto-detect statistically interesting patterns
        """
        
        patterns = []
        
        # Pattern 1: Highly skewed distributions
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            skewness = self.df[col].skew()
            if abs(skewness) > 2:
                patterns.append({
                    'type': 'Skewed Distribution',
                    'column': col,
                    'skewness': skewness,
                    'description': f"{col} is highly {'right' if skewness > 0 else 'left'}-skewed (skewness: {skewness:.2f})",
                    'implication': 'Consider log transformation for modeling'
                })
        
        # Pattern 2: Bimodal distributions
        for col in numeric_cols:
            hist, edges = np.histogram(self.df[col].dropna(), bins=50)
            # Find peaks
            from scipy.signal import find_peaks
            peaks, _ = find_peaks(hist, distance=10)
            
            if len(peaks) >= 2:
                patterns.append({
                    'type': 'Bimodal Distribution',
                    'column': col,
                    'description': f"{col} shows multiple peaks (possible sub-populations)",
                    'implication': 'Data may contain distinct groups - consider segmentation'
                })
        
        # Pattern 3: Constant or near-constant features
        for col in self.df.columns:
            if self.df[col].nunique() == 1:
                patterns.append({
                    'type': 'Constant Feature',
                    'column': col,
                    'description': f"{col} has only one unique value",
                    'implication': 'Remove this feature - provides no information'
                })
            elif self.df[col].nunique() / len(self.df) < 0.01:
                patterns.append({
                    'type': 'Low Variance',
                    'column': col,
                    'unique_ratio': self.df[col].nunique() / len(self.df),
                    'description': f"{col} has very few unique values ({self.df[col].nunique()} out of {len(self.df)})",
                    'implication': 'Consider if this feature adds value'
                })
        
        # Pattern 4: High cardinality categoricals
        cat_cols = self.df.select_dtypes(include=['object', 'category', 'string']).columns
        for col in cat_cols:
            unique_count = self.df[col].nunique()
            if unique_count > 50:
                patterns.append({
                    'type': 'High Cardinality',
                    'column': col,
                    'unique_count': unique_count,
                    'description': f"{col} has {unique_count} unique categories",
                    'implication': 'May need feature engineering (grouping, embedding, etc.)'
                })
        
        return patterns
    
    def _find_strong_correlations(self) -> List[Dict]:
        """Find statistically significant correlations"""
        
        correlations = []
        
        numeric_df = self.df.select_dtypes(include=[np.number])
        
        if len(numeric_df.columns) < 2:
            return correlations
        
        corr_matrix = numeric_df.corr()
        
        # Find strong correlations
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                corr_value = corr_matrix.iloc[i, j]
                
                if abs(corr_value) > 0.4:
                    col1 = corr_matrix.columns[i]
                    col2 = corr_matrix.columns[j]
                    
                    # Calculate p-value properly aligned
                    valid_idx = numeric_df[[col1, col2]].dropna().index
                    if len(valid_idx) > 2:
                        _, p_value = stats.pearsonr(
                            numeric_df.loc[valid_idx, col1],
                            numeric_df.loc[valid_idx, col2]
                        )
                    else:
                        p_value = 1.0
                    
                    strength = 'Moderate'
                    if abs(corr_value) > 0.7:
                        strength = 'Strong'
                    if abs(corr_value) > 0.9:
                        strength = 'Very Strong'

                    correlations.append({
                        'feature_1': col1,
                        'feature_2': col2,
                        'correlation': corr_value,
                        'p_value': p_value,
                        'strength': strength,
                        'direction': 'Positive' if corr_value > 0 else 'Negative',
                        'description': f"{col1} and {col2} are {'positively' if corr_value > 0 else 'negatively'} correlated (r={corr_value:.3f})",
                        'implication': 'Multicollinearity warning - consider removing one' if abs(corr_value) > 0.9 else 'Significant relationship detected'
                    })
        
        return correlations
    
    def _detect_statistical_anomalies(self) -> List[Dict]:
        """Detect statistical anomalies and outliers"""
        
        anomalies = []
        
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            # Z-score method
            z_scores = np.abs(stats.zscore(self.df[col].dropna()))
            outlier_indices = np.where(z_scores > 3)[0]
            
            if len(outlier_indices) > 0:
                outlier_percentage = (len(outlier_indices) / len(self.df)) * 100
                
                anomalies.append({
                    'type': 'Statistical Outliers',
                    'column': col,
                    'count': len(outlier_indices),
                    'percentage': outlier_percentage,
                    'description': f"{col} has {len(outlier_indices)} outliers ({outlier_percentage:.2f}%)",
                    'severity': 'HIGH' if outlier_percentage > 5 else 'MODERATE',
                    'example_values': self.df[col].iloc[outlier_indices[:3]].tolist()
                })
        
        return anomalies
    
    def _identify_key_drivers(self) -> Optional[Dict]:
        """Identify features that drive target variable (if exists)"""
        
        # Try to find target column
        potential_targets = [col for col in self.df.columns 
                            if any(keyword in col.lower() 
                            for keyword in ['target', 'label', 'class', 'outcome', 'y', 'price', 'sales', 'revenue'])]
        
        if not potential_targets:
            return None
        
        target_col = potential_targets[0]
        
        drivers = {
            'target_column': target_col,
            'key_drivers': []
        }
        
        # For numeric target
        if pd.api.types.is_numeric_dtype(self.df[target_col]):
            numeric_features = [col for col in self.df.select_dtypes(include=[np.number]).columns 
                              if col != target_col]
            
            # Calculate correlations with target
            correlations = []
            for col in numeric_features:
                corr = self.df[col].corr(self.df[target_col])
                if not np.isnan(corr):
                    correlations.append({
                        'feature': col,
                        'correlation': corr,
                        'abs_correlation': abs(corr)
                    })
            
            # Sort by absolute correlation
            correlations.sort(key=lambda x: x['abs_correlation'], reverse=True)
            
            # Top 5 drivers
            for item in correlations[:5]:
                drivers['key_drivers'].append({
                    'feature': item['feature'],
                    'impact': item['correlation'],
                    'description': f"{item['feature']} has {'positive' if item['correlation'] > 0 else 'negative'} impact on {target_col} (r={item['correlation']:.3f})"
                })
        
        # For categorical target
        elif self.df[target_col].dtype == 'object' or self.df[target_col].nunique() < 20:
            # Use chi-square test for categorical features
            cat_features = [col for col in self.df.select_dtypes(include=['object', 'category', 'string']).columns 
                           if col != target_col]
            
            from sklearn.feature_selection import chi2
            from sklearn.preprocessing import LabelEncoder
            
            le = LabelEncoder()
            y_encoded = le.fit_transform(self.df[target_col].astype(str))
            
            for col in cat_features[:5]:  # Limit to avoid long computation
                try:
                    # Create contingency table
                    contingency = pd.crosstab(self.df[col], self.df[target_col])
                    chi2_stat, p_value, _, _ = stats.chi2_contingency(contingency)
                    
                    if p_value < 0.05:  # Significant relationship
                        drivers['key_drivers'].append({
                            'feature': col,
                            'chi2_statistic': chi2_stat,
                            'p_value': p_value,
                            'description': f"{col} significantly affects {target_col} (χ²={chi2_stat:.2f}, p={p_value:.4f})"
                        })
                except:
                    continue
        
        return drivers if drivers['key_drivers'] else None
    
    def _detect_time_patterns(self) -> Optional[Dict]:
        """Detect time-based patterns if datetime column exists"""
        
        date_cols = self.df.select_dtypes(include=['datetime64']).columns
        
        if len(date_cols) == 0:
            # Try to detect date strings
            for col in self.df.select_dtypes(include=['object', 'category', 'string']).columns:
                try:
                    pd.to_datetime(self.df[col], errors='raise')
                    self.df[col] = pd.to_datetime(self.df[col])
                    date_cols = [col]
                    break
                except:
                    continue
        
        if len(date_cols) == 0:
            return None
        
        date_col = date_cols[0]
        patterns = {
            'date_column': date_col,
            'date_range': f"{self.df[date_col].min()} to {self.df[date_col].max()}",
            'duration_days': (self.df[date_col].max() - self.df[date_col].min()).days,
            'patterns': []
        }
        
        # Extract time components
        self.df['_year'] = self.df[date_col].dt.year
        self.df['_month'] = self.df[date_col].dt.month
        self.df['_dayofweek'] = self.df[date_col].dt.dayofweek
        
        # Check for seasonality
        if '_year' in self.df.columns and self.df['_year'].nunique() > 1:
            patterns['patterns'].append({
                'type': 'Multi-year data',
                'description': f"Data spans {self.df['_year'].nunique()} years - can analyze trends"
            })
        
        # Check day of week patterns
        numeric_cols = [col for col in self.df.select_dtypes(include=[np.number]).columns 
                       if col not in ['_year', '_month', '_dayofweek']]
        
        if len(numeric_cols) > 0:
            first_numeric = numeric_cols[0]
            dow_means = self.df.groupby('_dayofweek')[first_numeric].mean()
            
            # Check if weekends differ significantly
            if len(dow_means) == 7:
                weekday_mean = dow_means[:5].mean()
                weekend_mean = dow_means[5:].mean()
                
                if abs(weekend_mean - weekday_mean) / weekday_mean > 0.2:
                    patterns['patterns'].append({
                        'type': 'Weekend Effect',
                        'description': f"{first_numeric} shows significant weekend pattern (weekday avg: {weekday_mean:.2f}, weekend avg: {weekend_mean:.2f})"
                    })
        
        # Cleanup temporary columns
        self.df.drop(columns=['_year', '_month', '_dayofweek'], inplace=True)
        
        return patterns
    
    def _generate_natural_language_insights(
        self, 
        patterns: List[Dict],
        correlations: List[Dict],
        anomalies: List[Dict],
        drivers: Optional[Dict],
        time_patterns: Optional[Dict]
    ):
        """
        Convert technical findings into natural language insights
        """
        
        self.insights = []
        
        # Opening summary
        self.insights.append(
            f"📊 Your dataset contains {self.df.shape[0]:,} rows and {self.df.shape[1]} columns. "
            f"Here's what I found:"
        )
        
        # Key patterns
        if patterns:
            self.insights.append("\n🔍 Key Patterns Discovered:")
            for i, pattern in enumerate(patterns[:5], 1):
                self.insights.append(f"  {i}. {pattern['description']}")
                if 'implication' in pattern:
                    self.insights.append(f"     💡 {pattern['implication']}")
        
        # Correlations
        if correlations:
            self.insights.append("\n🔗 Strong Relationships Found:")
            for i, corr in enumerate(correlations[:3], 1):
                self.insights.append(f"  {i}. {corr['description']}")
                self.insights.append(f"     💡 {corr['implication']}")
        
        # Anomalies
        if anomalies:
            high_severity = [a for a in anomalies if a.get('severity') == 'HIGH']
            if high_severity:
                self.insights.append("\n⚠️  Data Quality Concerns:")
                for i, anomaly in enumerate(high_severity[:3], 1):
                    self.insights.append(f"  {i}. {anomaly['description']}")
        
        # Key drivers
        if drivers and drivers['key_drivers']:
            self.insights.append(f"\n🎯 What Drives '{drivers['target_column']}':")
            for i, driver in enumerate(drivers['key_drivers'][:5], 1):
                self.insights.append(f"  {i}. {driver['description']}")
        
        # Time patterns
        if time_patterns and time_patterns['patterns']:
            self.insights.append("\n📅 Time-Based Insights:")
            for i, pattern in enumerate(time_patterns['patterns'], 1):
                self.insights.append(f"  {i}. {pattern['description']}")
        
        # Recommendations
        self.insights.append("\n💡 Recommended Next Steps:")
        if any(p['type'] == 'Skewed Distribution' for p in patterns):
            self.insights.append("  • Apply log transformation to skewed features")
        if any(c['strength'] == 'Very Strong' for c in correlations):
            self.insights.append("  • Address multicollinearity before modeling")
        if anomalies:
            self.insights.append("  • Investigate and handle outliers")
        if drivers:
            self.insights.append(f"  • Focus feature engineering on top drivers")
    
    async def ask_question(self, question: str) -> str:
        """
        Natural language query interface with Ollama integration
        """
        
        question_lower = question.lower()
        
        # 0. Questions answered exactly by computation (counts, column aggregates)
        computed = self._answer_count_question(question_lower) or self._answer_aggregate_question(question_lower)
        if computed:
            return computed

        # 1. Pattern matching for common questions (Fast Path)
        # Use regex for correlation so misspellings like "correaltion" still match
        import re as _re
        if _re.search(r'corr\w+', question_lower) or any(word in question_lower for word in ['relationship', 'related', 'associat']):
            return self._answer_correlation_question(question)
        
        elif any(word in question_lower for word in ['distribut', 'spread', 'range', 'histogram']):
            return self._answer_distribution_question(question)
        
        elif any(word in question_lower for word in ['outlier', 'anomal', 'unusual', 'extreme']):
            return self._answer_outlier_question()
        
        elif any(word in question_lower for word in ['trend', 'over time', 'temporal', 'time series']):
            return self._answer_trend_question()
        
        elif any(word in question_lower for word in ['missing', 'null', 'nan', 'empty', 'incomplete']):
            return self._answer_missing_question()
        
        elif any(word in question_lower for word in ['summary', 'overview', 'describe', 'statistic', 'stat']):
            return self._answer_summary_question()
        
        elif any(word in question_lower for word in ['show', 'list', 'get', 'fetch', 'rows', 'records', 'where']):
            return self._answer_data_query(question)
        
        elif any(word in question_lower for word in ['train', 'classify', 'model', 'regression', 'predict']):
            return "I can help you explore and understand your data, but to train a model, please navigate to the 'MODELS' tab in the navigation menu. There you can configure and launch neural architecture training on this dataset."
        
        # 2. Use Ollama for complex reasoning (Reasoning Path)
        summary_context = {
            "shape": self.df.shape,
            "columns": self.df.columns.tolist(),
            "dtypes": self.df.dtypes.to_dict(),
            "missing": self.df.isnull().sum().to_dict(),
            "sample_insights": self.insights[:3] if self.insights else []
        }
        
        system_prompt = f"""
        You are an expert Data Scientist assistant. You are helping a user explore a dataset with columns: {summary_context['columns']}.
        The dataset has {summary_context['shape'][0]} rows.
        
        Key context:
        - Columns: {summary_context['columns']}
        - Types: { {k: str(v) for k, v in summary_context['dtypes'].items()} }
        - Missing values: {summary_context['missing']}
        
        Please provide a professional, concise, and helpful answer to the user's question about this data.
        If the question requires data analysis that isn't provided in the context, explain what analysis would be needed.
        Do not make up facts about the data values if they are not provided.
        """
        
        response = await ollama_client.generate_response(question, system_prompt)
        if response.startswith(("Ollama Server Error", "Ollama Connection Error", "Error: No response")):
            # The LLM is optional; say what can still be answered rather than
            # showing a connection error as if it were an answer.
            return (
                "The language-model assistant is not available, so this question cannot be "
                "answered in free form. Computed answers are still available, for example: "
                "\"how many rows?\", \"average <column>\", \"median <column>\", \"max <column>\", "
                "\"correlations\", \"missing values\", \"outliers\", \"distribution of <column>\", "
                "\"show 10 rows where <column> > <value>\"."
            )
        return response

    # ── Computed answers ────────────────────────────────────────────────
    _AGGREGATES = {
        'average': 'mean', 'mean': 'mean', 'avg': 'mean', 'median': 'median',
        'maximum': 'max', 'max': 'max', 'highest': 'max', 'largest': 'max',
        'minimum': 'min', 'min': 'min', 'lowest': 'min', 'smallest': 'min',
        'sum': 'sum', 'total': 'sum', 'standard deviation': 'std', 'std': 'std',
    }

    def _match_column(self, question_lower: str) -> Optional[str]:
        """The longest column name mentioned in the question (also with _ as space)."""
        import re as _re
        best = None
        for col in self.df.columns:
            name = str(col).lower()
            for variant in {name, name.replace('_', ' ')}:
                if _re.search(r'(?<![\w])' + _re.escape(variant) + r'(?![\w])', question_lower):
                    if best is None or len(variant) > len(str(best).lower()):
                        best = col
        return best

    def _answer_count_question(self, question_lower: str) -> Optional[str]:
        import re as _re
        if not _re.search(r'\bhow many\b|\bnumber of\b|\bcount\b', question_lower):
            return None
        if _re.search(r'\b(columns?|features?|variables?|fields?)\b', question_lower):
            return f"The dataset has {self.df.shape[1]:,} columns."
        if _re.search(r'\b(rows?|records?|entries|samples?|observations?)\b', question_lower):
            return f"The dataset has {self.df.shape[0]:,} rows."
        col = self._match_column(question_lower)
        if col is not None and _re.search(r'\b(unique|distinct|categor\w*|values?)\b', question_lower):
            return f"'{col}' has {self.df[col].nunique(dropna=True):,} distinct values."
        return None

    def _answer_aggregate_question(self, question_lower: str) -> Optional[str]:
        import re as _re
        func = None
        for word, f in self._AGGREGATES.items():
            if _re.search(r'\b' + _re.escape(word) + r'\b', question_lower):
                func = f
                break
        if func is None:
            return None
        col = self._match_column(question_lower)
        if col is None:
            return None
        series = self.df[col]
        if not pd.api.types.is_numeric_dtype(series):
            if func in ('max', 'min') and series.notna().any():
                counts = series.value_counts()
                label = counts.index[0] if func == 'max' else counts.index[-1]
                which = 'most' if func == 'max' else 'least'
                return f"'{col}' is not numeric. Its {which} frequent value is '{label}' ({counts.loc[label]:,} rows)."
            return f"'{col}' is not numeric, so its {func} cannot be computed."
        value = getattr(series, func)()
        if pd.isna(value):
            return f"'{col}' has no non-missing values."
        n = int(series.notna().sum())
        label = {'mean': 'average', 'std': 'standard deviation'}.get(func, func)
        return f"The {label} of '{col}' is {value:,.4g} (computed over {n:,} non-missing rows)."
    
    def _answer_correlation_question(self, question: str) -> str:
        """Answer questions about correlations"""
        
        numeric_df = self.df.select_dtypes(include=[np.number])
        
        if len(numeric_df.columns) < 2:
            return "Not enough numeric columns to calculate correlations."
        
        # Find target mentioned in question
        target = None
        for col in self.df.columns:
            if col.lower() in question.lower():
                target = col
                break
        
        if target and target in numeric_df.columns:
            # Correlations with specific target
            correlations = numeric_df.corr()[target].sort_values(ascending=False)
            correlations = correlations[correlations.index != target][:5]
            
            response = f"Top features correlated with {target}:\n"
            for i, (col, corr) in enumerate(correlations.items(), 1):
                response += f"  {i}. {col}: {corr:.3f} ({'positive' if corr > 0 else 'negative'})\n"
            
            return response
        else:
            # General correlations
            corr_matrix = numeric_df.corr().abs()
            
            # Find top correlations
            top_corrs = []
            for i in range(len(corr_matrix.columns)):
                for j in range(i+1, len(corr_matrix.columns)):
                    top_corrs.append({
                        'feat1': corr_matrix.columns[i],
                        'feat2': corr_matrix.columns[j],
                        'corr': corr_matrix.iloc[i, j]
                    })
            
            top_corrs.sort(key=lambda x: x['corr'], reverse=True)
            
            response = "Strongest correlations in the data:\n"
            for i, item in enumerate(top_corrs[:5], 1):
                response += f"  {i}. {item['feat1']} ↔ {item['feat2']}: {item['corr']:.3f}\n"
            
            return response
    
    def _answer_distribution_question(self, question: str) -> str:
        """Answer questions about distributions"""
        
        # Find column mentioned
        target_col = None
        for col in self.df.columns:
            if col.lower() in question.lower():
                target_col = col
                break
        
        if not target_col:
            # Default to first numeric column
            numeric_cols = self.df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                target_col = numeric_cols[0]
            else:
                return "No numeric columns found for distribution analysis."
        
        if pd.api.types.is_numeric_dtype(self.df[target_col]):
            stats_dict = {
                'mean': self.df[target_col].mean(),
                'median': self.df[target_col].median(),
                'std': self.df[target_col].std(),
                'min': self.df[target_col].min(),
                'max': self.df[target_col].max(),
                'skewness': self.df[target_col].skew()
            }
            
            response = f"Distribution of {target_col}:\n"
            response += f"  Mean: {stats_dict['mean']:.2f}\n"
            response += f"  Median: {stats_dict['median']:.2f}\n"
            response += f"  Std Dev: {stats_dict['std']:.2f}\n"
            response += f"  Range: [{stats_dict['min']:.2f}, {stats_dict['max']:.2f}]\n"
            response += f"  Skewness: {stats_dict['skewness']:.2f} "
            
            if abs(stats_dict['skewness']) < 0.5:
                response += "(roughly symmetric)\n"
            elif stats_dict['skewness'] > 0:
                response += "(right-skewed)\n"
            else:
                response += "(left-skewed)\n"
            
            return response
        else:
            # Categorical
            value_counts = self.df[target_col].value_counts()
            
            response = f"Distribution of {target_col} (categorical):\n"
            response += f"  Unique values: {len(value_counts)}\n"
            response += f"  Most common:\n"
            for i, (val, count) in enumerate(value_counts.head(5).items(), 1):
                pct = (count / len(self.df)) * 100
                response += f"    {i}. {val}: {count} ({pct:.1f}%)\n"
            
            return response
    
    def _answer_outlier_question(self) -> str:
        """Answer questions about outliers"""
        
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        
        outlier_summary = []
        
        for col in numeric_cols:
            z_scores = np.abs(stats.zscore(self.df[col].dropna()))
            outlier_count = len(z_scores[z_scores > 3])
            
            if outlier_count > 0:
                outlier_pct = (outlier_count / len(self.df)) * 100
                outlier_summary.append({
                    'column': col,
                    'count': outlier_count,
                    'percentage': outlier_pct
                })
        
        if not outlier_summary:
            return "No significant outliers detected in the data."
        
        response = "Outliers detected:\n"
        for item in outlier_summary:
            response += f"  • {item['column']}: {item['count']} outliers ({item['percentage']:.2f}%)\n"
        
        return response
    
    def _answer_trend_question(self) -> str:
        """Answer questions about trends over time"""
        
        date_cols = self.df.select_dtypes(include=['datetime64']).columns
        
        if len(date_cols) == 0:
            return "No date/time column found in the data."
        
        date_col = date_cols[0]
        numeric_cols = [col for col in self.df.select_dtypes(include=[np.number]).columns]
        
        if len(numeric_cols) == 0:
            return "No numeric columns to analyze trends."
        
        target_col = numeric_cols[0]
        
        # Sort by date
        df_sorted = self.df.sort_values(date_col)
        
        # Calculate trend
        x = np.arange(len(df_sorted))
        y = df_sorted[target_col].values
        
        # Linear regression
        slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
        
        response = f"Trend analysis for {target_col}:\n"
        
        if abs(r_value) > 0.7:
            if slope > 0:
                response += f"  ✅ Strong upward trend (R²={r_value**2:.3f})\n"
            else:
                response += f"  📉 Strong downward trend (R²={r_value**2:.3f})\n"
        elif abs(r_value) > 0.3:
            if slope > 0:
                response += f"  ↗️ Moderate upward trend (R²={r_value**2:.3f})\n"
            else:
                response += f"  ↘️ Moderate downward trend (R²={r_value**2:.3f})\n"
        else:
            response += f"  ➡️ No clear trend (R²={r_value**2:.3f})\n"
        
        response += f"  Slope: {slope:.4f} units per time period\n"
        
        return response
    
    def _answer_missing_question(self) -> str:
        """Answer questions about missing values"""
        
        missing_counts = self.df.isnull().sum()
        missing_counts = missing_counts[missing_counts > 0]
        
        if len(missing_counts) == 0:
            return "No missing values in the dataset! ✅"
        
        response = "Missing values summary:\n"
        response += f"  Total missing: {self.df.isnull().sum().sum():,}\n"
        response += f"  Columns affected: {len(missing_counts)}\n\n"
        response += "  Top columns with missing data:\n"
        
        missing_pct = (missing_counts / len(self.df)) * 100
        missing_sorted = missing_pct.sort_values(ascending=False)
        
        for i, (col, pct) in enumerate(missing_sorted.head(5).items(), 1):
            response += f"    {i}. {col}: {pct:.1f}% missing\n"
        
        return response
    
    def _answer_summary_question(self) -> str:
        """Answer general summary questions"""
        
        response = f"Dataset Overview:\n"
        response += f"  Shape: {self.df.shape[0]:,} rows × {self.df.shape[1]} columns\n"
        response += f"  Memory: {self.df.memory_usage(deep=True).sum() / 1024**2:.2f} MB\n\n"
        
        response += f"Column Types:\n"
        response += f"  Numeric: {len(self.df.select_dtypes(include=[np.number]).columns)}\n"
        response += f"  Categorical: {len(self.df.select_dtypes(include=['object', 'category', 'string']).columns)}\n"
        response += f"  DateTime: {len(self.df.select_dtypes(include=['datetime64']).columns)}\n\n"
        
        response += f"Data Quality:\n"
        missing_pct = (self.df.isnull().sum().sum() / self.df.size) * 100
        response += f"  Missing values: {missing_pct:.2f}%\n"
        duplicate_pct = (self.df.duplicated().sum() / len(self.df)) * 100
        response += f"  Duplicates: {duplicate_pct:.2f}%\n"
        
    def _answer_data_query(self, question: str) -> str:
        """Answer questions about specific data rows (filtering, limit)"""
        import re
        
        # Default settings
        limit = 5
        filters = []
        columns = None
        
        question_lower = question.lower()
        
        # 1. Parse Limit (top N, first N)
        limit_match = re.search(r'(?:top|first|show|limit)\s+(\d+)', question_lower)
        if limit_match:
            limit = int(limit_match.group(1))
            
        # 2. Parse Filters (where column operator value)
        # Operators: >, <, =, >=, <=, !=
        # This is a basic regex, might need refinement for complex queries
        # Example: "where sales > 1000"
        
        # We need to map natural language operators to pandas query operators
        op_map = {
            'greater than': '>', 'more than': '>', '>': '>',
            'less than': '<', 'lower than': '<', '<': '<',
            'equal to': '==', 'equals': '==', '=': '==', 'is': '==',
            'not equal to': '!=', '!=': '!='
        }
        
        # Construct dynamic regex from keys
        ops_pattern = '|'.join(map(re.escape, op_map.keys()))
        
        # Regex to capture: (column) (operator) (value)
        # We assume column names don't have spaces for this simple matching, or we check against known columns
        filter_pattern = fr'where\s+([\w\s]+?)\s+({ops_pattern})\s+([\d\.]+)'
        
        matches = re.finditer(filter_pattern, question_lower)
        
        query_parts = []
        
        for match in matches:
            col_raw = match.group(1).strip()
            op_raw = match.group(2).strip()
            val_raw = match.group(3).strip()
            
            # Match column name specifically (fuzzy match or exact)
            matched_col = None
            for col in self.df.columns:
                if col.lower() == col_raw.lower() or col.lower() in col_raw.split():
                    matched_col = col
                    break
            
            if matched_col:
                op = op_map.get(op_raw, '==')
                query_parts.append(f"`{matched_col}` {op} {val_raw}")
        
        # 3. Apply filters
        result_df = self.df.copy()
        
        if query_parts:
            try:
                query_str = " and ".join(query_parts)
                result_df = result_df.query(query_str)
            except Exception as e:
                return f"I understood the filter but couldn't apply it: {str(e)}"
        
        # 4. Apply Limit
        result_df = result_df.head(limit)
        
        # 5. Format Output
        if result_df.empty:
            return "No rows matched your criteria."
            
        # Return as a formatted string (markdown table-ish)
        # Select few columns if too wide?
        if len(result_df.columns) > 5:
             # Try to keep relevant columns (numeric + used in filter) or just first 5
             cols_to_show = list(result_df.columns[:5])
             result_df = result_df[cols_to_show]
        
        return f"Here are the top {len(result_df)} rows:\n\n" + result_df.to_string(index=False)


    
def create_interactive_dashboard(self) -> go.Figure:
    """
    Create comprehensive interactive dashboard
    """
    
    numeric_cols = self.df.select_dtypes(include=[np.number]).columns
    cat_cols = self.df.select_dtypes(include=['object', 'category', 'string']).columns
    
    # Determine layout based on available columns
    n_plots = 0
    if len(numeric_cols) > 0:
        n_plots += 2  # Histograms + correlation
    if len(cat_cols) > 0:
        n_plots += 1  # Bar charts
    if len(numeric_cols) >= 2:
        n_plots += 1  # Scatter plot
    
    # Create subplots
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            'Distribution of Numeric Features',
            'Correlation Heatmap',
            'Top Categories',
            'Feature Relationships'
        ),
        specs=[
            [{"type": "histogram"}, {"type": "heatmap"}],
            [{"type": "bar"}, {"type": "scatter"}]]
    )
    
    # Plot 1: Histograms
    if len(numeric_cols) > 0:
        for col in numeric_cols[:3]:  # Limit to 3
            fig.add_trace(
                go.Histogram(x=self.df[col], name=col, opacity=0.7),
                row=1, col=1
            )
    
    # Plot 2: Correlation heatmap
    if len(numeric_cols) >= 2:
        corr_matrix = self.df[numeric_cols].corr()
        fig.add_trace(
            go.Heatmap(
                z=corr_matrix.values,
                x=corr_matrix.columns,
                y=corr_matrix.columns,
                colorscale='RdBu',
                zmid=0
            ),
            row=1, col=2
        )
    
    # Plot 3: Top categories
    if len(cat_cols) > 0:
        col = cat_cols[0]
        value_counts = self.df[col].value_counts().head(10)
        fig.add_trace(
            go.Bar(x=value_counts.index, y=value_counts.values),
            row=2, col=1
        )
    
    # Plot 4: Scatter plot
    if len(numeric_cols) >= 2:
        fig.add_trace(
            go.Scatter(
                x=self.df[numeric_cols[0]],
                y=self.df[numeric_cols[1]],
                mode='markers',
                marker=dict(size=5, opacity=0.6)
            ),
            row=2, col=2
        )
    
    fig.update_layout(
        height=800,
        showlegend=True,
        title_text="Interactive Data Exploration Dashboard",
        title_font_size=20
    )
    
    return fig