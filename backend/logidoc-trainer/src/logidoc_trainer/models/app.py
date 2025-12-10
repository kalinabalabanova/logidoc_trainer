"""
App model for LogiDoc Trainer.
"""

from sqlalchemy import Column, String, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base


class App(Base):
    """
    App model representing registered applications.
    
    Apps are external systems that can use the LogiDoc platform
    to process documents.
    """
    
    __tablename__ = "app"
    
    app_id = Column(
        UUID(as_uuid=True), 
        primary_key=True, 
        server_default=func.gen_random_uuid(),
        doc="Unique identifier for the app"
    )
    
    app_name = Column(
        String(255), 
        nullable=False, 
        unique=True,
        doc="Human-readable name of the app"
    )
    
    api_key = Column(
        String(128),
        nullable=False,
        unique=True,
        doc="API key for authentication"
    )
    
    is_enabled = Column(
        Boolean,
        nullable=False,
        server_default='true',
        doc="Whether the app is enabled"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Optional description of the app"
    )
    
    # Relationships
    document_templates = relationship(
        "DocumentTemplate",
        secondary="app_document_template",
        back_populates="apps"
    )
    
    def __repr__(self):
        return f"<App(id={self.app_id}, name='{self.app_name}')>"
