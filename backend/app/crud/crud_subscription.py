from typing import Optional, Dict, Any
from datetime import datetime

import stripe
from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud.crud_base import BaseCRUD
from app.crud.crud_package import PackageRepository
from app.crud.crud_user import get_user_by_id
from app.exceptions.subscription import (
    UserNotFoundError,
    PackageNotFoundError,
    SubscriptionConflictError,
    SubscriptionNotFoundError
)
from app.models import Subscription, User
from app.models.subscription import SubscriptionStatus
from app.models.package import Package

# Initialize Stripe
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


class SubscriptionService:
    """Service class for subscription business logic and orchestration"""
    
    def __init__(self, db: Session):
        self.db = db
        self.stripe_service = StripeService()
        self.subscription_repo = SubscriptionRepository(db)
        self.package_repo = PackageRepository(db)
    
    def create_subscription_with_stripe(self, user_id: int, package_id: int, is_trial: bool = False) -> Dict[str, Any]:
        """Create a new subscription with Stripe integration"""
        user, package = self._validate_subscription_creation(user_id, package_id)
        
        stripe_subscription = None
        
        try:
            # 1. Create local subscription first (with incomplete status)
            db_subscription = self._create_local_subscription(user_id, package_id, None)
            self.db.flush()
            
            # 2. Create Stripe resources
            stripe_customer = self._get_or_create_stripe_customer(user)
            stripe_subscription = self._create_stripe_subscription(stripe_customer.id, package.stripe_price_id, is_trial, db_subscription.id)
            
            # 3. Update local subscription with Stripe data
            self._update_subscription_with_stripe_data(db_subscription, stripe_subscription, is_trial, stripe_customer.id)
            
            self.db.commit()
            
            return {
                'subscription_id': db_subscription.id,
                'client_secret': stripe_subscription.latest_invoice.payment_intent.client_secret
            }
        
        except Exception as e:
            self.db.rollback()
            if stripe_subscription:
                try:
                    stripe.Subscription.delete(stripe_subscription.id)
                except Exception:
                    pass
            raise
        

    
    def _validate_subscription_creation(self, user_id: int, package_id: int) -> tuple[User, Package]:
        """Validate inputs and check business rules for subscription creation"""
        user = get_user_by_id(self.db, user_id)
        if not user:
            raise UserNotFoundError()
        
        package = self.package_repo.get_by_id(package_id)
        if not package:
            raise PackageNotFoundError()
        
        existing_active = self.subscription_repo.get_active_subscription(user_id)
        if existing_active:
            raise SubscriptionConflictError()
        
        return user, package
    
    def _get_or_create_stripe_customer(self, user: User) -> Any:
        """Ensure user has a Stripe customer, create if needed"""
        if not user.stripe_customer_id:
            stripe_customer = self.stripe_service.create_customer(
                email=user.email,
                name=f"{user.firstname} {user.lastname}".strip(),
                user_id=str(user.id)
            )
            user.stripe_customer_id = stripe_customer.id
            self.db.flush()
            return stripe_customer
        return self.stripe_service.get_customer(user.stripe_customer_id)
    
    def _create_local_subscription(self, user_id: int, package_id: int, stripe_customer_id: Optional[str]) -> Subscription:
        """Create subscription record in local database"""
        subscription_data = {
            'user_id': user_id,
            'package_id': package_id,
            'stripe_customer_id': stripe_customer_id,
            'status': SubscriptionStatus.INCOMPLETE
        }
        return self.subscription_repo.create(**subscription_data)
    
    def _create_stripe_subscription(self, customer_id: str, price_id: str, is_trial: bool, subscription_id: int) -> Any:
        """Create subscription in Stripe"""
        return self.stripe_service.create_subscription(customer_id, price_id, is_trial)
    
    def _update_subscription_with_stripe_data(self, db_subscription: Subscription, stripe_subscription: Any, is_trial: bool, stripe_customer_id: str) -> None:
        """Update local subscription with data from Stripe"""
        status_enum = SubscriptionStatus(stripe_subscription.status)
        
        update_data = {
            'stripe_subscription_id': stripe_subscription.id,
            'stripe_customer_id': stripe_customer_id,
            'status': status_enum
        }
        
        if is_trial:
            update_data['current_period_start'] = datetime.fromtimestamp(stripe_subscription.current_period_start)
            update_data['current_period_end'] = datetime.fromtimestamp(stripe_subscription.current_period_end)
        
        self.subscription_repo.update(db_subscription.id, **update_data)
    
    
    def cancel_subscription_with_stripe(self, subscription_id: int) -> Dict[str, Any]:
        """Cancel subscription with Stripe integration"""
        subscription = self.subscription_repo.get_by_id(subscription_id)
        if not subscription or not subscription.stripe_subscription_id:
            raise SubscriptionNotFoundError()
        
        return self.stripe_service.cancel_subscription(subscription.stripe_subscription_id)
    
    def cancel_subscription_by_id(self, subscription_id: int, user_id: int) -> Dict[str, Any]:
        """Cancel a specific subscription by ID with user ownership validation"""
        subscription = self.subscription_repo.get_by_id(subscription_id)
        if not subscription:
            raise SubscriptionNotFoundError()
        
        if subscription.user_id != user_id:
            raise SubscriptionNotFoundError()
        
        return self.cancel_subscription_with_stripe(subscription_id)
    


