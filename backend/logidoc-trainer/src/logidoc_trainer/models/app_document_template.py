"""
App-Document Template association model for LogiDoc Trainer.
"""

from sqlalchemy import Column, ForeignKey, Table
from sqlalchemy.dialects.postgresql import UUID
from .base import Base


# Association table for many-to-many relationship between App and DocumentTemplate
app_document_template = Table(
    'app_document_template',
    Base.metadata,
    Column(
        'app_id',
        UUID(as_uuid=True),
        ForeignKey('app.app_id'),
        primary_key=True
    ),
    Column(
        'template_id',
        UUID(as_uuid=True),
        ForeignKey('document_template.template_id'),
        primary_key=True
    )
)
