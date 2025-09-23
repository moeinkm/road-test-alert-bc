import stripe
import stripe.error
import json
from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session
from app.core.config import settings
from app.crud.crud_webhook import WebhookService
from app.db.session import get_db
from app.models.subscription import WebhookEventType
from app.exceptions.webhook import (
    InvalidPayloadError,
    InvalidSignatureError,
    UnknownEventTypeError
)

# Initialize Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

router = APIRouter()


@router.post("/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Stripe webhook events with idempotency"""
    
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        raise InvalidPayloadError()
    except Exception as e:
        if "signature" in str(e).lower():
            raise InvalidSignatureError()
        else:
            raise InvalidPayloadError()
    
    # Convert string event type to enum
    event_type_str = event['type']
    try:
        event_type_enum = WebhookEventType(event_type_str)
    except ValueError:
        # Handle unknown event types as errors for security and debugging
        print(f"Unknown event type: {event_type_str}")
        raise UnknownEventTypeError(event_type_str)
    
    webhook_service = WebhookService(db)
    return webhook_service.process_webhook_event(event, event_type_enum)


