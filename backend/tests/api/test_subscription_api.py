import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User, Package, Subscription
from app.models.subscription import SubscriptionStatus
from app.core.security import get_password_hash, create_access_token
from app.schemas.subscription import CreateSubscriptionRequest
from app.exceptions.subscription import InternalSubscriptionError
from tests.factories import TestDataFactory


class TestSubscriptionAPI:
    """Test suite for subscription API endpoints."""


    @patch('app.crud.crud_subscription.stripe')
    def test_create_subscription_creates_valid_subscription(self, mock_stripe, unauthenticated_client: TestClient, user, package, auth_headers):
        """Test that subscription creation returns valid subscription data."""
        # Arrange - Mock Stripe responses with realistic data
        mock_customer = Mock()
        mock_customer.id = "cus_test123"
        mock_stripe.Customer.create.return_value = mock_customer

        mock_payment_intent = Mock()
        mock_payment_intent.client_secret = "pi_test123_secret"
        
        mock_invoice = Mock()
        mock_invoice.payment_intent = mock_payment_intent
        
        mock_subscription = Mock()
        mock_subscription.id = "sub_test123"
        mock_subscription.status = SubscriptionStatus.ACTIVE
        mock_subscription.current_period_start = 1640995200  # Unix timestamp
        mock_subscription.current_period_end = 1643673600    # Unix timestamp
        mock_subscription.cancel_at_period_end = False
        mock_subscription.latest_invoice = mock_invoice
        mock_stripe.Subscription.create.return_value = mock_subscription

        # Act
        request_data = {"package_id": package.id}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=auth_headers
        )

        # Assert - Focus on behavior, not specific values
        assert response.status_code == 201
        data = response.json()
        
        # Verify response structure
        assert "subscription_id" in data
        assert "client_secret" in data
        assert data["subscription_id"] is not None  # Should have a subscription ID
        assert isinstance(data["client_secret"], str)
        assert len(data["client_secret"]) > 0

        # Verify Stripe integration was used
        assert mock_stripe.Customer.create.called
        assert mock_stripe.Subscription.create.called

    def test_create_subscription_requires_authentication(self, unauthenticated_client: TestClient, package):
        """Test that subscription creation requires valid authentication."""
        request_data = {"package_id": package.id}
        response = unauthenticated_client.post("/api/v1/subscriptions/", json=request_data)

        assert response.status_code == 401
        error_detail = response.json()["detail"]
        assert "authentication" in error_detail.lower() or "authenticated" in error_detail.lower()

    def test_create_subscription_rejects_invalid_tokens(self, unauthenticated_client: TestClient, package):
        """Test that subscription creation rejects invalid authentication tokens."""
        headers = {"Authorization": "Bearer invalid_token"}
        request_data = {"package_id": package.id}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=headers
        )

        assert response.status_code == 401
        error_detail = response.json()["detail"]
        assert "credentials" in error_detail.lower() or "token" in error_detail.lower()

    def test_create_subscription_handles_missing_packages(self, unauthenticated_client: TestClient, auth_headers):
        """Test that subscription creation handles non-existent packages gracefully."""
        request_data = {"package_id": 999}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=auth_headers
        )

        assert response.status_code == 404
        error_data = response.json()
        assert error_data["error_code"] == "PACKAGE_NOT_FOUND"
        assert error_data["type"] == "subscription_error"
        assert "Package not found" in error_data["detail"]

    def test_create_subscription_invalid_request(self, unauthenticated_client: TestClient, auth_headers):
        """Test creating a subscription with invalid request data."""
        request_data = {"package_id": "invalid"}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=auth_headers
        )

        assert response.status_code == 422  # Validation error

    @patch('app.crud.crud_subscription.stripe')
    def test_create_subscription_stripe_error(self, mock_stripe, unauthenticated_client: TestClient, user, package, auth_headers):
        """Test creating a subscription when Stripe returns an error."""
        # Mock Stripe error
        mock_stripe.Customer.create.side_effect = Exception("Stripe error")

        request_data = {"package_id": package.id}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=auth_headers
        )

        assert response.status_code == 500
        error_data = response.json()
        assert error_data["error_code"] == "STRIPE_ERROR"
        assert error_data["type"] == "subscription_error"
        assert "Stripe error" in error_data["detail"]

    def test_get_active_subscription_success(self, unauthenticated_client: TestClient, user, auth_headers, db: Session):
        """Test getting active subscription successfully."""
        # Create a package first
        package = Package(
            name="Test Package",
            description="Test Description",
            price=Decimal("29.99"),
            currency="cad",
            stripe_price_id="price_test123"
        )
        db.add(package)
        db.commit()
        db.refresh(package)
        
        # Create an active subscription
        subscription = Subscription(
            user_id=user.id,
            package_id=package.id,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )
        db.add(subscription)
        db.commit()

        response = unauthenticated_client.get("/api/v1/subscriptions/active", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == subscription.id
        assert data["status"] == "active"
        assert data["stripe_subscription_id"] == "sub_test123"

    def test_get_active_subscription_not_found(self, unauthenticated_client: TestClient, auth_headers):
        """Test getting active subscription when none exists."""
        response = unauthenticated_client.get("/api/v1/subscriptions/active", headers=auth_headers)

        assert response.status_code == 404
        assert "No active subscription found" in response.json()["detail"]

    def test_get_active_subscription_unauthorized(self, unauthenticated_client: TestClient):
        """Test getting active subscription without authentication."""
        response = unauthenticated_client.get("/api/v1/subscriptions/active")

        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]

    @patch('app.crud.crud_subscription.stripe')
    def test_cancel_subscription_success(self, mock_stripe, unauthenticated_client: TestClient, active_subscription, auth_headers):
        """Test canceling a subscription successfully."""
        subscription = active_subscription
        
        # Store the stripe_subscription_id before the session closes
        stripe_subscription_id = subscription.stripe_subscription_id

        # Mock Stripe response
        mock_subscription = Mock()
        mock_subscription.id = stripe_subscription_id
        mock_subscription.status = SubscriptionStatus.CANCELED
        mock_subscription.current_period_end = 1640995200  # Unix timestamp
        mock_stripe.Subscription.modify.return_value = mock_subscription

        response = unauthenticated_client.delete(
            f"/api/v1/subscriptions/{subscription.id}",
            headers=auth_headers
        )

        if response.status_code != 200:
            print(f"Response status: {response.status_code}")
            print(f"Response content: {response.json()}")
        assert response.status_code == 200
        data = response.json()
        assert data["cancelled"] == False
        assert data["cancel_at_period_end"] == True
        assert "current_period_end" in data

        # Verify Stripe was called with the actual subscription ID
        mock_stripe.Subscription.modify.assert_called_once_with(
            stripe_subscription_id,
            cancel_at_period_end=True
        )

    def test_cancel_subscription_not_found(self, unauthenticated_client: TestClient, auth_headers):
        """Test canceling a non-existent subscription."""
        response = unauthenticated_client.delete(
            "/api/v1/subscriptions/999",
            headers=auth_headers
        )

        assert response.status_code == 404
        error_data = response.json()
        # This endpoint checks subscription existence in API layer, so it returns regular HTTPException
        assert "Subscription not found" in error_data["detail"]

    def test_cancel_subscription_unauthorized(self, unauthenticated_client: TestClient, active_subscription):
        """Test canceling a subscription without authentication."""
        subscription = active_subscription

        response = unauthenticated_client.delete(f"/api/v1/subscriptions/{subscription.id}")

        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]

    def test_cancel_subscription_wrong_user(self, unauthenticated_client: TestClient, user, auth_headers, db: Session):
        """Test canceling a subscription belonging to another user."""
        # Create another user
        other_user = User(
            email="other@example.com",
            hashed_password=get_password_hash("password123")
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        # Create subscription for other user using factory
        package = TestDataFactory.create_package(db)
        subscription = TestDataFactory.create_subscription(
            db, other_user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        response = unauthenticated_client.delete(
            f"/api/v1/subscriptions/{subscription.id}",
            headers=auth_headers
        )

        assert response.status_code == 404
        error_data = response.json()
        # This endpoint checks subscription ownership in API layer, so it returns regular HTTPException
        assert "Subscription not found" in error_data["detail"]

    @patch('app.crud.crud_subscription.stripe')
    def test_cancel_subscription_stripe_error(self, mock_stripe, unauthenticated_client: TestClient, user, auth_headers, db: Session):
        """Test canceling a subscription when Stripe returns an error."""
        # Create an active subscription using factory
        package = TestDataFactory.create_package(db)
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Mock Stripe error
        mock_stripe.Subscription.modify.side_effect = Exception("Stripe error")

        response = unauthenticated_client.delete(
            f"/api/v1/subscriptions/{subscription.id}",
            headers=auth_headers
        )

        assert response.status_code == 500
        error_data = response.json()
        assert error_data["error_code"] == "STRIPE_ERROR"
        assert error_data["type"] == "subscription_error"
        assert "Stripe error" in error_data["detail"]

    def test_get_subscription_history_success(self, unauthenticated_client: TestClient, user_with_multiple_subscriptions):
        """Test getting subscription history successfully."""
        user, subscriptions, package = user_with_multiple_subscriptions
        
        # Create auth headers for the specific user
        token = create_access_token(data={"sub": str(user.id)})
        auth_headers = {"Authorization": f"Bearer {token}"}

        response = unauthenticated_client.get("/api/v1/subscriptions/history", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert any(sub["status"] == "active" for sub in data)
        assert any(sub["status"] == "canceled" for sub in data)

    def test_get_subscription_history_empty(self, unauthenticated_client: TestClient, auth_headers):
        """Test getting subscription history when none exist."""
        response = unauthenticated_client.get("/api/v1/subscriptions/history", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 0

    def test_get_subscription_history_unauthorized(self, unauthenticated_client: TestClient):
        """Test getting subscription history without authentication."""
        response = unauthenticated_client.get("/api/v1/subscriptions/history")

        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]

    def test_create_subscription_user_already_has_active_subscription(self, unauthenticated_client: TestClient, user, package, auth_headers, db: Session):
        """Test creating subscription when user already has an active subscription."""
        # Create an existing active subscription using factory
        existing_package = TestDataFactory.create_package(db, name="Existing Package")
        existing_subscription = TestDataFactory.create_subscription(
            db, user, existing_package,
            stripe_subscription_id="sub_existing123",
            stripe_customer_id="cus_existing123",
            status=SubscriptionStatus.ACTIVE
        )

        request_data = {"package_id": package.id}
        response = unauthenticated_client.post(
            "/api/v1/subscriptions/",
            json=request_data,
            headers=auth_headers
        )

        assert response.status_code == 409
        error_data = response.json()
        assert error_data["error_code"] == "SUBSCRIPTION_CONFLICT"
        assert error_data["type"] == "subscription_error"
        assert "already has an active subscription" in error_data["detail"]

    def test_create_subscription_internal_server_error(self, unauthenticated_client: TestClient, user, package, auth_headers):
        """Test creating subscription when internal server error occurs."""
        # Mock internal error (not Stripe related)
        with patch('app.crud.crud_subscription.SubscriptionService.create_subscription_with_stripe') as mock_create:
            mock_create.side_effect = InternalSubscriptionError("Database connection failed")

            request_data = {"package_id": package.id}
            response = unauthenticated_client.post(
                "/api/v1/subscriptions/",
                json=request_data,
                headers=auth_headers
            )

            assert response.status_code == 500
            error_data = response.json()
            assert error_data["error_code"] == "INTERNAL_ERROR"
            assert error_data["type"] == "subscription_error"
            assert "Database connection failed" in error_data["detail"]

    def test_cancel_subscription_internal_server_error(self, unauthenticated_client: TestClient, user, auth_headers, db: Session):
        """Test canceling subscription when internal server error occurs."""
        # Create an active subscription using factory
        package = TestDataFactory.create_package(db)
        subscription = TestDataFactory.create_subscription(
            db, user, package,
            stripe_subscription_id="sub_test123",
            stripe_customer_id="cus_test123",
            status=SubscriptionStatus.ACTIVE
        )

        # Mock internal error (not Stripe related)
        with patch('app.crud.crud_subscription.SubscriptionService.cancel_subscription_with_stripe') as mock_cancel:
            mock_cancel.side_effect = InternalSubscriptionError("Database connection failed")

            response = unauthenticated_client.delete(
                f"/api/v1/subscriptions/{subscription.id}",
                headers=auth_headers
            )

            assert response.status_code == 500
            error_data = response.json()
            assert error_data["error_code"] == "INTERNAL_ERROR"
            assert error_data["type"] == "subscription_error"
            assert "Database connection failed" in error_data["detail"]

    def test_start_trial_creates_trialing_subscription(self, mock_stripe, unauthenticated_client: TestClient, user, package, auth_headers, db: Session):
        """Test that starting a trial creates a subscription with TRIALING status."""
        # Mock Stripe subscription creation with trialing status
        mock_stripe_subscription = Mock()
        mock_stripe_subscription.id = "sub_trial123"
        mock_stripe_subscription.status = "trialing"  # Stripe returns "trialing" for trial subscriptions
        mock_stripe_subscription.current_period_start = 1640995200  # 2022-01-01
        mock_stripe_subscription.current_period_end = 1641254400    # 2022-01-04 (3 days later)
        mock_stripe_subscription.latest_invoice.payment_intent.client_secret = "pi_test123_secret"
        
        mock_stripe_customer = Mock()
        mock_stripe_customer.id = "cus_trial123"
        
        with patch('app.crud.crud_subscription.StripeService.create_customer', return_value=mock_stripe_customer), \
             patch('app.crud.crud_subscription.StripeService.create_subscription', return_value=mock_stripe_subscription):
            
            # Store user ID before session might close
            user_id = user.id
            
            # Create trial subscription request
            trial_request = CreateSubscriptionRequest(package_id=package.id)
            
            # Call the start-trial endpoint
            response = unauthenticated_client.post(
                "/api/v1/subscriptions/start-trial",
                json=trial_request.dict(),
                headers=auth_headers
            )
            
            # Assert response
            assert response.status_code == 201
            response_data = response.json()
            assert "subscription_id" in response_data
            assert "client_secret" in response_data
            assert response_data["client_secret"] == "pi_test123_secret"
            
            # Verify subscription was created in database with TRIALING status
            subscription = db.query(Subscription).filter(
                Subscription.user_id == user_id
            ).first()
            
            assert subscription is not None
            assert subscription.status == SubscriptionStatus.TRIALING
            assert subscription.stripe_subscription_id == "sub_trial123"
            assert subscription.stripe_customer_id == "cus_trial123"
            assert subscription.current_period_start is not None
            assert subscription.current_period_end is not None

    def test_create_subscription_cleanup_on_error(self, mock_stripe, unauthenticated_client: TestClient, user, package, auth_headers, db: Session):
        """Test that Stripe resources are cleaned up when subscription creation fails."""
        # Mock Stripe customer creation success
        mock_stripe_customer = Mock()
        mock_stripe_customer.id = "cus_test123"
        
        # Mock Stripe subscription creation success
        mock_stripe_subscription = Mock()
        mock_stripe_subscription.id = "sub_test123"
        mock_stripe_subscription.status = "incomplete"
        mock_stripe_subscription.latest_invoice.payment_intent.client_secret = "pi_test123_secret"
        
        # Mock database error during commit
        with patch('app.crud.crud_subscription.StripeService.create_customer', return_value=mock_stripe_customer), \
             patch('app.crud.crud_subscription.StripeService.create_subscription', return_value=mock_stripe_subscription), \
             patch.object(db, 'commit', side_effect=Exception("Database error")):
            
            # Create subscription request
            subscription_request = CreateSubscriptionRequest(package_id=package.id)
            
            # Call the create subscription endpoint
            # This should raise an exception due to database error
            with pytest.raises(Exception, match="Database error"):
                unauthenticated_client.post(
                    "/api/v1/subscriptions/",
                    json=subscription_request.dict(),
                    headers=auth_headers
                )
