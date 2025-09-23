from datetime import datetime, timedelta, UTC
from typing import Optional
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import Depends, status
from fastapi.security import OAuth2PasswordBearer, HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.exceptions.auth import (
    InvalidCredentialsError,
    InactiveUserError,
    UserNotFoundError as AuthUserNotFoundError
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# FastAPI's built-in OAuth2PasswordBearer handles token extraction
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/signin")

# Alternative: FastAPI's built-in HTTPBearer for simple token validation
security = HTTPBearer()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


# FastAPI's built-in dependency injection pattern
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """
    FastAPI dependency to get current authenticated user.
    Uses FastAPI's built-in OAuth2PasswordBearer for token extraction.
    """
    try:
        # JWT token validation using python-jose (FastAPI recommended)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise InvalidCredentialsError()
    except JWTError:
        raise InvalidCredentialsError()
    
    # Database lookup using SQLAlchemy
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise AuthUserNotFoundError()
    return user


# FastAPI's built-in dependency chaining pattern
def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """
    FastAPI dependency to get current active user.
    Chains with get_current_user dependency.
    """
    if not current_user.is_active:
        raise InactiveUserError()
    return current_user


# Alternative: Using FastAPI's built-in HTTPBearer for even simpler implementation
def get_current_user_bearer(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    Alternative implementation using FastAPI's built-in HTTPBearer.
    This is even more "built-in" as it uses HTTPBearer directly.
    """
    try:
        # Extract token from HTTPBearer
        token = credentials.credentials
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise InvalidCredentialsError()
    except JWTError:
        raise InvalidCredentialsError()
    
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise AuthUserNotFoundError()
    return user