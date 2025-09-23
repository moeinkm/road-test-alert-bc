import pytest
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.orm import Session
from uuid import uuid4

from app.models import Subscription, Payment, Package, User
from app.models.subscription import SubscriptionStatus, PaymentStatus
from app.core.security import get_password_hash


class TestSubscriptionModel:
    """Test suite for Subscription model."""

    def test_create_subscription(self, db: Session):
        """Test creating a subscription with all required fields."""
        # Create a user first
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # Create subscription
        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc),
            cancel_at_period_end=False
        )
        
        db.add(subscription)
        db.commit()
        db.refresh(subscription)

        # Assertions
        assert subscription.id is not None
        assert subscription.user_id == user.id
        assert subscription.stripe_subscription_id == "sub_test123"
        assert subscription.stripe_customer_id == "cus_test123"
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert subscription.cancel_at_period_end is False
        assert subscription.created_at is not None
        assert subscription.user == user

    def test_subscription_relationships(self, db: Session):
        """Test subscription relationships with user and payments."""
        # Create user
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        # Create subscription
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

        # Create payments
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

        # Test relationships
        assert subscription.user == user
        assert len(subscription.payments) == 2
        assert payment1 in subscription.payments
        assert payment2 in subscription.payments

    def test_subscription_status_values(self, db: Session):
        """Test subscription with different status values."""
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

        statuses = [SubscriptionStatus.ACTIVE, SubscriptionStatus.CANCELED, SubscriptionStatus.INCOMPLETE, 
                   SubscriptionStatus.INCOMPLETE_EXPIRED, SubscriptionStatus.PAST_DUE, SubscriptionStatus.TRIALING, SubscriptionStatus.UNPAID]
        
        for status in statuses:
            subscription = Subscription(
                user_id=user.id,
                package_id=package.id,
                stripe_subscription_id=f"sub_test_{status}",
                stripe_customer_id="cus_test123",
                status=status
            )
            db.add(subscription)
            db.commit()
            db.refresh(subscription)
            
            assert subscription.status == status
            db.delete(subscription)
            db.commit()


class TestPaymentModel:
    """Test suite for Payment model."""

    def test_create_payment(self, db: Session):
        """Test creating a payment with all required fields."""
        # Create user and subscription
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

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

        # Create payment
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

        # Assertions
        assert payment.id is not None
        assert payment.subscription_id == subscription.id
        assert payment.stripe_payment_intent_id == "pi_test123"
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED
        assert payment.created_at is not None
        assert payment.subscription == subscription

    def test_payment_amount_precision(self, db: Session):
        """Test payment amount precision with decimal values."""
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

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

        # Test various decimal amounts
        amounts = [
            Decimal("0.01"),
            Decimal("29.99"),
            Decimal("100.00"),
            Decimal("999.99")
        ]
        
        for amount in amounts:
            payment = Payment(
                subscription_id=subscription.id,
                stripe_payment_intent_id=f"pi_test_{amount}",
                amount=amount,
                currency="usd",
                status=PaymentStatus.SUCCEEDED
            )
            db.add(payment)
            db.commit()
            db.refresh(payment)
            
            assert payment.amount == amount
            db.delete(payment)
            db.commit()

    def test_payment_status_values(self, db: Session):
        """Test payment with different status values."""
        user = User(
            email="test@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Create package
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123",
            is_active=True
        )
        db.add(package)
        db.commit()
        db.refresh(package)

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

        statuses = [PaymentStatus.SUCCEEDED, PaymentStatus.FAILED, PaymentStatus.PENDING, 
                   PaymentStatus.CANCELED, PaymentStatus.REQUIRES_PAYMENT_METHOD]
        
        for status in statuses:
            payment = Payment(
                subscription_id=subscription.id,
                stripe_payment_intent_id=f"pi_test_{status}",
                amount=Decimal("29.99"),
                currency="usd",
                status=status
            )
            db.add(payment)
            db.commit()
            db.refresh(payment)
            
            assert payment.status == status
            db.delete(payment)
            db.commit()


