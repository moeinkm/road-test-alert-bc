from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Boolean,
    ForeignKey,
    Text,
    Numeric,
    Enum,
    UniqueConstraint,
    Index,
)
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


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        Index(
            "idx_subscription_user_status",
            "user_id",
            "status",
            postgresql_where="status IN ('ACTIVE', 'TRIALING', 'PAST_DUE')",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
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
            SubscriptionStatus.PAST_DUE,
        ]

    def is_canceled(self):
        """Check if subscription is canceled - Stripe Direct approach"""
        return self.status == SubscriptionStatus.CANCELED

    def is_expired(self):
        """Check if subscription is expired - Stripe Direct approach"""
        return self.status in [
            SubscriptionStatus.CANCELED,
            SubscriptionStatus.UNPAID,
            SubscriptionStatus.INCOMPLETE_EXPIRED,
        ]


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    subscription_id = Column(
        Integer, ForeignKey("subscriptions.id"), nullable=False, index=True
    )
    stripe_payment_intent_id = Column(String(255), unique=True, index=True)

    amount = Column(
        Numeric(10, 2), nullable=False
    )  # Total amount (get tax details from Stripe when needed)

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
