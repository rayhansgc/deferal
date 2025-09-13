"""
Base repository class with common database operations
"""
from app import db
from sqlalchemy import func

class BaseRepository:
    def __init__(self, model_class):
        self.model_class = model_class
    
    def get_by_id(self, id):
        """Get single record by ID"""
        return self.model_class.query.get(id)
    
    def get_all(self):
        """Get all records"""
        return self.model_class.query.all()
    
    def get_active(self):
        """Get all active records (if model has is_active field)"""
        if hasattr(self.model_class, 'is_active'):
            return self.model_class.query.filter_by(is_active=True).all()
        return self.get_all()
    
    def create(self, **kwargs):
        """Create new record"""
        instance = self.model_class(**kwargs)
        db.session.add(instance)
        db.session.commit()
        return instance
    
    def update(self, id, **kwargs):
        """Update existing record"""
        instance = self.get_by_id(id)
        if instance:
            for key, value in kwargs.items():
                setattr(instance, key, value)
            db.session.commit()
        return instance
    
    def delete(self, id):
        """Delete record by ID"""
        instance = self.get_by_id(id)
        if instance:
            db.session.delete(instance)
            db.session.commit()
        return instance
    
    def soft_delete(self, id):
        """Soft delete record (set is_active=False)"""
        if hasattr(self.model_class, 'is_active'):
            return self.update(id, is_active=False)
        return None
    
    def count(self):
        """Count total records"""
        return self.model_class.query.count()
    
    def count_active(self):
        """Count active records"""
        if hasattr(self.model_class, 'is_active'):
            return self.model_class.query.filter_by(is_active=True).count()
        return self.count()
    
    def paginate(self, page=1, per_page=20):
        """Paginate records"""
        return self.model_class.query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
    
    def filter_by(self, **kwargs):
        """Filter records by given criteria"""
        return self.model_class.query.filter_by(**kwargs).all()
    
    def get_or_create(self, **kwargs):
        """Get existing record or create new one"""
        instance = self.model_class.query.filter_by(**kwargs).first()
        if instance:
            return instance, False
        else:
            instance = self.create(**kwargs)
            return instance, True
