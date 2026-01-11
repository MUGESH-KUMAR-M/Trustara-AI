import os
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://postgres:mugesh@localhost:5432/trustai_db'
)

engine = create_engine(DATABASE_URL)

def inspect_db():
    with engine.connect() as conn:
        print("--- PROJECTS ---")
        res = conn.execute(text("SELECT project_id, user_id, name FROM projects")).fetchall()
        for r in res:
            print(f"ProjectID: {r.project_id} | UserID: {r.user_id} | Name: {r.name}")
        
        print("\n--- DATASETS ---")
        try:
            res = conn.execute(text("SELECT file_id, project_id, filename FROM datasets")).fetchall()
            for r in res:
                print(f"FileID: {r.file_id} | ProjectID: {r.project_id} | Name: {r.filename}")
        except Exception as e:
            print(f"Error fetching datasets: {e}")

if __name__ == "__main__":
    inspect_db()
