"""
API Dependencies for Authentication
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from jwt import PyJWTError as JWTError
from pydantic import ValidationError

from src.core.security import SECRET_KEY, ALGORITHM
from app.db.db_manager import db_manager
from app.core.logging import get_logger

logger = get_logger(__name__)

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme)):
    """
    Validate token and return current user
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        # Decode token
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        
        if user_id is None:
            raise credentials_exception
            
    except (JWTError, ValidationError):
        raise credentials_exception
        
    # Get user from database
    try:
        query = "SELECT id, email, full_name, is_active, is_superuser FROM users WHERE id = :id"
        user = await db_manager.fetch_one(query, {"id": int(user_id)})
        
        if user is None:
            raise credentials_exception
            
        return {
            "id": user[0],
            "email": user[1],
            "full_name": user[2],
            "is_active": user[3],
            "is_superuser": user[4]
        }
        
    except Exception:
        logger.exception("fetch_user_failed")
        raise credentials_exception

async def get_current_active_user(current_user: dict = Depends(get_current_user)):
    """
    Ensure user is active
    """
    if not current_user["is_active"]:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user
