from sqlalchemy.orm import Session

from app.crud.crud_base import BaseCRUD
from app.models.subscription import Package


class PackageRepository(BaseCRUD):
    """Package Repository - Pure data access for Package entity"""
    
    def __init__(self, db: Session):
        super().__init__(db, Package)
    
    def get_active_packages(self):
        """Get all active packages"""
        return self.get_all(is_active=True)
