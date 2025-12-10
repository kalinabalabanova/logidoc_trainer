"""
Custom Field Frequency model for LogiDoc Trainer.
"""

from sqlalchemy import Column, Text, Integer, DateTime
from sqlalchemy.sql import func
from .base import Base


class CustomFieldFrequency(Base):
    """
    Custom Field Frequency model for tracking field usage per document type.
    
    Tracks how often custom fields appear within each document type to identify
    candidates for promotion to canonical fields.
    
    Promotion criteria: field appears >= 3 times within the same document type.
    """
    
    __tablename__ = "custom_field_frequency"
    
    field_name = Column(
        Text, 
        primary_key=True,
        doc="The custom field name being tracked"
    )
    
    document_type = Column(
        Text,
        primary_key=True,
        doc="The document type where this field appears"
    )
    
    occurrence_count = Column(
        Integer,
        nullable=False,
        server_default='1',
        doc="Number of times this field has appeared in this document type"
    )
    
    first_seen = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="When this field was first encountered"
    )
    
    last_seen = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        doc="When this field was last encountered"
    )
    
    promoted_to = Column(
        Text,
        nullable=True,
        doc="If promoted, the canonical key it was promoted to"
    )
    
    def __repr__(self):
        return f"<CustomFieldFrequency(field='{self.field_name}', type='{self.document_type}', count={self.occurrence_count})>"
