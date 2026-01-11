"""
Interactive visualizations using Plotly
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd


class InteractivePlots:
    """
    Create interactive Plotly visualizations
    """
    
    @staticmethod
    def create_scatter_matrix(df: pd.DataFrame):
        """Create interactive scatter matrix"""
        numeric_df = df.select_dtypes(include=['number'])
        fig = px.scatter_matrix(numeric_df)
        fig.update_layout(title='Interactive Scatter Matrix')
        return fig
    
    @staticmethod
    def create_correlation_heatmap(df: pd.DataFrame):
        """Create interactive correlation heatmap"""
        numeric_df = df.select_dtypes(include=['number'])
        corr_matrix = numeric_df.corr()
        
        fig = go.Figure(data=go.Heatmap(
            z=corr_matrix.values,
            x=corr_matrix.columns,
            y=corr_matrix.columns,
            colorscale='RdBu',
            zmid=0
        ))
        
        fig.update_layout(title='Correlation Heatmap')
        return fig