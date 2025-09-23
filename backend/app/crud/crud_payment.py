from sqlalchemy.orm import Session

from app.crud.crud_base import BaseCRUD
from app.models.subscription import Payment


class PaymentRepository(BaseCRUD):
    """Payment Repository - Pure data access for Payment entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, Payment)
    
    def get_subscription_payments(self, subscription_id: int):
        """Get payments for a subscription"""
        return self.get_all(subscription_id=subscription_id)


