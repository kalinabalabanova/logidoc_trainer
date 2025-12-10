"""
Field Synonym model for LogiDoc Trainer.
"""

from sqlalchemy import Column, Text, ForeignKey, ForeignKeyConstraint, PrimaryKeyConstraint
from sqlalchemy.orm import relationship
from .base import Base


class FieldSynonym(Base):
    """
    Field Synonym model for mapping alternative names to canonical fields.
    
    This allows the system to recognize different field names that refer 
    to the same canonical field (e.g., "revision" -> "version").
    Synonyms are per document type ('*' means global/all types).
    """
    
    __tablename__ = "field_synonym"
    __table_args__ = (
        PrimaryKeyConstraint('synonym', 'document_type'),
        ForeignKeyConstraint(
            ['canonical_key', 'document_type'],
            ['canonical_field.canonical_key', 'canonical_field.document_type']
        ),
    )
    
    synonym = Column(
        Text, 
        nullable=False,
        doc="Alternative name that maps to the canonical field"
    )
    
    document_type = Column(
        Text,
        nullable=False,
        doc="Document type this synonym applies to ('*' for all types)"
    )
    
    canonical_key = Column(
        Text, 
        nullable=False,
        doc="Reference to the canonical field key"
    )
    
    # Relationship to CanonicalField
    canonical_field = relationship(
        "CanonicalField",
        back_populates="synonyms",
        foreign_keys=[canonical_key, document_type]
    )
    
    def __repr__(self):
        return f"<FieldSynonym(synonym='{self.synonym}', doc_type='{self.document_type}', canonical='{self.canonical_key}')>"
