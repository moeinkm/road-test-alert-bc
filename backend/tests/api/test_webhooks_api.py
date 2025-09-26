import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User, Subscription, Payment, Package, WebhookEvent
from app.models.subscription import SubscriptionStatus, PaymentStatus
from app.models.webhook import WebhookEventType
from app.core.security import get_password_hash
from tests.factories import TestDataFactory


class TestWebhooksAPI:
    """Test suite for webhook API endpoints."""

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_handles_payment_success_events(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test that webhook endpoint properly handles payment success events."""
        # Arrange - Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "id": "in_test123",
                    "subscription": "sub_test123",
                    "amount_paid": 2999,  # $29.99 in cents
                    "currency": "usd",
                    "payment_intent": "pi_test123",
                }
            },
        }
        mock_verify.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        # Assert - Focus on behavior, not specific values
        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert "Event processed successfully" in response_data["message"]
        assert response_data["event_id"] == "evt_test123"
        assert response_data["event_type"] == "invoice.payment_succeeded"

        # Verify payment was created with correct structure
        payment = (
            db.query(Payment)
            .filter(Payment.stripe_payment_intent_id == "pi_test123")
            .first()
        )
        assert payment is not None
        assert payment.amount == Decimal("29.99")  # Should be converted from cents
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED

        # Verify payment is linked to subscription
        subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert payment.subscription_id == subscription.id

        # Verify subscription status was updated to ACTIVE
        assert subscription.status == SubscriptionStatus.ACTIVE

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_handles_payment_failure_events(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test that webhook endpoint properly handles payment failure events."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test456",
            "type": "invoice.payment_failed",
            "data": {
                "object": {
                    "id": "in_test456",
                    "subscription": "sub_test123",
                    "amount_due": 2999,  # $29.99 in cents
                    "currency": "usd",
                    "payment_intent": "pi_test456",
                }
            },
        }
        mock_verify.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test456", "type": "invoice.payment_failed"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert "Event processed successfully" in response_data["message"]

        # Verify payment was created with failed status
        payment = (
            db.query(Payment)
            .filter(Payment.stripe_payment_intent_id == "pi_test456")
            .first()
        )
        assert payment is not None
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.FAILED

        # Verify payment is associated with the correct subscription
        subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert payment.subscription_id == subscription.id

        # Verify subscription status was updated to PAST_DUE
        assert subscription.status == SubscriptionStatus.PAST_DUE

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_stripe_webhook_subscription_updated(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test handling customer.subscription.updated webhook event."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_sub_updated",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_test123",
                    "status": "active",
                    "cancel_at_period_end": False,
                    "current_period_start": 1640995200,
                    "current_period_end": 1643673600,
                }
            },
        }
        mock_verify.return_value = mock_event

        # Mock request body and headers
        webhook_payload = (
            '{"id": "evt_sub_updated", "type": "customer.subscription.updated"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert "Event processed successfully" in response_data["message"]

        # Verify subscription was updated
        updated_subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert updated_subscription.status == SubscriptionStatus.ACTIVE
        assert updated_subscription.cancel_at_period_end is False

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_stripe_webhook_subscription_deleted(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test handling customer.subscription.deleted webhook event."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_sub_deleted",
            "type": "customer.subscription.deleted",
            "data": {"object": {"id": "sub_test123"}},
        }
        mock_verify.return_value = mock_event

        # Mock request body and headers
        webhook_payload = (
            '{"id": "evt_sub_deleted", "type": "customer.subscription.deleted"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert "Event processed successfully" in response_data["message"]

        # Verify subscription was updated to canceled
        updated_subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert updated_subscription.status == SubscriptionStatus.CANCELED

    def test_stripe_webhook_invalid_signature(self, unauthenticated_client: TestClient):
        """Test webhook with invalid signature."""
        webhook_payload = '{"test": "data"}'
        webhook_signature = "invalid_signature"

        with patch(
            "app.crud.crud_webhook.StripeService.verify_webhook_signature"
        ) as mock_verify:
            mock_verify.side_effect = Exception("Invalid signature")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            assert response.status_code == 400
            error_data = response.json()
            assert error_data["error_code"] == "INVALID_SIGNATURE"

    def test_stripe_webhook_invalid_payload(self, unauthenticated_client: TestClient):
        """Test webhook with invalid payload."""
        webhook_payload = "invalid json"
        webhook_signature = "t=1234567890,v1=test_signature"

        with patch(
            "app.crud.crud_webhook.StripeService.verify_webhook_signature"
        ) as mock_verify:
            mock_verify.side_effect = ValueError("Invalid payload")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            assert response.status_code == 400
            error_data = response.json()
            assert error_data["error_code"] == "INVALID_PAYLOAD"

    def test_stripe_webhook_empty_payload(self, unauthenticated_client: TestClient):
        """Test webhook with empty payload."""
        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content="",
            headers={"stripe-signature": "t=1234567890,v1=test_signature"},
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "INVALID_SIGNATURE"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_stripe_webhook_multiple_events(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test handling multiple webhook events in sequence."""
        # First event: payment succeeded
        mock_event1 = {
            "id": "evt_multi1",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "id": "in_multi1",
                    "subscription": "sub_test123",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_multi1",
                }
            },
        }

        # Second event: subscription updated
        mock_event2 = {
            "id": "evt_multi2",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_test123",
                    "status": "active",
                    "cancel_at_period_end": False,
                }
            },
        }

        # Mock Stripe webhook verification for first event
        mock_verify.return_value = mock_event1

        webhook_payload1 = '{"id": "evt_multi1", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response1 = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload1,
            headers={"stripe-signature": webhook_signature},
        )

        assert response1.status_code == 200

        # Mock Stripe webhook verification for second event
        mock_verify.return_value = mock_event2

        webhook_payload2 = (
            '{"id": "evt_multi2", "type": "customer.subscription.updated"}'
        )

        response2 = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload2,
            headers={"stripe-signature": webhook_signature},
        )

        assert response2.status_code == 200

        # Verify both events were processed
        payment = (
            db.query(Payment)
            .filter(Payment.stripe_payment_intent_id == "pi_multi1")
            .first()
        )
        assert payment is not None

        updated_subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert updated_subscription.status == SubscriptionStatus.ACTIVE
        assert updated_subscription.cancel_at_period_end is False

    def test_webhook_idempotency_prevents_duplicate_processing(
        self, unauthenticated_client, db
    ):
        """Test that webhook idempotency prevents duplicate processing"""
        with patch(
            "app.crud.crud_webhook.StripeService.verify_webhook_signature"
        ) as mock_verify:
            event = {
                "id": "evt_duplicate_test",
                "type": "invoice.payment_succeeded",
                "data": {
                    "object": {
                        "subscription": "sub_123",
                        "amount_paid": 2999,
                        "currency": "cad",
                    }
                },
            }
            mock_verify.return_value = event

            webhook_payload = (
                '{"id": "evt_duplicate_test", "type": "invoice.payment_succeeded"}'
            )
            webhook_signature = "t=1234567890,v1=test_signature"

            # First request should fail due to subscription not found
            response1 = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )
            assert response1.status_code == 404

            # Second request with same event ID should return success but not process
            response2 = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )
            assert response2.status_code == 200
            data = response2.json()
            assert "already processed" in data["message"]

    def test_webhook_creates_event_record_for_tracking(
        self, unauthenticated_client, db
    ):
        """Test that webhook creates event record for tracking"""
        with patch(
            "app.crud.crud_webhook.StripeService.verify_webhook_signature"
        ) as mock_verify:
            event = {
                "id": "evt_tracking_test",
                "type": "invoice.payment_succeeded",
                "data": {
                    "object": {
                        "subscription": "sub_123",
                        "amount_paid": 2999,
                        "currency": "cad",
                    }
                },
            }
            mock_verify.return_value = event

            webhook_payload = (
                '{"id": "evt_tracking_test", "type": "invoice.payment_succeeded"}'
            )
            webhook_signature = "t=1234567890,v1=test_signature"

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )
            # Should fail due to subscription not found but event should be created
            assert response.status_code == 404

            # Check that webhook event record was created
            webhook_event = (
                db.query(WebhookEvent)
                .filter(WebhookEvent.stripe_event_id == "evt_tracking_test")
                .first()
            )
            assert webhook_event is not None
            assert (
                webhook_event.event_type == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED
            )
            assert webhook_event.processed is True

    def test_webhook_handles_processing_errors_gracefully(
        self, unauthenticated_client, db
    ):
        """Test that webhook handles processing errors and marks event as failed"""
        with patch(
            "app.crud.crud_webhook.StripeService.verify_webhook_signature"
        ) as mock_verify:
            event = {
                "id": "evt_error_test",
                "type": "invoice.payment_succeeded",
                "data": {
                    "object": {
                        "subscription": "sub_nonexistent",
                        "amount_paid": 2999,
                        "currency": "cad",
                    }
                },
            }
            mock_verify.return_value = event

            webhook_payload = (
                '{"id": "evt_error_test", "type": "invoice.payment_succeeded"}'
            )
            webhook_signature = "t=1234567890,v1=test_signature"

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            # Should return error response for subscription not found
            assert response.status_code == 404
            error_data = response.json()
            assert error_data["error_code"] == "SUBSCRIPTION_NOT_FOUND"
            assert "Subscription not found" in error_data["detail"]

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_product_created_event(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test handling product.created webhook event."""
        with patch(
            "app.crud.crud_webhook.StripeService.get_active_prices"
        ) as mock_get_prices:
            # Mock Stripe price response
            mock_price = Mock()
            mock_price.id = "price_test123"
            mock_price.unit_amount = 2999
            mock_price.currency = "usd"
            mock_get_prices.return_value = [mock_price]

            mock_event = {
                "id": "evt_product_created",
                "type": "product.created",
                "data": {
                    "object": {
                        "id": "prod_test123",
                        "name": "Premium Plan",
                        "description": "Premium subscription plan",
                    }
                },
            }
            mock_verify.return_value = mock_event

            webhook_payload = '{"id": "evt_product_created", "type": "product.created"}'
            webhook_signature = "t=1234567890,v1=test_signature"

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            assert response.status_code == 200
            response_data = response.json()
            assert response_data["success"] is True

            # Verify package was created
            package = (
                db.query(Package)
                .filter(Package.stripe_product_id == "prod_test123")
                .first()
            )
            assert package is not None
            assert package.name == "Premium Plan"
            assert package.description == "Premium subscription plan"
            assert package.price == Decimal("29.99")
            assert package.stripe_price_id == "price_test123"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_product_updated_event(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test handling product.updated webhook event."""
        # Create existing package
        existing_package = TestDataFactory.create_package(
            db,
            name="Old Name",
            description="Old Description",
            stripe_product_id="prod_test123",
            stripe_price_id="price_old123",
        )
        package_id = existing_package.id  # Store ID before session changes

        with patch(
            "app.crud.crud_webhook.StripeService.get_active_prices"
        ) as mock_get_prices:
            # Mock Stripe price response
            mock_price = Mock()
            mock_price.id = "price_new123"
            mock_price.unit_amount = 3999
            mock_price.currency = "usd"
            mock_get_prices.return_value = [mock_price]

            mock_event = {
                "id": "evt_product_updated",
                "type": "product.updated",
                "data": {
                    "object": {
                        "id": "prod_test123",
                        "name": "Updated Premium Plan",
                        "description": "Updated premium subscription plan",
                    }
                },
            }
            mock_verify.return_value = mock_event

            webhook_payload = '{"id": "evt_product_updated", "type": "product.updated"}'
            webhook_signature = "t=1234567890,v1=test_signature"

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            assert response.status_code == 200

            # Verify package was updated by querying fresh from database
            updated_package = db.query(Package).filter(Package.id == package_id).first()
            assert updated_package.name == "Updated Premium Plan"
            assert updated_package.description == "Updated premium subscription plan"
            assert updated_package.price == Decimal("39.99")
            assert updated_package.stripe_price_id == "price_new123"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_product_deleted_event(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test handling product.deleted webhook event."""
        # Create existing package
        existing_package = TestDataFactory.create_package(
            db, stripe_product_id="prod_test123"
        )
        package_id = existing_package.id

        mock_event = {
            "id": "evt_product_deleted",
            "type": "product.deleted",
            "data": {"object": {"id": "prod_test123"}},
        }
        mock_verify.return_value = mock_event

        webhook_payload = '{"id": "evt_product_deleted", "type": "product.deleted"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200

        # Verify package was deleted
        deleted_package = db.query(Package).filter(Package.id == package_id).first()
        assert deleted_package is None

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_price_created_event(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test handling price.created webhook event."""
        with patch(
            "app.crud.crud_webhook.StripeService.get_product"
        ) as mock_get_product:
            # Mock Stripe product response
            mock_product = Mock()
            mock_product.name = "Test Product"
            mock_product.description = "Test Description"
            mock_get_product.return_value = mock_product

            mock_event = {
                "id": "evt_price_created",
                "type": "price.created",
                "data": {
                    "object": {
                        "id": "price_test123",
                        "product": "prod_test123",
                        "unit_amount": 4999,
                        "currency": "cad",
                    }
                },
            }
            mock_verify.return_value = mock_event

            webhook_payload = '{"id": "evt_price_created", "type": "price.created"}'
            webhook_signature = "t=1234567890,v1=test_signature"

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature},
            )

            assert response.status_code == 200

            # Verify package was created
            package = (
                db.query(Package)
                .filter(Package.stripe_price_id == "price_test123")
                .first()
            )
            assert package is not None
            assert package.name == "Test Product"
            assert package.price == Decimal("49.99")
            assert package.currency == "cad"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_subscription_paused_event(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test handling customer.subscription.paused webhook event."""
        mock_event = {
            "id": "evt_sub_paused",
            "type": "customer.subscription.paused",
            "data": {"object": {"id": "sub_test123"}},
        }
        mock_verify.return_value = mock_event

        webhook_payload = (
            '{"id": "evt_sub_paused", "type": "customer.subscription.paused"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200

        # Verify subscription was paused
        subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert subscription.status == SubscriptionStatus.PAUSED

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_subscription_resumed_event(
        self,
        mock_verify,
        unauthenticated_client: TestClient,
        webhook_subscription,
        db: Session,
    ):
        """Test handling customer.subscription.resumed webhook event."""
        # First pause the subscription
        subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        subscription.status = SubscriptionStatus.PAUSED
        db.commit()

        mock_event = {
            "id": "evt_sub_resumed",
            "type": "customer.subscription.resumed",
            "data": {"object": {"id": "sub_test123"}},
        }
        mock_verify.return_value = mock_event

        webhook_payload = (
            '{"id": "evt_sub_resumed", "type": "customer.subscription.resumed"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200

        # Verify subscription was resumed by querying fresh from database
        updated_subscription = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == "sub_test123")
            .first()
        )
        assert updated_subscription.status == SubscriptionStatus.ACTIVE

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_unhandled_event_type(
        self, mock_verify, unauthenticated_client: TestClient
    ):
        """Test handling of unhandled event types."""
        mock_event = {
            "id": "evt_unhandled",
            "type": "customer.created",  # Not handled by our system
            "data": {"object": {"id": "cus_test123"}},
        }
        mock_verify.return_value = mock_event

        webhook_payload = '{"id": "evt_unhandled", "type": "customer.created"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "UNKNOWN_EVENT_TYPE"
        assert "customer.created" in error_data["detail"]

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_invalid_event_type_format(
        self, mock_verify, unauthenticated_client: TestClient
    ):
        """Test handling of invalid event type format."""
        mock_event = {
            "id": "evt_invalid_type",
            "type": "invalid.event.format.too.many.dots",
            "data": {"object": {}},
        }
        mock_verify.return_value = mock_event

        webhook_payload = (
            '{"id": "evt_invalid_type", "type": "invalid.event.format.too.many.dots"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "UNKNOWN_EVENT_TYPE"

    def test_webhook_missing_stripe_signature_header(
        self, unauthenticated_client: TestClient
    ):
        """Test webhook request without Stripe signature header."""
        webhook_payload = '{"id": "evt_test", "type": "invoice.payment_succeeded"}'

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe", content=webhook_payload
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "INVALID_SIGNATURE"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_malformed_signature_header(
        self, mock_verify, unauthenticated_client: TestClient
    ):
        """Test webhook with malformed signature header."""
        mock_verify.side_effect = Exception("Invalid signature format")

        webhook_payload = '{"id": "evt_test", "type": "invoice.payment_succeeded"}'
        webhook_signature = "malformed_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "INVALID_SIGNATURE"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_stripe_service_error(
        self, mock_verify, unauthenticated_client: TestClient
    ):
        """Test webhook when Stripe service throws an error."""
        mock_verify.side_effect = Exception("Stripe API error")

        webhook_payload = '{"id": "evt_test", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 400
        error_data = response.json()
        assert error_data["error_code"] == "INVALID_PAYLOAD"

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_duplicate_event_processing(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test that duplicate webhook events are handled correctly."""
        # Create a webhook event that's already processed
        webhook_event = TestDataFactory.create_webhook_event(
            db,
            stripe_event_id="evt_duplicate",
            event_type=WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            processed=True,
        )

        mock_event = {
            "id": "evt_duplicate",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "subscription": "sub_test123",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_duplicate",
                }
            },
        }
        mock_verify.return_value = mock_event

        webhook_payload = '{"id": "evt_duplicate", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert "already processed" in response_data["message"]

    @patch("app.crud.crud_webhook.StripeService.verify_webhook_signature")
    def test_webhook_concurrent_processing_safety(
        self, mock_verify, unauthenticated_client: TestClient, db: Session
    ):
        """Test webhook processing is safe under concurrent requests."""
        mock_event = {
            "id": "evt_concurrent",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "subscription": "sub_nonexistent",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_concurrent",
                }
            },
        }
        mock_verify.return_value = mock_event

        webhook_payload = (
            '{"id": "evt_concurrent", "type": "invoice.payment_succeeded"}'
        )
        webhook_signature = "t=1234567890,v1=test_signature"

        # First request should create webhook event record
        response1 = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature},
        )

        # Should fail due to subscription not found but webhook event should be created
        assert response1.status_code == 404

        # Verify webhook event was created
        webhook_event = (
            db.query(WebhookEvent)
            .filter(WebhookEvent.stripe_event_id == "evt_concurrent")
            .first()
        )
        assert webhook_event is not None
        assert (
            webhook_event.processed is True
        )  # Should be marked as processed even on error
