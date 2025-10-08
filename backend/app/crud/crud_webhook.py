from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.config import settings
from app.crud.crud_base import BaseCRUD
from app.crud.crud_package import PackageRepository
from app.crud.crud_payment import PaymentRepository
from app.crud.crud_subscription import SubscriptionRepository, StripeService
from app.exceptions.webhook import (
    InvalidPayloadError, InvalidSignatureError, UnknownEventTypeError,
    SubscriptionNotFoundError, ProductNotFoundError, PriceNotFoundError,
    UnhandledEventError
)
from app.models.subscription import PaymentStatus, SubscriptionStatus
from app.models.webhook import WebhookEvent, WebhookEventType
from app.schemas.webhook import WebhookResponse


class WebhookEventRepository(BaseCRUD):
    """Webhook Event Repository - Pure data access for WebhookEvent entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, WebhookEvent)
    
    def get_by_stripe_id(self, stripe_event_id: str):
        """Get webhook event by Stripe event ID"""
        return self.get_by_field('stripe_event_id', stripe_event_id)
    
    def mark_processed(self, stripe_event_id: str, error: Optional[str] = None) -> WebhookEvent:
        """Mark webhook event as processed and return it"""
        webhook_event = self.get_by_stripe_id(stripe_event_id)
        if webhook_event:
            webhook_event.processed = True
            if error:
                webhook_event.processing_error = error
            webhook_event.processed_at = func.now()
            self.db.commit()
        return webhook_event


class WebhookHandler(ABC):
    """Base class for webhook event handlers"""
    
    def __init__(self, db: Session):
        self.db = db
    
    @abstractmethod
    def can_handle(self, event_type: WebhookEventType) -> bool:
        """Check if this handler can process the event type"""
        pass
    
    @abstractmethod
    def handle(self, event_data: Dict[str, Any]) -> None:
        """Process the webhook event data"""
        pass


class InvoiceHandler(WebhookHandler):
    """Handles invoice-related webhook events"""
    
    def can_handle(self, event_type: WebhookEventType) -> bool:
        return WebhookEventType.is_invoice_event(event_type)
    
    def handle(self, event: Dict[str, Any]) -> None:
        event_type = event.get('type', '')
        event_data = event.get('data', {}).get('object', {})
        
        # Map event types to specific handlers
        handler_map = {
            'invoice.payment_succeeded': self._handle_payment_succeeded,
            'invoice.payment_failed': self._handle_payment_failed,
        }
        
        handler = handler_map.get(event_type)
        if handler:
            return handler(event_data)
        else:
            raise UnhandledEventError(event_type)
    
    def _handle_payment_succeeded(self, invoice: Dict[str, Any]) -> None:
        """Handle successful invoice payment"""
        subscription_id = invoice.get('subscription')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID in invoice")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        # Update subscription status
        subscription_repo.update(subscription.id, status=SubscriptionStatus.ACTIVE)
        
        # Create payment record
        total_amount = Decimal(invoice['amount_paid']) / 100
        payment_repo = PaymentRepository(self.db)
        payment_repo.create(
            subscription_id=subscription.id,
            amount=total_amount,
            currency=invoice['currency'],
            stripe_payment_intent_id=invoice['payment_intent'],
            status=PaymentStatus.SUCCEEDED
        )
    
    def _handle_payment_failed(self, invoice: Dict[str, Any]) -> None:
        """Handle failed invoice payment"""
        subscription_id = invoice.get('subscription')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID in invoice")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        # Update subscription status
        subscription_repo.update(subscription.id, status=SubscriptionStatus.PAST_DUE)
        
        # Create payment record
        total_amount = Decimal(invoice['amount_due']) / 100
        payment_repo = PaymentRepository(self.db)
        payment_repo.create(
            subscription_id=subscription.id,
            amount=total_amount,
            currency=invoice['currency'],
            stripe_payment_intent_id=invoice['payment_intent'],
            status=PaymentStatus.FAILED
        )
    


class SubscriptionHandler(WebhookHandler):
    """Handles subscription-related webhook events"""
    
    def can_handle(self, event_type: WebhookEventType) -> bool:
        return WebhookEventType.is_subscription_event(event_type)
    
    def handle(self, event: Dict[str, Any]) -> None:
        event_type = event.get('type', '')
        event_data = event.get('data', {}).get('object', {})
        
        # Map event types to specific handlers
        handler_map = {
            'customer.subscription.created': self._handle_subscription_created,
            'customer.subscription.updated': self._handle_subscription_updated,
            'customer.subscription.deleted': self._handle_subscription_deleted,
            'customer.subscription.paused': self._handle_subscription_paused,
            'customer.subscription.resumed': self._handle_subscription_resumed,
        }
        
        handler = handler_map.get(event_type)
        if handler:
            handler(event_data)
        else:
            raise UnhandledEventError(f"Unhandled subscription event: {event_type}")
    
    def _handle_subscription_created(self, subscription_data: Dict[str, Any]) -> None:
        """Handle subscription creation"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID found")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        # Update subscription status
        status = SubscriptionStatus(subscription_data['status'])
        subscription_repo.update(subscription.id, status=status)
    
    def _handle_subscription_updated(self, subscription_data: Dict[str, Any]) -> None:
        """Handle subscription update"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID found")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        status = SubscriptionStatus(subscription_data['status'])
        update_data = {'status': status}
        
        if 'cancel_at_period_end' in subscription_data:
            update_data['cancel_at_period_end'] = subscription_data['cancel_at_period_end']
        
        subscription_repo.update(subscription.id, **update_data)
    
    def _handle_subscription_deleted(self, subscription_data: Dict[str, Any]) -> None:
        """Handle subscription deletion"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID found")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        subscription_repo.update(subscription.id, status=SubscriptionStatus.CANCELED)
    
    def _handle_subscription_paused(self, subscription_data: Dict[str, Any]) -> None:
        """Handle subscription pause"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID found")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        subscription_repo.update(subscription.id, status=SubscriptionStatus.PAUSED)
    
    def _handle_subscription_resumed(self, subscription_data: Dict[str, Any]) -> None:
        """Handle subscription resume"""
        subscription_id = subscription_data.get('id')
        if not subscription_id:
            raise SubscriptionNotFoundError("No subscription ID found")
        
        subscription_repo = SubscriptionRepository(self.db)
        subscription = subscription_repo.get_by_field('stripe_subscription_id', subscription_id)
        
        if not subscription:
            raise SubscriptionNotFoundError(subscription_id)
        
        subscription_repo.update(subscription.id, status=SubscriptionStatus.ACTIVE)


class ProductHandler(WebhookHandler):
    """Handles product-related webhook events"""
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.stripe_service = StripeService()
    
    def can_handle(self, event_type: WebhookEventType) -> bool:
        return WebhookEventType.is_product_event(event_type)
    
    def handle(self, event: Dict[str, Any]) -> None:
        event_type = event.get('type', '')
        event_data = event.get('data', {}).get('object', {})
        
        # Map event types to specific handlers
        handler_map = {
            'product.created': self._handle_product_created,
            'product.updated': self._handle_product_updated,
            'product.deleted': self._handle_product_deleted,
        }
        
        handler = handler_map.get(event_type)
        print(f"DEBUG: Handling product event type: {event_type}, {handler}")
        if handler:
            handler(event_data)
        else:
            raise UnhandledEventError(f"Unhandled product event: {event_type}")
    
    def _handle_product_created(self, product_data: Dict[str, Any]) -> None:
        """Handle product creation"""
        self._handle_product_updated(product_data)
    
    def _handle_product_updated(self, product_data: Dict[str, Any]) -> None:
        """Handle product update"""
        product_id = product_data.get('id')
        if not product_id:
            raise ProductNotFoundError("No product ID found")
        
        try:
            package_repo = PackageRepository(self.db)
            local_package = package_repo.get_by_stripe_product_id(product_id)
            
            if not local_package:
                local_package = package_repo.create(
                    stripe_product_id=product_id,
                    stripe_price_id=None,
                    name=product_data.get('name', ''),
                    description=product_data.get('description', ''),
                    price=None,
                    currency=None
                )
            else:
                local_package = package_repo.update(local_package.id,
                    name=product_data.get('name', ''),
                    description=product_data.get('description', ''),
                    price=None,
                    currency=None,
                    stripe_price_id=None
                )
            
        except Exception as e:
            raise ProductNotFoundError(f"Failed to sync product: {str(e)}")
    
    def _handle_product_deleted(self, product_data: Dict[str, Any]) -> None:
        """Handle product deletion"""
        product_id = product_data.get('id')
        if not product_id:
            raise ProductNotFoundError("No product ID found")
        
        package_repo = PackageRepository(self.db)
        local_package = package_repo.get_by_stripe_product_id(product_id)
        
        if local_package:
            package_repo.delete(local_package.id)


class PriceHandler(WebhookHandler):
    """Handles price-related webhook events"""
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.stripe_service = StripeService()
    
    def can_handle(self, event_type: WebhookEventType) -> bool:
        return WebhookEventType.is_price_event(event_type)
    
    def handle(self, event: Dict[str, Any]) -> None:
        event_type = event.get('type', '')
        event_data = event.get('data', {}).get('object', {})
        
        # Map event types to specific handlers
        handler_map = {
            'price.created': self._handle_price_created,
            'price.updated': self._handle_price_updated,
            'price.deleted': self._handle_price_deleted,
        }
        
        handler = handler_map.get(event_type)
        if handler:
            handler(event_data)
        else:
            raise UnhandledEventError(f"Unhandled price event: {event_type}")
    
    def _handle_price_created(self, price_data: Dict[str, Any]) -> None:
        """Handle price creation"""
        self._handle_price_updated(price_data)
    
    def _handle_price_updated(self, price_data: Dict[str, Any]) -> None:
        """Handle price update"""
        price_id = price_data.get('id')
        product_id = price_data.get('product')
        
        if not price_id or not product_id:
            raise PriceNotFoundError("No price or product ID found")
        
        product = self.stripe_service.get_product(product_id)
        
        package_repo = PackageRepository(self.db)
        local_package = package_repo.get_by_stripe_product_id(product_id)
        
        if not local_package:
            raise ProductNotFoundError(f"No local product with product_id: {product_id} found")
    
        package_repo.update(local_package.id,
            name=product.name,
            description=product.description or '',
            price=Decimal(price_data.get('unit_amount', 0)) / 100,
            currency=price_data.get('currency', 'cad'),
            stripe_price_id=price_id
        )
            
    
    def _handle_price_deleted(self, price_data: Dict[str, Any]) -> None:
        """Handle price deletion"""
        price_id = price_data.get('id')
        
        package_repo = PackageRepository(self.db)
        # Find all packages that reference the deleted price and update them in bulk.
        packages = package_repo.get_all_by_stripe_price_id(price_id)

        if not packages:
            return

        errors: List[str] = []
        for pkg in packages:
            try:
                product_id = pkg.stripe_product_id
                prices = self.stripe_service.get_active_prices(product_id)

                # Filter for active prices
                active_prices = [p for p in prices.data if getattr(p, 'active', False)]
                if active_prices:
                    new_price = active_prices[0]
                    package_repo.update(pkg.id,
                        stripe_price_id=new_price.id,
                        price=Decimal(new_price.unit_amount) / 100 if new_price.unit_amount is not None else None,
                        currency=new_price.currency
                    )
                else:
                    # No replacement price available: clear price fields (safer than deleting)
                    package_repo.update(pkg.id,
                        stripe_price_id=None,
                        price=None,
                        currency=None
                    )
            except Exception as e:
                # Don't allow one failure to prevent other packages from being processed.
                err_msg = f"Failed to handle price deletion for package {getattr(pkg, 'id', 'unknown')}: {str(e)}"
                print(f"DEBUG: {err_msg}")
                errors.append(err_msg)

        if errors:
            # Surface a grouped error for visibility but do not abort partial updates.
            raise PriceNotFoundError("; ".join(errors))


class WebhookService:
    """Main webhook service that routes events to appropriate handlers"""
    
    def __init__(self, db: Session):
        self.db = db
        self.webhook_repo = WebhookEventRepository(db)
        self.handlers = self._register_handlers()
    
    def _register_handlers(self) -> List[WebhookHandler]:
        """Register all available webhook handlers"""
        return [
            InvoiceHandler(self.db),
            SubscriptionHandler(self.db),
            ProductHandler(self.db),
            PriceHandler(self.db),
        ]
    
    def handle_webhook_request(self, payload: bytes, sig_header: str) -> WebhookResponse:
        """Handle incoming webhook request with all business logic"""
        # Verify webhook signature
        event = self._verify_webhook_signature(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        print(event['type'])
        # Convert event type to enum
        event_type_enum = self._parse_event_type(event['type'])
        
        # Process the webhook event
        return self._process_webhook_event(event, event_type_enum)
    
    def _verify_webhook_signature(self, payload: bytes, sig_header: str, webhook_secret: str) -> dict:
        """Verify Stripe webhook signature and return event data"""
        stripe_service = StripeService()
        try:
            return stripe_service.verify_webhook_signature(payload, sig_header, webhook_secret)
        except Exception as e:
            if "signature" in str(e).lower() or "verification" in str(e).lower():
                raise InvalidSignatureError()
            else:
                raise InvalidPayloadError()
    
    def _parse_event_type(self, event_type: str) -> WebhookEventType:
        """Parse event type string to WebhookEventType enum"""
        try:
            return WebhookEventType(event_type)
        except ValueError:
            raise UnknownEventTypeError(event_type)
    
    def _process_webhook_event(self, event: dict, event_type_enum: WebhookEventType) -> WebhookResponse:
        """Process webhook event by routing to appropriate handler"""
        # Check for duplicate processing
        if self._is_event_already_processed(event['id']):
            return WebhookResponse(
                success=True,
                message="Event already processed",
                event_id=event['id'],
                event_type=event_type_enum.value
            )
        
        # Create webhook event record
        self._create_webhook_event_record(event, event_type_enum)
        
        # Process the event
        return self._process_event_with_handlers(event, event_type_enum)
    
    def _is_event_already_processed(self, event_id: str) -> bool:
        """Check if event has already been processed"""
        existing_event = self.webhook_repo.get_by_stripe_id(event_id)
        return bool(existing_event and getattr(existing_event, 'processed', False))
    
    def _create_webhook_event_record(self, event: dict, event_type_enum: WebhookEventType) -> None:
        """Create webhook event record in database"""
        # Check if event already exists to avoid duplicate key errors
        existing_event = self.webhook_repo.get_by_stripe_id(event['id'])
        if not existing_event:
            print(f"DEBUG: Creating webhook record with event_type: {event_type_enum}")
            print(f"DEBUG: Event type value: {event_type_enum.value}")
            print(f"DEBUG: Event type name: {event_type_enum.name}")
            # Pass the Enum member itself. With a str-backed Enum and Column(Enum(...))
            # SQLAlchemy will send the enum value (e.g. 'product.created') to Postgres.
            self.webhook_repo.create(
                stripe_event_id=event['id'],
                event_type=event_type_enum.value,
                processed=False,
                livemode=event.get('livemode', False)
            )
    
    def _process_event_with_handlers(self, event: dict, event_type_enum: WebhookEventType) -> WebhookResponse:
        """Process event using appropriate handlers"""
        # Find capable handlers
        capable_handlers = [
            handler for handler in self.handlers 
            if handler.can_handle(event_type_enum)
        ]
        print(f"DEBUG: Capable handlers for event type {event_type_enum.value}: {[handler.__class__.__name__ for handler in capable_handlers]}")
        
        if not capable_handlers:
            # Mark as processed even for unhandled events
            webhook_event = self.webhook_repo.mark_processed(event['id'], "Unhandled event type")
            raise UnhandledEventError(event_type_enum.value)
        
        # Process with first capable handler
        handler = capable_handlers[0]
        try:
            handler.handle(event)  # Handler processes the event (creates/updates records)
            print(f"DEBUG: Event {event['id']} of type {event_type_enum.value} processed by {handler.__class__.__name__}")
            # Mark as processed successfully
            webhook_event = self.webhook_repo.mark_processed(event['id'])
            
            return WebhookResponse(
                success=True,
                message="Event processed successfully",
                event_id=event['id'],
                event_type=event_type_enum.value,
                webhook_event=None,  # Don't serialize SQLAlchemy object
                processed_at=getattr(webhook_event, 'processed_at', None)
            )
        except Exception as e:
            # Mark as processed with error
            webhook_event = self.webhook_repo.mark_processed(event['id'], str(e))
            # Re-raise the exception to be handled by the exception handlers
            raise


