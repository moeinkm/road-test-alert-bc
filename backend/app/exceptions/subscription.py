from enum import Enum
from typing import Optional

class SubscriptionErrorCode(Enum):
    USER_NOT_FOUND = "USER_NOT_FOUND"
    PACKAGE_NOT_FOUND = "PACKAGE_NOT_FOUND"
    SUBSCRIPTION_NOT_FOUND = "SUBSCRIPTION_NOT_FOUND"
    SUBSCRIPTION_CONFLICT = "SUBSCRIPTION_CONFLICT"
    NO_STRIPE_SUBSCRIPTION_ID = "NO_STRIPE_SUBSCRIPTION_ID"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    STRIPE_ERROR = "STRIPE_ERROR"

class SubscriptionException(Exception):
    """Base exception for subscription-related errors"""
    def __init__(self, error_code: SubscriptionErrorCode, message: str, status_code: int):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class UserNotFoundError(SubscriptionException):
    """Raised when user is not found"""
    def __init__(self, message: str = "User not found"):
        super().__init__(SubscriptionErrorCode.USER_NOT_FOUND, message, 404)

class PackageNotFoundError(SubscriptionException):
    """Raised when package is not found"""
    def __init__(self, message: str = "Package not found"):
        super().__init__(SubscriptionErrorCode.PACKAGE_NOT_FOUND, message, 404)

class SubscriptionNotFoundError(SubscriptionException):
    """Raised when subscription is not found"""
    def __init__(self, message: str = "Subscription not found"):
        super().__init__(SubscriptionErrorCode.SUBSCRIPTION_NOT_FOUND, message, 404)

class SubscriptionConflictError(SubscriptionException):
    """Raised when there's a subscription conflict (e.g., already has active subscription)"""
    def __init__(self, message: str = "User already has an active subscription"):
        super().__init__(SubscriptionErrorCode.SUBSCRIPTION_CONFLICT, message, 409)


class NoStripeSubscriptionIdError(SubscriptionException):
    """Raised when subscription has no Stripe subscription ID"""
    def __init__(self, message: str = "No Stripe subscription ID found"):
        super().__init__(SubscriptionErrorCode.NO_STRIPE_SUBSCRIPTION_ID, message, 404)

class InternalSubscriptionError(SubscriptionException):
    """Raised when there's an internal subscription error"""
    def __init__(self, message: str = "Internal subscription error"):
        super().__init__(SubscriptionErrorCode.INTERNAL_ERROR, message, 500)

class StripeError(SubscriptionException):
    """Raised when there's a Stripe-related error"""
    def __init__(self, message: str = "Stripe error occurred"):
        super().__init__(SubscriptionErrorCode.STRIPE_ERROR, message, 500)

