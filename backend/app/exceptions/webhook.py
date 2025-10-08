from .base import BaseLoggedException
from enum import Enum
from typing import Optional


class WebhookErrorCode(Enum):
    INVALID_PAYLOAD = "INVALID_PAYLOAD"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    UNKNOWN_EVENT_TYPE = "UNKNOWN_EVENT_TYPE"
    SUBSCRIPTION_NOT_FOUND = "SUBSCRIPTION_NOT_FOUND"
    PRODUCT_NOT_FOUND = "PRODUCT_NOT_FOUND"
    PRICE_NOT_FOUND = "PRICE_NOT_FOUND"
    CUSTOMER_NOT_FOUND = "CUSTOMER_NOT_FOUND"
    PROCESSING_ERROR = "PROCESSING_ERROR"
    UNHANDLED_EVENT = "UNHANDLED_EVENT"

class WebhookException(BaseLoggedException):
    """Base exception for webhook processing errors"""
    def __init__(self, error_code: WebhookErrorCode, message: str, status_code: int):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class InvalidPayloadError(WebhookException):
    """Raised when webhook payload is invalid"""
    def __init__(self, message: str = "Invalid payload"):
        super().__init__(WebhookErrorCode.INVALID_PAYLOAD, message, 400)

class InvalidSignatureError(WebhookException):
    """Raised when webhook signature is invalid"""
    def __init__(self, message: str = "Invalid signature"):
        super().__init__(WebhookErrorCode.INVALID_SIGNATURE, message, 400)

class UnknownEventTypeError(WebhookException):
    """Raised when webhook event type is unknown"""
    def __init__(self, event_type: str):
        super().__init__(WebhookErrorCode.UNKNOWN_EVENT_TYPE, f"Unknown event type: {event_type}", 400)

class SubscriptionNotFoundError(WebhookException):
    """Raised when subscription is not found"""
    def __init__(self, subscription_id: str):
        super().__init__(WebhookErrorCode.SUBSCRIPTION_NOT_FOUND, f"Subscription not found: {subscription_id}", 404)

class ProductNotFoundError(WebhookException):
    """Raised when product is not found"""
    def __init__(self, product_id: str):
        super().__init__(WebhookErrorCode.PRODUCT_NOT_FOUND, f"Product not found: {product_id}", 404)

class PriceNotFoundError(WebhookException):
    """Raised when price is not found"""
    def __init__(self, price_id: str):
        super().__init__(WebhookErrorCode.PRICE_NOT_FOUND, f"Price not found: {price_id}", 404)

class CustomerNotFoundError(WebhookException):
    """Raised when customer is not found"""
    def __init__(self, customer_id: str):
        super().__init__(WebhookErrorCode.CUSTOMER_NOT_FOUND, f"Customer not found: {customer_id}", 404)

class WebhookProcessingError(WebhookException):
    """Raised when webhook processing fails"""
    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(WebhookErrorCode.PROCESSING_ERROR, message, 500)

class UnhandledEventError(WebhookException):
    """Raised when event type is not handled"""
    def __init__(self, event_type: str):
        super().__init__(WebhookErrorCode.UNHANDLED_EVENT, f"Unhandled event type: {event_type}", 400)