class TestPackageModel:
    """Test suite for Package model."""

    def test_create_package(self, db: Session):
        """Test creating a package with all required fields."""
        package = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )
        
        db.add(package)
        db.commit()
        db.refresh(package)

        # Assertions
        assert package.id is not None
        assert package.name == "Basic Plan"
        assert package.description == "Basic subscription plan"
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id == "price_test123"
        assert package.created_at is not None

    def package_unique_constraints(self, db: Session):
        """Test package unique constraints for stripe_price_id."""
        # Create first package
        package1 = Package(
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("29.99"),
            stripe_price_id="price_test123"
        )
        db.add(package1)
        db.commit()

        # Try to create package with duplicate stripe_price_id
        package2 = Package(
            name="Premium Plan",
            description="Premium subscription plan",
            price=Decimal("49.99"),
            stripe_price_id="price_test123"  # Duplicate stripe_price_id
        )
        db.add(package2)
        
        with pytest.raises(Exception):  # Should raise integrity error
            db.commit()

    def package_optional_fields(self, db: Session):
        """Test package with optional fields."""
        package = Package(
            name="Basic Plan",
            price=Decimal("29.99")
            # No description or stripe_price_id
        )
        
        db.add(package)
        db.commit()
        db.refresh(package)

        # Assertions
        assert package.id is not None
        assert package.name == "Basic Plan"
        assert package.description is None
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id is None

    def package_price_precision(self, db: Session):
        """Test package price precision with decimal values."""
        prices = [
            Decimal("0.99"),
            Decimal("9.99"),
            Decimal("29.99"),
            Decimal("99.99"),
            Decimal("999.99")
        ]
        
        for i, price in enumerate(prices):
            package = Package(
                name=f"Plan {i+1}",
                price=price
            )
            db.add(package)
            db.commit()
            db.refresh(package)
            
            assert package.price == price
            db.delete(package)
            db.commit()

    def test_subscription_is_active_method(self, db, user, package):
        """Test subscription is_active method - Stripe Direct approach"""
        # Test ACTIVE status
        active_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_active",
            stripe_customer_id="cus_active",
            status=SubscriptionStatus.ACTIVE
        )
        assert active_subscription.is_active() is True
        
        # Test TRIALING status
        trialing_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_trialing",
            stripe_customer_id="cus_trialing",
            status=SubscriptionStatus.TRIALING
        )
        assert trialing_subscription.is_active() is True
        
        # Test PAST_DUE status
        past_due_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_past_due",
            stripe_customer_id="cus_past_due",
            status=SubscriptionStatus.PAST_DUE
        )
        assert past_due_subscription.is_active() is True
        
        # Test CANCELED status
        canceled_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_canceled",
            stripe_customer_id="cus_canceled",
            status=SubscriptionStatus.CANCELED
        )
        assert canceled_subscription.is_active() is False

    def test_subscription_is_canceled_method(self, db, user, package):
        """Test subscription is_canceled method - Stripe Direct approach"""
        # Test CANCELED status
        canceled_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_canceled",
            stripe_customer_id="cus_canceled",
            status=SubscriptionStatus.CANCELED
        )
        assert canceled_subscription.is_canceled() is True
        
        # Test ACTIVE status
        active_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_active",
            stripe_customer_id="cus_active",
            status=SubscriptionStatus.ACTIVE
        )
        assert active_subscription.is_canceled() is False

    def test_subscription_is_expired_method(self, db, user, package):
        """Test subscription is_expired method - Stripe Direct approach"""
        # Test CANCELED status
        canceled_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_canceled",
            stripe_customer_id="cus_canceled",
            status=SubscriptionStatus.CANCELED
        )
        assert canceled_subscription.is_expired() is True
        
        # Test UNPAID status
        unpaid_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_unpaid",
            stripe_customer_id="cus_unpaid",
            status=SubscriptionStatus.UNPAID
        )
        assert unpaid_subscription.is_expired() is True
        
        # Test INCOMPLETE_EXPIRED status
        incomplete_expired_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_incomplete_expired",
            stripe_customer_id="cus_incomplete_expired",
            status=SubscriptionStatus.INCOMPLETE_EXPIRED
        )
        assert incomplete_expired_subscription.is_expired() is True
        
        # Test ACTIVE status
        active_subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_active",
            stripe_customer_id="cus_active",
            status=SubscriptionStatus.ACTIVE
        )
        assert active_subscription.is_expired() is False
