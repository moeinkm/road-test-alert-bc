from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.crud.crud_subscription import SubscriptionRepository
from app.crud.crud_payment import PaymentRepository
from app.db.session import get_db
from app.exceptions.subscription import SubscriptionNotFoundError
from app.models import User
from app.schemas import (
    PaymentResponse,
    SubscriptionResponse
)
from app.crud.crud_subscription import StripeService
from app.schemas.subscription import (
    CreateCheckoutSessionRequest,
    CreateCheckoutSessionResponse
)

router = APIRouter()


@router.post("/checkout-link", response_model=CreateCheckoutSessionResponse)
async def create_checkout_link(
    request: CreateCheckoutSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a Stripe Checkout Session and return the session URL."""
    stripe_service = StripeService()
    session = stripe_service.create_checkout_session(
        price_id=request.price_id,
        customer_email=current_user.email,
    )
    return session.url


@router.get("/active", response_model=SubscriptionResponse)
async def get_active_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's active subscription"""
    repo = SubscriptionRepository(db)
    subscription = repo.get_active_subscription(current_user.id)
    if not subscription:
        raise SubscriptionNotFoundError("No active subscription found")
    return subscription


@router.get("", response_model=list[SubscriptionResponse])
async def get_user_subscriptions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all user subscriptions"""
    repo = SubscriptionRepository(db)
    return repo.get_user_subscriptions(current_user.id)


@router.get("/history", response_model=list[SubscriptionResponse])
async def get_subscription_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's subscription history"""
    repo = SubscriptionRepository(db)
    return repo.get_user_subscriptions(current_user.id)


@router.get("/payments", response_model=list[PaymentResponse])
async def get_user_payments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all payments for the current user"""
    payment_repo = PaymentRepository(db)
    subscription_repo = SubscriptionRepository(db)
    
    # Get all user subscriptions
    user_subscriptions = subscription_repo.get_user_subscriptions(current_user.id)
    if not user_subscriptions:
        return []
    
    # Get payments for all user subscriptions
    all_payments = []
    for subscription in user_subscriptions:
        payments = payment_repo.get_subscription_payments(subscription.id)
        all_payments.extend(payments)
    
    return all_payments


@router.get("/{subscription_id}/payments", response_model=list[PaymentResponse])
async def get_subscription_payments(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get payments for a specific subscription"""
    subscription_repo = SubscriptionRepository(db)
    payment_repo = PaymentRepository(db)
    
    # Verify subscription exists and belongs to user
    subscription = subscription_repo.get_by_id(subscription_id)
    if not subscription or subscription.user_id != current_user.id:
        raise SubscriptionNotFoundError("Subscription not found")
    
    # Get payments for this subscription
    return payment_repo.get_subscription_payments(subscription_id)

