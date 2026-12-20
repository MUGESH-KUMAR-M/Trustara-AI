import pandas as pd
from sklearn.preprocessing import LabelEncoder
import numpy as np
import logging

logger = logging.getLogger(__name__)

BENCHMARKS = ('adult', 'compas', 'german', 'framingham', 'california_housing', 'medical_cost', 'ibm_hr',
              'student_performance')


def default_data_dir() -> str:
    """Where the bundled benchmark CSVs live: $TRUSTARA_BENCHMARK_DIR, else
    ./data (the backend's working directory), else <repo>/backend/data."""
    import os
    from pathlib import Path

    candidates = [os.environ.get('TRUSTARA_BENCHMARK_DIR'), str(Path.cwd() / 'data'),
                  str(Path(__file__).resolve().parents[4] / 'backend' / 'data')]
    for c in candidates:
        if c and Path(c, 'german_credit.csv').exists():
            return c
    raise FileNotFoundError('Benchmark CSVs not found; set TRUSTARA_BENCHMARK_DIR')


def load_dataset(name: str, data_dir: str | None = None):
    """
    Load a standard benchmark dataset for fairness/trust evaluations.
    Supported: see BENCHMARKS. Reads local CSVs (never downloads).
    Returns (df, target_column, sensitive_column).
    """
    import os
    logger.info(f"Loading dataset: {name}")
    data_dir = data_dir or default_data_dir()
    
    if name == 'adult':
        df = pd.read_csv(os.path.join(data_dir, 'adult.csv'))
        target = 'class'
        sensitive = 'sex'
        df[target] = (df[target] == '>50K').astype(int)
        
    elif name == 'compas':
        df = pd.read_csv(os.path.join(data_dir, 'compas.csv'))
        target = 'two_year_recid'
        sensitive = 'sex'
        df[target] = df[target].astype(int)
        
    elif name == 'german':
        df = pd.read_csv(os.path.join(data_dir, 'german_credit.csv'))
        target = 'class'
        sensitive = 'personal_status'
        df[target] = (df[target] == 'bad').astype(int)
        
    elif name == 'framingham':
        df = pd.read_csv(os.path.join(data_dir, 'framingham.csv'))
        target = 'TenYearCHD'
        sensitive = 'male'
        
    elif name == 'california_housing':
        df = pd.read_csv(os.path.join(data_dir, 'california_housing.csv'))
        target = 'MedHouseVal'
        sensitive = 'MedInc_Proxy'
        df[sensitive] = (df['MedInc'] > df['MedInc'].median()).astype(int)
        
    elif name == 'medical_cost':
        df = pd.read_csv(os.path.join(data_dir, 'medical_cost.csv'))
        target = 'charges'
        sensitive = 'sex'
        
    elif name == 'ibm_hr':
        df = pd.read_csv(os.path.join(data_dir, 'ibm_hr.csv'))
        target = 'Attrition'
        sensitive = 'Gender'
        if df[target].dtype == 'object':
            df[target] = (df[target] == 'Yes').astype(int)
        
    elif name == 'student_performance':
        df = pd.read_csv(os.path.join(data_dir, 'student_performance.csv'))
        target = 'G3'
        sensitive = 'sex'
        df[target] = (df[target] >= 10).astype(int)
        
    else:
        raise ValueError(f"Unknown dataset: {name}")

    # Standardize categorical encoding so we don't hit downstream issues in the pipeline
    for col in df.columns:
        if df[col].dtype.name in ['category', 'object'] and col != target:
            df[col] = LabelEncoder().fit_transform(df[col].astype(str))
            
    return df, target, sensitive
