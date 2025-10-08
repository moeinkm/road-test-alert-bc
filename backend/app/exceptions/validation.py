from .base import BaseLoggedException
from enum import Enum
from typing import Optional

class ValidationErrorCode(Enum):
    INVALID_DATE_RANGE = "INVALID_DATE_RANGE"

class ValidationException(BaseLoggedException):
    """Base exception for validation errors"""
    def __init__(self, error_code: ValidationErrorCode, message: str, status_code: int):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class InvalidDateRangeError(ValidationException):
    """Raised when date range validation fails"""
    def __init__(self, message: str = "end_date must be after start_date"):
        super().__init__(ValidationErrorCode.INVALID_DATE_RANGE, message, 400)

