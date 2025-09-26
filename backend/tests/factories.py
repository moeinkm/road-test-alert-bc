"""
Test data factories for creating consistent test objects.

This module provides factory functions to create test data in a consistent way,
reducing the coupling between tests and the current data model structure.
"""

from decimal import Decimal
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import User, Subscription, Payment, Package
from app.models.subscription import SubscriptionStatus, PaymentStatus
from app.core.security import get_password_hash


class TestDataFactory:
    """Factory class for creating test data objects with minimal coupling."""

    @staticmethod
    def create_user(
        db: Session,
        email: str = None,
        password: str = "password123",
        firstname: str = "Test",
        lastname: str = "User",
        is_active: bool = True,
        **kwargs,
    ) -> User:
        """Create a test user with unique email if not provided."""
        import uuid

        if email is None:
            email = f"test_{uuid.uuid4().hex[:8]}@example.com"

        user = User(
            email=email,
            hashed_password=get_password_hash(password),
            firstname=firstname,
            lastname=lastname,
            is_active=is_active,
            **kwargs,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def create_package(
        db: Session,
        name: str = "Test Package",
        description: str = "Test Description",
        price: Decimal = Decimal("29.99"),
        currency: str = "cad",
        stripe_product_id: str = None,
        stripe_price_id: str = None,
        **kwargs,
    ) -> Package:
        """Create a test package with unique identifiers."""
        import uuid

        if stripe_product_id is None:
            stripe_product_id = f"prod_test_{uuid.uuid4().hex[:8]}"
        if stripe_price_id is None:
            stripe_price_id = f"price_test_{uuid.uuid4().hex[:8]}"

        package = Package(
            name=name,
            description=description,
            price=price,
            currency=currency,
            stripe_product_id=stripe_product_id,
            stripe_price_id=stripe_price_id,
            **kwargs,
        )
        db.add(package)
        db.commit()
        db.refresh(package)
        return package

    @staticmethod
    def create_subscription(
        db: Session,
        user: User,
        package: Package = None,
        stripe_subscription_id: str = "auto",
        stripe_customer_id: str = "auto",
        status: SubscriptionStatus = SubscriptionStatus.ACTIVE,
        current_period_start: datetime = None,
        current_period_end: datetime = None,
        cancel_at_period_end: bool = False,
        **kwargs,
    ) -> Subscription:
        """Create a test subscription with all required fields."""
        import uuid

        if package is None:
            package = TestDataFactory.create_package(db)

        # Generate IDs only if "auto" is passed (default behavior)
        if stripe_subscription_id == "auto":
            stripe_subscription_id = f"sub_test_{uuid.uuid4().hex[:8]}"

        if stripe_customer_id == "auto":
            stripe_customer_id = f"cus_test_{uuid.uuid4().hex[:8]}"

        if current_period_start is None:
            current_period_start = datetime.now(timezone.utc)
        if current_period_end is None:
            current_period_end = datetime.now(timezone.utc)

        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id=stripe_subscription_id,
            stripe_customer_id=stripe_customer_id,
            status=status,
            current_period_start=current_period_start,
            current_period_end=current_period_end,
            cancel_at_period_end=cancel_at_period_end,
            **kwargs,
        )
        db.add(subscription)
        db.commit()
        db.refresh(subscription)
        return subscription

    @staticmethod
    def create_payment(
        db: Session,
        subscription: Subscription,
        stripe_payment_intent_id: str = "pi_test123",
        amount: Decimal = Decimal("29.99"),
        currency: str = "usd",
        status: PaymentStatus = PaymentStatus.SUCCEEDED,
    ) -> Payment:
        """Create a test payment."""
        payment = Payment(
            subscription_id=subscription.id,
            stripe_payment_intent_id=stripe_payment_intent_id,
            amount=amount,
            currency=currency,
            status=status,
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        return payment

    @staticmethod
    def create_webhook_event(
        db: Session,
        stripe_event_id: str = None,
        event_type=None,
        processed: bool = False,
        livemode: bool = False,
        processing_error: str = None,
        **kwargs,
    ):
        """Create a test webhook event."""
        import uuid
        from app.models.webhook import WebhookEvent, WebhookEventType

        if stripe_event_id is None:
            stripe_event_id = f"evt_test_{uuid.uuid4().hex[:8]}"
        if event_type is None:
            event_type = WebhookEventType.INVOICE_PAYMENT_SUCCEEDED

        webhook_event = WebhookEvent(
            stripe_event_id=stripe_event_id,
            event_type=event_type,
            processed=processed,
            livemode=livemode,
            processing_error=processing_error,
            **kwargs,
        )
        db.add(webhook_event)
        db.commit()
        db.refresh(webhook_event)
        return webhook_event


# Convenience functions for common test scenarios
def create_test_user_with_subscription(
    db: Session, **kwargs
) -> tuple[User, Subscription, Package]:
    """Create a user with an active subscription."""
    user = TestDataFactory.create_user(db, **kwargs.get("user_kwargs", {}))
    package = TestDataFactory.create_package(db, **kwargs.get("package_kwargs", {}))
    subscription = TestDataFactory.create_subscription(
        db, user, package, **kwargs.get("subscription_kwargs", {})
    )
    return user, subscription, package


def create_test_user_with_multiple_subscriptions(
    db: Session, count: int = 2
) -> tuple[User, list[Subscription], Package]:
    """Create a user with multiple subscriptions."""
    user = TestDataFactory.create_user(db)
    package = TestDataFactory.create_package(db)
    subscriptions = []

    for i in range(count):
        subscription = TestDataFactory.create_subscription(
            db,
            user,
            package,
            stripe_subscription_id=f"sub_test{i+1}",
            status=SubscriptionStatus.ACTIVE if i == 0 else SubscriptionStatus.CANCELED,
        )
        subscriptions.append(subscription)

    return user, subscriptions, package
