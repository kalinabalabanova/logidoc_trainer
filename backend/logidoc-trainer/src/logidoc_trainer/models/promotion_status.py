"""
Promotion Status model for LogiDoc Trainer.
"""

from sqlalchemy import Column, Text, Boolean, Integer, DateTime
from sqlalchemy.sql import func
from .base import Base


class PromotionStatus(Base):
    """
    Promotion Status model for tracking pending changes.
    
    Used by the field promotion service to determine if there are
    new custom fields to process. This allows the promotion service
    to run independently (as a separate service or scheduled job).
    """
    
    __tablename__ = "promotion_status"
    
    document_type = Column(
        Text,
        primary_key=True,
        doc="Document type this status applies to"
    )
    
    has_pending_changes = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="TRUE when new custom fields have been tracked since last promotion"
    )
    
    last_document_processed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When the last document was processed for this type"
    )
    
    last_promotion_run_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When field promotion last ran for this type"
    )
    
    pending_field_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Count of custom field frequency updates since last promotion"
    )
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="When this record was created"
    )
    
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        doc="When this record was last updated"
    )
    
    def __repr__(self):
        return f"<PromotionStatus(type='{self.document_type}', pending={self.has_pending_changes}, count={self.pending_field_count})>"
