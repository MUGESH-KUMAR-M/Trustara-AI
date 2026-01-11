import os
import sys
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://postgres:mugesh@localhost:5432/trustai_db'
)

engine = create_engine(DATABASE_URL)

def inspect_db():
    with engine.connect() as conn:
        print("--- Projects ---")
        res = conn.execute(text("SELECT project_id, user_id, name FROM projects")).fetchall()
        for r in res:
            print(f"ProjectID: {r[0]}, UserID: {r[1]}, Name: {r[2]}")
        
        print("\n--- Datasets ---")
        try:
            res = conn.execute(text("SELECT file_id, project_id, filename FROM datasets")).fetchall()
            for r in res:
                print(f"FileID: {r[0]}, ProjectID: {r[1]}, Filename: {r[2]}")
        except Exception as e:
            print(f"Error fetching datasets: {e}")

        print("\n--- Users ---")
        res = conn.execute(text("SELECT id, email FROM users")).fetchall()
        for r in res:
            print(f"ID: {r[0]}, Email: {r[1]}")

if __name__ == "__main__":
    inspect_db()
