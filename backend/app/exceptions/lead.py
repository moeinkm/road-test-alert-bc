from .base import BaseLoggedException
from enum import Enum
from typing import Optional

class LeadErrorCode(Enum):
    LEAD_ALREADY_EXISTS = "LEAD_ALREADY_EXISTS"
    INVALID_CENTER_IDS = "INVALID_CENTER_IDS"

class LeadException(BaseLoggedException):
    """Base exception for lead-related errors"""
    def __init__(self, error_code: LeadErrorCode, message: str, status_code: int):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class LeadAlreadyExistsError(LeadException):
    """Raised when lead with email already exists"""
    def __init__(self, message: str = "Lead with this email already exists"):
        super().__init__(LeadErrorCode.LEAD_ALREADY_EXISTS, message, 409)

class InvalidCenterIdsError(LeadException):
    """Raised when invalid center IDs are provided"""
    def __init__(self, message: str = "One or more invalid test center IDs provided"):
        super().__init__(LeadErrorCode.INVALID_CENTER_IDS, message, 400)
