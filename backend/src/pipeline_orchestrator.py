"""
Orchestrate the complete ML pipeline
"""

from src.core.data_health_checker import DataHealthChecker
from src.core.smart_eda_engine import SmartEDAEngine
from src.core.explainable_model_builder import ExplainableModelBuilder
from src.core.trust_auditor import TrustAuditor
import pandas as pd


class PipelineOrchestrator:
    """
    Orchestrate end-to-end ML pipeline
    """
    
    def __init__(self, project_name: str):
        self.project_name = project_name
        self.auditor = TrustAuditor(project_name)
        self.health_checker = DataHealthChecker()
        self.results = {}
    
    def run_complete_pipeline(
        self,
        df: pd.DataFrame,
        target_column: str
    ) -> dict:
        """
        Run complete pipeline from data to model
        """
        
        print("🚀 Starting Complete Pipeline...")
        
        # Step 1: Data Health Check
        print("\n1️⃣ Data Health Check...")
        health_report = self.health_checker.analyze_full_health(df)
        
        # Step 2: Auto-clean if needed
        if health_report['overall_score'] < 70:
            print("\n2️⃣ Auto-cleaning data...")
            df_cleaned = self.health_checker.auto_clean(df)
        else:
            df_cleaned = df.copy()
        
        # Step 3: EDA
        print("\n3️⃣ Exploratory Data Analysis...")
        eda_engine = SmartEDAEngine(df_cleaned)
        eda_results = eda_engine.auto_analyze()
        
        # Step 4: Build Model
        print("\n4️⃣ Building Explainable Model...")
        X = df_cleaned.drop(columns=[target_column])
        y = df_cleaned[target_column]
        
        model_builder = ExplainableModelBuilder()
        model_results = model_builder.auto_build(X, y)
        
        print("\n✅ Pipeline Complete!")
        
        return {
            'health_report': health_report,
            'eda_results': eda_results,
            'model_results': model_results
        }