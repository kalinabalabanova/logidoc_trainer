"""
Registry Version model for LogiDoc Trainer.
"""

from sqlalchemy import Column, Text, Integer, DateTime
from sqlalchemy.sql import func
from .base import Base


class RegistryVersion(Base):
    """
    Registry Version model for tracking schema versions per document type.
    
    Each time the canonical registry is updated for a document type 
    (e.g., field promotion), a new version is created for that type.
    """
    
    __tablename__ = "registry_version"
    
    version_id = Column(
        Integer, 
        primary_key=True, 
        autoincrement=True,
        doc="Auto-incrementing version ID"
    )
    
    document_type = Column(
        Text,
        nullable=False,
        doc="Document type this version applies to"
    )
    
    version_tag = Column(
        Text,
        nullable=False,
        doc="Version tag (e.g., 'v1.0', 'v1.1')"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Description of changes in this version"
    )
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="When this version was created"
    )
    
    # Unique constraint on (document_type, version_tag)
    __table_args__ = (
        {'extend_existing': True}
    )
    
    def __repr__(self):
        return f"<RegistryVersion(type='{self.document_type}', tag='{self.version_tag}')>"
