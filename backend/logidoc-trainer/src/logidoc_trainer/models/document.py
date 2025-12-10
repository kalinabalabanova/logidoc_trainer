"""
Document model for LogiDoc Trainer.
"""

from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base


class Document(Base):
    """
    Document model representing processed documents.
    
    Stores the extracted data, canonical mappings, and custom fields
    for each processed document.
    """
    
    __tablename__ = "document"
    
    document_id = Column(
        UUID(as_uuid=True), 
        primary_key=True, 
        server_default=func.gen_random_uuid(),
        doc="Unique identifier for the document"
    )
    
    template_id = Column(
        UUID(as_uuid=True),
        ForeignKey('document_template.template_id'),
        nullable=False,
        doc="Foreign key to the document template"
    )
    
    filename = Column(
        Text,
        nullable=False,
        doc="Original filename of the document"
    )
    
    extracted_data = Column(
        JSONB,
        nullable=False,
        doc="Raw extracted data from the document"
    )
    
    canonical_data = Column(
        JSONB,
        nullable=True,
        doc="Data mapped to canonical fields"
    )
    
    custom_fields = Column(
        JSONB,
        nullable=True,
        doc="Custom fields that don't map to canonical fields"
    )
    
    registry_version = Column(
        Text,
        nullable=True,
        doc="Version of the canonical registry used"
    )
    
    ts_uploaded = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="Timestamp when the document was uploaded"
    )
    
    ts_processed = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when the document was processed"
    )
    
    # Relationships
    template = relationship(
        "DocumentTemplate",
        back_populates="documents"
    )
    
    def __repr__(self):
        return f"<Document(id={self.document_id}, filename='{self.filename}')>"
