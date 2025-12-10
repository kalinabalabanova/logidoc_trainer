"""
Field Synonym Repository for LogiDoc Trainer.
"""

from typing import Optional, Dict, List, Any, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..models.field_synonym import FieldSynonym
from ..models.canonical_field import CanonicalField
from ..config.logging import LoggerMixin


class FieldSynonymRepository(LoggerMixin):
    """
    Repository for Field Synonym operations.
    
    Handles mapping of field names to canonical keys per document type.
    Type-specific synonyms/fields take precedence, with global ('*') as fallback.
    """
    
    def __init__(self, session: AsyncSession, document_type: str = '*'):
        self.session = session
        self.document_type = document_type
        # Cache: (synonym, doc_type) -> canonical_key
        self._synonym_cache: Dict[Tuple[str, str], str] = {}
    
    async def load_synonym_map(self) -> Dict[str, str]:
        """
        Load synonyms for current document type AND global ('*').
        Type-specific takes precedence over global.
        Returns a simple dict for backward compatibility.
        """
        from sqlalchemy import or_
        
        try:
            # Load synonyms for specific doc type AND global '*'
            stmt = select(FieldSynonym).where(
                or_(
                    FieldSynonym.document_type == self.document_type,
                    FieldSynonym.document_type == '*'
                )
            )
            result = await self.session.execute(stmt)
            synonyms = result.scalars().all()
            
            # Build cache with (synonym, doc_type) keys
            self._synonym_cache = {}
            simple_cache = {}
            for s in synonyms:
                self._synonym_cache[(s.synonym, s.document_type)] = s.canonical_key
                # For simple_cache, type-specific takes precedence over global
                if s.document_type == self.document_type or s.synonym not in simple_cache:
                    simple_cache[s.synonym] = s.canonical_key
            
            self.logger.info("Synonym map loaded", count=len(simple_cache), document_type=self.document_type)
            return simple_cache
        except Exception as e:
            self.logger.error("Failed to load synonym map", error=str(e))
            raise
    
    async def get_canonical_key(self, field_name: str) -> Optional[str]:
        """
        Get canonical key for a field name.
        
        Checks type-specific first, then falls back to global ('*').
        """
        from sqlalchemy import or_
        
        # Check type-specific synonym first, then global
        if (field_name, self.document_type) in self._synonym_cache:
            return self._synonym_cache[(field_name, self.document_type)]
        if (field_name, '*') in self._synonym_cache:
            return self._synonym_cache[(field_name, '*')]
        
        # Check if it's already a canonical key (type-specific or global)
        try:
            stmt = select(CanonicalField).where(
                CanonicalField.canonical_key == field_name,
                or_(
                    CanonicalField.document_type == self.document_type,
                    CanonicalField.document_type == '*'
                )
            )
            result = await self.session.execute(stmt)
            canonical = result.scalars().first()
            
            if canonical:
                return canonical.canonical_key
            
            return None
        except Exception as e:
            self.logger.error("Failed to check canonical key", field_name=field_name, error=str(e))
            return None
    
    async def map_fields_to_canonical(
        self, 
        extracted_fields: Dict[str, Any]
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Map extracted fields to canonical and custom fields.
        
        Returns:
            Tuple of (canonical_data, custom_fields)
        """
        if not self._synonym_cache:
            await self.load_synonym_map()
        
        canonical_data = {}
        custom_fields = {}
        
        for field_name, value in extracted_fields.items():
            canonical_key = await self.get_canonical_key(field_name)
            
            if canonical_key:
                canonical_data[canonical_key] = value
                self.logger.debug(
                    "Field mapped to canonical",
                    field_name=field_name,
                    canonical_key=canonical_key
                )
            else:
                custom_fields[field_name] = value
                self.logger.debug(
                    "Field marked as custom",
                    field_name=field_name
                )
        
        return canonical_data, custom_fields
    
    async def create_synonym(
        self, 
        synonym: str, 
        canonical_key: str,
        document_type: str = None
    ) -> Optional[FieldSynonym]:
        """
        Create a new synonym mapping for a document type.
        
        Args:
            synonym: The alternative field name
            canonical_key: The canonical field key
            document_type: Document type (defaults to self.document_type)
        
        Returns None if synonym already exists (no error raised).
        """
        doc_type = document_type or self.document_type
        
        # Check if synonym already exists for this doc type
        try:
            stmt = select(FieldSynonym).where(
                FieldSynonym.synonym == synonym,
                FieldSynonym.document_type == doc_type
            )
            result = await self.session.execute(stmt)
            existing = result.scalar_one_or_none()
            
            if existing:
                self.logger.debug(
                    "Synonym already exists",
                    synonym=synonym,
                    document_type=doc_type,
                    existing_canonical_key=existing.canonical_key
                )
                return None
            
            field_synonym = FieldSynonym(
                synonym=synonym,
                document_type=doc_type,
                canonical_key=canonical_key
            )
            self.session.add(field_synonym)
            await self.session.flush()
            
            # Update cache
            self._synonym_cache[(synonym, doc_type)] = canonical_key
            
            self.logger.info(
                "Synonym created", 
                synonym=synonym, 
                document_type=doc_type,
                canonical_key=canonical_key
            )
            return field_synonym
        except Exception as e:
            self.logger.error("Failed to create synonym", synonym=synonym, error=str(e))
            return None
    
    async def get_all_synonyms_for_key(
        self, 
        canonical_key: str,
        document_type: str = None
    ) -> List[FieldSynonym]:
        """Get all synonyms for a canonical key and document type (type-specific only)."""
        doc_type = document_type or self.document_type
        try:
            # Only get type-specific synonyms (no global fallback)
            stmt = select(FieldSynonym).where(
                FieldSynonym.canonical_key == canonical_key,
                FieldSynonym.document_type == doc_type
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            self.logger.error("Failed to get synonyms", canonical_key=canonical_key, error=str(e))
            raise
