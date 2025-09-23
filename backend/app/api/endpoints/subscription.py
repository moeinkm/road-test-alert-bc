from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.crud.crud_subscription import SubscriptionService, SubscriptionRepository, PackageRepository
from app.crud.crud_payment import PaymentRepository
from app.db.session import get_db
from app.exceptions.subscription import SubscriptionNotFoundError
from app.models import User
from app.schemas import (
    CreateSubscriptionRequest, 
    CreateSubscriptionResponse, 
    PackageResponse, 
    PaymentResponse,
    SubscriptionResponse
)

router = APIRouter()


@router.post("", response_model=CreateSubscriptionResponse, status_code=status.HTTP_201_CREATED)
async def create_subscription(
    request: CreateSubscriptionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new subscription for a user and return Stripe client secret"""   
    service = SubscriptionService(db)
    return service.create_subscription_with_stripe(
        current_user.id, 
        request.package_id, 
        is_trial=False
    )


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


@router.post("/start-trial", response_model=CreateSubscriptionResponse, status_code=status.HTTP_201_CREATED)
async def start_trial(
    request: CreateSubscriptionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Start free trial for logged-in user"""
    
    service = SubscriptionService(db)
    return service.create_subscription_with_stripe(
        current_user.id, 
        request.package_id, 
        is_trial=True
    )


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


@router.delete("/{subscription_id}", status_code=status.HTTP_200_OK)
async def cancel_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cancel a specific subscription by ID"""
    service = SubscriptionService(db)
    return service.cancel_subscription_by_id(subscription_id, current_user.id)
