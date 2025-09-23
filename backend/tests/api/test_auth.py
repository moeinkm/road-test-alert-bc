from urllib.parse import urljoin
from typing import Any
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models import User
from app.schemas import UserCreate
from app.core.security import (
    get_password_hash, 
    create_access_token, 
    get_current_user, 
    get_current_active_user,
    get_current_user_bearer
)
from app.core.config import settings
from app.exceptions.auth import (
    InvalidCredentialsError, 
    UserNotFoundError, 
    InactiveUserError
)


class TestAuthEndpoints:
    """Test suite for authentication endpoints."""

    @pytest.mark.parametrize(
        "email,password,expected_status,expected_message",
        [
            ("test@example.com", "password123", 200, None),
            ("dup@example.com", "password", 409, "Email already registered"),
        ]
    )
    def test_signup_scenarios(
        self, 
        unauthenticated_client: TestClient, 
        db: Session, 
        get_url: callable,
        email: str, 
        password: str, 
        expected_status: int,
        expected_message: str
    ) -> None:
        """Test various signup scenarios."""
        # Setup duplicate user if needed
        if expected_status == 409:
            user = User(email=email, hashed_password=get_password_hash(password))
            db.add(user)
            db.commit()

        # Execute request
        data = {"email": email, "password": password}
        response = unauthenticated_client.post(get_url("auth:signup"), json=data)
        
        # Assert results
        assert response.status_code == expected_status, f"Unexpected status code: {response.status_code}, Expected: {expected_status}, Response: {response.text}"
        if expected_message:
            assert expected_message in response.text
        elif expected_status == 200:
            assert response.json()["email"] == email

    @pytest.mark.parametrize(
        "email,password,db_password,expected_status,expected_message",
        [
            ("signin@example.com", "mypassword", "mypassword", 200, None),
            ("wrongpass@example.com", "wrongpass", "rightpass", 401, "Incorrect email or password"),
            ("nouser@example.com", "any", None, 401, "Incorrect email or password"),
        ]
    )
    def test_signin_scenarios(
        self,
        unauthenticated_client: TestClient,
        db: Session,
        get_url: callable,
        email: str,
        password: str,
        db_password: str | None,
        expected_status: int,
        expected_message: str
    ) -> None:
        """Test various signin scenarios."""
        # Setup user if password is provided
        if db_password:
            user = User(email=email, hashed_password=get_password_hash(db_password))
            db.add(user)
            db.commit()

        # Execute request
        data = {"username": email, "password": password}
        response = unauthenticated_client.post(get_url("auth:signin"), data=data)

        # Assert results
        assert response.status_code == expected_status, f"Unexpected status code: {response.status_code}, Expected: {expected_status}, Response: {response.text}"
        if expected_message:
            assert expected_message in response.text
        elif expected_status == 200:
            assert "access_token" in response.json()
            assert response.json()["token_type"] == "bearer"


