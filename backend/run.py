"""
TrustAI Platform - Production Backend Server
"""

import uvicorn
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent))

def main():
    """Start the FastAPI server"""
    
    print("=" * 70)
    print("  TrustAI Platform - Backend Server")
    print("=" * 70)
    print(f"  Environment: {'Production' if os.getenv('ENV') == 'production' else 'Development'}")
    print(f"  API Base URL: http://localhost:8000")
    print(f"  API Documentation: http://localhost:8000/docs")
    print(f"  Interactive API: http://localhost:8000/redoc")
    print("=" * 70)
    print()
    
    # Configuration
    config = {
        "app": "api.main:app",
        "host": "0.0.0.0",
        "port": 8000,
        "reload": os.getenv("ENV") != "production",
        "log_level": "info",
        "access_log": True,
    }
    
    # Start server
    uvicorn.run(**config)


if __name__ == "__main__":
    main()