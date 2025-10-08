from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, Enum
from sqlalchemy.sql import func
from app.db.base import Base
from enum import Enum as PyEnum


class WebhookEventType(str, PyEnum):
    # Subscription events
    CUSTOMER_SUBSCRIPTION_CREATED = "customer.subscription.created"
    CUSTOMER_SUBSCRIPTION_UPDATED = "customer.subscription.updated"
    CUSTOMER_SUBSCRIPTION_DELETED = "customer.subscription.deleted"
    CUSTOMER_SUBSCRIPTION_PAUSED = "customer.subscription.paused"
    CUSTOMER_SUBSCRIPTION_RESUMED = "customer.subscription.resumed"
    CUSTOMER_SUBSCRIPTION_TRIAL_WILL_END = "customer.subscription.trial_will_end"

    # Invoice events (only payment-related)
    INVOICE_PAYMENT_SUCCEEDED = "invoice.payment_succeeded"
    INVOICE_PAYMENT_FAILED = "invoice.payment_failed"

    # Product events
    PRODUCT_CREATED = "product.created"
    PRODUCT_UPDATED = "product.updated"
    PRODUCT_DELETED = "product.deleted"

    # Price events
    PRICE_CREATED = "price.created"
    PRICE_UPDATED = "price.updated"
    PRICE_DELETED = "price.deleted"

    @classmethod
    def _to_enum(cls, event_type):
        """Convert input (enum member, value string like 'product.created', or name string like 'PRODUCT_CREATED') to an enum member, or return None."""
        if isinstance(event_type, cls):
            return event_type
        if isinstance(event_type, str):
            # If it's a value (contains dot), try value lookup
            if "." in event_type:
                try:
                    return cls(event_type)
                except ValueError:
                    return None
            # Otherwise treat as name
            try:
                return cls[event_type]
            except KeyError:
                # try uppercase
                try:
                    return cls[event_type.upper()]
                except Exception:
                    return None
        return None

    @classmethod
    def get_subscription_events(cls):
        return {
            cls.CUSTOMER_SUBSCRIPTION_CREATED,
            cls.CUSTOMER_SUBSCRIPTION_UPDATED,
            cls.CUSTOMER_SUBSCRIPTION_DELETED,
            cls.CUSTOMER_SUBSCRIPTION_PAUSED,
            cls.CUSTOMER_SUBSCRIPTION_RESUMED,
            cls.CUSTOMER_SUBSCRIPTION_TRIAL_WILL_END,
        }

    @classmethod
    def get_invoice_events(cls):
        return {
            cls.INVOICE_PAYMENT_SUCCEEDED,
            cls.INVOICE_PAYMENT_FAILED,
        }

    @classmethod
    def get_product_events(cls):
        return {
            cls.PRODUCT_CREATED,
            cls.PRODUCT_UPDATED,
            cls.PRODUCT_DELETED,
        }

    @classmethod
    def get_price_events(cls):
        return {
            cls.PRICE_CREATED,
            cls.PRICE_UPDATED,
            cls.PRICE_DELETED,
        }

    @classmethod
    def is_subscription_event(cls, event_type):
        enum_member = cls._to_enum(event_type)
        return enum_member in cls.get_subscription_events() if enum_member else False

    @classmethod
    def is_invoice_event(cls, event_type):
        enum_member = cls._to_enum(event_type)
        return enum_member in cls.get_invoice_events() if enum_member else False

    @classmethod
    def is_product_event(cls, event_type):
        enum_member = cls._to_enum(event_type)
        return enum_member in cls.get_product_events() if enum_member else False

    @classmethod
    def is_price_event(cls, event_type):
        enum_member = cls._to_enum(event_type)
        return enum_member in cls.get_price_events() if enum_member else False


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id = Column(Integer, primary_key=True, index=True)
    stripe_event_id = Column(String(255), unique=True, index=True, nullable=False)
    # Enum column mapped to Postgres enum type; WebhookEventType is str-backed so SQLAlchemy binds values
    event_type = Column(
        Enum(
            WebhookEventType,
            name="webhookeventtype",
            values_callable=lambda enum: [e.value for e in enum],
            native_enum=False,
        ),
        nullable=False,
        index=True,
    )
    processed = Column(Boolean, default=False, index=True)
    processing_error = Column(Text)
    livemode = Column(Boolean, default=False, index=True)  # Test vs Live mode
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True))

    def is_processed(self):
        """Check if webhook event was processed successfully"""
        return self.processed

    def is_live_event(self):
        """Check if this is a live mode event (not test)"""
        return self.livemode

    def is_test_event(self):
        """Check if this is a test mode event"""
        return not self.livemode

    def is_payment_event(self):
        """Check if this is a payment-related event"""
        return WebhookEventType.is_invoice_event(self.event_type)

    def is_subscription_event(self):
        """Check if this is a subscription-related event"""
        return WebhookEventType.is_subscription_event(self.event_type)

    def is_product_event(self):
        """Check if this is a product-related event"""
        return WebhookEventType.is_product_event(self.event_type)

    def is_price_event(self):
        """Check if this is a price-related event"""
        return WebhookEventType.is_price_event(self.event_type)

    def is_invoice_event(self):
        """Check if this is an invoice-related event"""
        return WebhookEventType.is_invoice_event(self.event_type)