class TestSecurityFunctions:
    """Test suite for security functions."""

    def test_get_current_user_valid_token(self, db: Session):
        """Test get_current_user with valid token."""
        
        # Create a test user
        user = User(email="test@example.com", hashed_password=get_password_hash("password123"))
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create a valid token
        token = create_access_token(data={"sub": str(user.id)})

        # Test get_current_user
        result_user = get_current_user(token, db)

        assert result_user.id == user.id
        assert result_user.email == user.email

    def test_get_current_user_invalid_token(self, db: Session):
        """Test get_current_user with invalid token."""

        # Test with invalid token
        with pytest.raises(InvalidCredentialsError) as exc_info:
            get_current_user("invalid_token", db)

        assert exc_info.value.status_code == 401
        assert "Could not validate credentials" in exc_info.value.message

    def test_get_current_user_expired_token(self, db: Session):
        """Test get_current_user with expired token."""

        # Create a test user
        user = User(email="test@example.com", hashed_password=get_password_hash("password123"))
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create an expired token
        expired_token = create_access_token(
            data={"sub": str(user.id)},
            expires_delta=timedelta(seconds=-1)  # Expired 1 second ago
        )

        # Test get_current_user with expired token
        with pytest.raises(InvalidCredentialsError) as exc_info:
            get_current_user(expired_token, db)

        assert exc_info.value.status_code == 401
        assert "Could not validate credentials" in exc_info.value.message

    def test_get_current_user_nonexistent_user(self, db: Session):
        """Test get_current_user with token for non-existent user."""

        # Create a token for a non-existent user
        fake_user_id = str(uuid4())
        token = create_access_token(data={"sub": fake_user_id})

        # Test get_current_user
        with pytest.raises(UserNotFoundError) as exc_info:
            get_current_user(token, db)

        assert exc_info.value.status_code == 401
        assert "User not found" in exc_info.value.message

    def test_get_current_user_malformed_token(self, db: Session):
        """Test get_current_user with malformed token."""

        # Test with malformed token
        malformed_tokens = [
            "not.a.token",
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid",
            "invalid.token.here",
            ""
        ]

        for token in malformed_tokens:
            with pytest.raises(InvalidCredentialsError) as exc_info:
                get_current_user(token, db)

            assert exc_info.value.status_code == 401
            assert "Could not validate credentials" in exc_info.value.message

    def test_get_current_active_user_active_user(self, db: Session):
        """Test get_current_active_user with active user."""
        
        # Create an active user
        user = User(
            email="test@example.com", 
            hashed_password=get_password_hash("password123"),
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create a valid token
        token = create_access_token(data={"sub": str(user.id)})

        # Test get_current_active_user
        result_user = get_current_active_user(get_current_user(token, db))

        assert result_user.id == user.id
        assert result_user.email == user.email
        assert result_user.is_active is True

    def test_get_current_active_user_inactive_user(self, db: Session):
        """Test get_current_active_user with inactive user."""
        
        # Create an inactive user
        user = User(
            email="test@example.com", 
            hashed_password=get_password_hash("password123"),
            is_active=False
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create a valid token
        token = create_access_token(data={"sub": str(user.id)})

        # Test get_current_active_user with inactive user
        with pytest.raises(InactiveUserError) as exc_info:
            get_current_active_user(get_current_user(token, db))

        assert exc_info.value.status_code == 400
        assert "Inactive user" in exc_info.value.message

    def test_get_current_user_bearer_valid_token(self, db: Session):
        """Test get_current_user_bearer with valid token."""
        # Create a test user
        user = User(email="test@example.com", hashed_password=get_password_hash("password123"))
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create a valid token
        token = create_access_token(data={"sub": str(user.id)})

        # Create mock credentials
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        # Test get_current_user_bearer
        result_user = get_current_user_bearer(credentials, db)

        assert result_user.id == user.id
        assert result_user.email == user.email

    def test_get_current_user_bearer_invalid_token(self, db: Session):
        """Test get_current_user_bearer with invalid token."""
        # Create mock credentials with invalid token
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid_token")

        # Test get_current_user_bearer
        with pytest.raises(InvalidCredentialsError) as exc_info:
            get_current_user_bearer(credentials, db)

        assert exc_info.value.status_code == 401
        assert "Could not validate credentials" in exc_info.value.message

    def test_token_creation_and_verification_roundtrip(self, db: Session):
        """Test complete roundtrip of token creation and verification."""
        
        # Create a test user
        user = User(email="test@example.com", hashed_password=get_password_hash("password123"))
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create token
        token = create_access_token(data={"sub": str(user.id)})

        # Verify token
        verified_user = get_current_user(token, db)

        # Assertions
        assert verified_user.id == user.id
        assert verified_user.email == user.email
        assert token is not None
        assert len(token.split('.')) == 3  # JWT has 3 parts

    def test_token_with_different_user_data(self, db: Session):
        """Test token creation with different user data."""
        
        # Create multiple test users
        user1 = User(email="user1@example.com", hashed_password=get_password_hash("password123"))
        user2 = User(email="user2@example.com", hashed_password=get_password_hash("password123"))
        db.add_all([user1, user2])
        db.commit()
        db.refresh(user1)
        db.refresh(user2)

        # Create tokens for different users
        token1 = create_access_token(data={"sub": str(user1.id)})
        token2 = create_access_token(data={"sub": str(user2.id)})

        # Verify tokens return correct users
        verified_user1 = get_current_user(token1, db)
        verified_user2 = get_current_user(token2, db)

        assert verified_user1.id == user1.id
        assert verified_user1.email == user1.email
        assert verified_user2.id == user2.id
        assert verified_user2.email == user2.email
        assert verified_user1.id != verified_user2.id
