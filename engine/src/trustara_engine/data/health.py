"""
Automated Data Health Checker
Addresses: "80% of time spent cleaning data" problem
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import warnings
from scipy import stats
from sklearn.preprocessing import StandardScaler
from trustara_engine.serialization import to_json_serializable


class DataHealthChecker:
    """
    Comprehensive data quality assessment and auto-fixing
    """
    
    def __init__(self):
        self.health_report = {}
        self.issues_detected = []
        self.auto_fixes_applied = []
        self.critical_issues = []
    
    # Strings commonly used as sentinel / placeholder for missing data
    SENTINEL_VALUES = [
        '?', 'N/A', 'n/a', 'NA', 'na', 'NaN', 'nan',
        'null', 'NULL', 'Null',
        '-', '--', '---', '', ' ',
    ]

    def _normalize_sentinels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Replace string sentinel values (e.g. '?') with real NaN so that
        all downstream missing-value logic works correctly.
        """
        obj_cols = df.select_dtypes(include='object').columns
        if len(obj_cols) == 0:
            return df
        df = df.copy()
        df[obj_cols] = df[obj_cols].replace(self.SENTINEL_VALUES, pd.NA)
        return df

    def _standardize_schema(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Flexibly handle mixed-types, datetimes, high-cardinality and multi-label.
        """
        df = df.copy()
        for col in df.columns:
            if df[col].dtype == 'object':
                # 1. Multi-label / list-valued handling
                try:
                    # Check if actual lists or stringified lists (e.g., "['tag1', 'tag2']")
                    is_multi = df[col].dropna().apply(lambda x: isinstance(x, list) or (isinstance(x, str) and x.strip().startswith('[') and x.strip().endswith(']'))).any()
                    if is_multi:
                        df[col] = df[col].apply(lambda x: str(x) if isinstance(x, list) else x)
                        self.critical_issues.append(f"High-cardinality / Multi-label detected in {col}. Treated as string.")
                        continue
                except:
                    pass

                # 2. Mixed-type (e.g., "$500") -> float
                if df[col].str.contains(r'[\$\,]', na=False).any():
                    cleaned = df[col].replace(r'[\$\,]', '', regex=True)
                    try:
                        df[col] = pd.to_numeric(cleaned)
                        continue
                    except:
                        pass
                
                # 3. Datetime detection (quarantine from numeric checks)
                try:
                    # Only attempt if it looks date-like
                    if df[col].astype(str).str.contains(r'\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}', na=False).any():
                        converted = pd.to_datetime(df[col], errors='coerce', format='mixed')
                        if converted.notna().any():
                            df[col] = converted
                except:
                    pass
        return df

    def analyze_full_health(self, df: pd.DataFrame) -> Dict:
        """
        Complete health check with actionable recommendations
        """
        # Normalise sentinel strings → NaN before any analysis
        df = self._normalize_sentinels(df)
        df = self._standardize_schema(df)
        
        print("🏥 Running Comprehensive Data Health Check...")
        print("=" * 60)
        
        # 1. Schema Issues
        schema_issues = self._check_schema(df)
        
        # 2. Missing Values Analysis
        missing_analysis = self._analyze_missing_values(df)
        
        # 3. Outlier Detection
        outliers = self._detect_outliers(df)
        
        # 4. Duplicates
        duplicates = self._check_duplicates(df)
        
        # 5. Data Type Inconsistencies
        type_issues = self._check_data_types(df)
        
        # 6. Distribution Problems
        distribution_issues = self._analyze_distributions(df)
        
        # 7. Correlation Issues
        correlation_problems = self._check_correlations(df)
        
        # 8. Label Imbalance (if target exists)
        imbalance = self._check_label_imbalance(df)
        
        # Generate Health Score
        health_score = self._calculate_health_score(df)
        
        # Compile Report
        self.health_report = {
            'overall_score': health_score,
            'status': 'CRITICAL' if self.critical_issues else 'OK' if health_score >= 80 else 'WARNING',
            'quality_metrics': {
                'missing_total': int(df.isnull().sum().sum()),
                'outlier_columns': len(outliers.get('details', {})),
                'duplicate_rows': int(duplicates.get('count', 0)),
                'total_issues': len(self.issues_detected) + len(self.critical_issues)
            },
            'schema': schema_issues,
            'missing_values': missing_analysis,
            'outliers': outliers,
            'duplicates': duplicates,
            'type_issues': type_issues,
            'distributions': distribution_issues,
            'correlations': correlation_problems,
            'label_imbalance': imbalance,
            'critical_issues': self.critical_issues,
            'recommendations': self._generate_recommendations()
        }
        
        self._print_health_summary()
        
        return to_json_serializable(self.health_report)
    
    def _check_schema(self, df: pd.DataFrame) -> Dict:
        """Check for schema-level issues"""
        
        issues = []
        
        # Check for unnamed columns
        unnamed_cols = [col for col in df.columns if 'Unnamed' in str(col)]
        if unnamed_cols:
            issues.append({
                'type': 'CRITICAL',
                'issue': 'Unnamed columns detected',
                'columns': unnamed_cols,
                'fix': 'Drop or rename these columns'
            })
            self.critical_issues.append('Unnamed columns found')
        
        # Check for duplicate column names
        duplicate_cols = df.columns[df.columns.duplicated()].tolist()
        if duplicate_cols:
            issues.append({
                'type': 'CRITICAL',
                'issue': 'Duplicate column names',
                'columns': duplicate_cols,
                'fix': 'Rename duplicate columns'
            })
            self.critical_issues.append('Duplicate column names')
        
        # Check for empty columns
        empty_cols = df.columns[df.isnull().all()].tolist()
        if empty_cols:
            issues.append({
                'type': 'HIGH',
                'issue': 'Completely empty columns',
                'columns': empty_cols,
                'fix': 'Drop these columns'
            })
        
        return {
            'total_columns': len(df.columns),
            'total_rows': len(df),
            'issues': issues,
            'status': 'CRITICAL' if self.critical_issues else 'OK'
        }
    
    def _analyze_missing_values(self, df: pd.DataFrame) -> Dict:
        """Detailed missing value analysis"""
        
        missing_counts = df.isnull().sum()
        missing_percentages = (missing_counts / len(df)) * 100
        
        # Categorize by severity
        critical = missing_percentages[missing_percentages > 50].to_dict()
        high = missing_percentages[(missing_percentages > 20) & (missing_percentages <= 50)].to_dict()
        moderate = missing_percentages[(missing_percentages > 5) & (missing_percentages <= 20)].to_dict()
        low = missing_percentages[(missing_percentages > 0) & (missing_percentages <= 5)].to_dict()
        
        # Generate recommendations
        recommendations = []
        
        for col, pct in critical.items():
            recommendations.append({
                'column': col,
                'severity': 'CRITICAL',
                'missing_pct': f"{pct:.1f}%",
                'recommended_action': 'DROP COLUMN (>50% missing)',
                'alternative': 'Collect more data or use domain knowledge imputation'
            })
            self.critical_issues.append(f"{col}: {pct:.1f}% missing")
        
        for col, pct in high.items():
            recommendations.append({
                'column': col,
                'severity': 'HIGH',
                'missing_pct': f"{pct:.1f}%",
                'recommended_action': 'Advanced imputation (KNN, MICE)',
                'alternative': 'Use as indicator variable (missing/not missing)'
            })
        
        for col, pct in moderate.items():
            dtype = df[col].dtype
            if pd.api.types.is_numeric_dtype(dtype):
                method = 'Median imputation'
            else:
                method = 'Mode imputation'
            
            recommendations.append({
                'column': col,
                'severity': 'MODERATE',
                'missing_pct': f"{pct:.1f}%",
                'recommended_action': method,
                'alternative': 'Forward fill if time-series'
            })
        
        for col, pct in low.items():
            recommendations.append({
                'column': col,
                'severity': 'LOW',
                'missing_pct': f"{pct:.1f}%",
                'recommended_action': 'Safe to drop rows or simple imputation',
                'alternative': 'Leave as-is if random'
            })
        
        return {
            'total_missing': int(df.isnull().sum().sum()),
            'missing_percentage': f"{(df.isnull().sum().sum() / df.size) * 100:.2f}%" if df.size > 0 else "0.00%",
            'columns_with_missing': len(missing_percentages[missing_percentages > 0]),
            'critical_columns': list(critical.keys()),
            'recommendations': recommendations
        }
    
    def _detect_outliers(self, df: pd.DataFrame) -> Dict:
        """Detect outliers using multiple methods"""
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        outlier_summary = {}
        
        for col in numeric_cols:
            if df[col].nunique() < 2:  # Skip constant columns
                continue
            
            # Method 1: IQR
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 3 * IQR
            upper_bound = Q3 + 3 * IQR
            
            iqr_outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
            
            # Method 2: Z-score
            z_scores = np.abs(stats.zscore(df[col].dropna()))
            z_outliers = len(z_scores[z_scores > 3])
            
            if len(iqr_outliers) > 0 or z_outliers > 0:
                outlier_summary[col] = {
                    'count_iqr': len(iqr_outliers),
                    'count_zscore': z_outliers,
                    'percentage': f"{(len(iqr_outliers) / len(df)) * 100:.2f}%" if len(df) > 0 else "0.00%",
                    'range': f"[{df[col].min():.2f}, {df[col].max():.2f}]",
                    'recommended_bounds': f"[{lower_bound:.2f}, {upper_bound:.2f}]",
                    'action': 'REVIEW' if len(iqr_outliers) < len(df) * 0.05 else 'CAP/REMOVE'
                }
        
        return {
            'columns_with_outliers': len(outlier_summary),
            'details': outlier_summary
        }
    
    def _check_duplicates(self, df: pd.DataFrame) -> Dict:
        """Check for duplicate rows"""
        
        duplicates = df.duplicated()
        duplicate_count = duplicates.sum()
        
        if duplicate_count > 0:
            self.issues_detected.append({
                'type': 'Duplicates',
                'count': duplicate_count,
                'percentage': f"{(duplicate_count / len(df)) * 100:.2f}%" if len(df) > 0 else "0.00%"
            })
        
        return {
            'has_duplicates': duplicate_count > 0,
            'count': int(duplicate_count),
            'percentage': f"{(duplicate_count / len(df)) * 100:.2f}%" if len(df) > 0 else "0.00%",
            'recommendation': 'Remove duplicates' if duplicate_count > 0 else 'No action needed'
        }
    
    def _check_data_types(self, df: pd.DataFrame) -> Dict:
        """Check for data type inconsistencies"""
        
        issues = []
        
        for col in df.columns:
            # Check if numeric columns stored as strings
            if df[col].dtype == 'object':
                # Try to convert to numeric
                try:
                    pd.to_numeric(df[col], errors='coerce')
                    non_numeric = df[col][pd.to_numeric(df[col], errors='coerce').isna()]
                    
                    if len(non_numeric) < len(df) * 0.1:  # Less than 10% non-numeric
                        issues.append({
                            'column': col,
                            'issue': 'Numeric data stored as text',
                            'recommendation': 'Convert to numeric, handle non-numeric values'
                        })
                except:
                    pass
            
            # Check for mixed types
            if df[col].dtype == 'object':
                types = df[col].apply(type).unique()
                if len(types) > 1:
                    issues.append({
                        'column': col,
                        'issue': f'Mixed types detected: {types}',
                        'recommendation': 'Standardize data type'
                    })
        
        return {
            'issues_found': len(issues),
            'details': issues
        }
    
    def _analyze_distributions(self, df: pd.DataFrame) -> Dict:
        """Analyze statistical distributions"""
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        distribution_analysis = {}
        
        for col in numeric_cols:
            skewness = df[col].skew()
            kurtosis = df[col].kurt()
            
            # Assess normality
            is_normal = abs(skewness) < 1 and abs(kurtosis) < 3
            
            distribution_analysis[col] = {
                'skewness': f"{skewness:.2f}",
                'kurtosis': f"{kurtosis:.2f}",
                'is_normal': is_normal,
                'recommendation': 'No transformation needed' if is_normal else 'Consider log/sqrt transform'
            }
        
        return distribution_analysis
    
    def _check_correlations(self, df: pd.DataFrame) -> Dict:
        """Check for high correlations (multicollinearity)"""
        
        numeric_df = df.select_dtypes(include=[np.number])
        
        if len(numeric_df.columns) < 2:
            return {'status': 'Insufficient numeric columns'}
        
        corr_matrix = numeric_df.corr().abs()
        
        # Find high correlations (exclude diagonal)
        high_corr = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                if corr_matrix.iloc[i, j] > 0.9:
                    high_corr.append({
                        'feature_1': corr_matrix.columns[i],
                        'feature_2': corr_matrix.columns[j],
                        'correlation': f"{corr_matrix.iloc[i, j]:.3f}",
                        'recommendation': 'Consider removing one feature'
                    })
        
        return {
            'high_correlations_found': len(high_corr),
            'details': high_corr
        }
    
    def _check_label_imbalance(self, df: pd.DataFrame) -> Dict:
        """Check for class imbalance in target variable"""
        
        # Try to detect target column
        potential_targets = [col for col in df.columns 
                            if any(keyword in col.lower() 
                            for keyword in ['target', 'label', 'class', 'outcome', 'y'])]
        
        if not potential_targets:
            return {'status': 'No target column detected'}
        
        target_col = potential_targets[0]
        
        if df[target_col].dtype == 'object' or df[target_col].nunique() < 20:
            # Categorical target
            value_counts = df[target_col].value_counts()
            percentages = (value_counts / len(df)) * 100 if len(df) > 0 else 0
            
            # Check for severe imbalance
            min_class_pct = percentages.min()
            max_class_pct = percentages.max()
            
            is_imbalanced = min_class_pct < 10 or (max_class_pct / min_class_pct) > 10
            
            return {
                'target_column': target_col,
                'class_distribution': percentages.to_dict(),
                'is_imbalanced': is_imbalanced,
                'severity': 'HIGH' if min_class_pct < 5 else 'MODERATE' if min_class_pct < 10 else 'LOW',
                'recommendation': 'Use SMOTE, class weights, or collect more minority samples' if is_imbalanced else 'Balanced'
            }
        
        return {'status': 'Continuous target (regression problem)'}
    
    def _calculate_health_score(self, df: pd.DataFrame) -> int:
        """
        Calculate overall data health score (0-100)
        """
        if df.empty:
            return 0
            
        score = 100
        
        # Deduct for missing values
        missing_pct = (df.isnull().sum().sum() / df.size) * 100 if df.size > 0 else 0
        score -= min(missing_pct, 30)
        
        # Deduct for critical issues
        score -= len(self.critical_issues) * 15
        
        # Deduct for duplicates
        duplicate_pct = (df.duplicated().sum() / len(df)) * 100 if len(df) > 0 else 0
        score -= min(duplicate_pct, 20)
        
        return max(0, int(score))
    
    def _generate_recommendations(self) -> List[str]:
        """Generate prioritized action items"""
        
        recommendations = []
        
        if self.critical_issues:
            recommendations.append("🚨 CRITICAL: Address these issues immediately:")
            for issue in self.critical_issues:
                recommendations.append(f"   • {issue}")
        
        recommendations.append("\n📋 Recommended Actions (in order):")
        recommendations.append("1. Remove duplicate rows")
        recommendations.append("2. Drop columns with >50% missing values")
        recommendations.append("3. Impute remaining missing values")
        recommendations.append("4. Handle outliers (cap or investigate)")
        recommendations.append("5. Check for class imbalance")
        recommendations.append("6. Validate data types")
        
        return recommendations
    
    def _print_health_summary(self):
        """Print user-friendly summary"""
        
        print("\n" + "=" * 60)
        print("📊 DATA HEALTH SUMMARY")
        print("=" * 60)
        
        score = self.health_report['overall_score']
        
        if score >= 80:
            status = "✅ EXCELLENT"
            color = "green"
        elif score >= 60:
            status = "⚠️  GOOD"
            color = "yellow"
        elif score >= 40:
            status = "⚠️  FAIR"
            color = "orange"
        else:
            status = "🚨 POOR"
            color = "red"
        
        print(f"\nOverall Health Score: {score}/100 {status}")
        
        print(f"\n📈 Dataset Overview:")
        print(f"  Rows: {self.health_report['schema']['total_rows']:,}")
        print(f"  Columns: {self.health_report['schema']['total_columns']}")
        
        print(f"\n🔍 Issues Detected:")
        print(f"  Missing Values: {self.health_report['missing_values']['columns_with_missing']} columns affected")
        print(f"  Outliers: {self.health_report['outliers']['columns_with_outliers']} columns with outliers")
        print(f"  Duplicates: {self.health_report['duplicates']['count']} rows")
        
        if self.critical_issues:
            print(f"\n🚨 CRITICAL ISSUES ({len(self.critical_issues)}):")
            for issue in self.critical_issues:
                print(f"  • {issue}")
        
        print("\n💡 Next Steps:")
        for rec in self.health_report['recommendations'][:5]:
            print(f"  {rec}")
    
    def auto_clean(self, df: pd.DataFrame, aggressive: bool = False) -> pd.DataFrame:
        """
        Automatically clean data based on health check
        
        Args:
            df: Input DataFrame
            aggressive: If True, applies more aggressive cleaning
        
        Returns:
            Cleaned DataFrame
        """
        
        print("\n🧹 Starting Automatic Data Cleaning...")
        
        cleaned_df = df.copy()
        cleaned_df = self._standardize_schema(cleaned_df)
        cleaning_log = []

        # 0. Normalise string sentinel values → NaN first so all
        #    subsequent steps correctly see and handle missing data
        obj_cols = cleaned_df.select_dtypes(include='object').columns
        if len(obj_cols) > 0:
            before_sentinel = cleaned_df[obj_cols].isin(self.SENTINEL_VALUES).sum().sum()
            cleaned_df[obj_cols] = cleaned_df[obj_cols].replace(self.SENTINEL_VALUES, pd.NA)
            if before_sentinel > 0:
                cleaning_log.append(
                    f"Replaced {int(before_sentinel)} sentinel placeholder values "
                    f"(e.g. '?', 'N/A') with NaN across {len(obj_cols)} text columns"
                )
        
        # 1. Remove unnamed columns
        unnamed_cols = [col for col in cleaned_df.columns if 'Unnamed' in str(col)]
        if unnamed_cols:
            cleaned_df = cleaned_df.drop(columns=unnamed_cols)
            cleaning_log.append(f"Dropped {len(unnamed_cols)} unnamed columns")
        
        # 2. Remove duplicates
        before_dup = len(cleaned_df)
        cleaned_df = cleaned_df.drop_duplicates()
        if len(cleaned_df) < before_dup:
            cleaning_log.append(f"Removed {before_dup - len(cleaned_df)} duplicate rows")
        
        # 3. Handle missing values
        missing_pct = (cleaned_df.isnull().sum() / len(cleaned_df)) * 100
        
        # Drop columns with >50% missing
        cols_to_drop = missing_pct[missing_pct > 50].index.tolist()
        if cols_to_drop:
            cleaned_df = cleaned_df.drop(columns=cols_to_drop)
            cleaning_log.append(f"Dropped {len(cols_to_drop)} columns with >50% missing")
        
        # Impute remaining missing values
        for col in cleaned_df.columns:
            if cleaned_df[col].isnull().any():
                if pd.api.types.is_numeric_dtype(cleaned_df[col]):
                    # Median for numeric
                    # Assign back instead of chained inplace fillna, which
                    # silently stops working under pandas copy-on-write (M0-10)
                    cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].median())
                else:
                    # Mode for categorical
                    cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].mode()[0])
                
                cleaning_log.append(f"Imputed missing values in '{col}'")
        
        # 4. Handle outliers (if aggressive)
        if aggressive:
            numeric_cols = cleaned_df.select_dtypes(include=[np.number]).columns
            
            for col in numeric_cols:
                Q1 = cleaned_df[col].quantile(0.25)
                Q3 = cleaned_df[col].quantile(0.75)
                IQR = Q3 - Q1
                
                lower_bound = Q1 - 3 * IQR
                upper_bound = Q3 + 3 * IQR
                
                # Cap outliers
                before = cleaned_df[col].copy()
                cleaned_df[col] = cleaned_df[col].clip(lower=lower_bound, upper=upper_bound)
                
                if not cleaned_df[col].equals(before):
                    cleaning_log.append(f"Capped outliers in '{col}'")
        
        print("\n✅ Cleaning Complete!")
        print("\nCleaning Actions Taken:")
        for log in cleaning_log:
            print(f"  ✓ {log}")
        
        print(f"\nFinal Dataset: {len(cleaned_df)} rows × {len(cleaned_df.columns)} columns")
        
        self.auto_fixes_applied = cleaning_log
        
        return cleaned_df