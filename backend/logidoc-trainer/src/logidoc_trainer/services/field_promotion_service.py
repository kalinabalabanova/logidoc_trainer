"""
Field Promotion Service for LogiDoc Trainer.

Handles promotion of frequently used custom fields to canonical fields.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from ..config.logging import LoggerMixin
from ..config.settings import ChatGPTConfig
from ..database.connection import get_database_manager
from ..repositories.custom_field_frequency_repository import CustomFieldFrequencyRepository
from ..repositories.canonical_field_repository import CanonicalFieldRepository
from ..repositories.field_synonym_repository import FieldSynonymRepository
from ..repositories.document_template_repository import DocumentTemplateRepository
from ..repositories.document_repository import DocumentRepository
from ..repositories.registry_version_repository import RegistryVersionRepository
from ..repositories.promotion_status_repository import PromotionStatusRepository
from ..models.document import Document
from ..models.document_template import DocumentTemplate


@dataclass
class PromotionCandidate:
    """A custom field that is a candidate for promotion."""
    field_name: str
    occurrence_count: int
    document_types: List[str]


@dataclass
class PromotionResult:
    """Result of a field promotion operation."""
    field_name: str
    canonical_key: str
    success: bool
    error: Optional[str] = None


class FieldPromotionService(LoggerMixin):
    """
    Service for promoting custom fields to canonical fields.
    
    Implements Steps 9, 10, 11 from Main flow:
    - Monitor custom field frequency
    - Promote frequent fields to canonical
    - Update templates after promotion
    """
    
    def __init__(
        self,
        min_occurrences: int = 3,
        chatgpt_config: ChatGPTConfig = None
    ):
        """
        Initialize the promotion service.
        
        Args:
            min_occurrences: Minimum occurrences within a document type to be a candidate (default: 3)
            chatgpt_config: ChatGPT configuration for AI synonym discovery
        """
        self.min_occurrences = min_occurrences
        self.chatgpt_config = chatgpt_config
        self._chatgpt_client = None
    
    def _get_chatgpt_client(self):
        """Lazy initialization of ChatGPT client."""
        if self._chatgpt_client is None and self.chatgpt_config:
            from .chatgpt_client import ChatGPTClient
            self._chatgpt_client = ChatGPTClient(self.chatgpt_config)
        return self._chatgpt_client
    
    async def get_promotion_candidates(self) -> List[PromotionCandidate]:
        """
        Get all custom fields that are candidates for promotion.
        
        Returns:
            List of promotion candidates (one per field/document_type combination)
        """
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                repo = CustomFieldFrequencyRepository(session)
                candidates = await repo.get_promotion_candidates(
                    min_occurrences=self.min_occurrences
                )
                
                return [
                    PromotionCandidate(
                        field_name=c.field_name,
                        occurrence_count=c.occurrence_count,
                        document_types=[c.document_type]  # Single document type per entry
                    )
                    for c in candidates
                ]
                
        except Exception as e:
            self.logger.error("Failed to get promotion candidates", error=str(e))
            raise
    
    async def promote_field(
        self,
        field_name: str,
        canonical_key: str = None,
        description: str = None,
        section: str = "promoted_fields",
        document_types: List[str] = None
    ) -> PromotionResult:
        """
        Promote a custom field to canonical for specific document types.
        
        Args:
            field_name: The custom field to promote
            canonical_key: The canonical key to use (defaults to field_name)
            description: Description for the canonical field
            section: Section to assign the field to
            document_types: List of document types to promote for (type-specific, not global)
            
        Returns:
            PromotionResult with success status
        """
        if canonical_key is None:
            canonical_key = field_name
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                # Get document types from frequency table if not provided
                freq_repo = CustomFieldFrequencyRepository(session)
                if not document_types:
                    # Look up document types where this field meets the promotion threshold
                    from sqlalchemy import select
                    from ..models.custom_field_frequency import CustomFieldFrequency
                    stmt = select(CustomFieldFrequency.document_type).where(
                        CustomFieldFrequency.field_name == field_name,
                        CustomFieldFrequency.promoted_to.is_(None),
                        CustomFieldFrequency.occurrence_count >= self.min_occurrences
                    )
                    result = await session.execute(stmt)
                    document_types = [row[0] for row in result.fetchall()]
                
                if not document_types:
                    self.logger.warning(
                        "No document types found for field promotion",
                        field_name=field_name
                    )
                    return PromotionResult(
                        field_name=field_name,
                        canonical_key=canonical_key,
                        success=False,
                        error="No document types found for this field"
                    )
                
                total_synonyms_added = 0
                
                # Process each document type separately
                for doc_type in document_types:
                    # Step 10a: Add to canonical_field table (per document type)
                    canonical_repo = CanonicalFieldRepository(session, document_type=doc_type)
                    canonical_field, was_created = await canonical_repo.get_or_create(
                        canonical_key=canonical_key,
                        document_type=doc_type,
                        description=description or f"Promoted from custom field: {field_name}",
                        section=section
                    )
                    
                    if not was_created:
                        self.logger.debug(
                            "Canonical field already exists for document type",
                            canonical_key=canonical_key,
                            document_type=doc_type
                        )
                    
                    # Step 10b: Add synonym mapping (original field name) - per document type
                    synonym_repo = FieldSynonymRepository(session, document_type=doc_type)
                    if field_name != canonical_key:
                        await synonym_repo.create_synonym(field_name, canonical_key, document_type=doc_type)
                    
                    # Step 10b.1: Use AI to discover additional synonyms for this document type
                    ai_synonyms = await self._discover_synonyms_with_ai(
                        field_name=field_name,
                        canonical_key=canonical_key,
                        description=description,
                        document_type=doc_type
                    )
                    
                    # Add AI-discovered synonyms (per document type)
                    added_count = 0
                    for synonym in ai_synonyms:
                        result = await synonym_repo.create_synonym(synonym, canonical_key, document_type=doc_type)
                        if result:
                            added_count += 1
                    
                    total_synonyms_added += added_count
                    
                    if added_count > 0:
                        self.logger.info(
                            "AI synonyms added for document type",
                            canonical_key=canonical_key,
                            document_type=doc_type,
                            added_count=added_count,
                            total_suggested=len(ai_synonyms)
                        )
                
                # Step 10c: Mark as promoted in frequency table (for each document type)
                for doc_type in document_types:
                    await freq_repo.mark_as_promoted(field_name, doc_type, canonical_key)
                
                # Step 10d: Update all affected templates
                # Remove from custom_fields, add to core_fields
                template_repo = DocumentTemplateRepository(session)
                
                for doc_type in document_types:
                    await template_repo.promote_field_in_schema(
                        document_type=doc_type,
                        field_name=field_name,
                        canonical_key=canonical_key
                    )
                
                self.logger.info(
                    "Templates updated after promotion",
                    field_name=field_name,
                    affected_templates=len(document_types),
                    total_synonyms_added=total_synonyms_added
                )
                
                # Step 13: Create new registry version for each document type
                version_repo = RegistryVersionRepository(session)
                for doc_type in document_types:
                    await version_repo.create_new_version(
                        document_type=doc_type,
                        description=f"Promoted field '{field_name}' to canonical '{canonical_key}'"
                    )
                
                await session.commit()
                
                self.logger.info(
                    "Field promoted successfully",
                    field_name=field_name,
                    canonical_key=canonical_key,
                    document_types=document_types,
                    section=section
                )
                
                return PromotionResult(
                    field_name=field_name,
                    canonical_key=canonical_key,
                    success=True
                )
                
        except Exception as e:
            self.logger.error(
                "Failed to promote field",
                field_name=field_name,
                error=str(e)
            )
            return PromotionResult(
                field_name=field_name,
                canonical_key=canonical_key or field_name,
                success=False,
                error=str(e)
            )
    
    async def _discover_synonyms_with_ai(
        self,
        field_name: str,
        canonical_key: str,
        description: str = None,
        document_type: str = None
    ) -> List[str]:
        """
        Use AI to discover synonyms for a promoted field for a specific document type.
        
        Args:
            field_name: The original field name
            canonical_key: The canonical key being created
            description: Optional description of the field
            document_type: The document type to find synonyms for (type-specific)
            
        Returns:
            List of discovered synonyms
        """
        client = self._get_chatgpt_client()
        if not client:
            self.logger.info(
                "ChatGPT client not configured, skipping AI synonym discovery",
                field_name=field_name
            )
            return []
        
        try:
            response = await client.find_field_synonyms(
                field_name=canonical_key,
                description=description,
                document_type=document_type
            )
            
            if response.success and response.data:
                synonyms = response.data.get('synonyms', [])
                # Filter out the original field name and canonical key
                synonyms = [
                    s for s in synonyms 
                    if s != field_name and s != canonical_key
                ]
                
                self.logger.info(
                    "AI discovered synonyms for document type",
                    canonical_key=canonical_key,
                    document_type=document_type,
                    synonyms_count=len(synonyms),
                    tokens_used=response.tokens_used
                )
                
                return synonyms
            else:
                self.logger.warning(
                    "AI synonym discovery failed",
                    field_name=field_name,
                    document_type=document_type,
                    error=response.error
                )
                return []
                
        except Exception as e:
            self.logger.error(
                "Error in AI synonym discovery",
                field_name=field_name,
                document_type=document_type,
                error=str(e)
            )
            return []
    
    async def auto_promote_candidates(self) -> List[PromotionResult]:
        """
        Automatically promote all eligible candidates.
        
        Only runs if there are pending changes in the database.
        Clears pending changes after successful promotion.
        
        Returns:
            List of promotion results
        """
        db_manager = get_database_manager()
        
        # Check if there are pending changes
        async with db_manager.get_session() as session:
            status_repo = PromotionStatusRepository(session)
            has_pending = await status_repo.has_any_pending_changes()
            
            if not has_pending:
                self.logger.info("No pending changes, skipping promotion")
                return []
            
            # Get document types with pending changes
            pending_types = await status_repo.get_types_with_pending_changes()
        
        # Get promotion candidates
        candidates = await self.get_promotion_candidates()
        results = []
        
        if not candidates:
            self.logger.info("No promotion candidates found")
            # Clear pending changes even if no candidates met criteria
            async with db_manager.get_session() as session:
                status_repo = PromotionStatusRepository(session)
                await status_repo.clear_all_pending_changes(pending_types)
                await session.commit()
            return []
        
        self.logger.info(
            "Starting auto-promotion",
            candidates_count=len(candidates),
            pending_types=pending_types
        )
        
        # Track which document types were affected by promotions
        affected_types = set()
        
        for candidate in candidates:
            result = await self.promote_field(
                field_name=candidate.field_name,
                description=f"Auto-promoted field appearing {candidate.occurrence_count} times across {len(candidate.document_types)} document types"
            )
            results.append(result)
            
            if result.success:
                affected_types.update(candidate.document_types)
                
                # Align historical documents for this promoted field
                alignment_result = await self.align_historical_data(
                    field_name=candidate.field_name,
                    canonical_key=result.canonical_key,
                    document_types=candidate.document_types
                )
                self.logger.info(
                    "Historical alignment after promotion",
                    field_name=candidate.field_name,
                    moved=alignment_result.get('moved', 0),
                    extracted=alignment_result.get('extracted', 0),
                    skipped=alignment_result.get('skipped', 0)
                )
        
        successful = sum(1 for r in results if r.success)
        self.logger.info(
            "Auto-promotion completed",
            total=len(results),
            successful=successful,
            failed=len(results) - successful
        )
        
        # Clear pending changes for all types that had pending changes
        async with db_manager.get_session() as session:
            status_repo = PromotionStatusRepository(session)
            await status_repo.clear_all_pending_changes(pending_types)
            await session.commit()
            
            self.logger.info(
                "Cleared pending changes",
                types=pending_types
            )
        
        return results
    
    async def align_historical_data(
        self,
        field_name: str,
        canonical_key: str,
        document_types: List[str] = None
    ) -> Dict[str, int]:
        """
        Align historical documents after field promotion.
        
        For each document of the specified types:
        1. If the promoted field exists in custom_fields -> move it to canonical_data
        2. If the field exists in extracted_data (under field_name or synonyms) -> copy to canonical_data
        3. Only if field truly doesn't exist anywhere -> skip (don't add null)
        
        Args:
            field_name: Original custom field name
            canonical_key: New canonical key
            document_types: List of document types to align (required)
            
        Returns:
            Dict with 'moved', 'extracted', and 'skipped' counts
        """
        if not document_types:
            self.logger.warning(
                "align_historical_data called without document_types - skipping"
            )
            return {'moved': 0, 'extracted': 0, 'skipped': 0}
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                from sqlalchemy import select
                
                # Get template IDs for the specified document types
                template_repo = DocumentTemplateRepository(session)
                template_ids = []
                for doc_type in document_types:
                    template = await template_repo.get_by_document_type(doc_type)
                    if template:
                        template_ids.append(template.template_id)
                
                if not template_ids:
                    self.logger.warning(
                        "No templates found for document types",
                        document_types=document_types
                    )
                    return {'moved': 0, 'extracted': 0, 'skipped': 0}
                
                # Get all synonyms for this field (to check extracted_data)
                synonym_repo = FieldSynonymRepository(session)
                field_names_to_check = {field_name, canonical_key}
                
                # Add synonyms for each document type
                for doc_type in document_types:
                    synonym_repo_typed = FieldSynonymRepository(session, document_type=doc_type)
                    await synonym_repo_typed.load_synonym_map()
                    # Get synonyms that map to this canonical key
                    for (syn, dtype), canon in synonym_repo_typed._synonym_cache.items():
                        if canon == canonical_key and dtype in (doc_type, '*'):
                            field_names_to_check.add(syn)
                
                # Find all documents of these types
                stmt = select(Document).where(
                    Document.template_id.in_(template_ids)
                )
                result = await session.execute(stmt)
                documents = result.scalars().all()
                
                moved_count = 0
                extracted_count = 0
                skipped_count = 0
                
                for doc in documents:
                    custom_fields = dict(doc.custom_fields or {})
                    canonical_data = dict(doc.canonical_data or {})
                    extracted_data = dict(doc.extracted_data or {})
                    
                    # Skip if already in canonical_data
                    if canonical_key in canonical_data and canonical_data[canonical_key] is not None:
                        continue
                    
                    value_found = None
                    source = None
                    
                    # Case 1: Check custom_fields first
                    if field_name in custom_fields:
                        value_found = custom_fields.pop(field_name)
                        doc.custom_fields = custom_fields
                        source = 'custom_fields'
                    
                    # Case 2: Check extracted_data under various field names
                    if value_found is None:
                        # Check in extracted_data.fields if it exists
                        fields_data = extracted_data.get('fields', extracted_data)
                        
                        for check_name in field_names_to_check:
                            if check_name in fields_data:
                                val = fields_data[check_name]
                                # Handle both direct values and nested {value: ...} structures
                                if isinstance(val, dict) and 'value' in val:
                                    value_found = val['value']
                                else:
                                    value_found = val
                                source = 'extracted_data'
                                break
                    
                    # Update canonical_data if value found
                    if value_found is not None:
                        canonical_data[canonical_key] = value_found
                        doc.canonical_data = canonical_data
                        
                        if source == 'custom_fields':
                            moved_count += 1
                            self.logger.debug(
                                "Moved field from custom to canonical",
                                document_id=str(doc.document_id),
                                field_name=field_name,
                                canonical_key=canonical_key
                            )
                        else:
                            extracted_count += 1
                            self.logger.debug(
                                "Extracted field value to canonical",
                                document_id=str(doc.document_id),
                                field_name=field_name,
                                canonical_key=canonical_key
                            )
                    else:
                        # Field doesn't exist in this document - skip, don't add null
                        skipped_count += 1
                        self.logger.debug(
                            "Field not found in document, skipping",
                            document_id=str(doc.document_id),
                            canonical_key=canonical_key
                        )
                
                await session.commit()
                
                self.logger.info(
                    "Historical data alignment completed",
                    field_name=field_name,
                    canonical_key=canonical_key,
                    documents_moved=moved_count,
                    documents_extracted=extracted_count,
                    documents_skipped=skipped_count,
                    document_types=document_types
                )
                
                return {'moved': moved_count, 'extracted': extracted_count, 'skipped': skipped_count}
                
        except Exception as e:
            self.logger.error(
                "Failed to align historical data",
                field_name=field_name,
                canonical_key=canonical_key,
                error=str(e)
            )
            raise
    
    async def promote_and_align(
        self,
        field_name: str,
        canonical_key: str = None,
        description: str = None,
        section: str = "promoted_fields",
        align_historical: bool = True
    ) -> PromotionResult:
        """
        Full promotion workflow: promote field and optionally align historical data.
        
        Args:
            field_name: The custom field to promote
            canonical_key: The canonical key to use
            description: Description for the canonical field
            section: Section to assign the field to
            align_historical: Whether to align historical documents
            
        Returns:
            PromotionResult with success status
        """
        # Step 9: Promote the field
        result = await self.promote_field(
            field_name=field_name,
            canonical_key=canonical_key,
            description=description,
            section=section
        )
        
        if not result.success:
            return result
        
        # Step 10: Align historical data (optional)
        if align_historical:
            try:
                alignment_result = await self.align_historical_data(
                    field_name=field_name,
                    canonical_key=result.canonical_key
                )
                self.logger.info(
                    "Full promotion completed with historical alignment",
                    field_name=field_name,
                    canonical_key=result.canonical_key,
                    documents_moved=alignment_result.get('moved', 0),
                    documents_extracted=alignment_result.get('extracted', 0),
                    documents_skipped=alignment_result.get('skipped', 0)
                )
            except Exception as e:
                self.logger.warning(
                    "Historical alignment failed, but promotion succeeded",
                    field_name=field_name,
                    error=str(e)
                )
        
        return result
    
    async def align_all_documents_for_type(
        self,
        document_type: str
    ) -> Dict[str, int]:
        """
        Align all documents of a specific type to have all canonical fields.
        
        Ensures every document has all canonical fields in canonical_data,
        adding null values for any missing fields.
        
        Args:
            document_type: The document type to align
            
        Returns:
            Dict with count of documents updated
        """
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                from sqlalchemy import select
                
                # Get all canonical fields for this document type
                canonical_repo = CanonicalFieldRepository(session, document_type=document_type)
                canonical_fields = await canonical_repo.get_all(document_type)
                canonical_keys = {cf.canonical_key for cf in canonical_fields}
                
                # Also get global canonical fields
                global_repo = CanonicalFieldRepository(session, document_type='*')
                global_fields = await global_repo.get_all('*')
                canonical_keys.update(cf.canonical_key for cf in global_fields)
                
                if not canonical_keys:
                    self.logger.info(
                        "No canonical fields found for document type",
                        document_type=document_type
                    )
                    return {'updated': 0}
                
                # Get template for this document type
                template_repo = DocumentTemplateRepository(session)
                template = await template_repo.get_by_document_type(document_type)
                
                if not template:
                    self.logger.warning(
                        "No template found for document type",
                        document_type=document_type
                    )
                    return {'updated': 0}
                
                # Find all documents of this type
                stmt = select(Document).where(
                    Document.template_id == template.template_id
                )
                result = await session.execute(stmt)
                documents = result.scalars().all()
                
                updated_count = 0
                
                for doc in documents:
                    canonical_data = dict(doc.canonical_data or {})
                    custom_fields = dict(doc.custom_fields or {})
                    updated = False
                    
                    for canonical_key in canonical_keys:
                        # If canonical field is missing, check custom_fields or add null
                        if canonical_key not in canonical_data:
                            if canonical_key in custom_fields:
                                # Move from custom to canonical
                                canonical_data[canonical_key] = custom_fields.pop(canonical_key)
                                doc.custom_fields = custom_fields
                            else:
                                # Add as null
                                canonical_data[canonical_key] = None
                            updated = True
                    
                    if updated:
                        doc.canonical_data = canonical_data
                        updated_count += 1
                
                await session.commit()
                
                self.logger.info(
                    "Document alignment completed for type",
                    document_type=document_type,
                    documents_updated=updated_count,
                    canonical_fields_count=len(canonical_keys)
                )
                
                return {'updated': updated_count}
                
        except Exception as e:
            self.logger.error(
                "Failed to align documents for type",
                document_type=document_type,
                error=str(e)
            )
            raise
