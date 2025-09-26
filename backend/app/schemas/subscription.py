from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.subscription import SubscriptionStatus, PaymentStatus


class PackageBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: Decimal
    currency: str = "cad"


class PackageCreate(PackageBase):
    stripe_product_id: str
    stripe_price_id: str


class PackageResponse(PackageBase):
    id: int
    stripe_product_id: str
    stripe_price_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SubscriptionBase(BaseModel):
    status: SubscriptionStatus
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False


class SubscriptionCreate(BaseModel):
    package_id: int
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    status: Optional[SubscriptionStatus] = SubscriptionStatus.INCOMPLETE
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: Optional[bool] = False


class SubscriptionResponse(SubscriptionBase):
    id: int
    user_id: UUID  # UUID type
    stripe_subscription_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PaymentBase(BaseModel):
    amount: Decimal
    currency: str = "cad"
    status: PaymentStatus
    description: Optional[str] = None


class PaymentResponse(PaymentBase):
    id: int
    subscription_id: int
    stripe_payment_intent_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CreateSubscriptionRequest(BaseModel):
    package_id: int


class CreateSubscriptionResponse(BaseModel):
    client_secret: str
    subscription_id: int
