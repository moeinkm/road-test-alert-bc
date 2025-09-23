import pytest
from datetime import datetime, timezone
from decimal import Decimal
from pydantic import ValidationError

from app.schemas.subscription import (
    PackageResponse,
    SubscriptionResponse,
    PaymentResponse,
    CreateSubscriptionRequest,
    CreateSubscriptionResponse,
    WebhookEvent,
    SubscriptionCreate,
    PackageCreate
)
from app.models.subscription import SubscriptionStatus, PaymentStatus, WebhookEventType


class TestPackageResponse:
    """Test suite for PackageResponse schema."""

    def test_package_response_valid_data(self):
        """Test PackageResponse with valid data."""
        data = {
            "id": 1,
            "name": "Basic Plan",
            "description": "Basic subscription plan",
            "price": 29.99,
            "stripe_price_id": "price_test123",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        package = PackageResponse(**data)
        
        assert package.id == 1
        assert package.name == "Basic Plan"
        assert package.description == "Basic subscription plan"
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id == "price_test123"
        assert package.created_at is not None
        assert package.updated_at is not None

    def test_package_response_optional_fields(self):
        """Test PackageResponse with optional fields."""
        data = {
            "id": 1,
            "name": "Basic Plan",
            "price": 29.99,
            "created_at": datetime.now(timezone.utc)
            # No description, stripe_price_id, or updated_at
        }
        
        package = PackageResponse(**data)
        
        assert package.id == 1
        assert package.name == "Basic Plan"
        assert package.description is None
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id is None
        assert package.created_at is not None
        assert package.updated_at is None

    def test_package_response_invalid_data(self):
        """Test PackageResponse with invalid data."""
        with pytest.raises(ValidationError):
            PackageResponse(
                id="invalid",  # Should be int
                name="Basic Plan",
                price=29.99,
                created_at=datetime.now(timezone.utc)
            )


class TestSubscriptionResponse:
    """Test suite for SubscriptionResponse schema."""

    def test_subscription_response_valid_data(self):
        """Test SubscriptionResponse with valid data."""
        data = {
            "id": 1,
            "user_id": "123e4567-e89b-12d3-a456-426614174000",  # UUID as string
            "stripe_subscription_id": "sub_test123",
            "stripe_customer_id": "cus_test123",
            "status": SubscriptionStatus.ACTIVE,
            "current_period_start": datetime.now(timezone.utc),
            "current_period_end": datetime.now(timezone.utc),
            "cancel_at_period_end": False,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        subscription = SubscriptionResponse(**data)
        
        assert subscription.id == 1
        assert str(subscription.user_id) == "123e4567-e89b-12d3-a456-426614174000"
        assert subscription.stripe_subscription_id == "sub_test123"
        assert subscription.stripe_customer_id == "cus_test123"
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert subscription.cancel_at_period_end is False
        assert subscription.created_at is not None
        assert subscription.updated_at is not None

    def test_subscription_response_optional_fields(self):
        """Test SubscriptionResponse with optional fields."""
        data = {
            "id": 1,
            "user_id": "123e4567-e89b-12d3-a456-426614174000",  # UUID as string
            "status": SubscriptionStatus.ACTIVE,
            "created_at": datetime.now(timezone.utc)
            # No optional fields
        }
        
        subscription = SubscriptionResponse(**data)
        
        assert subscription.id == 1
        assert str(subscription.user_id) == "123e4567-e89b-12d3-a456-426614174000"
        assert subscription.stripe_subscription_id is None
        assert subscription.stripe_customer_id is None
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert subscription.current_period_start is None
        assert subscription.current_period_end is None
        assert subscription.cancel_at_period_end is False
        assert subscription.created_at is not None
        assert subscription.updated_at is None


class TestPaymentResponse:
    """Test suite for PaymentResponse schema."""

    def test_payment_response_valid_data(self):
        """Test PaymentResponse with valid data."""
        data = {
            "id": 1,
            "subscription_id": 1,
            "stripe_payment_intent_id": "pi_test123",
            "amount": 29.99,
            "currency": "usd",
            "status": PaymentStatus.SUCCEEDED,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        payment = PaymentResponse(**data)
        
        assert payment.id == 1
        assert payment.subscription_id == 1
        assert payment.stripe_payment_intent_id == "pi_test123"
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED
        assert payment.created_at is not None
        assert payment.updated_at is not None

    def test_payment_response_optional_fields(self):
        """Test PaymentResponse with optional fields."""
        data = {
            "id": 1,
            "subscription_id": 1,
            "amount": 29.99,
            "currency": "usd",
            "status": PaymentStatus.SUCCEEDED,
            "created_at": datetime.now(timezone.utc)
            # No stripe_payment_intent_id or updated_at
        }
        
        payment = PaymentResponse(**data)
        
        assert payment.id == 1
        assert payment.subscription_id == 1
        assert payment.stripe_payment_intent_id is None
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED
        assert payment.created_at is not None
        assert payment.updated_at is None


class TestCreateSubscriptionRequest:
    """Test suite for CreateSubscriptionRequest schema."""

    def test_create_subscription_request_valid_data(self):
        """Test CreateSubscriptionRequest with valid data."""
        data = {"package_id": 1}
        
        request = CreateSubscriptionRequest(**data)
        
        assert request.package_id == 1

    def test_create_subscription_request_invalid_data(self):
        """Test CreateSubscriptionRequest with invalid data."""
        with pytest.raises(ValidationError):
            CreateSubscriptionRequest(package_id="invalid")  # Should be int

        with pytest.raises(ValidationError):
            CreateSubscriptionRequest()  # Missing required field


class TestCreateSubscriptionResponse:
    """Test suite for CreateSubscriptionResponse schema."""

    def test_create_subscription_response_valid_data(self):
        """Test CreateSubscriptionResponse with valid data."""
        data = {
            "subscription_id": 1,
            "client_secret": "pi_test123_secret"
        }
        
        response = CreateSubscriptionResponse(**data)
        
        assert response.subscription_id == 1
        assert response.client_secret == "pi_test123_secret"


class TestWebhookEvent:
    """Test suite for WebhookEvent schema."""

    def test_webhook_event_valid_data(self):
        """Test WebhookEvent with valid data."""
        data = {
            "id": "evt_test123",
            "type": WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            "data": {
                "object": {
                    "id": "in_test123",
                    "subscription": "sub_test123"
                }
            }
        }
        
        event = WebhookEvent(**data)
        
        assert event.id == "evt_test123"
        assert event.type == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED
        assert event.data["object"]["id"] == "in_test123"
        assert event.data["object"]["subscription"] == "sub_test123"

    def test_webhook_event_invalid_data(self):
        """Test WebhookEvent with invalid data."""
        with pytest.raises(ValidationError):
            WebhookEvent(
                id="evt_test123",
                # Missing required fields
            )


class TestSubscriptionCreate:
    """Test suite for SubscriptionCreate schema."""

    def test_subscription_create_valid_data(self):
        """Test SubscriptionCreate with valid data."""
        data = {
            "package_id": 1
        }
        
        subscription = SubscriptionCreate(**data)
        
        assert subscription.package_id == 1

    def test_subscription_create_invalid_data(self):
        """Test SubscriptionCreate with invalid data."""
        with pytest.raises(ValidationError):
            SubscriptionCreate(package_id="invalid")  # Should be int

        with pytest.raises(ValidationError):
            SubscriptionCreate()  # Missing required field




class TestPackageCreate:
    """Test suite for PackageCreate schema."""

    def test_package_create_valid_data(self):
        """Test PackageCreate with valid data."""
        data = {
            "name": "Basic Plan",
            "description": "Basic subscription plan",
            "price": Decimal("29.99"),
            "stripe_price_id": "price_test123"
        }
        
        package = PackageCreate(**data)
        
        assert package.name == "Basic Plan"
        assert package.description == "Basic subscription plan"
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id == "price_test123"

    def test_package_create_optional_fields(self):
        """Test PackageCreate with optional fields."""
        data = {
            "name": "Basic Plan",
            "price": Decimal("29.99")
            # No description or stripe_price_id
        }
        
        package = PackageCreate(**data)
        
        assert package.name == "Basic Plan"
        assert package.description is None
        assert package.price == Decimal("29.99")
        assert package.stripe_price_id is None

    def test_package_create_invalid_data(self):
        """Test PackageCreate with invalid data."""
        with pytest.raises(ValidationError):
            PackageCreate(
                name="Basic Plan",
                price="invalid"  # Should be Decimal
            )

        with pytest.raises(ValidationError):
            PackageCreate(
                price=Decimal("29.99")
                # Missing required name field
            )
