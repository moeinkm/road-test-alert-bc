import stripe
from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud.crud_webhook import WebhookService
from app.db.session import get_db
from app.schemas.webhook import WebhookResponse


# Initialize Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

router = APIRouter()


@router.post("/stripe", response_model=WebhookResponse)
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Stripe webhook events"""
    
    # Get request data
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')
    
    # Delegate all business logic to service layer
    webhook_service = WebhookService(db)
    return webhook_service.handle_webhook_request(payload, sig_header)


