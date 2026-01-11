from typing import List, Dict, Any

def create_evolution_chart(history: List[Dict]) -> Dict[str, Any]:
    """
    Generate Plotly JSON for model evolution over time.
    
    Args:
        history: List of dicts, each containing 'epoch', 'metrics', 'feature_importance'
        
    Returns:
        Dict with 'data' and 'layout' keys for Plotly.js
    """
    if not history:
        return {}
        
    epochs = [h.get('epoch', i) for i, h in enumerate(history)]
    
    # Trace 1: Accuracy/Metric Evolution
    metric_trace = {
        "x": epochs,
        "y": [h.get('metrics', {}).get('accuracy', 0) for h in history],
        "type": "scatter",
        "mode": "lines+markers",
        "name": "Model Accuracy",
        "line": {"color": "#2563eb", "width": 3}
    }
    
    # Traces for top features importance
    traces = [metric_trace]
    
    # Get all unique features
    all_features = set()
    for h in history:
        all_features.update(h.get('feature_importance', {}).keys())
        
    # Add a line for each feature (limit to top 5 for clarity)
    # Sort features by importance in last epoch
    last_epoch = history[-1].get('feature_importance', {})
    sorted_features = sorted(all_features, key=lambda f: last_epoch.get(f, 0), reverse=True)[:5]
    
    colors = ["#10b981", "#8b5cf6", "#f59e0b", "#ef4444", "#ec4899"]
    
    for i, feature in enumerate(sorted_features):
        feature_trace = {
            "x": epochs,
            "y": [h.get('feature_importance', {}).get(feature, 0) for h in history],
            "type": "scatter",
            "mode": "lines",
            "name": f"Feature: {feature}",
            "line": {"color": colors[i % len(colors)], "dash": "dot"}
        }
        traces.append(feature_trace)
        
    layout = {
        "title": "Model Logic Evolution",
        "xaxis": {"title": "Training Epochs"},
        "yaxis": {"title": "Score / Importance"},
        "template": "plotly_white",
        "hovermode": "x unified"
    }
    
    return {"data": traces, "layout": layout}

def create_stability_heatmap(history: List[Dict]) -> Dict[str, Any]:
    """
    Generate Heatmap of feature stability over time.
    X-axis: Epochs
    Y-axis: Features
    Z: Importance
    """
    if not history:
        return {}
        
    epochs = [h.get('epoch', i) for i, h in enumerate(history)]
    
    # Get all features
    all_features = set()
    for h in history:
        all_features.update(h.get('feature_importance', {}).keys())
    features = sorted(list(all_features))
    
    z_values = []
    for feature in features:
        row = []
        for h in history:
            row.append(h.get('feature_importance', {}).get(feature, 0))
        z_values.append(row)
        
    trace = {
        "x": epochs,
        "y": features,
        "z": z_values,
        "type": "heatmap",
        "colorscale": "Blues"
    }
    
    layout = {
        "title": "Feature Importance Stability",
        "xaxis": {"title": "Epochs"},
        "yaxis": {"title": "Features"}
    }
    
    return {"data": [trace], "layout": layout}
