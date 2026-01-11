"""
Trust Score Visualizations
Create comprehensive visualizations for trust monitoring
"""

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from datetime import datetime


class TrustVisualizer:
    """
    Create interactive visualizations for trust scores and monitoring
    """
    
    @staticmethod
    def create_trust_gauge(trust_score: float, grade: str = None) -> go.Figure:
        """
        Create gauge chart for trust score
        
        Args:
            trust_score: Overall trust score (0-100)
            grade: Trust grade (Excellent/Good/Fair/Poor)
        
        Returns:
            Plotly figure
        """
        # Determine color based on score
        if trust_score >= 80:
            color = "green"
            grade = grade or "Excellent"
        elif trust_score >= 60:
            color = "lightgreen"
            grade = grade or "Good"
        elif trust_score >= 40:
            color = "orange"
            grade = grade or "Fair"
        else:
            color = "red"
            grade = grade or "Poor"
        
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=trust_score,
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': f"Trust Score<br><span style='font-size:0.8em'>{grade}</span>"},
            delta={'reference': 70, 'increasing': {'color': "green"}},
            gauge={
                'axis': {'range': [None, 100]},
                'bar': {'color': color},
                'steps': [
                    {'range': [0, 40], 'color': "rgba(255, 0, 0, 0.2)"},
                    {'range': [40, 60], 'color': "rgba(255, 165, 0, 0.2)"},
                    {'range': [60, 80], 'color': "rgba(144, 238, 144, 0.2)"},
                    {'range': [80, 100], 'color': "rgba(0, 128, 0, 0.2)"}
                ],
                'threshold': {
                    'line': {'color': "black", 'width': 4},
                    'thickness': 0.75,
                    'value': 90
                }
            }
        ))
        
        fig.update_layout(
            height=400,
            margin=dict(l=20, r=20, t=60, b=20)
        )
        
        return fig
    
    @staticmethod
    def create_breakdown_chart(breakdown: Dict) -> go.Figure:
        """
        Create breakdown chart showing contribution of each dimension
        
        Args:
            breakdown: Dictionary with dimension scores and contributions
        
        Returns:
            Plotly figure
        """
        dimensions = []
        scores = []
        contributions = []
        
        for dim, data in breakdown.items():
            dimensions.append(dim.replace('_', ' ').title())
            scores.append(data['score'])
            contributions.append(data['contribution'])
        
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('Dimension Scores', 'Contribution to Overall Score'),
            specs=[[{'type': 'bar'}, {'type': 'bar'}]]
        )
        
        # Dimension scores
        fig.add_trace(
            go.Bar(
                x=dimensions,
                y=scores,
                marker_color=['green' if s >= 70 else 'orange' if s >= 50 else 'red' for s in scores],
                text=scores,
                textposition='auto',
                name='Score'
            ),
            row=1, col=1
        )
        
        # Contributions
        fig.add_trace(
            go.Bar(
                x=dimensions,
                y=contributions,
                marker_color='lightblue',
                text=[f"{c:.1f}" for c in contributions],
                textposition='auto',
                name='Contribution'
            ),
            row=1, col=2
        )
        
        fig.update_yaxes(title_text="Score (0-100)", row=1, col=1)
        fig.update_yaxes(title_text="Contribution", row=1, col=2)
        
        fig.update_layout(
            height=500,
            showlegend=False,
            title_text="Trust Score Breakdown"
        )
        
        return fig
    
    @staticmethod
    def create_trend_chart(history: List[Dict]) -> go.Figure:
        """
        Create trend chart showing trust score over time
        
        Args:
            history: List of historical trust scores with timestamps
        
        Returns:
            Plotly figure
        """
        if not history:
            # Empty chart
            fig = go.Figure()
            fig.add_annotation(
                text="No historical data available",
                xref="paper", yref="paper",
                x=0.5, y=0.5, showarrow=False,
                font=dict(size=20, color="gray")
            )
            fig.update_layout(height=400)
            return fig
        
        # Extract data
        timestamps = [h['timestamp'] for h in history]
        overall_scores = [h['overall_score'] for h in history]
        
        # Convert timestamps to datetime
        dates = [pd.to_datetime(ts) for ts in timestamps]
        
        fig = go.Figure()
        
        # Overall score line
        fig.add_trace(go.Scatter(
            x=dates,
            y=overall_scores,
            mode='lines+markers',
            name='Trust Score',
            line=dict(color='blue', width=3),
            marker=dict(size=8)
        ))
        
        # Add threshold lines
        fig.add_hline(y=80, line_dash="dash", line_color="green", 
                     annotation_text="Excellent")
        fig.add_hline(y=60, line_dash="dash", line_color="orange", 
                     annotation_text="Good")
        fig.add_hline(y=40, line_dash="dash", line_color="red", 
                     annotation_text="Fair")
        
        fig.update_layout(
            title="Trust Score Trend",
            xaxis_title="Time",
            yaxis_title="Trust Score",
            yaxis_range=[0, 100],
            height=500,
            hovermode='x unified'
        )
        
        return fig
    
    @staticmethod
    def create_radar_chart(breakdown: Dict) -> go.Figure:
        """
        Create radar/spider chart for trust dimensions
        
        Args:
            breakdown: Dictionary with dimension scores
        
        Returns:
            Plotly figure
        """
        categories = []
        values = []
        
        for dim, data in breakdown.items():
            categories.append(dim.replace('_', ' ').title())
            values.append(data['score'])
        
        # Close the radar chart
        categories.append(categories[0])
        values.append(values[0])
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=categories,
            fill='toself',
            name='Trust Dimensions',
            line_color='blue'
        ))
        
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )
            ),
            showlegend=False,
            title="Trust Dimensions Radar",
            height=500
        )
        
        return fig
    
    @staticmethod
    def create_comparison_chart(
        dimension_history: Dict[str, List[Dict]]
    ) -> go.Figure:
        """
        Create multi-line chart comparing all dimensions over time
        
        Args:
            dimension_history: Dictionary with dimension names and their historical scores
        
        Returns:
            Plotly figure
        """
        fig = go.Figure()
        
        colors = {
            'data_quality': 'blue',
            'model_performance': 'green',
            'explainability': 'orange',
            'fairness': 'purple',
            'user_confidence': 'red'
        }
        
        for dimension, history in dimension_history.items():
            if not history:
                continue
            
            dates = [pd.to_datetime(h['timestamp']) for h in history]
            scores = [h['score'] for h in history]
            
            fig.add_trace(go.Scatter(
                x=dates,
                y=scores,
                mode='lines+markers',
                name=dimension.replace('_', ' ').title(),
                line=dict(color=colors.get(dimension, 'gray'), width=2),
                marker=dict(size=6)
            ))
        
        fig.update_layout(
            title="Trust Dimensions Over Time",
            xaxis_title="Time",
            yaxis_title="Score",
            yaxis_range=[0, 100],
            height=500,
            hovermode='x unified'
        )
        
        return fig
    
    @staticmethod
    def create_alert_timeline(alerts: List[Dict]) -> go.Figure:
        """
        Create timeline visualization for trust alerts
        
        Args:
            alerts: List of trust alerts with timestamps and severity
        
        Returns:
            Plotly figure
        """
        if not alerts:
            fig = go.Figure()
            fig.add_annotation(
                text="No alerts",
                xref="paper", yref="paper",
                x=0.5, y=0.5, showarrow=False,
                font=dict(size=20, color="green")
            )
            fig.update_layout(height=300)
            return fig
        
        dates = [pd.to_datetime(a['timestamp']) for a in alerts]
        messages = [a['message'] for a in alerts]
        severities = [a['severity'] for a in alerts]
        
        # Map severity to color
        color_map = {'high': 'red', 'medium': 'orange', 'low': 'yellow'}
        colors = [color_map.get(s, 'gray') for s in severities]
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=dates,
            y=[1] * len(dates),  # All on same line
            mode='markers+text',
            marker=dict(
                size=20,
                color=colors,
                line=dict(width=2, color='black')
            ),
            text=[f"{s[0].upper()}" for s in severities],  # H/M/L
            textposition="middle center",
            hovertext=messages,
            hoverinfo='text'
        ))
        
        fig.update_layout(
            title="Trust Alerts Timeline",
            xaxis_title="Time",
            yaxis=dict(visible=False),
            height=300,
            showlegend=False
        )
        
        return fig
    
    @staticmethod
    def create_health_matrix(health_metrics: Dict) -> go.Figure:
        """
        Create heatmap for data health metrics
        
        Args:
            health_metrics: Dictionary of health metric scores
        
        Returns:
            Plotly figure
        """
        metrics = list(health_metrics.keys())
        scores = list(health_metrics.values())
        
        # Reshape for heatmap
        matrix = np.array(scores).reshape(1, -1)
        
        fig = go.Figure(data=go.Heatmap(
            z=matrix,
            x=metrics,
            y=['Health'],
            colorscale=[
                [0, 'red'],
                [0.4, 'orange'],
                [0.6, 'yellow'],
                [0.8, 'lightgreen'],
                [1, 'green']
            ],
            text=matrix,
            texttemplate='%{text:.1f}',
            textfont={"size": 14},
            colorbar=dict(title="Score")
        ))
        
        fig.update_layout(
            title="Data Health Metrics",
            height=200,
            margin=dict(l=100, r=20, t=60, b=20)
        )
        
        return fig
    
    @staticmethod
    def create_comprehensive_dashboard(
        trust_score: float,
        breakdown: Dict,
        history: List[Dict],
        alerts: List[Dict]
    ) -> go.Figure:
        """
        Create comprehensive dashboard with all visualizations
        
        Args:
            trust_score: Overall trust score
            breakdown: Dimension breakdown
            history: Historical trust scores
            alerts: List of alerts
        
        Returns:
            Plotly figure with subplots
        """
        from plotly.subplots import make_subplots
        
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=(
                'Overall Trust Score',
                'Dimension Breakdown',
                'Trust Score Trend',
                'Trust Radar'
            ),
            specs=[
                [{'type': 'indicator'}, {'type': 'bar'}],
                [{'type': 'scatter'}, {'type': 'scatterpolar'}]
            ]
        )
        
        # 1. Gauge
        color = "green" if trust_score >= 80 else "lightgreen" if trust_score >= 60 else "orange" if trust_score >= 40 else "red"
        
        fig.add_trace(go.Indicator(
            mode="gauge+number",
            value=trust_score,
            gauge={
                'axis': {'range': [None, 100]},
                'bar': {'color': color},
                'steps': [
                    {'range': [0, 40], 'color': "rgba(255, 0, 0, 0.2)"},
                    {'range': [40, 60], 'color': "rgba(255, 165, 0, 0.2)"},
                    {'range': [60, 80], 'color': "rgba(144, 238, 144, 0.2)"},
                    {'range': [80, 100], 'color': "rgba(0, 128, 0, 0.2)"}
                ]
            }
        ), row=1, col=1)
        
        # 2. Breakdown
        dimensions = [d.replace('_', ' ').title() for d in breakdown.keys()]
        scores = [data['score'] for data in breakdown.values()]
        
        fig.add_trace(go.Bar(
            x=dimensions,
            y=scores,
            marker_color=['green' if s >= 70 else 'orange' if s >= 50 else 'red' for s in scores]
        ), row=1, col=2)
        
        # 3. Trend
        if history:
            dates = [pd.to_datetime(h['timestamp']) for h in history]
            overall_scores = [h['overall_score'] for h in history]
            
            fig.add_trace(go.Scatter(
                x=dates,
                y=overall_scores,
                mode='lines+markers',
                line=dict(color='blue', width=2)
            ), row=2, col=1)
        
        # 4. Radar
        categories = [d.replace('_', ' ').title() for d in breakdown.keys()]
        values = [data['score'] for data in breakdown.values()]
        categories.append(categories[0])
        values.append(values[0])
        
        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=categories,
            fill='toself',
            line_color='blue'
        ), row=2, col=2)
        
        fig.update_layout(
            height=800,
            showlegend=False,
            title_text="Trust Monitoring Dashboard"
        )
        
        return fig
