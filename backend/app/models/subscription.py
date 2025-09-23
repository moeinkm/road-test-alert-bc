from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Text, Numeric, Enum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base
from enum import Enum as PyEnum
from datetime import datetime, timezone


class SubscriptionStatus(PyEnum):
    INCOMPLETE = "incomplete"
    INCOMPLETE_EXPIRED = "incomplete_expired"
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    UNPAID = "unpaid"
    CANCELED = "canceled"
    PAUSED = "paused"


class PaymentStatus(PyEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PENDING = "pending"
    CANCELED = "canceled"
    REQUIRES_PAYMENT_METHOD = "requires_payment_method"
    REQUIRES_ACTION = "requires_action"
    PROCESSING = "processing"
    REQUIRES_CONFIRMATION = "requires_confirmation"


class WebhookEventType(PyEnum):
    # Subscription events
    CUSTOMER_SUBSCRIPTION_CREATED = "customer.subscription.created"
    CUSTOMER_SUBSCRIPTION_UPDATED = "customer.subscription.updated"
    CUSTOMER_SUBSCRIPTION_DELETED = "customer.subscription.deleted"
    
    # Payment events
    INVOICE_PAYMENT_SUCCEEDED = "invoice.payment_succeeded"
    INVOICE_PAYMENT_FAILED = "invoice.payment_failed"
    PAYMENT_INTENT_SUCCEEDED = "payment_intent.succeeded"
    PAYMENT_INTENT_PAYMENT_FAILED = "payment_intent.payment_failed"
    
    # Customer events
    CUSTOMER_CREATED = "customer.created"
    CUSTOMER_UPDATED = "customer.updated"
    CUSTOMER_DELETED = "customer.deleted"


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        Index('idx_subscription_user_status', 'user_id', 'status', 
              postgresql_where="status IN ('ACTIVE', 'TRIALING', 'PAST_DUE')"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    package_id = Column(Integer, ForeignKey("packages.id"), nullable=False, index=True)
    
    # Stripe integration
    stripe_subscription_id = Column(String(255), unique=True, index=True)
    stripe_customer_id = Column(String(255), index=True)
    
    # Subscription status
    status = Column(Enum(SubscriptionStatus), nullable=False, index=True)
    
    # Billing periods
    current_period_start = Column(DateTime(timezone=True))
    current_period_end = Column(DateTime(timezone=True))
    cancel_at_period_end = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="subscriptions")
    package = relationship("Package")
    payments = relationship("Payment", back_populates="subscription")

    def is_active(self):
        """Check if subscription is currently active - Stripe Direct approach"""
        return self.status in [
            SubscriptionStatus.ACTIVE,
            SubscriptionStatus.TRIALING,
            SubscriptionStatus.PAST_DUE
        ]

    def is_canceled(self):
        """Check if subscription is canceled - Stripe Direct approach"""
        return self.status == SubscriptionStatus.CANCELED

    def is_expired(self):
        """Check if subscription is expired - Stripe Direct approach"""
        return self.status in [
            SubscriptionStatus.CANCELED,
            SubscriptionStatus.UNPAID,
            SubscriptionStatus.INCOMPLETE_EXPIRED
        ]


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"), nullable=False, index=True)
    stripe_payment_intent_id = Column(String(255), unique=True, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="cad")
    status = Column(Enum(PaymentStatus), nullable=False, index=True)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    subscription = relationship("Subscription", back_populates="payments")

    def is_successful(self):
        """Check if payment was successful"""
        return self.status == PaymentStatus.SUCCEEDED

    def is_failed(self):
        """Check if payment failed"""
        return self.status == PaymentStatus.FAILED

    def is_pending(self):
        """Check if payment is pending"""
        return self.status == PaymentStatus.PENDING


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="cad")
    stripe_price_id = Column(String(255), unique=True, index=True)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id = Column(Integer, primary_key=True, index=True)
    stripe_event_id = Column(String(255), unique=True, index=True, nullable=False)
    event_type = Column(Enum(WebhookEventType), nullable=False, index=True)
    processed = Column(Boolean, default=False, index=True)
    processing_error = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True))

    def is_processed(self):
        """Check if webhook event was processed"""
        return self.processed

    def is_payment_event(self):
        """Check if this is a payment-related event"""
        return self.event_type in [
            WebhookEventType.INVOICE_PAYMENT_SUCCEEDED,
            WebhookEventType.INVOICE_PAYMENT_FAILED,
            WebhookEventType.PAYMENT_INTENT_SUCCEEDED,
            WebhookEventType.PAYMENT_INTENT_PAYMENT_FAILED
        ]

    def is_subscription_event(self):
        """Check if this is a subscription-related event"""
        return self.event_type in [
            WebhookEventType.CUSTOMER_SUBSCRIPTION_CREATED,
            WebhookEventType.CUSTOMER_SUBSCRIPTION_UPDATED,
            WebhookEventType.CUSTOMER_SUBSCRIPTION_DELETED
        ]
