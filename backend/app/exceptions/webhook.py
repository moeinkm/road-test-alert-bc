from enum import Enum
from typing import Optional

class WebhookErrorCode(Enum):
    INVALID_PAYLOAD = "INVALID_PAYLOAD"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    UNKNOWN_EVENT_TYPE = "UNKNOWN_EVENT_TYPE"

class WebhookException(Exception):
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

