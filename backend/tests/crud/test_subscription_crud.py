import pytest
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.orm import Session
from uuid import uuid4
from unittest.mock import patch

from app.models import Subscription, Payment, Package, User, WebhookEvent
from app.models.subscription import SubscriptionStatus, PaymentStatus, WebhookEventType
from app.schemas.subscription import SubscriptionCreate, PackageCreate
from app.crud.crud_subscription import SubscriptionRepository, SubscriptionService
from app.crud.crud_package import PackageRepository
from app.crud.crud_payment import PaymentRepository
from app.crud.crud_webhook import WebhookEventRepository
from app.core.security import get_password_hash
from app.exceptions.subscription import (
    UserNotFoundError,
    PackageNotFoundError,
    SubscriptionConflictError,
    SubscriptionNotFoundError,

)
from tests.factories import TestDataFactory


class TestSubscriptionCRUD:
    """Test suite for subscription CRUD operations."""


    def test_create_subscription(self, db: Session, package):
        """Test creating a subscription via CRUD."""
        # Create user
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create subscription data
        subscription_data = {
            'user_id': user.id,
            'package_id': package.id,
            'status': SubscriptionStatus.INCOMPLETE
        }

        # Create subscription using repository
        repo = SubscriptionRepository(db)
        subscription = repo.create(**subscription_data)

        # Assertions
        assert subscription.id is not None
        assert subscription.user_id == user.id
        assert subscription.status == SubscriptionStatus.INCOMPLETE

    def test_get_subscription_by_id(self, db: Session, package):
        """Test getting a subscription by ID."""
        # Create user and subscription
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        db.add(subscription)
        db.commit()
        db.refresh(subscription)

        # Get subscription
        repo = SubscriptionRepository(db)
        retrieved_subscription = repo.get_by_id(subscription.id)

        # Assertions
        assert retrieved_subscription is not None
        assert retrieved_subscription.id == subscription.id
        assert retrieved_subscription.stripe_subscription_id == "sub_test123"

    def test_get_subscription_by_stripe_id(self, db: Session, user, package):
        """Test getting a subscription by Stripe subscription ID."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Get subscription by Stripe ID
        repo = SubscriptionRepository(db)
        retrieved_subscription = repo.get_by_field('stripe_subscription_id', "sub_test123")

        # Assertions
        assert retrieved_subscription is not None
        assert retrieved_subscription.id == subscription.id
        assert retrieved_subscription.stripe_subscription_id == "sub_test123"

    def test_get_user_subscriptions(self, db: Session, user, package):
        """Test getting all subscriptions for a user."""
        # Create multiple subscriptions using factory
        subscription1 = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test1",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        subscription2 = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test2",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.CANCELED
        )

        # Get user subscriptions
        repo = SubscriptionRepository(db)
        subscriptions = repo.get_user_subscriptions(user.id)

        # Assertions
        assert len(subscriptions) == 2
        assert subscription1 in subscriptions
        assert subscription2 in subscriptions

    def test_get_active_subscription(self, db: Session, user, package):
        """Test getting active subscription for a user."""
        # Create subscriptions with different statuses using factory
        active_subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_active",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        canceled_subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_canceled",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.CANCELED
        )

        # Get active subscription
        repo = SubscriptionRepository(db)
        active = repo.get_active_subscription(user.id)

        # Assertions
        assert active is not None
        assert active.id == active_subscription.id
        assert active.status == SubscriptionStatus.ACTIVE

    def test_update_subscription(self, db: Session, user, package):
        """Test updating a subscription."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Update subscription
        repo = SubscriptionRepository(db)
        updated_subscription = repo.update(
            subscription.id, status=SubscriptionStatus.CANCELED, cancel_at_period_end=True
        )

        # Assertions
        assert updated_subscription.status == SubscriptionStatus.CANCELED
        assert updated_subscription.cancel_at_period_end is True
        assert updated_subscription.id == subscription.id


