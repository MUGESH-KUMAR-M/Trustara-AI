import os
import sys
import pandas as pd
import sqlite3
import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))
from src.utils.data_loader import DataLoader
from src.core.data_health_checker import DataHealthChecker

def create_stress_data():
    np.random.seed(42)
    n_rows = 550
    
    # Generate messy currency (high cardinality)
    incomes = np.random.uniform(30000, 150000, n_rows)
    currency_formats = [f"${inc:,.2f}" if i%2==0 else f"{inc:.0f}" for i, inc in enumerate(incomes)]
    
    # Generate multi-format datetimes
    dates = pd.date_range(start='2020-01-01', periods=n_rows).tolist()
    date_formats = [d.strftime('%Y-%m-%d') if i%2==0 else d.strftime('%m/%d/%Y') for i, d in enumerate(dates)]
    
    # Generate list-valued / multi-label cells
    tags = [['tag_A', 'tag_B'] if i%3==0 else ['tag_C'] if i%3==1 else 'tag_D' for i in range(n_rows)]
    
    # Target
    target = np.random.randint(0, 2, n_rows)
    
    df = pd.DataFrame({
        'id': range(n_rows),
        'income_str': currency_formats,
        'join_date_str': date_formats,
        'tags_mixed': tags,
        'target': target
    })
    
    os.makedirs('test_data', exist_ok=True)
    
    df.to_csv('test_data/stress.csv', index=False)
    df.to_excel('test_data/stress.xlsx', index=False)
    df.to_json('test_data/stress.json', orient='records')
    
    df_pq = df.copy()
    df_pq['tags_mixed'] = df_pq['tags_mixed'].astype(str)
    df_pq.to_parquet('test_data/stress.parquet')
    
    conn = sqlite3.connect('test_data/stress.db')
    df_pq.to_sql('data', conn, if_exists='replace', index=False)
    conn.close()

def test_formats():
    formats = [
        ('csv', 'test_data/stress.csv'),
        ('excel', 'test_data/stress.xlsx'),
        ('json', 'test_data/stress.json'),
        ('parquet', 'test_data/stress.parquet'),
        ('sql', 'sqlite:///test_data/stress.db')
    ]
    
    dhc = DataHealthChecker()
    base_rows, base_cols = None, None
    results = []
    
    for fmt_name, path in formats:
        print(f"\n{'='*40}")
        print(f"Testing Format: {fmt_name.upper()}")
        print(f"{'='*40}")
        
        try:
            # 1. Load Data
            df, meta = DataLoader.load_data(path, source_type=fmt_name)
            print(f"Ingested shape: {df.shape}. Source: {meta['source']}")
            
            # 2. Standardize Schema (Cross-format consistency test)
            df_cleaned = dhc._standardize_schema(df)
            
            # Assertions for consistency
            if base_rows is None:
                base_rows, base_cols = df_cleaned.shape
            else:
                assert df_cleaned.shape == (base_rows, base_cols), f"Shape mismatch! Expected {(base_rows, base_cols)}, got {df_cleaned.shape}"
            
            # Ensure messy currency converted to float
            assert pd.api.types.is_numeric_dtype(df_cleaned['income_str']), f"income_str not numeric: {df_cleaned['income_str'].dtype}"
            # Ensure multi-format datetimes converted to datetime
            assert pd.api.types.is_datetime64_any_dtype(df_cleaned['join_date_str']), f"join_date_str not datetime: {df_cleaned['join_date_str'].dtype}"
            # Ensure lists stringified
            assert pd.api.types.is_object_dtype(df_cleaned['tags_mixed']), "tags_mixed not string/object"
            assert not any(isinstance(x, list) for x in df_cleaned['tags_mixed']), "List object detected in tags_mixed"
            
            print(f"✅ Schema standardized successfully. Cross-format consistent.")
            results.append({'Format': fmt_name.upper(), 'Rows': len(df_cleaned), 'Status': 'PASS'})
            
        except Exception as e:
            print(f"❌ Failed for {fmt_name}: {e}")
            results.append({'Format': fmt_name.upper(), 'Rows': 'N/A', 'Status': f'FAIL: {e}'})
            
    print("\n\nSTRESS TEST COMPATIBILITY RESULTS:")
    print(pd.DataFrame(results).to_string(index=False))

if __name__ == "__main__":
    create_stress_data()
    test_formats()
