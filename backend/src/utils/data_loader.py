import pandas as pd
import json
import urllib.request
from sqlalchemy import create_engine
import pyarrow.parquet as pq
from typing import Union, Tuple, Dict
import logging

logger = logging.getLogger(__name__)

class DataLoader:
    """
    Unified Data Ingestion Layer for tabular data formats.
    Supports CSV, Excel, JSON, Parquet, SQL, and remote URLs.
    """
    
    @staticmethod
    def load_data(source: str, source_type: str = 'auto', **kwargs) -> Tuple[pd.DataFrame, Dict]:
        """
        Load tabular data from various sources into a pandas DataFrame.
        """
        metadata = {'source': source, 'type': source_type}
        
        try:
            if source_type == 'sql' or source.startswith('sqlite://') or source.startswith('postgresql://') or source.startswith('mysql://'):
                engine = create_engine(source)
                query = kwargs.get('query', 'SELECT * FROM data')
                df = pd.read_sql(query, engine)
                metadata['type'] = 'sql'
                metadata['query'] = query
                return df, metadata

            if source.startswith('http://') or source.startswith('https://'):
                # Download remote file
                logger.info(f"Downloading from {source}")
                response = urllib.request.urlopen(source)
                
                if source.endswith('.json'):
                    df = pd.read_json(response)
                    metadata['type'] = 'url_json'
                elif source.endswith('.parquet'):
                    df = pd.read_parquet(source)
                    metadata['type'] = 'url_parquet'
                elif source.endswith('.xlsx') or source.endswith('.xls'):
                    df = pd.read_excel(response)
                    metadata['type'] = 'url_excel'
                else:
                    df = pd.read_csv(response)
                    metadata['type'] = 'url_csv'
                return df, metadata

            # Local files
            if source_type == 'csv' or source.endswith('.csv'):
                df = pd.read_csv(source, **kwargs)
                metadata['type'] = 'csv'
            elif source_type == 'excel' or source.endswith('.xlsx') or source.endswith('.xls'):
                df = pd.read_excel(source, **kwargs)
                metadata['type'] = 'excel'
            elif source_type == 'json' or source.endswith('.json'):
                # Handle nested JSON flattening
                with open(source, 'r') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    df = pd.json_normalize(data)
                elif isinstance(data, dict):
                    # Assume there's a key containing the list of records
                    for key, val in data.items():
                        if isinstance(val, list):
                            df = pd.json_normalize(val)
                            break
                    else:
                        df = pd.json_normalize([data])
                else:
                    df = pd.read_json(source, **kwargs)
                metadata['type'] = 'json'
            elif source_type == 'jsonl' or source.endswith('.jsonl'):
                df = pd.read_json(source, lines=True, **kwargs)
                metadata['type'] = 'jsonl'
            elif source_type == 'parquet' or source.endswith('.parquet'):
                df = pd.read_parquet(source, **kwargs)
                metadata['type'] = 'parquet'
            else:
                # Fallback to CSV
                df = pd.read_csv(source, **kwargs)
                metadata['type'] = 'csv (fallback)'
                
            return df, metadata
            
        except Exception as e:
            logger.error(f"Failed to load data from {source}: {str(e)}")
            raise
