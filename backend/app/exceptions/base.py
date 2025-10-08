"""
Error types with string inheritance for JSON serialization.
This provides type safety for error types across the application.
"""
import logging
from enum import Enum


class BaseLoggedException(Exception):
    """Base exception that logs the error message on instantiation"""
    def __init__(self, message: str):
        logging.getLogger("exceptions").error(message)
        super().__init__(message)


class ErrorType(str, Enum):
    """
    Error types organized by domain/feature where the error occurs.
    
    This approach provides:
    - Clear domain boundaries
    - Consistent error categorization
    - Domain context in error type, specific error in error code
    - Easy to understand and maintain
    """
    # Business domains
    SUBSCRIPTION_ERROR = "subscription_error"      # Subscription-related errors
    LEAD_ERROR = "lead_error"                      # Lead management errors
    AUTH_ERROR = "auth_error"                      # Authentication/authorization errors
    WEBHOOK_ERROR = "webhook_error"                # Webhook processing errors
    
    # System/technical domains
    VALIDATION_ERROR = "validation_error"          # Input validation errors
    VALUE_ERROR = "value_error"                    # Value-related errors (legacy)
    GENERAL_ERROR = "general_error"                # Unexpected/general errors