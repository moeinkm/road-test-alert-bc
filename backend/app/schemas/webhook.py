from datetime import datetime
from typing import Optional, Any

from pydantic import BaseModel

class WebhookResponse(BaseModel):
    """Webhook response with Stripe-required fields and our webhook event"""
    success: bool
    message: str
    event_id: str
    event_type: str
    webhook_event: Optional[Any] = None  # Can be SQLAlchemy object or dict
    processed_at: Optional[datetime] = None
