"""
Dynamic Visualization API Endpoints
Generate images and charts from backend analysis instead of static notebook images
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import Response
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.io as pio
import pandas as pd
import numpy as np
import io
import base64
from typing import Optional
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.visualization.trust_visualizer import TrustVisualizer
from api.services.data_service import DataService
from api.services.model_service import ModelService
from api.dependencies import get_current_active_user

router = APIRouter()
data_service = DataService()

# Configure plotly for image generation
try:
    if pio.kaleido and pio.kaleido.scope:
        pio.kaleido.scope.mathjax = None
except AttributeError:
    # Kaleido not available, continue without static image generation
    pass


@router.get("/architecture-diagram")
async def get_architecture_diagram(format: str = "png", current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic Trustara architecture diagram
    """
    try:
        # Create architecture visualization
        fig = create_architecture_diagram()

        if format == "png":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return {"html": fig.to_html()}

    except Exception as e:
        raise HTTPException(500, f"Error generating architecture diagram: {str(e)}")


@router.get("/trust-breakdown/{file_id}")
async def get_trust_breakdown(file_id: str, format: str = "png", current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic trust score breakdown from data analysis
    """
    try:
        # Get data and analyze trust metrics
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        if df is None:
            raise HTTPException(404, "Dataset not found")

        # Calculate trust breakdown from data quality
        breakdown = calculate_trust_breakdown_from_data(df)

        # Generate visualization
        fig = TrustVisualizer.create_breakdown_chart(breakdown)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=800, height=500)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=800, height=500)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating trust breakdown: {str(e)}")


@router.get("/feature-importance/{file_id}")
async def get_feature_importance(file_id: str, target_column: str = None, format: str = "png",
                                current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic feature importance chart from data analysis
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        if df is None:
            raise HTTPException(404, "Dataset not found")

        # Calculate feature importance
        importance_data = calculate_feature_importance(df, target_column)

        # Create visualization
        fig = create_feature_importance_chart(importance_data)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating feature importance: {str(e)}")


@router.get("/ml-pipeline/{file_id}")
async def get_ml_pipeline(file_id: str, format: str = "png", current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic ML pipeline visualization based on data characteristics
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        if df is None:
            raise HTTPException(404, "Dataset not found")

        # Analyze data characteristics to determine pipeline
        pipeline_config = analyze_ml_pipeline_config(df)

        # Create pipeline visualization
        fig = create_ml_pipeline_diagram(pipeline_config)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=1000, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=1000, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating ML pipeline: {str(e)}")


@router.get("/temporal-shap/{model_id}")
async def get_temporal_shap(model_id: str, format: str = "png", epochs: int = 10,
                           current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic temporal SHAP evolution visualization
    """
    try:
        # Get temporal SHAP data from model tracking
        shap_evolution = get_temporal_shap_data(model_id, epochs)

        if not shap_evolution:
            # Generate simulated temporal SHAP data for demonstration
            shap_evolution = generate_simulated_shap_evolution(epochs)

        # Create temporal SHAP visualization
        fig = create_temporal_shap_chart(shap_evolution)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=1000, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=1000, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating temporal SHAP: {str(e)}")


@router.get("/fairness-analysis/{file_id}")
async def get_fairness_analysis(file_id: str, target_column: str, sensitive_attribute: str,
                               format: str = "png", current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic fairness analysis visualization
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        if df is None:
            raise HTTPException(404, "Dataset not found")

        # Analyze fairness metrics
        fairness_metrics = analyze_fairness_metrics(df, target_column, sensitive_attribute)

        # Create fairness visualization
        fig = create_fairness_chart(fairness_metrics)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=800, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating fairness analysis: {str(e)}")


@router.get("/trust-radar/{project_id}")
async def get_trust_radar(project_id: str, format: str = "png", current_user: dict = Depends(get_current_active_user)):
    """
    Generate dynamic trust radar chart from project metrics
    """
    try:
        # Get trust metrics for project
        trust_metrics = get_project_trust_metrics(project_id, current_user['id'])

        # Create radar visualization
        fig = TrustVisualizer.create_radar_chart(trust_metrics)

        if format == "png":
            img_bytes = fig.to_image(format="png", width=600, height=600)
            return Response(content=img_bytes, media_type="image/png")
        elif format == "base64":
            img_bytes = fig.to_image(format="png", width=600, height=600)
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            return {"image": f"data:image/png;base64,{img_base64}"}
        else:
            return fig.to_dict()

    except Exception as e:
        raise HTTPException(500, f"Error generating trust radar: {str(e)}")


# Helper functions for data analysis and visualization generation

def create_architecture_diagram():
    """Create Trustara architecture diagram"""
    fig = go.Figure()

    # Define components and their positions
    components = {
        'Data Layer': {'x': 0.2, 'y': 0.8, 'color': '#3498db'},
        'Processing': {'x': 0.2, 'y': 0.6, 'color': '#e74c3c'},
        'ML Models': {'x': 0.2, 'y': 0.4, 'color': '#f39c12'},
        'Trust Engine': {'x': 0.5, 'y': 0.6, 'color': '#2ecc71'},
        'Explainability': {'x': 0.8, 'y': 0.8, 'color': '#9b59b6'},
        'Fairness': {'x': 0.8, 'y': 0.6, 'color': '#1abc9c'},
        'Monitoring': {'x': 0.8, 'y': 0.4, 'color': '#34495e'},
        'Frontend': {'x': 0.5, 'y': 0.2, 'color': '#e67e22'}
    }

    # Add components as scatter points with labels
    for name, props in components.items():
        fig.add_trace(go.Scatter(
            x=[props['x']],
            y=[props['y']],
            mode='markers+text',
            marker=dict(size=60, color=props['color']),
            text=[name],
            textposition="middle center",
            textfont=dict(color='white', size=12),
            showlegend=False,
            name=name
        ))

    # Add connections
    connections = [
        ('Data Layer', 'Processing'), ('Processing', 'ML Models'),
        ('ML Models', 'Trust Engine'), ('Trust Engine', 'Explainability'),
        ('Trust Engine', 'Fairness'), ('Trust Engine', 'Monitoring'),
        ('Trust Engine', 'Frontend')
    ]

    for start, end in connections:
        start_pos = components[start]
        end_pos = components[end]

        fig.add_trace(go.Scatter(
            x=[start_pos['x'], end_pos['x'], None],
            y=[start_pos['y'], end_pos['y'], None],
            mode='lines',
            line=dict(color='gray', width=2),
            showlegend=False
        ))

    fig.update_layout(
        title="Trustara AI Platform Architecture",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        height=600,
        width=800,
        plot_bgcolor='white'
    )

    return fig


def calculate_trust_breakdown_from_data(df):
    """Calculate trust metrics from data analysis"""
    breakdown = {}

    # Data quality score
    missing_pct = (df.isnull().sum().sum() / (len(df) * len(df.columns))) * 100
    duplicate_pct = (df.duplicated().sum() / len(df)) * 100
    data_quality = max(0, 100 - missing_pct - duplicate_pct)

    breakdown['data_quality'] = {
        'score': round(data_quality, 1),
        'contribution': 0.3
    }

    # Model performance (simulated based on data characteristics)
    numeric_cols = df.select_dtypes(include=[np.number]).shape[1]
    categorical_cols = df.select_dtypes(include=['object']).shape[1]
    model_performance = min(100, 60 + (numeric_cols * 5) + (categorical_cols * 3))

    breakdown['model_performance'] = {
        'score': round(model_performance, 1),
        'contribution': 0.25
    }

    # Explainability (higher for simpler datasets)
    feature_count = df.shape[1]
    explainability = max(50, 100 - (feature_count * 2))

    breakdown['explainability'] = {
        'score': round(explainability, 1),
        'contribution': 0.2
    }

    # Fairness (check for class balance if categorical target exists)
    fairness = 75  # Default
    categorical_cols = df.select_dtypes(include=['object']).columns
    is_regression = True
    if len(categorical_cols) > 0:
        is_regression = False
        target_col = categorical_cols[-1]  # Assume last categorical is target
        if df[target_col].nunique() <= 10:
            value_counts = df[target_col].value_counts()
            balance_ratio = value_counts.min() / value_counts.max()
            fairness = 50 + (balance_ratio * 50)
            
    if not is_regression:
        breakdown['fairness'] = {
            'score': round(fairness, 1),
            'contribution': 0.15
        }
    else:
        # If regression, redistribute fairness contribution (0.15) to other metrics
        # Data Quality (0.3 -> 0.35), Model Performance (0.25 -> 0.3), Explainability (0.2 -> 0.25), User Confidence (0.1 -> 0.1)
        breakdown['data_quality']['contribution'] = 0.35
        breakdown['model_performance']['contribution'] = 0.3
        breakdown['explainability']['contribution'] = 0.25

    # User confidence (based on data completeness)
    user_confidence = max(50, 100 - (missing_pct * 2))

    breakdown['user_confidence'] = {
        'score': round(user_confidence, 1),
        'contribution': 0.1
    }

    return breakdown


def calculate_feature_importance(df, target_column=None):
    """Calculate feature importance using correlation analysis"""
    if target_column is None or target_column not in df.columns:
        # Use variance as importance if no target specified
        numeric_df = df.select_dtypes(include=[np.number])
        importance = numeric_df.var().sort_values(ascending=False).head(12)
        return {
            'features': importance.index.tolist(),
            'importance': (importance / importance.max()).tolist(),
            'method': 'variance'
        }

    # Use correlation with target
    numeric_df = df.select_dtypes(include=[np.number])
    if target_column in numeric_df.columns:
        correlations = numeric_df.corr()[target_column].abs().sort_values(ascending=False)[1:13]  # Exclude self
        return {
            'features': correlations.index.tolist(),
            'importance': correlations.tolist(),
            'method': 'correlation'
        }

    # Fallback to variance
    importance = numeric_df.var().sort_values(ascending=False).head(12)
    return {
        'features': importance.index.tolist(),
        'importance': (importance / importance.max()).tolist(),
        'method': 'variance'
    }


def create_feature_importance_chart(importance_data):
    """Create feature importance visualization"""
    features = importance_data['features']
    importance = importance_data['importance']
    method = importance_data['method']

    fig = go.Figure()

    fig.add_trace(go.Bar(
        y=features[::-1],  # Reverse for horizontal bars
        x=importance[::-1],
        orientation='h',
        marker_color=px.colors.qualitative.Set3[:len(features)]
    ))

    fig.update_layout(
        title=f"Feature Importance ({method.title()})",
        xaxis_title="Importance Score",
        yaxis_title="Features",
        height=600,
        margin=dict(l=120)
    )

    return fig


def analyze_ml_pipeline_config(df):
    """Analyze data to determine optimal ML pipeline"""
    config = {
        'data_shape': df.shape,
        'missing_values': df.isnull().sum().sum(),
        'numeric_features': df.select_dtypes(include=[np.number]).shape[1],
        'categorical_features': df.select_dtypes(include=['object']).shape[1],
        'recommended_preprocessing': [],
        'recommended_models': []
    }

    # Determine preprocessing steps
    if config['missing_values'] > 0:
        config['recommended_preprocessing'].append('Imputation')
    if config['categorical_features'] > 0:
        config['recommended_preprocessing'].append('Encoding')
    if config['numeric_features'] > 0:
        config['recommended_preprocessing'].append('Scaling')

    # Determine model recommendations
    if config['data_shape'][0] < 1000:
        config['recommended_models'] = ['Random Forest', 'SVM', 'Logistic Regression']
    elif config['data_shape'][1] > 50:
        config['recommended_models'] = ['Feature Selection', 'Random Forest', 'Gradient Boosting']
    else:
        config['recommended_models'] = ['Random Forest', 'Gradient Boosting', 'Neural Network']

    return config


def create_ml_pipeline_diagram(config):
    """Create ML pipeline flowchart"""
    fig = go.Figure()

    # Define pipeline stages
    stages = ['Raw Data'] + config['recommended_preprocessing'] + ['Model Training'] + config['recommended_models'][:1] + ['Validation', 'Deployment']

    # Position stages
    y_pos = 0.5
    x_positions = np.linspace(0.1, 0.9, len(stages))

    # Add stages
    for i, (stage, x_pos) in enumerate(zip(stages, x_positions)):
        color = '#3498db' if 'Data' in stage else '#e74c3c' if stage in config['recommended_preprocessing'] else '#f39c12' if 'Model' in stage or stage in config['recommended_models'] else '#2ecc71'

        fig.add_trace(go.Scatter(
            x=[x_pos],
            y=[y_pos],
            mode='markers+text',
            marker=dict(size=50, color=color),
            text=[stage],
            textposition="middle center",
            textfont=dict(color='white', size=10),
            showlegend=False
        ))

        # Add arrows
        if i < len(stages) - 1:
            fig.add_annotation(
                x=x_positions[i+1], y=y_pos,
                ax=x_pos, ay=y_pos,
                xref='x', yref='y',
                axref='x', ayref='y',
                arrowhead=2, arrowsize=1, arrowwidth=2,
                arrowcolor='gray'
            )

    # Add data info
    fig.add_annotation(
        text=f"Dataset: {config['data_shape'][0]} rows × {config['data_shape'][1]} columns<br>" +
             f"Missing: {config['missing_values']} values<br>" +
             f"Features: {config['numeric_features']} numeric, {config['categorical_features']} categorical",
        xref="paper", yref="paper",
        x=0.02, y=0.98,
        showarrow=False,
        font=dict(size=12),
        bgcolor="rgba(255,255,255,0.8)",
        bordercolor="gray",
        borderwidth=1
    )

    fig.update_layout(
        title="Recommended ML Pipeline",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        height=400,
        plot_bgcolor='white'
    )

    return fig


def get_temporal_shap_data(model_id, epochs):
    """Get temporal SHAP data from database"""
    # This would query the database for temporal SHAP tracking
    # For now, return None to trigger simulation
    return None


def generate_simulated_shap_evolution(epochs):
    """Generate simulated temporal SHAP evolution for demonstration"""
    features = ['age', 'workclass', 'education', 'marital_status', 'occupation', 'relationship',
               'race', 'sex', 'capital_gain', 'capital_loss', 'hours_per_week', 'native_country']

    evolution = []
    for epoch in range(1, epochs + 1):
        # Simulate feature importance evolution
        base_importance = np.random.dirichlet(np.ones(len(features)) * 5)
        # Add some temporal drift
        drift = np.sin(np.arange(len(features)) * epoch * 0.1) * 0.1
        importance = np.abs(base_importance + drift)
        importance = importance / importance.sum()

        evolution.append({
            'epoch': epoch,
            'features': features,
            'importance': importance.tolist()
        })

    return evolution


def create_temporal_shap_chart(shap_evolution):
    """Create temporal SHAP evolution visualization"""
    fig = go.Figure()

    # Get unique features
    all_features = shap_evolution[0]['features']
    epochs = [data['epoch'] for data in shap_evolution]

    # Create traces for each feature
    colors = px.colors.qualitative.Set3 + px.colors.qualitative.Pastel

    for i, feature in enumerate(all_features):
        importance_values = []
        for data in shap_evolution:
            feat_idx = data['features'].index(feature)
            importance_values.append(data['importance'][feat_idx])

        fig.add_trace(go.Scatter(
            x=epochs,
            y=importance_values,
            mode='lines+markers',
            name=feature,
            line=dict(color=colors[i % len(colors)], width=2),
            marker=dict(size=6)
        ))

    fig.update_layout(
        title="Temporal SHAP Feature Importance Evolution",
        xaxis_title="Training Epoch",
        yaxis_title="SHAP Importance",
        height=600,
        hovermode='x unified'
    )

    return fig


def analyze_fairness_metrics(df, target_column, sensitive_attribute):
    """Analyze fairness metrics from data"""
    if target_column not in df.columns or sensitive_attribute not in df.columns:
        return {'error': 'Columns not found'}

    # Calculate demographic parity
    target_rates = df.groupby(sensitive_attribute)[target_column].mean()

    # Calculate statistical parity difference
    parity_diff = target_rates.max() - target_rates.min()

    metrics = {
        'demographic_parity': {
            'groups': target_rates.index.tolist(),
            'rates': target_rates.values.tolist(),
            'parity_difference': float(parity_diff)
        },
        'fairness_score': max(0, 100 - (parity_diff * 100))  # Convert to 0-100 score
    }

    return metrics


def create_fairness_chart(fairness_metrics):
    """Create fairness analysis visualization"""
    if 'error' in fairness_metrics:
        fig = go.Figure()
        fig.add_annotation(
            text=fairness_metrics['error'],
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False
        )
        return fig

    groups = fairness_metrics['demographic_parity']['groups']
    rates = fairness_metrics['demographic_parity']['rates']

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=groups,
        y=rates,
        marker_color=['red' if r == max(rates) else 'orange' if r == min(rates) else 'lightblue' for r in rates]
    ))

    fig.update_layout(
        title=f"Fairness Analysis (Score: {fairness_metrics['fairness_score']:.1f}/100)",
        xaxis_title="Groups",
        yaxis_title="Positive Rate",
        height=500
    )

    return fig


def get_project_trust_metrics(project_id, user_id):
    """Get trust metrics for project from database"""
    # This would query trust scores from database
    # For now, return sample metrics
    return {
        'data_quality': {'score': 85},
        'model_performance': {'score': 78},
        'explainability': {'score': 82},
        'fairness': {'score': 76},
        'user_confidence': {'score': 80}
    }