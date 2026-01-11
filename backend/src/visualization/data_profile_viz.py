"""
Visualizations for data profiling
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd


class DataProfileVisualizer:
    """
    Create data profile visualizations
    """
    
    @staticmethod
    def plot_missing_values(df: pd.DataFrame):
        """Plot missing values heatmap"""
        plt.figure(figsize=(12, 6))
        sns.heatmap(df.isnull(), cbar=False, yticklabels=False, cmap='viridis')
        plt.title('Missing Values Pattern')
        plt.tight_layout()
        return plt.gcf()
    
    @staticmethod
    def plot_distributions(df: pd.DataFrame):
        """Plot distributions of numeric columns"""
        numeric_cols = df.select_dtypes(include=['number']).columns
        
        n_cols = len(numeric_cols)
        n_rows = (n_cols + 2) // 3
        
        fig, axes = plt.subplots(n_rows, 3, figsize=(15, 5*n_rows))
        axes = axes.flatten() if n_cols > 1 else [axes]
        
        for idx, col in enumerate(numeric_cols):
            df[col].hist(bins=30, ax=axes[idx])
            axes[idx].set_title(col)
        
        plt.tight_layout()
        return fig