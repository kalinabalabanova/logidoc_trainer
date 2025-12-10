"""
Document Template model for LogiDoc Trainer.
"""

from sqlalchemy import Column, String, Text, Boolean, DateTime, ARRAY
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base


class DocumentTemplate(Base):
    """
    Document Template model representing document type schemas.
    
    Templates define the structure and expected fields for a document type.
    """
    
    __tablename__ = "document_template"
    
    template_id = Column(
        UUID(as_uuid=True), 
        primary_key=True, 
        server_default=func.gen_random_uuid(),
        doc="Unique identifier for the template"
    )
    
    document_type = Column(
        Text, 
        nullable=False,
        doc="Type of document (e.g., 'invoice', 'contract')"
    )
    
    draft = Column(
        Boolean,
        nullable=False,
        server_default='false',
        doc="Whether this template is a draft"
    )
    
    tags = Column(
        ARRAY(Text),
        nullable=False,
        server_default='{}',
        doc="Array of tags associated with this template"
    )
    
    document_schema = Column(
        JSONB,
        nullable=False,
        doc="JSON schema defining the document structure"
    )
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="Timestamp when the template was created"
    )
    
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        doc="Timestamp when the template was last updated"
    )
    
    # Relationships
    apps = relationship(
        "App",
        secondary="app_document_template",
        back_populates="document_templates"
    )
    
    documents = relationship(
        "Document",
        back_populates="template"
    )
    
    def __repr__(self):
        return f"<DocumentTemplate(id={self.template_id}, type='{self.document_type}')>"
