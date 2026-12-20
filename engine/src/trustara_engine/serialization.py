"""
Serialization utilities for the TrustAI Platform
Handles conversion of numpy, pandas, and datetime objects to JSON-serializable formats.
"""

import numpy as np
import pandas as pd
from datetime import datetime, date
import logging

logger = logging.getLogger(__name__)

def to_json_serializable(obj):
    """
    Recursively converts an object to a JSON-serializable format.
    Handles numpy types, pandas series/dataframes, and datetime objects.
    """
    if isinstance(obj, dict):
        return {k: to_json_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple, set, np.ndarray)):
        return [to_json_serializable(item) for item in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32, np.float16)):
        return float(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, pd.Series):
        return to_json_serializable(obj.tolist())
    elif isinstance(obj, pd.DataFrame):
        return to_json_serializable(obj.to_dict('records'))
    elif pd.isna(obj):
        return None
    else:
        return obj
