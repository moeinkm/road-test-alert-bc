from .base import BaseLoggedException
from enum import Enum


class AuthErrorCode(Enum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    INACTIVE_USER = "INACTIVE_USER"
    USER_NOT_FOUND = "USER_NOT_FOUND"

class AuthException(BaseLoggedException):
    """Base exception for authentication and authorization errors"""
    def __init__(self, error_code: AuthErrorCode, message: str, status_code: int):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class InvalidCredentialsError(AuthException):
    """Raised when credentials are invalid"""
    def __init__(self, message: str = "Could not validate credentials"):
        super().__init__(AuthErrorCode.INVALID_CREDENTIALS, message, 401)

class InactiveUserError(AuthException):
    """Raised when user account is inactive"""
    def __init__(self, message: str = "Inactive user"):
        super().__init__(AuthErrorCode.INACTIVE_USER, message, 400)

class UserNotFoundError(AuthException):
    """Raised when user is not found during authentication"""
    def __init__(self, message: str = "User not found"):
        super().__init__(AuthErrorCode.USER_NOT_FOUND, message, 401)
