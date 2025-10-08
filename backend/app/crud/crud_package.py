from sqlalchemy.orm import Session

from app.crud.crud_base import BaseCRUD
from app.models.package import Package


class PackageRepository(BaseCRUD):
    """Package Repository - Pure data access for Package entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, Package)
    
    def get_active_packages(self):
        """Get all active packages"""
        return self.get_all(is_active=True)
    
    def get_by_stripe_product_id(self, stripe_product_id: str):
        """Get package by Stripe product ID"""
        return self.get_by_field('stripe_product_id', stripe_product_id)
    
    def get_by_stripe_price_id(self, stripe_price_id: str):
        """Get package by Stripe price ID"""
        return self.get_by_field('stripe_price_id', stripe_price_id)

    def get_all_by_stripe_price_id(self, stripe_price_id: str):
        """Get all packages that reference the given Stripe price ID"""
        return self.get_all(stripe_price_id=stripe_price_id)