# Quick Start Guide - TrustAI Backend

## Install Dependencies (in venv)

```bash
# Activate virtual environment
.\venv\Scripts\activate

# Install all dependencies
pip install numpy pandas scipy scikit-learn matplotlib seaborn plotly
pip install fastapi uvicorn sqlalchemy psycopg2-binary pydantic python-multipart
pip install shap lightgbm xgboost pyyaml python-dateutil

# Or install from requirements.txt
pip install -r requirements.txt
```

## Start Server

```bash
python run.py
```

Server will start at: http://localhost:8000
API Docs: http://localhost:8000/docs

## If PostgreSQL Not Running

The server will work WITHOUT PostgreSQL for testing. Database features will be disabled but all innovations still work.

## Test Innovations

```bash
# Quick test
python test_imports.py

# Functional test
python test_functional.py
```

## Common Issues

### ModuleNotFoundError
- Make sure venv is activated: `.\venv\Scripts\activate`
- Install missing package: `pip install <package-name>`

### PostgreSQL Connection Error
- Optional - server works without it
- Or start PostgreSQL and configure DATABASE_URL in `.env`
