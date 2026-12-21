import sys
sys.path.insert(0, 'D:/Trust-AI/backend')

from sqlalchemy import create_engine, text

DATABASE_URL = 'postgresql://postgres:mugesh@localhost:5432/trustai_db'
engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    rows = conn.execute(text(
        "SELECT file_id, filename, rows, size_bytes, uploaded_at FROM datasets ORDER BY uploaded_at DESC"
    )).fetchall()
    print("=== DATASETS ===")
    print(f"{'FILE_ID':<12} {'ROWS':>7} {'SIZE_MB':>8}  FILENAME")
    print("-"*85)
    for r in rows:
        size_mb = round((r[3] or 0)/1024/1024, 2)
        print(f"{str(r[0])[:10]:<12} {str(r[2]):>7} {size_mb:>7.2f}MB  {str(r[1])}")

    print()
    print("=== MODELS ===")
    mcols = conn.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_name='models' ORDER BY ordinal_position"
    )).fetchall()
    print('Model columns:', [c[0] for c in mcols])
    mrows = conn.execute(text("SELECT model_id, model_type, file_id, target_column, created_at FROM models ORDER BY created_at DESC")).fetchall()
    print(f"{'MODEL_ID':<12} {'TYPE':<16} {'FILE_ID':<12} TARGET")
    print("-"*60)
    for r in mrows:
        print(f"{str(r[0])[:10]:<12} {str(r[1]):<16} {str(r[2] or '')[:10]:<12} {r[3]}")
