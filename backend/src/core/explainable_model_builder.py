"""
Transparent Model Builder with Built-in Explainability
Addresses: "Black box model" and "interpretability crisis" problems
"""

import pandas as pd
import numpy as np
import random

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
from typing import Dict, List, Optional, Tuple, Any
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression, Ridge
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    mean_squared_error, r2_score, mean_absolute_error,
    confusion_matrix, classification_report
)
import shap
import matplotlib.pyplot as plt
import warnings
warnings.filterwarnings('ignore')
import logging
logger = logging.getLogger(__name__)

# ── Optional boosting libraries (installed via requirements.txt) ──
try:
    from xgboost import XGBClassifier, XGBRegressor
    _XGB_AVAILABLE = True
except ImportError:
    logger.warning("XGBoost not installed! Running in degraded mode without XGBoost.")
    _XGB_AVAILABLE = False

try:
    from lightgbm import LGBMClassifier, LGBMRegressor
    _LGB_AVAILABLE = True
except ImportError:
    logger.warning("LightGBM not installed! Running in degraded mode without LightGBM.")
    _LGB_AVAILABLE = False


class ExplainableModelBuilder:
    """
    Build models with automatic explainability
    """
    
    def __init__(self):
        self.model = None
        self.model_type = None
        self.problem_type = None  # 'classification' or 'regression'
        self.feature_names = None
        self.target_name = None
        self.scaler = None
        self.label_encoder = None  # For target
        self.label_encoders = {}   # For features
        self._medians = {}         # For NaNs (training medians)
        self._cat_modes = {}       # Training mode per categorical feature
        self.explainer = None
        self.shap_values = None
        self.model_card = {}
    
    def auto_build(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        test_size: float = 0.2,
        model_preference: Optional[str] = None
    ) -> Dict:
        """
        Automatically build and explain best model
        
        Args:
            X: Features
            y: Target
            test_size: Test set proportion
            model_preference: 'interpretable' or 'performance' or None (auto)
        
        Returns:
            Complete model report with explanations
        """
        
        print("🤖 Building Explainable Model...")
        print("=" * 60)
        
        self.feature_names = X.columns.tolist()
        self.target_name = y.name if hasattr(y, 'name') else 'target'
        
        # 1. Detect problem type
        self.problem_type = self._detect_problem_type(y)
        print(f"Problem Type: {self.problem_type.upper()}")
        
        # 2. Train-test split on the RAW data, BEFORE any fitting (M0-08).
        # Previously encoders, medians and the scaler were fitted on all rows
        # and only then split, so test-set statistics leaked into training and
        # reported metrics were optimistic.
        stratify_col = y.astype(str) if self.problem_type == 'classification' else None
        try:
            X_train_raw, X_test_raw, y_train_raw, y_test_raw = train_test_split(
                X, y,
                test_size=test_size,
                random_state=SEED,
                stratify=stratify_col
            )
        except ValueError as _strat_err:
            # Some classes have only 1 sample — stratification impossible; plain split
            print(f"  ⚠ Stratified split not possible ({_strat_err}) — using plain split")
            X_train_raw, X_test_raw, y_train_raw, y_test_raw = train_test_split(
                X, y,
                test_size=test_size,
                random_state=SEED
            )

        # 3. Fit preprocessing on the training split only; apply it to the test split
        X_train, y_train = self._preprocess_data(X_train_raw, y_train_raw)
        X_test = self.transform(X_test_raw)
        y_test = self.transform_target(y_test_raw)

        print(f"Training set: {len(X_train)} samples")
        print(f"Test set: {len(X_test)} samples")
        
        # 4. Train multiple models and compare
        print("\n🔄 Training and comparing models...")
        model_results = self._train_multiple_models(X_train, y_train, X_test, y_test)
        
        # 5. Select best model based on preference
        best_model_name = self._select_best_model(model_results, model_preference)
        self.model = model_results[best_model_name]['model']
        self.model_type = best_model_name
        
        print(f"\n✅ Selected Model: {best_model_name}")
        
        # 6. Generate explanations
        print("\n📊 Generating explanations...")
        explanations = self._generate_explanations(
            X_train, X_test, y_test,
            model_results[best_model_name]
        )
        
        # 7. Create model card
        self._create_model_card(model_results[best_model_name], explanations)
        
        # 8. Generate natural language summary
        summary = self._generate_summary(model_results, explanations)
        
        return {
            'model': self.model,
            'model_type': self.model_type,
            'problem_type': self.problem_type,
            'performance': model_results[best_model_name]['metrics'],
            'all_models': model_results,
            'explanations': explanations,
            'model_card': self.model_card,
            'summary': summary
        }
    
    def _detect_problem_type(self, y: pd.Series) -> str:
        """Detect if classification or regression"""
        
        if y.dtype == 'object' or y.nunique() < 20:
            return 'classification'
        else:
            return 'regression'
    
    def _preprocess_data(self, X: pd.DataFrame, y: pd.Series) -> Tuple[np.ndarray, np.ndarray]:
        """Preprocess features and target"""
        
        X_processed = X.copy()
        self._cat_modes = {}
        self._medians = {}

        # ── Step 0: Normalize pandas extension / special dtypes to plain numpy ──
        # pandas 2.x uses nullable dtypes (Int8/16/32/64, UInt*, Float32/64, boolean)
        # that are incompatible with numpy 2.x in sklearn's fit_transform / stratify.
        for col in list(X_processed.columns):
            col_dtype = X_processed[col].dtype
            if hasattr(col_dtype, 'numpy_dtype'):
                # Nullable pandas dtype → plain numpy dtype
                try:
                    X_processed[col] = X_processed[col].astype(col_dtype.numpy_dtype)
                except Exception:
                    X_processed[col] = X_processed[col].astype(str)
            elif col_dtype.kind == 'M':  # datetime64
                # Convert to seconds-since-epoch float
                X_processed[col] = X_processed[col].astype('int64').astype(float) / 1e9
            elif col_dtype.kind == 'm':  # timedelta64
                X_processed[col] = X_processed[col].dt.total_seconds()
        # ─────────────────────────────────────────────────────────────────────────

        # Handle categorical features (object + pandas Categorical)
        for col in X_processed.select_dtypes(include=['object', 'category']).columns:
            # Fill NaN with mode before encoding so LabelEncoder never sees NaN
            mode_val = X_processed[col].mode()
            if len(mode_val) > 0:
                X_processed[col] = X_processed[col].fillna(mode_val[0])
                self._cat_modes[col] = str(mode_val[0])
            le = LabelEncoder()
            X_processed[col] = le.fit_transform(X_processed[col].astype(str))
            self.label_encoders[col] = le
        
        # Impute NaN in numeric columns with median before scaling
        for col in X_processed.select_dtypes(include=['number']).columns:
            median_val = X_processed[col].median()
            self._medians[col] = median_val
            X_processed[col] = X_processed[col].fillna(median_val)
        
        # Scale numeric features — force float64 before fitting to avoid numpy 2.x
        # issues when the DataFrame still holds mixed-precision integer columns.
        self.scaler = StandardScaler()
        X_processed = self.scaler.fit_transform(
            X_processed.values.astype(np.float64)
        )
        
        # Encode / normalise target
        y_processed = y.copy()

        # Normalise nullable pandas extension dtype on target as well
        if hasattr(y_processed.dtype, 'numpy_dtype'):
            y_processed = y_processed.astype(y_processed.dtype.numpy_dtype)

        if self.problem_type == 'classification' and (y_processed.dtype == object or str(y_processed.dtype) == 'category' or pd.api.types.is_string_dtype(y_processed)):
            # String / object / categorical target → LabelEncode to integer
            self.label_encoder = LabelEncoder()
            y_processed = self.label_encoder.fit_transform(y_processed.astype(str))
        elif self.problem_type == 'classification':
            # Numeric classification — must be plain int for stratify / bincount
            y_processed = np.asarray(y_processed).astype(np.int64)
        else:
            # Regression — plain float64 numpy array
            y_processed = np.asarray(y_processed).astype(np.float64)
        
        return X_processed, y_processed
    
    def transform(self, X: pd.DataFrame) -> np.ndarray:
        """
        Apply the preprocessing fitted on the training split to new rows.

        Mirrors _preprocess_data step for step. Unseen or missing categories
        are mapped per value to the training mode - the old fallback replaced
        the ENTIRE column with 0 whenever a single value was unseen.
        """
        X_proc = X.copy()

        # Same dtype normalisation as at fit time, in the same order
        for col in list(X_proc.columns):
            col_dtype = X_proc[col].dtype
            if hasattr(col_dtype, 'numpy_dtype'):
                try:
                    X_proc[col] = X_proc[col].astype(col_dtype.numpy_dtype)
                except Exception:
                    X_proc[col] = X_proc[col].astype(str)
            elif col_dtype.kind == 'M':  # datetime64
                X_proc[col] = X_proc[col].astype('int64').astype(float) / 1e9
            elif col_dtype.kind == 'm':  # timedelta64
                X_proc[col] = X_proc[col].dt.total_seconds()

        # Categorical features: fitted encoders, per-value fallback
        cat_modes = getattr(self, '_cat_modes', {}) or {}
        for col, le in self.label_encoders.items():
            if col not in X_proc.columns:
                continue
            known = set(le.classes_)
            fallback = cat_modes.get(col, le.classes_[0])
            if fallback not in known:
                fallback = le.classes_[0]
            values = X_proc[col].where(X_proc[col].notna(), fallback).astype(str)
            values = values.where(values.isin(known), fallback)
            X_proc[col] = le.transform(values)

        # Numeric NaN -> training median
        medians = getattr(self, '_medians', {}) or {}
        for col in X_proc.select_dtypes(include=['number']).columns:
            if col in medians:
                X_proc[col] = X_proc[col].fillna(medians[col])

        values = X_proc.values.astype(np.float64)
        if self.scaler is not None:
            return self.scaler.transform(values)
        return values

    def transform_target(self, y: pd.Series) -> np.ndarray:
        """
        Apply the target encoding fitted on the training split.

        A class that never appeared in training is encoded as -1, so it can
        never be counted as a correct prediction (previously every label of
        the batch was silently replaced with 0).
        """
        if self.problem_type == 'classification':
            if self.label_encoder is not None:
                mapping = {cls: i for i, cls in enumerate(self.label_encoder.classes_)}
                return np.array([mapping.get(v, -1) for v in pd.Series(y).astype(str)], dtype=np.int64)
            return np.asarray(y).astype(np.int64)
        return np.asarray(y).astype(np.float64)
    
    def _train_multiple_models(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray
    ) -> Dict:
        """Train multiple models and return results"""
        
        results = {}
        print(f"Building interpretable models for {self.problem_type}...")
        
        min_class_ratio = pd.Series(y_train).value_counts(normalize=True).min() if self.problem_type == 'classification' else 1.0
        cw = 'balanced' if min_class_ratio < 0.20 else None
        
        if cw:
            logger.info(f"High class imbalance detected (minority class < 20%). Using class_weight='balanced'.")
        
        if self.problem_type == 'classification':
            models = {
                'Logistic Regression': LogisticRegression(max_iter=1000, random_state=SEED, class_weight=cw),
                'Decision Tree': DecisionTreeClassifier(max_depth=5, random_state=SEED, class_weight=cw),
                'Random Forest': RandomForestClassifier(n_estimators=100, max_depth=10, random_state=SEED, class_weight=cw),
            }
            if _XGB_AVAILABLE:
                scale_pos = 1.0
                if cw == 'balanced':
                    counts = pd.Series(y_train).value_counts()
                    if 1 in counts and 0 in counts:
                        scale_pos = counts[0] / counts[1]
                models['XGBoost'] = XGBClassifier(
                    n_estimators=200, max_depth=6, learning_rate=0.1,
                    subsample=0.8, colsample_bytree=0.8,
                    eval_metric='logloss',
                    random_state=SEED, verbosity=0, n_jobs=1,
                    scale_pos_weight=scale_pos
                )
            if _LGB_AVAILABLE:
                models['LightGBM'] = LGBMClassifier(
                    n_estimators=200, max_depth=6, learning_rate=0.1,
                    subsample=0.8, colsample_bytree=0.8,
                    random_state=SEED, verbose=-1, n_jobs=1, deterministic=True, force_row_wise=True,
                    class_weight=cw
                )
        else:
            models = {
                'Linear Regression': LinearRegression(),
                'Ridge Regression': Ridge(alpha=1.0, random_state=SEED),
                'Decision Tree': DecisionTreeRegressor(max_depth=5, random_state=SEED),
                'Random Forest': RandomForestRegressor(n_estimators=100, max_depth=10, random_state=SEED),
            }
            if _XGB_AVAILABLE:
                models['XGBoost'] = XGBRegressor(
                    n_estimators=200, max_depth=6, learning_rate=0.1,
                    subsample=0.8, colsample_bytree=0.8,
                    random_state=SEED, verbosity=0, n_jobs=1
                )
            if _LGB_AVAILABLE:
                models['LightGBM'] = LGBMRegressor(
                    n_estimators=200, max_depth=6, learning_rate=0.1,
                    subsample=0.8, colsample_bytree=0.8,
                    random_state=SEED, verbose=-1, n_jobs=1, deterministic=True, force_row_wise=True
                )
        
        for name, model in models.items():
            print(f"  Training {name}...")
            
            # Train
            model.fit(X_train, y_train)
            
            # Predict — wrap in try/except because sklearn 1.5.2's tree predict
            # has a Cython/numpy ABI bug on this platform (TypeError: Cannot convert
            # numpy.ndarray to numpy.ndarray in _get_value_ndarray).
            try:
                y_pred = model.predict(X_test)
            except TypeError as _pred_err:
                print(f"    ⚠ Predict failed ({_pred_err}) — skipping {name}")
                continue
            
            # Calculate metrics
            if self.problem_type == 'classification':
                metrics = {
                    'accuracy': accuracy_score(y_test, y_pred),
                    'precision': precision_score(y_test, y_pred, average='weighted', zero_division=0),
                    'recall': recall_score(y_test, y_pred, average='weighted', zero_division=0),
                    'f1': f1_score(y_test, y_pred, average='weighted', zero_division=0)
                }
                print(f"    Accuracy: {metrics['accuracy']:.4f}")
            else:
                metrics = {
                    'r2': r2_score(y_test, y_pred),
                    'rmse': np.sqrt(mean_squared_error(y_test, y_pred)),
                    'mae': mean_absolute_error(y_test, y_pred)
                }
                print(f"    R²: {metrics['r2']:.4f}")
            
            # Cross-validation — clamp cv to min class count so sparse classes
            # (e.g. user_id as target) don't cause a ValueError from StratifiedKFold
            if self.problem_type == 'classification':
                class_counts = np.bincount(y_train.astype(np.int64))
                min_class_samples = int(class_counts[class_counts > 0].min())
                safe_cv = max(2, min(5, min_class_samples))
            else:
                safe_cv = min(5, len(y_train))

            try:
                cv_scores = cross_val_score(
                    model, X_train, y_train,
                    cv=safe_cv,
                    scoring='accuracy' if self.problem_type == 'classification' else 'r2'
                )
                metrics['cv_mean'] = float(cv_scores.mean())
                metrics['cv_std'] = float(cv_scores.std())
            except Exception as _cv_err:
                print(f"    Cross-validation skipped: {_cv_err}")
                metrics['cv_mean'] = float(metrics.get('accuracy', metrics.get('r2', 0.0)))
                metrics['cv_std'] = 0.0
            
            results[name] = {
                'model': model,
                'metrics': metrics,
                'predictions': y_pred
            }
        
        return results
    
    def _select_best_model(
        self,
        model_results: Dict,
        preference: Optional[str]
    ) -> str:
        """Select best model based on preference.

        Preference values accepted:
          Direct names  : 'xgboost', 'lightgbm', 'random_forest', 'decision_tree',
                          'logistic_regression', 'linear_regression', 'ridge_regression'
          Strategy tags : 'interpretable', 'performance'
          None / other  : auto (best score with slight interpretability bias)
        """

        # ── Map frontend slug → trained model name ──────────────────────────────
        _SLUG_MAP = {
            'xgboost':             'XGBoost',
            'lightgbm':            'LightGBM',
            'random_forest':       'Random Forest',
            'decision_tree':       'Decision Tree',
            'logistic_regression': 'Logistic Regression',
            'linear_regression':   'Linear Regression',
            'ridge_regression':    'Ridge Regression',
        }
        if preference and preference.lower() in _SLUG_MAP:
            target = _SLUG_MAP[preference.lower()]
            if target in model_results:
                return target
            # Graceful fallback: drop through to auto if that model wasn't trained

        if preference == 'interpretable':
            # Prefer simpler models
            priority = ['Logistic Regression', 'Linear Regression', 'Decision Tree', 'Random Forest']
            for model_name in priority:
                if model_name in model_results:
                    return model_name

        elif preference == 'performance':
            # Select highest performing (boosters go first if available)
            if self.problem_type == 'classification':
                return max(model_results, key=lambda k: model_results[k]['metrics']['accuracy'])
            else:
                return max(model_results, key=lambda k: model_results[k]['metrics']['r2'])

        # ── Auto: balance performance + interpretability ─────────────────────────
        if self.problem_type == 'classification':
            sorted_models = sorted(
                model_results.items(),
                key=lambda x: x[1]['metrics']['accuracy'],
                reverse=True
            )
        else:
            sorted_models = sorted(
                model_results.items(),
                key=lambda x: x[1]['metrics']['r2'],
                reverse=True
            )

        # If top 2 are within 2% performance, choose simpler
        if len(sorted_models) >= 2:
            best_name, best_result = sorted_models[0]
            second_name, second_result = sorted_models[1]

            if self.problem_type == 'classification':
                perf_diff = abs(best_result['metrics']['accuracy'] - second_result['metrics']['accuracy'])
            else:
                perf_diff = abs(best_result['metrics']['r2'] - second_result['metrics']['r2'])

            if perf_diff < 0.02:
                simple_models = ['Logistic Regression', 'Linear Regression', 'Decision Tree']
                if second_name in simple_models and best_name not in simple_models:
                    return second_name

        return sorted_models[0][0]
    
    def _generate_explanations(
        self,
        X_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray,
        model_result: Dict
    ) -> Dict:
        """Generate comprehensive model explanations"""
        
        explanations = {}
        
        # 1. Feature Importance
        explanations['feature_importance'] = self._get_feature_importance(model_result['model'])
        
        # 2. SHAP Values
        try:
            print("  Computing SHAP values...")
            self.explainer = shap.Explainer(model_result['model'], X_train)
            try:
                self.shap_values = self.explainer(X_test[:100], check_additivity=False)
            except TypeError:
                # Older/newer SHAP versions (e.g. LinearExplainer) don't accept
                # check_additivity as a keyword argument — retry without it.
                self.shap_values = self.explainer(X_test[:100])

            explanations['shap'] = {
                'values': self.shap_values,
                'available': True
            }
        except Exception as e:
            print(f"  SHAP computation skipped: {str(e)}")
            explanations['shap'] = {'available': False}
        
        # 3. Prediction explanations (sample)
        explanations['sample_explanations'] = self._explain_sample_predictions(
            X_test[:5], y_test[:5], model_result
        )
        
        # 4. Model behavior summary
        explanations['behavior_summary'] = self._analyze_model_behavior(
            X_test, model_result
        )
        
        return explanations
    
    def _get_feature_importance(self, model: Any) -> Dict[str, float]:
        """Extract feature importance"""
        
        importance_dict = {}
        
        if hasattr(model, 'feature_importances_'):
            # Tree-based models
            importances = model.feature_importances_
            for feat, imp in zip(self.feature_names, importances):
                importance_dict[feat] = float(imp)
        
        elif hasattr(model, 'coef_'):
            # Linear models
            coef = model.coef_
            if len(coef.shape) > 1:
                coef = np.abs(coef).mean(axis=0)
            else:
                coef = np.abs(coef)
            
            # Normalize
            coef = coef / coef.sum()
            
            for feat, imp in zip(self.feature_names, coef):
                importance_dict[feat] = float(imp)
        
        # Sort by importance
        importance_dict = dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
        
        return importance_dict
    
    def _explain_sample_predictions(
        self,
        X_sample: np.ndarray,
        y_sample: np.ndarray,
        model_result: Dict
    ) -> List[Dict]:
        """Generate explanations for sample predictions"""
        
        explanations = []
        
        predictions = model_result['model'].predict(X_sample)
        
        for i in range(len(X_sample)):
            # Feature contributions
            feature_values = {}
            for j, feat in enumerate(self.feature_names):
                feature_values[feat] = float(X_sample[i][j])
            
            explanation = {
                'true_value': float(y_sample[i]) if self.problem_type == 'regression' else int(y_sample[i]),
                'predicted_value': float(predictions[i]) if self.problem_type == 'regression' else int(predictions[i]),
                'feature_values': feature_values,
                'natural_language': self._generate_prediction_explanation(
                    X_sample[i], predictions[i], y_sample[i]
                )
            }
            
            explanations.append(explanation)
        
        return explanations
    
    def _generate_prediction_explanation(
        self,
        features: np.ndarray,
        prediction: float,
        true_value: float
    ) -> str:
        """Generate natural language explanation for prediction"""
        
        # Get feature importance
        if hasattr(self.model, 'feature_importances_'):
            importance = self.model.feature_importances_
        elif hasattr(self.model, 'coef_'):
            coef = np.abs(self.model.coef_)
            # For multi-class LogisticRegression coef_ is (n_classes, n_features).
            # Reduce to 1-D by averaging across classes so indices stay in range.
            if coef.ndim > 1:
                importance = coef.mean(axis=0)
            else:
                importance = coef.flatten()
        else:
            return "Feature importance not available for this model."

        # Guard: importance must have the same length as feature_names
        n_feats = len(self.feature_names)
        importance = importance[:n_feats]

        # Find top 3 features
        top_k = min(3, len(importance))
        top_indices = np.argsort(importance)[-top_k:][::-1]
        top_features = [(self.feature_names[i], features[i], importance[i]) for i in top_indices]
        
        if self.problem_type == 'classification':
            explanation = f"Predicted class: {int(prediction)} (Actual: {int(true_value)})\n"
            explanation += "Key factors:\n"
        else:
            explanation = f"Predicted: {prediction:.2f} (Actual: {true_value:.2f})\n"
            explanation += "Key factors:\n"
        
        for feat, val, imp in top_features:
            explanation += f"  • {feat} = {val:.2f} (importance: {imp:.3f})\n"
        
        return explanation
    
    def _analyze_model_behavior(
        self,
        X_test: np.ndarray,
        model_result: Dict
    ) -> Dict:
        """Analyze overall model behavior"""
        
        behavior = {}
        
        # Confidence/uncertainty
        if hasattr(model_result['model'], 'predict_proba'):
            probas = model_result['model'].predict_proba(X_test)
            max_probas = probas.max(axis=1)
            
            behavior['confidence'] = {
                'mean': float(max_probas.mean()),
                'std': float(max_probas.std()),
                'low_confidence_count': int((max_probas < 0.7).sum()),
                'low_confidence_percentage': float((max_probas < 0.7).mean() * 100)
            }
        
        # Prediction distribution
        predictions = model_result['model'].predict(X_test)
        
        if self.problem_type == 'classification':
            unique, counts = np.unique(predictions, return_counts=True)
            behavior['prediction_distribution'] = {
                str(k): int(v) for k, v in zip(unique, counts)
            }
        else:
            behavior['prediction_stats'] = {
                'mean': float(predictions.mean()),
                'std': float(predictions.std()),
                'min': float(predictions.min()),
                'max': float(predictions.max())
            }
        
        return behavior
    
    def _create_model_card(self, model_result: Dict, explanations: Dict):
        """Create standardized model documentation (Model Card)"""
        
        self.model_card = {
            'model_details': {
                'name': self.model_type,
                'version': '1.0',
                'type': self.problem_type,
                'framework': 'scikit-learn',
                'date_created': pd.Timestamp.now().strftime('%Y-%m-%d')
            },
            'intended_use': {
                'primary_use': f'{self.problem_type.capitalize()} task',
                'target_variable': self.target_name,
                'input_features': self.feature_names
            },
            'performance': model_result['metrics'],
            'explainability': {
                'feature_importance_available': len(explanations['feature_importance']) > 0,
                'shap_values_available': explanations['shap']['available'],
                'top_3_features': list(explanations['feature_importance'].keys())[:3]
            },
            'limitations': self._identify_limitations(model_result, explanations),
            'recommendations': self._generate_model_recommendations(model_result, explanations)
        }
    
    def _identify_limitations(self, model_result: Dict, explanations: Dict) -> List[str]:
        """Identify model limitations"""
        
        limitations = []
        
        # Check if low confidence predictions exist
        if 'confidence' in explanations['behavior_summary']:
            low_conf_pct = explanations['behavior_summary']['confidence']['low_confidence_percentage']
            if low_conf_pct > 20:
                limitations.append(
                    f"{low_conf_pct:.1f}% of predictions have low confidence (<70%) - "
                    "model may be uncertain on many cases"
                )
        
        # Check cross-validation stability
        cv_std = model_result['metrics']['cv_std']
        if cv_std > 0.1:
            limitations.append(
                f"High cross-validation variance (±{cv_std:.3f}) - "
                "model performance may be unstable"
            )
        
        # Check for imbalanced predictions (classification)
        if self.problem_type == 'classification' and 'prediction_distribution' in explanations['behavior_summary']:
            dist = explanations['behavior_summary']['prediction_distribution']
            if len(dist) > 1:
                max_count = max(dist.values())
                min_count = min(dist.values())
                if max_count / min_count > 10:
                    limitations.append(
                        "Model predictions are highly imbalanced - "
                        "may underperform on minority classes"
                    )
        
        if not limitations:
            limitations.append("No major limitations identified")
        
        return limitations
    
    def _generate_model_recommendations(self, model_result: Dict, explanations: Dict) -> List[str]:
        """Generate recommendations for model improvement"""
        
        recommendations = []
        
        # Performance-based recommendations
        if self.problem_type == 'classification':
            acc = model_result['metrics']['accuracy']
            if acc < 0.7:
                recommendations.append("Consider feature engineering or trying more complex models")
            elif acc < 0.85:
                recommendations.append("Performance is moderate - hyperparameter tuning may help")
        else:
            r2 = model_result['metrics']['r2']
            if r2 < 0.5:
                recommendations.append("Low R² - consider feature engineering or different models")
            elif r2 < 0.8:
                recommendations.append("Decent performance - feature selection may improve results")
        
        # Feature importance recommendations
        if explanations['feature_importance']:
            top_feature = list(explanations['feature_importance'].keys())[0]
            recommendations.append(
                f"Focus on '{top_feature}' - it's the most important feature"
            )
        
        # SHAP recommendations
        if not explanations['shap']['available']:
            recommendations.append("Enable SHAP analysis for deeper insights")
        
        return recommendations
    
    def _generate_summary(self, model_results: Dict, explanations: Dict) -> str:
        """Generate natural language summary"""
        
        summary = []
        
        summary.append("🤖 MODEL SUMMARY")
        summary.append("=" * 60)
        
        # Model selection
        summary.append(f"\n✅ Selected Model: {self.model_type}")
        summary.append(f"Problem Type: {self.problem_type.capitalize()}")
        
        # Performance
        summary.append("\n📊 Performance Metrics:")
        metrics = model_results[self.model_type]['metrics']
        
        if self.problem_type == 'classification':
            summary.append(f"  • Accuracy: {metrics['accuracy']:.2%}")
            summary.append(f"  • F1 Score: {metrics['f1']:.2%}")
            summary.append(f"  • Cross-validation: {metrics['cv_mean']:.2%} (±{metrics['cv_std']:.2%})")
        else:
            summary.append(f"  • R² Score: {metrics['r2']:.4f}")
            summary.append(f"  • RMSE: {metrics['rmse']:.4f}")
            summary.append(f"  • Cross-validation R²: {metrics['cv_mean']:.4f} (±{metrics['cv_std']:.4f})")
        
        # Feature importance
        summary.append("\n🎯 Top 5 Most Important Features:")
        for i, (feat, imp) in enumerate(list(explanations['feature_importance'].items())[:5], 1):
            summary.append(f"  {i}. {feat}: {imp:.3f}")
        
        # Model behavior
        summary.append("\n💡 Key Insights:")
        
        if 'confidence' in explanations['behavior_summary']:
            conf = explanations['behavior_summary']['confidence']
            summary.append(f"  • Average prediction confidence: {conf['mean']:.1%}")
            if conf['low_confidence_percentage'] > 10:
                summary.append(f"  ⚠️  {conf['low_confidence_percentage']:.1f}% predictions have low confidence")
        
        # Limitations
        summary.append("\n⚠️  Limitations:")
        for limitation in self.model_card['limitations']:
            summary.append(f"  • {limitation}")
        
        # Recommendations
        summary.append("\n💭 Recommendations:")
        for rec in self.model_card['recommendations']:
            summary.append(f"  • {rec}")
        
        return "\n".join(summary)
    
    def explain_prediction(self, X_new: pd.DataFrame, detailed: bool = True) -> Dict:
        """
        Explain a new prediction
        
        Args:
            X_new: New data point(s)
            detailed: Whether to include detailed SHAP explanation
        
        Returns:
            Explanation dictionary
        """
        
        if self.model is None:
            raise ValueError("No model trained yet. Call auto_build() first.")
        
        # Ensure we have the same features in same order
        if self.feature_names:
            # Fill missing columns with 0 (numeric default) rather than hard-failing
            missing_cols = set(self.feature_names) - set(X_new.columns)
            if missing_cols:
                for col in missing_cols:
                    X_new[col] = np.nan  # imputed with the training median/mode by transform()

            # Drop extra columns the model doesn't know about
            extra_cols = set(X_new.columns) - set(self.feature_names)
            if extra_cols:
                X_new = X_new.drop(columns=list(extra_cols))

            # Reorder to match training data
            X_processed = X_new[self.feature_names].copy()
        else:
            X_processed = X_new.copy()

        # Same preprocessing as training (encoders, medians, scaler fitted on train only)
        X_processed = self.transform(X_processed)
        
        # Predict
        prediction = self.model.predict(X_processed)
        
        # Get confidence if available
        confidence = None
        if hasattr(self.model, 'predict_proba'):
            probas = self.model.predict_proba(X_processed)
            confidence = probas.max(axis=1)
        
        # Explanation
        explanation = {
            'prediction': prediction.tolist(),
            'confidence': confidence.tolist() if confidence is not None else None,
            'feature_contributions': {}
        }
        
        # Feature importance for this prediction
        if hasattr(self.model, 'feature_importances_'):
            importance = self.model.feature_importances_
            for i, feat in enumerate(self.feature_names):
                explanation['feature_contributions'][feat] = {
                    'value': float(X_processed[0][i]),
                    'importance': float(importance[i])
                }
        
        # SHAP explanation if detailed
        if detailed and self.explainer:
            try:
                shap_values = self.explainer(X_processed, check_additivity=False)
                explanation['shap_values'] = {
                    feat: float(shap_values.values[0][i])
                    for i, feat in enumerate(self.feature_names)
                }
            except:
                pass
        
        # Natural language
        explanation['natural_language'] = self._generate_prediction_explanation(
            X_processed[0], prediction[0], prediction[0]  # Using prediction as placeholder for true value
        )
        
        return explanation