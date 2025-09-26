from sqlalchemy import Column, Integer, String, DateTime, Text, Numeric
from sqlalchemy.sql import func
from app.db.base import Base


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Stripe integration
    stripe_product_id = Column(String(255), unique=True, index=True, nullable=False)
    stripe_price_id = Column(String(255), unique=True, index=True, nullable=False)
    
    # Pricing information (for display and caching)
    price = Column(Numeric(10, 2), nullable=False)  # Base price (get tax details from Stripe when needed)
    currency = Column(String(3), default="cad")
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
