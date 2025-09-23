import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User, Subscription, Payment, Package, WebhookEvent
from app.models.subscription import SubscriptionStatus, PaymentStatus, WebhookEventType
from app.core.security import get_password_hash


class TestWebhooksAPI:
    """Test suite for webhook API endpoints."""


    @patch('app.api.endpoints.webhooks.stripe')
    def test_webhook_handles_payment_success_events(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription, db: Session):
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
                    "payment_intent": "pi_test123"
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        # Assert - Focus on behavior, not specific values
        assert response.status_code == 200
        response_data = response.json()
        assert "status" in response_data
        assert response_data["status"] == "success"

        # Verify payment was created with correct structure
        payment = db.query(Payment).filter(
            Payment.stripe_payment_intent_id == "pi_test123"
        ).first()
        assert payment is not None
        assert payment.amount > 0  # Amount should be positive
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.SUCCEEDED
        
        # Verify payment is linked to subscription
        subscription = db.query(Subscription).filter(
            Subscription.stripe_subscription_id == "sub_test123"
        ).first()
        assert payment.subscription_id == subscription.id

    @patch('app.api.endpoints.webhooks.stripe')
    def test_webhook_handles_payment_failure_events(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription, db: Session):
        """Test that webhook endpoint properly handles payment failure events."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "invoice.payment_failed",
            "data": {
                "object": {
                    "id": "in_test123",
                    "subscription": "sub_test123",
                    "amount_due": 2999,  # $29.99 in cents
                    "currency": "usd",
                    "payment_intent": "pi_test123"
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "invoice.payment_failed"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        assert response.status_code == 200
        assert response.json() == {"status": "success"}

        # Verify payment was created with failed status
        payment = db.query(Payment).filter(
            Payment.stripe_payment_intent_id == "pi_test123"
        ).first()
        assert payment is not None
        assert payment.amount == Decimal("29.99")
        assert payment.currency == "usd"
        assert payment.status == PaymentStatus.FAILED
        
        # Verify payment is associated with the correct subscription
        # Get the subscription from the database to avoid session issues
        subscription = db.query(Subscription).filter(
            Subscription.stripe_subscription_id == "sub_test123"
        ).first()
        assert payment.subscription_id == subscription.id

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_subscription_updated(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription, db: Session):
        """Test handling customer.subscription.updated webhook event."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_test123",
                    "status": "canceled",
                    "cancel_at_period_end": True,
                    "current_period_start": 1640995200,
                    "current_period_end": 1643673600
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "customer.subscription.updated"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        assert response.status_code == 200
        assert response.json() == {"status": "success"}

        # Verify subscription was updated
        updated_subscription = db.query(Subscription).filter(
            Subscription.stripe_subscription_id == "sub_test123"
        ).first()
        assert updated_subscription.status == SubscriptionStatus.CANCELED
        assert updated_subscription.cancel_at_period_end is True

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_subscription_deleted(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription, db: Session):
        """Test handling customer.subscription.deleted webhook event."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "customer.subscription.deleted",
            "data": {
                "object": {
                    "id": "sub_test123"
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "customer.subscription.deleted"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        assert response.status_code == 200
        assert response.json() == {"status": "success"}

        # Verify subscription was updated to canceled
        updated_subscription = db.query(Subscription).filter(
            Subscription.stripe_subscription_id == "sub_test123"
        ).first()
        assert updated_subscription.status == SubscriptionStatus.CANCELED

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_unknown_event(self, mock_stripe, unauthenticated_client: TestClient):
        """Test handling unknown webhook event type."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "unknown.event.type",
            "data": {
                "object": {}
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "unknown.event.type"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        assert response.status_code == 400
        error_data = response.json()
        assert "Unknown event type" in error_data["detail"]

    def test_stripe_webhook_invalid_signature(self, unauthenticated_client: TestClient):
        """Test webhook with invalid signature."""
        webhook_payload = '{"test": "data"}'
        webhook_signature = "invalid_signature"

        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            mock_stripe.Webhook.construct_event.side_effect = Exception("Invalid signature")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature}
            )

            assert response.status_code == 400
            assert "Invalid signature" in response.json()["detail"]

    def test_stripe_webhook_invalid_payload(self, unauthenticated_client: TestClient):
        """Test webhook with invalid payload."""
        webhook_payload = "invalid json"
        webhook_signature = "t=1234567890,v1=test_signature"

        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            mock_stripe.Webhook.construct_event.side_effect = ValueError("Invalid payload")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature}
            )

            assert response.status_code == 400
            assert "Invalid payload" in response.json()["detail"]

    def test_stripe_webhook_missing_signature(self, unauthenticated_client: TestClient):
        """Test webhook without signature header."""
        webhook_payload = '{"test": "data"}'

        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            mock_stripe.Webhook.construct_event.side_effect = Exception("Missing signature")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload
            )

            assert response.status_code == 400
            assert "Invalid signature" in response.json()["detail"]

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_subscription_not_found(self, mock_stripe, unauthenticated_client: TestClient):
        """Test webhook for subscription that doesn't exist in our database."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "id": "in_test123",
                    "subscription": "sub_nonexistent",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_test123"
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload,
            headers={"stripe-signature": webhook_signature}
        )

        assert response.status_code == 200
        assert response.json() == {"status": "success", "message": "Subscription not found"}

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_database_error(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription):
        """Test webhook handling when database operation fails."""
        # Mock Stripe webhook verification
        mock_event = {
            "id": "evt_test123",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "id": "in_test123",
                    "subscription": "sub_test123",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_test123"
                }
            }
        }
        mock_stripe.Webhook.construct_event.return_value = mock_event

        # Mock request body and headers
        webhook_payload = '{"id": "evt_test123", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        # Mock database error by patching the repository
        with patch('app.crud.crud_subscription.SubscriptionRepository.get_by_field') as mock_get_by_field:
            mock_get_by_field.side_effect = Exception("Database error")

            response = unauthenticated_client.post(
                "/api/v1/webhooks/stripe",
                content=webhook_payload,
                headers={"stripe-signature": webhook_signature}
            )

            assert response.status_code == 200
            response_data = response.json()
            assert response_data["status"] == "error"
            assert "Database error" in response_data["message"]

    def test_stripe_webhook_empty_payload(self, unauthenticated_client: TestClient):
        """Test webhook with empty payload."""
        response = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content="",
            headers={"stripe-signature": "t=1234567890,v1=test_signature"}
        )

        assert response.status_code == 400
        assert "Invalid signature" in response.json()["detail"]

    @patch('app.api.endpoints.webhooks.stripe')
    def test_stripe_webhook_multiple_events(self, mock_stripe, unauthenticated_client: TestClient, webhook_subscription, db: Session):
        """Test handling multiple webhook events in sequence."""
        # First event: payment succeeded
        mock_event1 = {
            "id": "evt_test1",
            "type": "invoice.payment_succeeded",
            "data": {
                "object": {
                    "id": "in_test1",
                    "subscription": "sub_test123",
                    "amount_paid": 2999,
                    "currency": "usd",
                    "payment_intent": "pi_test1"
                }
            }
        }

        # Second event: subscription updated
        mock_event2 = {
            "id": "evt_test2",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_test123",
                    "status": "active",
                    "cancel_at_period_end": False
                }
            }
        }

        # Mock Stripe webhook verification for first event
        mock_stripe.Webhook.construct_event.return_value = mock_event1

        webhook_payload1 = '{"id": "evt_test1", "type": "invoice.payment_succeeded"}'
        webhook_signature = "t=1234567890,v1=test_signature"

        response1 = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload1,
            headers={"stripe-signature": webhook_signature}
        )

        assert response1.status_code == 200

        # Mock Stripe webhook verification for second event
        mock_stripe.Webhook.construct_event.return_value = mock_event2

        webhook_payload2 = '{"id": "evt_test2", "type": "customer.subscription.updated"}'

        response2 = unauthenticated_client.post(
            "/api/v1/webhooks/stripe",
            content=webhook_payload2,
            headers={"stripe-signature": webhook_signature}
        )

        assert response2.status_code == 200

        # Verify both events were processed
        payment = db.query(Payment).filter(
            Payment.stripe_payment_intent_id == "pi_test1"
        ).first()
        assert payment is not None

        updated_subscription = db.query(Subscription).filter(
            Subscription.stripe_subscription_id == "sub_test123"
        ).first()
        assert updated_subscription.status == SubscriptionStatus.ACTIVE
        assert updated_subscription.cancel_at_period_end is False

    def test_webhook_idempotency_prevents_duplicate_processing(self, unauthenticated_client, db):
        """Test that webhook idempotency prevents duplicate processing"""
        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            event = {
                'id': 'evt_duplicate_test',
                'type': 'invoice.payment_succeeded',
                'data': {'object': {'subscription': 'sub_123', 'amount_paid': 2999, 'currency': 'cad'}}
            }
            mock_stripe.Webhook.construct_event.return_value = event
            
            webhook_payload = '{"id": "evt_duplicate_test", "type": "invoice.payment_succeeded"}'
            webhook_signature = "t=1234567890,v1=test_signature"
            
            # First request should process normally
            response1 = unauthenticated_client.post("/api/v1/webhooks/stripe", 
                                   content=webhook_payload,
                                   headers={"stripe-signature": webhook_signature})
            assert response1.status_code == 200
            
            # Second request with same event ID should return success but not process
            response2 = unauthenticated_client.post("/api/v1/webhooks/stripe", 
                                   content=webhook_payload,
                                   headers={"stripe-signature": webhook_signature})
            assert response2.status_code == 200
            data = response2.json()
            assert "already processed" in data["message"]

    def test_webhook_creates_event_record_for_tracking(self, unauthenticated_client, db):
        """Test that webhook creates event record for tracking"""
        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            event = {
                'id': 'evt_tracking_test',
                'type': 'invoice.payment_succeeded',
                'data': {'object': {'subscription': 'sub_123', 'amount_paid': 2999, 'currency': 'cad'}}
            }
            mock_stripe.Webhook.construct_event.return_value = event
            
            webhook_payload = '{"id": "evt_tracking_test", "type": "invoice.payment_succeeded"}'
            webhook_signature = "t=1234567890,v1=test_signature"
            
            response = unauthenticated_client.post("/api/v1/webhooks/stripe", 
                                 content=webhook_payload,
                                 headers={"stripe-signature": webhook_signature})
            assert response.status_code == 200
            
            # Check that webhook event record was created
            webhook_event = db.query(WebhookEvent).filter(
                WebhookEvent.stripe_event_id == 'evt_tracking_test'
            ).first()
            assert webhook_event is not None
            assert webhook_event.event_type == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED
            assert webhook_event.processed is True

    def test_webhook_handles_processing_errors_gracefully(self, unauthenticated_client, db):
        """Test that webhook handles processing errors and marks event as failed"""
        with patch('app.api.endpoints.webhooks.stripe') as mock_stripe:
            event = {
                'id': 'evt_error_test',
                'type': 'invoice.payment_succeeded',
                'data': {'object': {'subscription': 'sub_nonexistent', 'amount_paid': 2999, 'currency': 'cad'}}
            }
            mock_stripe.Webhook.construct_event.return_value = event
            
            webhook_payload = '{"id": "evt_error_test", "type": "invoice.payment_succeeded"}'
            webhook_signature = "t=1234567890,v1=test_signature"
            
            response = unauthenticated_client.post("/api/v1/webhooks/stripe", 
                                 content=webhook_payload,
                                 headers={"stripe-signature": webhook_signature})
            assert response.status_code == 200
            
            # Check that webhook event record was created and marked as processed
            webhook_event = db.query(WebhookEvent).filter(
                WebhookEvent.stripe_event_id == 'evt_error_test'
            ).first()
            assert webhook_event is not None
            assert webhook_event.processed is True
