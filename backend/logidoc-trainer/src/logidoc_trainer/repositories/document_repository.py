"""
Document Repository for LogiDoc Trainer.
"""

from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..models.document import Document
from ..config.logging import LoggerMixin


class DocumentRepository(LoggerMixin):
    """
    Repository for Document operations.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(
        self,
        template_id: UUID,
        filename: str,
        extracted_data: Dict[str, Any],
        canonical_data: Dict[str, Any] = None,
        custom_fields: Dict[str, Any] = None,
        registry_version: str = None
    ) -> Document:
        """Create a new document record."""
        try:
            document = Document(
                template_id=template_id,
                filename=filename,
                extracted_data=extracted_data,
                canonical_data=canonical_data,
                custom_fields=custom_fields,
                registry_version=registry_version,
                ts_processed=datetime.now()
            )
            self.session.add(document)
            await self.session.flush()
            
            self.logger.info(
                "Document created",
                filename=filename,
                document_id=str(document.document_id),
                template_id=str(template_id)
            )
            return document
        except Exception as e:
            self.logger.error("Failed to create document", filename=filename, error=str(e))
            raise
    
    async def get_by_id(self, document_id: UUID) -> Optional[Document]:
        """Get document by ID."""
        try:
            stmt = select(Document).where(Document.document_id == document_id)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error("Failed to get document", document_id=str(document_id), error=str(e))
            raise
    
    async def get_by_filename(self, filename: str) -> Optional[Document]:
        """Get document by filename."""
        try:
            stmt = select(Document).where(Document.filename == filename)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error("Failed to get document by filename", filename=filename, error=str(e))
            raise
    
    async def get_by_template(self, template_id: UUID) -> List[Document]:
        """Get all documents for a template."""
        try:
            stmt = select(Document).where(
                Document.template_id == template_id
            ).order_by(Document.ts_uploaded.desc())
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            self.logger.error("Failed to get documents by template", template_id=str(template_id), error=str(e))
            raise
    
    async def update_processed_data(
        self,
        document_id: UUID,
        canonical_data: Dict[str, Any],
        custom_fields: Dict[str, Any],
        registry_version: str = None
    ) -> Document:
        """Update document with processed data."""
        try:
            stmt = select(Document).where(Document.document_id == document_id)
            result = await self.session.execute(stmt)
            document = result.scalar_one_or_none()
            
            if document:
                document.canonical_data = canonical_data
                document.custom_fields = custom_fields
                document.registry_version = registry_version
                document.ts_processed = datetime.now()
                await self.session.flush()
                
                self.logger.info("Document updated", document_id=str(document_id))
            
            return document
        except Exception as e:
            self.logger.error("Failed to update document", document_id=str(document_id), error=str(e))
            raise
    
    async def list_all(self, limit: int = 100) -> List[Document]:
        """Get all documents with optional limit."""
        stmt = select(Document).order_by(Document.ts_uploaded.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