class TestPaymentCRUD:
    """Test suite for payment CRUD operations."""

    def test_create_payment(self, db: Session, user, package):
        """Test creating a payment via CRUD."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Create payment
        payment_repo = PaymentRepository(db)
        payment = payment_repo.create(
            subscription_id=subscription.id,
            amount=29.99,
            currency="usd",
            status=PaymentStatus.SUCCEEDED,
            stripe_payment_intent_id="pi_test123"
        )

        # Assertions
        assert payment.id is not None
        assert payment.subscription_id == subscription.id
        assert payment.stripe_payment_intent_id == "pi_test123"
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED

    def test_get_payment_by_id(self, db: Session, user, package):
        """Test getting a payment by ID."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        payment = Payment(
            subscription_id=subscription.id,
            stripe_payment_intent_id="pi_test123",
            amount=Decimal("29.99"),
            currency="usd",
            status=PaymentStatus.SUCCEEDED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

        # Get payment
        payment_repo = PaymentRepository(db)
        retrieved_payment = payment_repo.get_by_id(payment.id)

        # Assertions
        assert retrieved_payment is not None
        assert retrieved_payment.id == payment.id
        assert retrieved_payment.stripe_payment_intent_id == "pi_test123"

    def test_get_payment_by_stripe_id(self, db: Session, user, package):
        """Test getting a payment by Stripe payment intent ID."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        payment = Payment(
            subscription_id=subscription.id,
            stripe_payment_intent_id="pi_test123",
            amount=Decimal("29.99"),
            currency="usd",
            status=PaymentStatus.SUCCEEDED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

        # Get payment by Stripe ID
        payment_repo = PaymentRepository(db)
        retrieved_payment = payment_repo.get_by_field('stripe_payment_intent_id', "pi_test123")

        # Assertions
        assert retrieved_payment is not None
        assert retrieved_payment.id == payment.id
        assert retrieved_payment.stripe_payment_intent_id == "pi_test123"

    def test_get_subscription_payments(self, db: Session, user, package):
        """Test getting all payments for a subscription."""
        # Create subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Create multiple payments
        payment1 = Payment(
            subscription_id=subscription.id,
            stripe_payment_intent_id="pi_test1",
            amount=Decimal("29.99"),
            currency="usd",
            status=PaymentStatus.SUCCEEDED
        )
        payment2 = Payment(
            subscription_id=subscription.id,
            stripe_payment_intent_id="pi_test2",
            amount=Decimal("29.99"),
            currency="usd",
            status=PaymentStatus.SUCCEEDED
        )
        db.add_all([payment1, payment2])
        db.commit()

        # Get subscription payments
        payment_repo = PaymentRepository(db)
        payments = payment_repo.get_subscription_payments(subscription.id)

        # Assertions
        assert len(payments) == 2
        assert payment1 in payments
        assert payment2 in payments


class TestPackageCRUD:
    """Test suite for package CRUD operations."""

    def test_create_package(self, db: Session):
        """Test creating a package via CRUD."""
        # Create package data
        package_data = PackageCreate(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )

        # Create package
        package_repo = PackageRepository(db)
        package = package_repo.create(**package_data.model_dump())

        # Assertions
        assert package.id is not None
        assert package.name == "Basic Plan"
        assert package.description == "Basic subscription plan"
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id == "price_test123"

    def test_get_package_by_id(self, db: Session):
        """Test getting a package by ID."""
        # Create package
        package = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # Get package
        package_repo = PackageRepository(db)
        retrieved_package = package_repo.get_by_id(package.id)

        # Assertions
        assert retrieved_package is not None
        assert retrieved_package.id == package.id
        assert retrieved_package.name == "Basic Plan"

    def test_get_package_by_stripe_id(self, db: Session):
        """Test getting a package by Stripe price ID."""
        # Create package
        package = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # Get package by Stripe ID
        package_repo = PackageRepository(db)
        retrieved_package = package_repo.get_by_field('stripe_price_id', "price_test123")

        # Assertions
        assert retrieved_package is not None
        assert retrieved_package.id == package.id
        assert retrieved_package.stripe_price_id == "price_test123"

    def test_get_all_packages(self, db: Session):
        """Test getting all packages."""
        # Create multiple packages
        package1 = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test1"
        )
        package2 = Package(
            name="Premium Plan",
            description="Premium subscription plan",
            price=Decimal("49.99"),
            stripe_price_id="price_test2"
        )
        db.add_all([package1, package2])
        db.commit()

        # Get all packages
        package_repo = PackageRepository(db)
        packages = package_repo.get_all()

        # Assertions
        assert len(packages) == 2
        assert package1 in packages
        assert package2 in packages

    def test_update_package(self, db: Session):
        """Test updating a package."""
        # Create package
        package = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # Update package
        package_repo = PackageRepository(db)
        updated_package = package_repo.update(package.id, name="Updated Plan", price=Decimal("39.99"))

        # Assertions
        assert updated_package.name == "Updated Plan"
        assert updated_package.price == Decimal("39.99")
        assert updated_package.id == package.id


class TestWebhookEventCRUD:
    """Test suite for webhook event CRUD operations."""

    def test_create_webhook_event(self, db: Session):
        """Test creating a webhook event."""
        webhook_repo = WebhookEventRepository(db)
        webhook_event = webhook_repo.create(
            stripe_event_id="evt_test123", 
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=False
        )
        
        assert webhook_event is not None
        assert webhook_event.stripe_event_id == "evt_test123"
        assert webhook_event.event_type == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED
        assert webhook_event.processed is False

    def test_get_webhook_event(self, db: Session):
        """Test getting a webhook event by Stripe event ID."""
        # Create webhook event
        webhook_repo = WebhookEventRepository(db)
        webhook_event = webhook_repo.create(
            stripe_event_id="evt_test123", 
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=False
        )
        
        # Get webhook event
        retrieved_event = webhook_repo.get_by_stripe_id("evt_test123")
        
        assert retrieved_event is not None
        assert retrieved_event.id == webhook_event.id
        assert retrieved_event.stripe_event_id == "evt_test123"

    def test_mark_webhook_event_processed(self, db: Session):
        """Test marking a webhook event as processed."""
        # Create webhook event
        webhook_repo = WebhookEventRepository(db)
        webhook_event = webhook_repo.create(
            stripe_event_id="evt_test123", 
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=False
        )
        
        # Mark as processed
        success = webhook_repo.mark_processed("evt_test123")
        
        assert success is True
        
        # Verify the event was marked as processed
        db.refresh(webhook_event)
        assert webhook_event.processed is True
        assert webhook_event.processed_at is not None

    def test_mark_webhook_event_processed_with_error(self, db: Session):
        """Test marking a webhook event as processed with error message."""
        # Create webhook event
        webhook_repo = WebhookEventRepository(db)
        webhook_event = webhook_repo.create(
            stripe_event_id="evt_test123", 
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=False
        )
        
        # Mark as processed with error
        success = webhook_repo.mark_processed("evt_test123", "Processing failed")
        
        assert success is True
        
        # Verify error was recorded
        db.refresh(webhook_event)
        assert webhook_event.processed is True
        assert webhook_event.processing_error == "Processing failed"

    def test_webhook_event_duplicate_handling(self, db: Session):
        """Test that duplicate webhook events are handled properly."""
        # Create first webhook event
        webhook_repo = WebhookEventRepository(db)
        webhook_event1 = webhook_repo.create(
            stripe_event_id="evt_duplicate", 
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=False
        )
        assert webhook_event1 is not None
        
        # Try to create duplicate webhook event - should raise IntegrityError
        with pytest.raises(Exception):  # Should raise IntegrityError due to unique constraint
            try:
                webhook_repo.create(
                    stripe_event_id="evt_duplicate", 
                    event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
                    processed=False
                )
            except Exception as e:
                # Rollback the session to clean up the failed transaction
                db.rollback()
                raise e
        
        # Verify only one event exists
        events = db.query(WebhookEvent).filter(
            WebhookEvent.stripe_event_id == "evt_duplicate"
        ).all()
        assert len(events) == 1


class TestCRUDTransactionHandling:
    """Test suite for CRUD transaction handling improvements."""

    def test_create_subscription_with_transaction_rollback(self, db: Session):
        """Test that subscription creation properly rolls back on error."""

        # Create a test user first (outside the mock context)
        user = TestDataFactory.create_user(db)
        
        subscription_data = SubscriptionCreate(
            package_id=1,
            stripe_customer_id="cus_test123",
            stripe_subscription_id="sub_test123",
            status=SubscriptionStatus.INCOMPLETE
        )

        # Mock a database error during commit
        with patch.object(db, 'commit', side_effect=Exception("Database error")):
            with pytest.raises(Exception, match="Database error"):
                subscription_repo = SubscriptionRepository(db)
                subscription_repo.create(**subscription_data.model_dump(), user_id=user.id)

    def test_create_payment_with_transaction_rollback(self, db: Session, user, package):
        """Test that payment creation properly rolls back on error."""
        
        # Create a subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            status=SubscriptionStatus.ACTIVE
        )
        
        # Mock a database error during commit
        with patch.object(db, 'commit', side_effect=Exception("Database error")):
            with pytest.raises(Exception, match="Database error"):
                payment_repo = PaymentRepository(db)
                payment_repo.create(
                    subscription_id=subscription.id,
                    amount=29.99,
                    currency="cad",
                    status=PaymentStatus.SUCCEEDED,
                    stripe_payment_intent_id="pi_test123"
                )

    def test_update_subscription_with_transaction_rollback(self, db: Session, user, package):
        """Test that subscription update properly rolls back on error."""
        
        # Create a subscription using factory
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            status=SubscriptionStatus.INCOMPLETE
        )
        
        # Mock a database error during commit
        with patch.object(db, 'commit', side_effect=Exception("Database error")):
            with pytest.raises(Exception, match="Database error"):
                subscription_repo = SubscriptionRepository(db)
                subscription_repo.update(subscription.id, status=SubscriptionStatus.ACTIVE)

    # Tests for new exception handling approach
    def test_create_subscription_with_stripe_user_not_found(self, db: Session, package):
        """Test that create_subscription_with_stripe raises UserNotFoundError for non-existent user."""
        with pytest.raises(UserNotFoundError):
            service = SubscriptionService(db)
            service.create_subscription_with_stripe(user_id=uuid4(), package_id=package.id)

    def test_create_subscription_with_stripe_package_not_found(self, db: Session, user):
        """Test that create_subscription_with_stripe raises PackageNotFoundError for non-existent package."""
        with pytest.raises(PackageNotFoundError):
            service = SubscriptionService(db)
            service.create_subscription_with_stripe(user_id=user.id, package_id=999)

    def test_create_subscription_with_stripe_user_already_has_active_subscription(self, db: Session, user, package):
        """Test that create_subscription_with_stripe raises SubscriptionConflictError when user has active subscription."""
        # Create an existing active subscription
        existing_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_existing123",
            stripe_customer_id="cus_existing123",
            status=SubscriptionStatus.ACTIVE
        )
        db.add(existing_subscription)
        db.commit()

        with pytest.raises(SubscriptionConflictError):
            service = SubscriptionService(db)
            service.create_subscription_with_stripe(user_id=user.id, package_id=package.id)

    def test_cancel_subscription_with_stripe_subscription_not_found(self, db: Session):
        """Test that cancel_subscription_with_stripe raises SubscriptionNotFoundError for non-existent subscription."""
        with pytest.raises(SubscriptionNotFoundError):
            service = SubscriptionService(db)
            service.cancel_subscription_with_stripe(subscription_id=999)

    def test_cancel_subscription_with_stripe_no_stripe_id(self, db: Session, user, package):
        """Test that cancel_subscription_with_stripe raises NoStripeSubscriptionIdError when subscription has no Stripe ID."""
        # Create subscription without Stripe ID
        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id=None,
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        db.add(subscription)
        db.commit()

        with pytest.raises(SubscriptionNotFoundError):
            service = SubscriptionService(db)
            service.cancel_subscription_with_stripe(subscription_id=subscription.id)

    @pytest.mark.skip(reason="Requires Stripe mocking - would need to mock stripe.Subscription.modify")
    def test_cancel_subscription_with_stripe_stripe_error(self, db: Session, user, package):
        """Test that cancel_subscription_with_stripe raises StripeError when Stripe API fails."""
        # Create subscription with Stripe ID
        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        db.add(subscription)
        db.commit()

        # This test would require mocking stripe.Subscription.modify to raise an exception
        # For now, we'll skip it as it's more of an integration test
        pass
