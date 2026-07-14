from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import timedelta

from src.core.security import verify_password, get_password_hash, create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES
from database.db_manager import db_manager
from api.dependencies import get_current_active_user

router = APIRouter()

# Schema for Registration
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

# Schema for Token
class Token(BaseModel):
    access_token: str
    token_type: str

# Schema for User Response
class UserResponse(BaseModel):
    id: int
    email: str
    full_name: Optional[str]
    is_active: bool

@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate):
    """
    Register a new user
    """
    # Check if user exists
    check_query = "SELECT id FROM users WHERE email = :email"
    existing_user = await db_manager.fetch_one(check_query, {"email": user.email})
    
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    
    # Hash password
    hashed_password = get_password_hash(user.password)
    
    # Create user
    insert_query = """
        INSERT INTO users (email, hashed_password, full_name)
        VALUES (:email, :hashed_password, :full_name)
        RETURNING id, email, full_name, is_active
    """
    
    try:
        # Assuming db_manager has a method to execute and fetch one (needed for RETURNING)
        # If not, we might need to adjust or use raw connection
        async with db_manager.get_session() as session:
            from sqlalchemy import text
            result = await session.execute(text(insert_query), {
                "email": user.email,
                "hashed_password": hashed_password,
                "full_name": user.full_name
            })
            result = result.fetchone()
            await session.commit()
            
            return {
                "id": result[0],
                "email": result[1],
                "full_name": result[2],
                "is_active": result[3]
            }
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error registering user: {str(e)}"
        )

@router.post("/login", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    OAuth2 compatible token login, retrieve an access token for future requests.
    
    IMPORTANT: For the `username` field, please enter your registered **EMAIL ADDRESS**.
    """
    # Authenticate user
    query = "SELECT id, email, hashed_password FROM users WHERE email = :email"
    user = await db_manager.fetch_one(query, {"email": form_data.username})
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    user_id, email, hashed_password = user
    
    if not verify_password(form_data.password, hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    # Generate token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user_id, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: dict = Depends(get_current_active_user)):
    """
    Get current user info
    """
    return current_user
