"""
Transparent Model Builder with Built-in Explainability
Addresses: "Black box model" and "interpretability crisis" problems
"""

import pandas as pd
import numpy as np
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
        
        # 2. Preprocess data
        X_processed, y_processed = self._preprocess_data(X, y)
        
        # 3. Train-test split
        X_train, X_test, y_train, y_test = train_test_split(
            X_processed, y_processed,
            test_size=test_size,
            random_state=42,
            stratify=y_processed if self.problem_type == 'classification' else None
        )
        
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
        
        # Handle categorical features
        for col in X_processed.select_dtypes(include=['object']).columns:
            le = LabelEncoder()
            X_processed[col] = le.fit_transform(X_processed[col].astype(str))
            self.label_encoders[col] = le
        
        # Scale numeric features
        self.scaler = StandardScaler()
        X_processed = self.scaler.fit_transform(X_processed)
        
        # Encode target if classification
        y_processed = y.copy()
        if self.problem_type == 'classification' and y.dtype == 'object':
            self.label_encoder = LabelEncoder()
            y_processed = self.label_encoder.fit_transform(y.astype(str))
        else:
            # For regression (or numeric classification), ensure it's numpy array
            # to avoid KeyError when accessing by index later (after train_test_split shuffle)
            y_processed = y_processed.values if hasattr(y_processed, 'values') else np.array(y_processed)
        
        return X_processed, y_processed
    
    def transform(self, X: pd.DataFrame) -> np.ndarray:
        """Apply fitted preprocessing to new features"""
        X_proc = X.copy()
        
        # Handle categorical features using fitted encoders
        for col, le in self.label_encoders.items():
            if col in X_proc.columns:
                # Use fitted encoder - handle new labels by casting to string and 
                # potentially failing if entirely new (expected in this environment)
                # For robust demo, we can use a safe mapping if needed
                try:
                    X_proc[col] = le.transform(X_proc[col].astype(str))
                except Exception:
                    # Fallback for unseen: just use the first class or 0
                    # This is just for the temporal simulation to avoid crashing
                    # since it's a slice of the original data, it shouldn't have unseen labels.
                    X_proc[col] = 0
        
        # Scale numeric features
        if self.scaler:
            X_proc = self.scaler.transform(X_proc)
        
        return X_proc

    def transform_target(self, y: pd.Series) -> np.ndarray:
        """Apply fitted preprocessing to target"""
        if self.label_encoder and self.problem_type == 'classification':
            try:
                return self.label_encoder.transform(y.astype(str))
            except Exception:
                return np.zeros(len(y))
        
        return y.values if hasattr(y, 'values') else np.array(y)
    
    def _train_multiple_models(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray
    ) -> Dict:
        """Train multiple models and return results"""
        
        results = {}
        
        if self.problem_type == 'classification':
            models = {
                'Logistic Regression': LogisticRegression(max_iter=1000, random_state=42),
                'Decision Tree': DecisionTreeClassifier(max_depth=5, random_state=42),
                'Random Forest': RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
            }
        else:
            models = {
                'Linear Regression': LinearRegression(),
                'Ridge Regression': Ridge(alpha=1.0, random_state=42),
                'Decision Tree': DecisionTreeRegressor(max_depth=5, random_state=42),
                'Random Forest': RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
            }
        
        for name, model in models.items():
            print(f"  Training {name}...")
            
            # Train
            model.fit(X_train, y_train)
            
            # Predict
            y_pred = model.predict(X_test)
            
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
            
            # Cross-validation score
            cv_scores = cross_val_score(
                model, X_train, y_train,
                cv=5,
                scoring='accuracy' if self.problem_type == 'classification' else 'r2'
            )
            metrics['cv_mean'] = cv_scores.mean()
            metrics['cv_std'] = cv_scores.std()
            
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
        """Select best model based on preference"""
        
        if preference == 'interpretable':
            # Prefer simpler models
            priority = ['Logistic Regression', 'Linear Regression', 'Decision Tree', 'Random Forest']
            for model_name in priority:
                if model_name in model_results:
                    return model_name
        
        elif preference == 'performance':
            # Select highest performing
            if self.problem_type == 'classification':
                return max(model_results, key=lambda k: model_results[k]['metrics']['accuracy'])
            else:
                return max(model_results, key=lambda k: model_results[k]['metrics']['r2'])
        
        else:
            # Auto: Balance performance and interpretability
            # Give slight preference to simpler models if performance is close
            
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
                    # Choose simpler model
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
            self.shap_values = self.explainer(X_test[:100], check_additivity=False)  # Limit for speed, disable additivity check
            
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
            importance = np.abs(self.model.coef_).flatten()
        else:
            return "Feature importance not available for this model."
        
        # Find top 3 features
        top_indices = np.argsort(importance)[-3:][::-1]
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
                    X_new[col] = 0

            # Drop extra columns the model doesn't know about
            extra_cols = set(X_new.columns) - set(self.feature_names)
            if extra_cols:
                X_new = X_new.drop(columns=list(extra_cols))

            # Reorder to match training data
            X_processed = X_new[self.feature_names].copy()
        else:
            X_processed = X_new.copy()

        # Preprocess using saved encoders
        for col, le in self.label_encoders.items():
            if col in X_processed.columns:
                # Handle potential new categories by assigning them to a known invalid value or mode
                # For simplicity in this demo, we'll cast to string and try transform
                # In production, you might want to handle 'unknown' explicitly
                
                # Check for unseen labels
                current_values = set(X_processed[col].astype(str).unique())
                known_values = set(le.classes_)
                unknown_values = current_values - known_values
                
                if unknown_values:
                    # simplistic fallback: replace unknown with the most frequent known class (mode)
                    # or just let it crash. Let's try to be slightly robust: replace with mode[0]
                    mode_val = le.classes_[0] 
                    X_processed[col] = X_processed[col].astype(str).apply(
                        lambda x: x if x in known_values else mode_val
                    )
                
                X_processed[col] = le.transform(X_processed[col].astype(str))
        
        X_processed = self.scaler.transform(X_processed)
        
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