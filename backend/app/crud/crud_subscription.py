from typing import Dict, Any
from datetime import datetime

import stripe
from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud.crud_base import BaseCRUD
from app.crud.crud_user import get_user_by_id

from app.models import Subscription
from app.models.subscription import SubscriptionStatus

stripe.api_key = settings.STRIPE_SECRET_KEY


class SubscriptionRepository(BaseCRUD):
    """Subscription Repository - Pure data access for Subscription entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, Subscription)
    
    def get_user_subscriptions(self, user_id: int):
        """Get all subscriptions for a user"""
        return self.get_all(user_id=user_id)
    
    def get_active_subscription(self, user_id: int):
        """Get user's active subscription"""
        return self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status.in_([
                SubscriptionStatus.ACTIVE,
                SubscriptionStatus.TRIALING,
                SubscriptionStatus.PAST_DUE
            ])
        ).first()


class StripeService:
    """Service class for Stripe operations"""

    def create_checkout_session(
            self,
            price_id: str,
            customer_email: str,
            success_url: str = settings.FRONTEND_DOMAIN + "/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url: str = settings.FRONTEND_DOMAIN + "/cancel") -> Any:
        """Create a Stripe Checkout Session for a subscription"""
        return stripe.checkout.Session.create(
            customer_email=customer_email,
            payment_method_types=["card"],
            line_items=[{
                "price": price_id,
                "quantity": 1,
            }],
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url
        )

    def verify_webhook_signature(self, payload: bytes, sig_header: str, webhook_secret: str) -> dict:
        """Verify Stripe webhook signature and return event data"""
        return stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    
    def get_product(self, product_id: str) -> Any:
        """Get Stripe product by ID"""
        return stripe.Product.retrieve(product_id)
    
    def get_active_prices(self, product_id: str, limit: int = 1) -> Any:
        """Get active prices for a product"""
        return stripe.Price.list(product=product_id, active=True, limit=limit)
    
    def create_customer(self, email: str, name: str, user_id: str) -> Any:
        """Create a new Stripe customer"""
        return stripe.Customer.create(
            email=email,
            name=name,
            metadata={"user_id": user_id}
        )
    
    def get_customer(self, customer_id: str) -> Any:
        """Retrieve an existing Stripe customer"""
        return stripe.Customer.retrieve(customer_id)
    
    def create_subscription(self, customer_id: str, price_id: str, is_trial: bool) -> Any:
        """Create a new Stripe subscription"""
        params = {
            'customer': customer_id,
            'items': [{'price': price_id}],
            'payment_behavior': 'default_incomplete',
            'payment_settings': {'save_default_payment_method': 'on_subscription'},
            'expand': ['latest_invoice.payment_intent']
        }
        
        if is_trial:
            params['trial_period_days'] = settings.STRIPE_TRIAL_PERIOD_DAYS
        
        return stripe.Subscription.create(**params)
    
    def cancel_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Cancel a Stripe subscription"""
        subscription = stripe.Subscription.modify(
            subscription_id,
            cancel_at_period_end=True
        )
        return {
            "cancelled": False,
            "cancel_at_period_end": True,
            "current_period_end": datetime.fromtimestamp(subscription.current_period_end)
        }
