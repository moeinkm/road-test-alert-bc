from typing import Optional, List, Any

from sqlalchemy.orm import Session


class BaseCRUD:
    """Simple base class for common CRUD patterns"""
    
    def __init__(self, db: Session, model_class):
        self.db = db
        self.model_class = model_class
    
    def get_by_id(self, id: int):
        """Get entity by ID"""
        return self.db.query(self.model_class).filter(self.model_class.id == id).first()
    
    def get_by_field(self, field: str, value):
        """Get entity by any field"""
        if hasattr(self.model_class, field):
            return self.db.query(self.model_class).filter(getattr(self.model_class, field) == value).first()
        return None
    
    def get_all(self, **filters):
        """Get all entities with optional filters"""
        query = self.db.query(self.model_class)
        for key, value in filters.items():
            if hasattr(self.model_class, key):
                query = query.filter(getattr(self.model_class, key) == value)
        return query.all()
    
    def create(self, **data):
        """Create new entity"""
        entity = self.model_class(**data)
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity
    
    def update(self, id: int, **data):
        """Update entity"""
        entity = self.db.query(self.model_class).filter(self.model_class.id == id).first()
        if entity:
            for key, value in data.items():
                if hasattr(entity, key):
                    setattr(entity, key, value)
            self.db.commit()
            self.db.refresh(entity)
        return entity
    
    def delete(self, id: int):
        """Delete entity"""
        entity = self.get_by_id(id)
        if entity:
            self.db.delete(entity)
            self.db.commit()
            return True
        return False
