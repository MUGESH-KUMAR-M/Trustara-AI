"""
Generate comprehensive reports
"""

import html as _html

import pandas as pd
from datetime import datetime
from typing import Dict


class ReportGenerator:
    """
    Generate various types of reports
    """
    
    def generate_data_quality_report(
        self,
        health_report: Dict,
        output_format: str = 'html'
    ) -> str:
        """
        Generate data quality report
        """
        if output_format == 'html':
            return self._generate_html_quality_report(health_report)
        elif output_format == 'markdown':
            return self._generate_markdown_quality_report(health_report)
        else:
            raise ValueError(f"Unsupported format: {output_format}")
    
    def _generate_html_quality_report(self, health_report: Dict) -> str:
        """Generate HTML quality report"""
        # Values are escaped as defence in depth (M0-07).
        e = lambda v: _html.escape(str(v), quote=True)

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Data Quality Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2c3e50; }}
                .score {{ font-size: 3em; font-weight: bold; }}
                .metric {{ padding: 15px; margin: 10px 0; border-left: 4px solid #3498db; }}
            </style>
        </head>
        <body>
            <h1>Data Quality Report</h1>
            <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            
            <div class="score">
                Health Score: {e(health_report['overall_score'])}/100
            </div>
            
            <h2>Summary</h2>
            <div class="metric">
                <strong>Total Rows:</strong> {e(format(health_report['schema']['total_rows'], ','))}
            </div>
            <div class="metric">
                <strong>Total Columns:</strong> {e(health_report['schema']['total_columns'])}
            </div>
            <div class="metric">
                <strong>Missing Values:</strong> {e(health_report['missing_values']['total_missing'])}
            </div>
        </body>
        </html>
        """
        
        return html
    
    def _generate_markdown_quality_report(self, health_report: Dict) -> str:
        """Generate Markdown quality report"""
        
        md = f"""# Data Quality Report

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Health Score: {health_report['overall_score']}/100

## Summary

- **Total Rows:** {health_report['schema']['total_rows']:,}
- **Total Columns:** {health_report['schema']['total_columns']}
- **Missing Values:** {health_report['missing_values']['total_missing']}
- **Duplicates:** {health_report['duplicates']['count']}

---
"""
        
        return md