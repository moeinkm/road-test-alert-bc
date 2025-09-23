from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.crud.crud_base import BaseCRUD
from app.models.subscription import WebhookEvent


class WebhookEventRepository(BaseCRUD):
    """Webhook Event Repository - Pure data access for WebhookEvent entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, WebhookEvent)
    
    def get_by_stripe_id(self, stripe_event_id: str):
        """Get webhook event by Stripe event ID"""
        return self.get_by_field('stripe_event_id', stripe_event_id)
    
    def mark_processed(self, stripe_event_id: str, error: Optional[str] = None) -> bool:
        """Mark webhook event as processed"""
        webhook_event = self.get_by_stripe_id(stripe_event_id)
        if webhook_event:
            webhook_event.processed = True
            if error:
                webhook_event.processing_error = error
            webhook_event.processed_at = func.now()
            self.db.commit()
            return True
        return False


class WebhookService:
    """Service class for webhook business logic and orchestration"""
    
    def __init__(self, db: Session):
        self.db = db
        self.webhook_repo = WebhookEventRepository(db)
    
    def process_webhook_event(self, event: dict, event_type_enum) -> dict:
        """Process webhook event with business logic"""
        # Check if event already exists and is processed
        existing_event = self.webhook_repo.get_by_stripe_id(event['id'])
        if existing_event and existing_event.processed:
            return {"status": "success", "message": "Event already processed"}
        
        # Create webhook event record
        try:
            self.webhook_repo.create(
                stripe_event_id=event['id'],
                event_type=event_type_enum,
                processed=False
            )
        except Exception:
            # Event already exists but not processed, continue processing
            pass
        
        try:
            # Handle the event based on type
            result = self._handle_event_by_type(event_type_enum, event['data']['object'])
            
            # Mark as processed
            self.webhook_repo.mark_processed(event['id'])
            
            return result if result else {"status": "success"}
            
        except Exception as e:
            error_msg = f"Error processing webhook: {str(e)}"
            print(error_msg)
            self.webhook_repo.mark_processed(event['id'], error_msg)
            return {"status": "error", "message": error_msg}
    
    def _handle_event_by_type(self, event_type_enum, event_data: dict) -> Optional[dict]:
        """Handle webhook event based on type"""
        from app.models.subscription import WebhookEventType
        
        if event_type_enum == WebhookEventType.INVOICE_PAYMENT_SUCCEEDED:
            return self._handle_payment_succeeded(event_data)
        elif event_type_enum == WebhookEventType.INVOICE_PAYMENT_FAILED:
            self._handle_payment_failed(event_data)
        elif event_type_enum == WebhookEventType.CUSTOMER_SUBSCRIPTION_UPDATED:
            self._handle_subscription_updated(event_data)
        elif event_type_enum == WebhookEventType.CUSTOMER_SUBSCRIPTION_DELETED:
            self._handle_subscription_deleted(event_data)
        else:
            print(f"Unhandled event type: {event_type_enum}")
            return {"status": "success", "message": "Unhandled event type"}
    
    def _handle_payment_succeeded(self, invoice: dict) -> dict:
        """Handle successful payment - Stripe Direct approach"""
        subscription_id = invoice.get('subscription')
        if not subscription_id:
            return {"status": "success", "message": "No subscription found"}
        
        # Find subscription in database
        from app.crud.crud_subscription import SubscriptionRepository
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            return {"status": "success", "message": "Subscription not found"}
        
        # Update subscription status
        from app.models.subscription import SubscriptionStatus
        subscription_repo.update(subscription.id, status=SubscriptionStatus.ACTIVE)
        
        # Create payment record
        from app.crud.crud_payment import PaymentRepository
        from app.models.subscription import PaymentStatus
        from decimal import Decimal
        payment_repo = PaymentRepository(self.db)
        payment_repo.create(
            subscription_id=subscription.id,
            amount=Decimal(invoice['amount_paid']) / 100,  # Convert from cents to dollars
            currency=invoice['currency'],
            stripe_payment_intent_id=invoice['payment_intent'],
            status=PaymentStatus.SUCCEEDED
        )
        
        return {"status": "success", "message": "Payment processed"}
    
    def _handle_payment_failed(self, invoice: dict) -> dict:
        """Handle failed payment"""
        subscription_id = invoice.get('subscription')
        if not subscription_id:
            return {"status": "success", "message": "No subscription found"}
        
        from app.crud.crud_subscription import SubscriptionRepository
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            return {"status": "error", "message": "Subscription not found"}
        
        # Update subscription status
        from app.models.subscription import SubscriptionStatus
        subscription_repo.update(subscription.id, status=SubscriptionStatus.PAST_DUE)
        
        # Create payment record for failed payment
        from app.crud.crud_payment import PaymentRepository
        from app.models.subscription import PaymentStatus
        from decimal import Decimal
        payment_repo = PaymentRepository(self.db)
        payment_repo.create(
            subscription_id=subscription.id,
            amount=Decimal(invoice['amount_due']) / 100,  # Convert from cents to dollars
            currency=invoice['currency'],
            stripe_payment_intent_id=invoice['payment_intent'],
            status=PaymentStatus.FAILED
        )
        
        return {"status": "success", "message": "Payment failure processed"}
    
    def _handle_subscription_updated(self, subscription_data: dict) -> dict:
        """Handle subscription update"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            return {"status": "success", "message": "No subscription ID"}
        
        from app.crud.crud_subscription import SubscriptionRepository
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            return {"status": "error", "message": "Subscription not found"}
        
        # Update subscription status and other fields
        from app.models.subscription import SubscriptionStatus
        status = SubscriptionStatus(subscription_data['status'])
        
        update_data = {'status': status}
        
        # Handle cancel_at_period_end field
        if 'cancel_at_period_end' in subscription_data:
            update_data['cancel_at_period_end'] = subscription_data['cancel_at_period_end']
        
        subscription_repo.update(subscription.id, **update_data)
        
        return {"status": "success", "message": "Subscription updated"}
    
    def _handle_subscription_deleted(self, subscription_data: dict) -> None:
        """Handle subscription deletion"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            return
        
        from app.crud.crud_subscription import SubscriptionRepository
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if subscription:
            from app.models.subscription import SubscriptionStatus
            subscription_repo.update(subscription.id, status=SubscriptionStatus.CANCELED)

