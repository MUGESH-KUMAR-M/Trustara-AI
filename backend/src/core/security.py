"""
Security utilities for password hashing and JWT
"""
import logging
import os
from datetime import datetime, timedelta
from typing import Optional, Union, Any
import jwt  # PyJWT (MIT); replaced python-jose, which has unfixed advisories
from passlib.context import CryptContext

logger = logging.getLogger(__name__)

# ── Configuration ────────────────────────────────────────────────
# SECRET_KEY MUST come from the environment. The k8s Secret and
# docker-compose both inject it; previously it was hardcoded here and
# the injected value was silently ignored.
_DEV_FALLBACK_SECRET = "dev-only-insecure-key-do-not-use-in-production"

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()

if ENVIRONMENT == "production" and SECRET_KEY and len(SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY is too short for production (minimum 32 characters). "
        "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
    )

if not SECRET_KEY:
    if ENVIRONMENT == "production":
        raise RuntimeError(
            "SECRET_KEY environment variable is required when ENVIRONMENT=production. "
            "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
        )
    SECRET_KEY = _DEV_FALLBACK_SECRET
    logger.warning(
        "SECRET_KEY not set - using insecure development fallback. "
        "Set SECRET_KEY before deploying."
    )

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "300"))

# Password context
pwd_context = CryptContext(
    schemes=["bcrypt"], 
    deprecated="auto",
    bcrypt__truncate_error=False
)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return pwd_context.verify(plain_password[:72], hashed_password)

def get_password_hash(password: str) -> str:
    """Hash password"""
    return pwd_context.hash(password[:72])

def create_access_token(subject: Union[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {"sub": str(subject), "exp": expire}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
