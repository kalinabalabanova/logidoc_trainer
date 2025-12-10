"""
Canonical Field Repository for LogiDoc Trainer.
"""

from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..models.canonical_field import CanonicalField
from ..config.logging import LoggerMixin


class CanonicalFieldRepository(LoggerMixin):
    """
    Repository for Canonical Field operations.
    
    Handles CRUD operations for canonical fields with proper error handling
    and logging. Uses (canonical_key, document_type) as composite primary key.
    Only type-specific canonical fields are considered during lookup.
    Global canonical fields ('*') are NOT used as fallback.
    """
    
    def __init__(self, session: AsyncSession, document_type: str = '*'):
        """
        Initialize repository with database session.
        
        Args:
            session: Async database session
            document_type: Document type for operations (default '*' for global)
        """
        self.session = session
        self.document_type = document_type
    
    async def get_by_key(
        self, 
        canonical_key: str,
        document_type: str = None
    ) -> Optional[CanonicalField]:
        """
        Get canonical field by key and document type.
        Only checks type-specific canonical fields (no global fallback).
        
        Args:
            canonical_key: Unique key of the canonical field
            document_type: Document type (defaults to self.document_type)
            
        Returns:
            CanonicalField if found, None otherwise
        """
        doc_type = document_type or self.document_type
        try:
            # Only check specific document type (no global fallback)
            stmt = select(CanonicalField).where(
                CanonicalField.canonical_key == canonical_key,
                CanonicalField.document_type == doc_type
            )
            result = await self.session.execute(stmt)
            field = result.scalar_one_or_none()
            
            if field:
                self.logger.debug(
                    "Canonical field found",
                    canonical_key=canonical_key,
                    document_type=field.document_type
                )
            else:
                self.logger.debug(
                    "Canonical field not found",
                    canonical_key=canonical_key,
                    document_type=doc_type
                )
            
            return field
            
        except Exception as e:
            self.logger.error(
                "Failed to get canonical field by key",
                canonical_key=canonical_key,
                document_type=doc_type,
                error=str(e)
            )
            raise
    
    async def create(
        self, 
        canonical_key: str, 
        document_type: str = None,
        description: str = None, 
        section: str = None
    ) -> CanonicalField:
        """
        Create a new canonical field.
        
        Args:
            canonical_key: Unique key for the field (e.g., 'title')
            document_type: Document type (defaults to self.document_type)
            description: Field description
            section: Section the field belongs to (e.g., 'core')
            
        Returns:
            Created CanonicalField
            
        Raises:
            IntegrityError: If canonical key already exists for this doc type
        """
        doc_type = document_type or self.document_type
        try:
            field = CanonicalField(
                canonical_key=canonical_key,
                document_type=doc_type,
                description=description,
                section=section
            )
            
            self.session.add(field)
            await self.session.flush()
            
            self.logger.info(
                "Canonical field created",
                canonical_key=canonical_key,
                document_type=doc_type,
                section=section
            )
            
            return field
            
        except IntegrityError as e:
            await self.session.rollback()
            self.logger.warning(
                "Canonical field already exists",
                canonical_key=canonical_key,
                document_type=doc_type,
                error=str(e)
            )
            raise
        except Exception as e:
            await self.session.rollback()
            self.logger.error(
                "Failed to create canonical field",
                canonical_key=canonical_key,
                document_type=doc_type,
                error=str(e)
            )
            raise
    
    async def get_or_create(
        self, 
        canonical_key: str, 
        document_type: str = None,
        description: str = None,
        section: str = None
    ) -> Tuple[CanonicalField, bool]:
        """
        Get existing canonical field or create new one.
        
        Args:
            canonical_key: Unique key for the field
            document_type: Document type (defaults to self.document_type)
            description: Field description
            section: Section the field belongs to
            
        Returns:
            Tuple of (CanonicalField, was_created: bool)
        """
        doc_type = document_type or self.document_type
        
        # Try to get existing field
        field = await self.get_by_key(canonical_key, doc_type)
        
        if field:
            return field, False
        
        try:
            created_field = await self.create(
                canonical_key=canonical_key,
                document_type=doc_type,
                description=description,
                section=section
            )
            return created_field, True
        except IntegrityError:
            # Handle race condition
            self.logger.debug(
                "Canonical field created by another process, fetching",
                canonical_key=canonical_key,
                document_type=doc_type
            )
            existing = await self.get_by_key(canonical_key, doc_type)
            if existing:
                return existing, False
            raise
    
    async def get_all(self, document_type: str = None) -> List[CanonicalField]:
        """Get all canonical fields for a document type (type-specific only, no global)."""
        doc_type = document_type or self.document_type
        try:
            # Only get type-specific canonical fields (no global fallback)
            stmt = select(CanonicalField).where(
                CanonicalField.document_type == doc_type
            ).order_by(CanonicalField.canonical_key)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            self.logger.error("Failed to get all canonical fields", error=str(e))
            raise
    
    async def get_all_keys(self, document_type: str = None) -> List[str]:
        """Get all canonical field keys as a list for a document type."""
        fields = await self.get_all(document_type)
        return list(set(f.canonical_key for f in fields))
    
    async def list_by_section(
        self, 
        section: str,
        document_type: str = None
    ) -> List[CanonicalField]:
        """
        Get all canonical fields in a section (type-specific only).
        
        Args:
            section: Section name
            document_type: Document type (defaults to self.document_type)
            
        Returns:
            List of CanonicalField objects in the section
        """
        doc_type = document_type or self.document_type
        try:
            # Only get type-specific canonical fields (no global fallback)
            stmt = select(CanonicalField).where(
                CanonicalField.section == section,
                CanonicalField.document_type == doc_type
            ).order_by(CanonicalField.canonical_key)
            
            result = await self.session.execute(stmt)
            fields = result.scalars().all()
            
            self.logger.debug(
                "Retrieved canonical fields by section",
                section=section,
                document_type=doc_type,
                count=len(fields)
            )
            
            return list(fields)
            
        except Exception as e:
            self.logger.error(
                "Failed to list canonical fields by section",
                section=section,
                document_type=doc_type,
                error=str(e)
            )
            raise
