"""
Canonical Field model for LogiDoc Trainer.
"""

from sqlalchemy import Column, String, Text, DateTime, PrimaryKeyConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base


class CanonicalField(Base):
    """
    Canonical Field model representing standard field definitions.
    
    These are the known, standard fields that can be extracted from documents.
    Field synonyms map alternative names to these canonical keys.
    Canonical fields are per document type ('*' means global/all types).
    """
    
    __tablename__ = "canonical_field"
    __table_args__ = (
        PrimaryKeyConstraint('canonical_key', 'document_type'),
    )
    
    canonical_key = Column(
        Text, 
        nullable=False,
        doc="Unique key identifier for the canonical field (e.g., 'title', 'version')"
    )
    
    document_type = Column(
        Text,
        nullable=False,
        doc="Document type this field applies to ('*' for all types)"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Description of what this field represents"
    )
    
    section = Column(
        Text,
        nullable=True,
        doc="Section or category this field belongs to (e.g., 'core', 'dates')"
    )
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="Timestamp when the field was created"
    )
    
    # Relationship to synonyms
    synonyms = relationship(
        "FieldSynonym",
        back_populates="canonical_field",
        cascade="all, delete-orphan",
        foreign_keys="[FieldSynonym.canonical_key, FieldSynonym.document_type]"
    )
    
    def __repr__(self):
        return f"<CanonicalField(key='{self.canonical_key}', doc_type='{self.document_type}')>"
