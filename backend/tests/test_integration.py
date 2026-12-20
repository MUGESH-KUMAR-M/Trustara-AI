"""
Integration tests for TrustAI Platform
"""

import os
import pytest
import pandas as pd
import numpy as np
from fastapi.testclient import TestClient
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from api.main import app
from api.dependencies import get_current_active_user

# Mock auth
app.dependency_overrides[get_current_active_user] = lambda: {"id": 1, "username": "testuser"}
import api.services.data_service as ds
ds.s3_client = None

from api.services.project_service import project_service
from database.db_manager import db_manager

import api.services.data_service as ds
from unittest import mock

client = TestClient(app)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="needs a live PostgreSQL (set DATABASE_URL)")
def test_api_health():
    """Test API health endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


@pytest.mark.skip(reason="Requires live database with valid user and project for foreign keys")
def test_complete_workflow():
    """Test complete ML workflow"""
    
    # 1. Create sample data
    df = pd.DataFrame({
        'feature1': np.random.randn(100),
        'feature2': np.random.randn(100),
        'target': np.random.choice([0, 1], 100)
    })
    
    # Save to CSV
    csv_path = 'test_data.csv'
    df.to_csv(csv_path, index=False)
    
    # 2. Upload data
    with open(csv_path, 'rb') as f:
        response = client.post(
            "/api/data/upload",
            files={"file": ("test_data.csv", f, "text/csv")}
        )
    
    assert response.status_code == 200
    file_id = response.json()["file_id"]
    
    # 3. Check health
    response = client.get(f"/api/data/health/{file_id}")
    assert response.status_code == 200
    assert "overall_score" in response.json()
    
    # 4. Train model
    response = client.post(
        "/api/models/train",
        json={
            "file_id": file_id,
            "target_column": "target",
            "test_size": 0.2
        }
    )
    
    assert response.status_code == 200
    assert "model_id" in response.json()
    
    # Cleanup
    import os
    os.remove(csv_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])