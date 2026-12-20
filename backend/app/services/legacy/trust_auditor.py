"""
Trust & Audit System - Complete Data and Model Lineage
Addresses: "Lack of transparency" and "Cannot trace decisions" problems
"""

import pandas as pd
from typing import Dict, List, Optional, Any
import json
import logging
import hashlib
import html as _html
import re
from datetime import datetime
import os

logger = logging.getLogger(__name__)


_SAFE_NAME_RE = re.compile(r'[^A-Za-z0-9_.-]')


def _safe_filename_component(value: str) -> str:
    """
    Reduce an arbitrary identifier to a filesystem-safe component.

    project_id reaches this class straight from the upload form, so values
    like '../../etc' must never be able to escape the audit directory.
    """
    cleaned = _SAFE_NAME_RE.sub('_', str(value or 'unknown'))
    cleaned = cleaned.strip('.') or 'unknown'
    return cleaned[:128]


class TrustAuditor:
    """
    Complete audit trail for data and model decisions
    """
    
    def __init__(self, project_name: str, audit_dir: str = 'outputs/audit_logs'):
        self.project_name = project_name
        self.audit_dir = audit_dir
        os.makedirs(audit_dir, exist_ok=True)
        
        self.audit_log = []
        self.data_lineage = {}
        self.model_lineage = {}
        self.decision_log = []
        self.version_history = []
        
        self.session_id = self._generate_session_id()
        self._load_audit_log()
        
    def _generate_session_id(self) -> str:
        """Generate unique session ID"""
        timestamp = datetime.now().isoformat()
        return hashlib.sha256(f"{self.project_name}_{timestamp}".encode()).hexdigest()[:12]
    
    def log_data_upload(self, filepath: str, df: pd.DataFrame) -> str:
        """Log initial data upload"""
        
        data_hash = self._compute_data_hash(df)
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'DATA_UPLOAD',
            'filepath': filepath,
            'data_hash': data_hash,
            'shape': df.shape,
            'columns': df.columns.tolist(),
            'dtypes': df.dtypes.astype(str).to_dict(),
            'memory_mb': df.memory_usage(deep=True).sum() / 1024**2
        }
        
        self.audit_log.append(log_entry)
        self.data_lineage['original'] = {
            'hash': data_hash,
            'timestamp': log_entry['timestamp'],
            'shape': df.shape
        }
        
        self._save_audit_log()
        
        return data_hash
    
    def log_data_cleaning(
        self,
        before_df: pd.DataFrame,
        after_df: pd.DataFrame,
        operations: List[str]
    ) -> str:
        """Log data cleaning operations"""
        
        before_hash = self._compute_data_hash(before_df)
        after_hash = self._compute_data_hash(after_df)
        
        # Calculate what changed
        changes = {
            'rows_removed': len(before_df) - len(after_df),
            'columns_removed': len(before_df.columns) - len(after_df.columns),
            'missing_values_before': int(before_df.isnull().sum().sum()),
            'missing_values_after': int(after_df.isnull().sum().sum()),
            'operations_applied': operations
        }
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'DATA_CLEANING',
            'before_hash': before_hash,
            'after_hash': after_hash,
            'before_shape': before_df.shape,
            'after_shape': after_df.shape,
            'changes': changes
        }
        
        self.audit_log.append(log_entry)
        self.data_lineage['cleaned'] = {
            'hash': after_hash,
            'parent_hash': before_hash,
            'timestamp': log_entry['timestamp'],
            'operations': operations
        }
        
        self._save_audit_log()
        
        return after_hash
    
    def log_feature_engineering(
        self,
        before_df: pd.DataFrame,
        after_df: pd.DataFrame,
        features_created: List[str],
        method: str
    ) -> str:
        """Log feature engineering"""
        
        before_hash = self._compute_data_hash(before_df)
        after_hash = self._compute_data_hash(after_df)
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'FEATURE_ENGINEERING',
            'before_hash': before_hash,
            'after_hash': after_hash,
            'method': method,
            'features_created': features_created,
            'new_feature_count': len(features_created)
        }
        
        self.audit_log.append(log_entry)
        self.data_lineage['engineered'] = {
            'hash': after_hash,
            'parent_hash': before_hash,
            'timestamp': log_entry['timestamp'],
            'features_added': features_created
        }
        
        self._save_audit_log()
        
        return after_hash
    
    def log_model_training(
        self,
        model_type: str,
        hyperparameters: Dict,
        training_data_hash: str,
        performance_metrics: Dict,
        feature_names: List[str]
    ) -> str:
        """Log model training"""
        
        model_hash = self._generate_model_hash(model_type, hyperparameters, training_data_hash)
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'MODEL_TRAINING',
            'model_hash': model_hash,
            'model_type': model_type,
            'hyperparameters': hyperparameters,
            'training_data_hash': training_data_hash,
            'performance_metrics': performance_metrics,
            'feature_names': feature_names,
            'feature_count': len(feature_names)
        }
        
        self.audit_log.append(log_entry)
        self.model_lineage[model_hash] = {
            'timestamp': log_entry['timestamp'],
            'model_type': model_type,
            'training_data': training_data_hash,
            'performance': performance_metrics
        }
        
        self.version_history.append({
            'version': len(self.version_history) + 1,
            'model_hash': model_hash,
            'timestamp': log_entry['timestamp'],
            'performance': performance_metrics
        })
        
        self._save_audit_log()
        
        return model_hash
    
    def log_prediction(
        self,
        model_hash: str,
        input_data: Dict,
        prediction: Any,
        confidence: Optional[float] = None,
        explanation: Optional[Dict] = None
    ) -> str:
        """Log individual prediction for audit trail"""
        
        prediction_id = self._generate_prediction_id()
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'PREDICTION',
            'prediction_id': prediction_id,
            'model_hash': model_hash,
            'input_data': input_data,
            'prediction': str(prediction),
            'confidence': confidence,
            'explanation': explanation
        }
        
        self.decision_log.append(log_entry)
        self._save_audit_log()
        
        return prediction_id
    
    def log_bias_check(
        self,
        data_hash: str,
        bias_metrics: Dict,
        fairness_status: str
    ):
        """Log bias and fairness analysis"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'BIAS_CHECK',
            'data_hash': data_hash,
            'bias_metrics': bias_metrics,
            'fairness_status': fairness_status
        }
        
        self.audit_log.append(log_entry)
        self._save_audit_log()
    
    def log_drift_detection(
        self,
        baseline_hash: str,
        current_hash: str,
        drift_metrics: Dict,
        drift_detected: bool
    ):
        """Log data drift detection"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'DRIFT_DETECTION',
            'baseline_hash': baseline_hash,
            'current_hash': current_hash,
            'drift_metrics': drift_metrics,
            'drift_detected': drift_detected
        }
        
        self.audit_log.append(log_entry)
        self._save_audit_log()
    
    def log_user_decision(
        self,
        decision_type: str,
        description: str,
        rationale: Optional[str] = None
    ):
        """Log human decisions in the workflow"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'session_id': self.session_id,
            'action': 'USER_DECISION',
            'decision_type': decision_type,
            'description': description,
            'rationale': rationale
        }
        
        self.audit_log.append(log_entry)
        self._save_audit_log()
    
    def get_data_lineage(self, data_hash: str) -> Dict:
        """Trace complete lineage of a dataset"""
        
        lineage_chain = []
        current_hash = data_hash
        
        # Walk backwards through lineage
        while current_hash:
            found = False
            for stage, info in self.data_lineage.items():
                if info['hash'] == current_hash:
                    lineage_chain.append({
                        'stage': stage,
                        'hash': current_hash,
                        'timestamp': info['timestamp'],
                        'parent': info.get('parent_hash'),
                        'operations': info.get('operations', []),
                        'features_added': info.get('features_added', [])
                    })
                    current_hash = info.get('parent_hash')
                    found = True
                    break
            
            if not found:
                break
        
        return {
            'target_hash': data_hash,
            'lineage_chain': list(reversed(lineage_chain)),
            'total_transformations': len(lineage_chain) - 1
        }
    
    def get_model_lineage(self, model_hash: str) -> Dict:
        """Trace complete lineage of a model"""
        
        if model_hash not in self.model_lineage:
            return {'error': 'Model not found in lineage'}
        
        model_info = self.model_lineage[model_hash]
        
        # Get training data lineage
        training_data_lineage = self.get_data_lineage(model_info['training_data'])
        
        # Get all related audit entries
        related_entries = [
            entry for entry in self.audit_log
            if entry.get('model_hash') == model_hash
        ]
        
        return {
            'model_hash': model_hash,
            'model_type': model_info['model_type'],
            'trained_at': model_info['timestamp'],
            'performance': model_info['performance'],
            'training_data_lineage': training_data_lineage,
            'related_events': related_entries
        }
    
    def trace_prediction(self, prediction_id: str) -> Dict:
        """Trace a specific prediction back to source data and model"""
        
        # Find prediction log
        prediction_entry = None
        for entry in self.decision_log:
            if entry.get('prediction_id') == prediction_id:
                prediction_entry = entry
                break
        
        if not prediction_entry:
            return {'error': 'Prediction not found'}
        
        # Get model lineage
        model_lineage = self.get_model_lineage(prediction_entry['model_hash'])
        
        return {
            'prediction_id': prediction_id,
            'timestamp': prediction_entry['timestamp'],
            'input_data': prediction_entry['input_data'],
            'prediction': prediction_entry['prediction'],
            'confidence': prediction_entry['confidence'],
            'explanation': prediction_entry['explanation'],
            'model_lineage': model_lineage,
            'full_trace': 'Complete trace from raw data to prediction'
        }
    
    def generate_audit_report(self) -> Dict:
        """Generate comprehensive audit report"""
        
        report = {
            'project_name': self.project_name,
            'session_id': self.session_id,
            'report_generated': datetime.now().isoformat(),
            'summary': {
                'total_actions': len(self.audit_log),
                'data_transformations': len([e for e in self.audit_log if 'DATA' in e['action']]),
                'models_trained': len([e for e in self.audit_log if e['action'] == 'MODEL_TRAINING']),
                'predictions_made': len(self.decision_log),
                'bias_checks': len([e for e in self.audit_log if e['action'] == 'BIAS_CHECK']),
                'drift_checks': len([e for e in self.audit_log if e['action'] == 'DRIFT_DETECTION'])
            },
            'timeline': self._create_timeline(),
            'data_lineage': self.data_lineage,
            'model_versions': self.version_history,
            'compliance': self._check_compliance()
        }
        
        return report
    
    def _create_timeline(self) -> List[Dict]:
        """Create chronological timeline of all events"""
        
        all_events = self.audit_log + self.decision_log
        all_events.sort(key=lambda x: x['timestamp'])
        
        timeline = []
        for event in all_events:
            item = {
                'timestamp': event['timestamp'],
                'action': event['action'],
                'description': self._format_event_description(event)
            }
            # Hashes let the UI jump from an event to its lineage trace.
            for key in ('data_hash', 'model_hash'):
                if event.get(key):
                    item[key] = event[key]
            timeline.append(item)
        
        return timeline
    
    def _format_event_description(self, event: Dict) -> str:
        """Format event into human-readable description"""
        
        action = event['action']
        
        if action == 'DATA_UPLOAD':
            return f"Uploaded dataset: {event['shape'][0]:,} rows, {event['shape'][1]} columns"
        
        elif action == 'DATA_CLEANING':
            changes = event['changes']
            return f"Cleaned data: removed {changes['rows_removed']} rows, {changes['columns_removed']} columns"
        
        elif action == 'FEATURE_ENGINEERING':
            return f"Created {event['new_feature_count']} new features using {event['method']}"
        
        elif action == 'MODEL_TRAINING':
            perf = event['performance_metrics']
            metric_str = ', '.join([f"{k}: {v:.3f}" for k, v in perf.items()])
            return f"Trained {event['model_type']} model ({metric_str})"
        
        elif action == 'PREDICTION':
            return f"Made prediction (confidence: {event.get('confidence', 'N/A')})"
        
        elif action == 'BIAS_CHECK':
            return f"Bias check: {event['fairness_status']}"
        
        elif action == 'DRIFT_DETECTION':
            return f"Drift detection: {'DRIFT DETECTED' if event['drift_detected'] else 'No drift'}"
        
        elif action == 'USER_DECISION':
            return f"User decision: {event['description']}"
        
        return action
    
    def _check_compliance(self) -> Dict:
        """Check compliance with best practices"""
        
        compliance = {
            'data_cleaning_performed': any(e['action'] == 'DATA_CLEANING' for e in self.audit_log),
            'bias_checked': any(e['action'] == 'BIAS_CHECK' for e in self.audit_log),
            'drift_monitored': any(e['action'] == 'DRIFT_DETECTION' for e in self.audit_log),
            'models_documented': len(self.model_lineage) > 0,
            'predictions_logged': len(self.decision_log) > 0,
            'full_lineage_available': len(self.data_lineage) > 0
        }
        
        compliance['compliance_score'] = sum(compliance.values()) / len(compliance)
        # Share of audit-trail checks satisfied. This is NOT a regulatory compliance
        # verdict (docs/CLAUDE.md rule 2: never claim compliance).
        compliance['status'] = 'CHECKS_COMPLETE' if compliance['compliance_score'] >= 0.8 else 'INCOMPLETE'
        
        return compliance
    
    def _compute_data_hash(self, df: pd.DataFrame) -> str:
        """Compute hash of dataframe for versioning"""
        # Use first 1000 rows for speed
        sample = df.head(1000)
        data_str = pd.util.hash_pandas_object(sample).sum()
        return hashlib.sha256(str(data_str).encode()).hexdigest()[:16]
    
    def _generate_model_hash(self, model_type: str, hyperparams: Dict, data_hash: str) -> str:
        """Generate unique hash for model"""
        combined = f"{model_type}_{json.dumps(hyperparams, sort_keys=True)}_{data_hash}"
        return hashlib.sha256(combined.encode()).hexdigest()[:16]
    
    def _generate_prediction_id(self) -> str:
        """Generate unique prediction ID"""
        timestamp = datetime.now().isoformat()
        return hashlib.sha256(f"{self.session_id}_{timestamp}".encode()).hexdigest()[:12]
    
    def _load_audit_log(self):
        """Load audit log from disk if it exists"""
        filepath = os.path.join(self.audit_dir, f"{_safe_filename_component(self.project_name)}_audit.json")
        if not os.path.exists(filepath):
            return

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.audit_log = data.get('audit_log', [])
                self.data_lineage = data.get('data_lineage', {})
                self.model_lineage = data.get('model_lineage', {})
                self.decision_log = data.get('decision_log', [])
                self.version_history = data.get('version_history', [])
                # Keep current session_id or load project session ID? 
                # Let's keep the one from disk to maintain session continuity
                self.session_id = data.get('session_id', self.session_id)
                logger.warning(f"✓ Loaded persistent audit trail for {self.project_name}")
        except Exception as e:
            logger.warning(f"⚠️ Error loading audit log: {e}")
    def _save_audit_log(self):
        """Save audit log to disk"""
        filepath = os.path.join(self.audit_dir, f"{_safe_filename_component(self.project_name)}_audit.json")
        
        full_log = {
            'project_name': self.project_name,
            'session_id': self.session_id,
            'audit_log': self.audit_log,
            'data_lineage': self.data_lineage,
            'model_lineage': self.model_lineage,
            'decision_log': self.decision_log,
            'version_history': self.version_history
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(full_log, f, indent=2)
    
    def export_report(self, format: str = 'html') -> str:
        """Export audit report in different formats"""
        
        report = self.generate_audit_report()
        
        if format == 'html':
            return self._generate_html_report(report)
        elif format == 'json':
            return json.dumps(report, indent=2)
        elif format == 'markdown':
            return self._generate_markdown_report(report)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def _generate_html_report(self, report: Dict) -> str:
        """Generate HTML audit report"""
        # Every interpolated value is escaped (M0-07): project names, file
        # paths and event descriptions are user-controlled and previously
        # produced stored XSS in the downloaded report.
        def e(v):
            return _html.escape(str(v), quote=True)
        compliance_bg = '#d4edda' if report['compliance']['status'] in ('CHECKS_COMPLETE', 'COMPLIANT') else '#f8d7da'

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>TrustAI Audit Report - {e(report['project_name'])}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2c3e50; }}
                h2 {{ color: #34495e; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
                .summary {{ background: #ecf0f1; padding: 20px; border-radius: 5px; }}
                .timeline {{ margin-top: 20px; }}
                .event {{ padding: 10px; border-left: 3px solid #3498db; margin-bottom: 10px; }}
                .compliance {{ background: {compliance_bg}; 
                              padding: 15px; border-radius: 5px; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #3498db; color: white; }}
            </style>
        </head>
        <body>
            <h1>TrustAI Audit Report</h1>
            <p><strong>Project:</strong> {e(report['project_name'])}</p>
            <p><strong>Session ID:</strong> {e(report['session_id'])}</p>
            <p><strong>Generated:</strong> {e(report['report_generated'])}</p>
            
            <h2>Summary</h2>
            <div class="summary">
                <p><strong>Total Actions:</strong> {report['summary']['total_actions']}</p>
                <p><strong>Data Transformations:</strong> {report['summary']['data_transformations']}</p>
                <p><strong>Models Trained:</strong> {report['summary']['models_trained']}</p>
                <p><strong>Predictions Made:</strong> {report['summary']['predictions_made']}</p>
                <p><strong>Bias Checks:</strong> {report['summary']['bias_checks']}</p>
                <p><strong>Drift Checks:</strong> {report['summary']['drift_checks']}</p>
            </div>
            
            <h2>Compliance Status</h2>
            <div class="compliance">
                <p><strong>Status:</strong> {e(report['compliance']['status'])}</p>
                <p><strong>Score:</strong> {report['compliance']['compliance_score']:.0%}</p>
                <ul>
                    {''.join([f"<li>{'✅' if v else '❌'} {e(k.replace('_', ' ').title())}</li>" 
                              for k, v in report['compliance'].items() 
                              if k not in ['compliance_score', 'status']])}
                </ul>
            </div>
            
            <h2>Timeline</h2>
            <div class="timeline">
                {''.join([f"<div class='event'><strong>{e(event['timestamp'])}</strong>: {e(event['description'])}</div>" 
                          for event in report['timeline'][-20:]])}
            </div>
            
            <h2>Model Versions</h2>
            <table>
                <tr>
                    <th>Version</th>
                    <th>Model Hash</th>
                    <th>Timestamp</th>
                    <th>Performance</th>
                </tr>
                {''.join([f"<tr><td>{e(v['version'])}</td><td>{e(v['model_hash'])}</td><td>{e(v['timestamp'])}</td><td>{e(v['performance'])}</td></tr>" 
                          for v in report['model_versions']])}
            </table>
        </body>
        </html>
        """
        
        # Save HTML report
        output_path = os.path.join(self.audit_dir, f"{_safe_filename_component(self.project_name)}_report.html")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return output_path
    
    def _generate_markdown_report(self, report: Dict) -> str:
        """Generate Markdown audit report"""
        
        md = f"""# TrustAI Audit Report

**Project:** {report['project_name']}  
**Session ID:** {report['session_id']}  
**Generated:** {report['report_generated']}

---

## Summary

- **Total Actions:** {report['summary']['total_actions']}
- **Data Transformations:** {report['summary']['data_transformations']}
- **Models Trained:** {report['summary']['models_trained']}
- **Predictions Made:** {report['summary']['predictions_made']}
- **Bias Checks:** {report['summary']['bias_checks']}
- **Drift Checks:** {report['summary']['drift_checks']}

---

## Compliance Status

**Status:** {report['compliance']['status']}  
**Score:** {report['compliance']['compliance_score']:.0%}

"""
        
        for key, value in report['compliance'].items():
            if key not in ['compliance_score', 'status']:
                md += f"- {'✅' if value else '❌'} {key.replace('_', ' ').title()}\n"
        
        md += "\n---\n\n## Timeline\n\n"
        
        for event in report['timeline'][-20:]:
            md += f"**{event['timestamp']}**: {event['description']}\n\n"
        
        md += "\n---\n\n## Model Versions\n\n"
        md += "| Version | Model Hash | Timestamp | Performance |\n"
        md += "|---------|------------|-----------|-------------|\n"
        
        for v in report['model_versions']:
            md += f"| {v['version']} | {v['model_hash']} | {v['timestamp']} | {v['performance']} |\n"
        
        # Save markdown report
        output_path = os.path.join(self.audit_dir, f"{_safe_filename_component(self.project_name)}_report.md")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(md)
        
        return output_path