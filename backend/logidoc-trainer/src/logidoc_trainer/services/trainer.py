"""
Main document trainer service for LogiDoc Trainer.
"""

from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ..config.settings import ChatGPTConfig, TrainerConfig
from ..config.logging import LoggerMixin
from ..services.file_processor import FileProcessor, FileInfo
from ..services.chatgpt_client import ChatGPTClient, DocumentAnalysisResponse
from ..database.connection import get_database_manager
from ..repositories.document_template_repository import DocumentTemplateRepository
from ..repositories.document_repository import DocumentRepository
from ..repositories.field_synonym_repository import FieldSynonymRepository
from ..repositories.custom_field_frequency_repository import CustomFieldFrequencyRepository
from ..repositories.registry_version_repository import RegistryVersionRepository
from ..repositories.promotion_status_repository import PromotionStatusRepository
from .processing_logger import FileProcessingLogger
from .field_promotion_service import FieldPromotionService


@dataclass
class ProcessingResult:
    """Result of processing a single document."""
    
    file_info: FileInfo
    success: bool
    document_type: Optional[str] = None
    canonical_fields_count: int = 0
    custom_fields_count: int = 0
    processing_time: float = 0.0
    error: Optional[str] = None
    tokens_used: int = 0


@dataclass
class TrainingStats:
    """Statistics for the entire training session."""
    
    total_files: int = 0
    processed_files: int = 0
    failed_files: int = 0
    skipped_files: int = 0
    total_tokens_used: int = 0
    total_processing_time: float = 0.0
    document_types_discovered: int = 0
    documents_stored: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class DocumentTrainer(LoggerMixin):
    """
    Main document training service.
    
    Orchestrates the entire document processing workflow including
    file discovery, AI analysis, and database storage.
    """
    
    def __init__(self, chatgpt_config: ChatGPTConfig, trainer_config: TrainerConfig):
        """
        Initialize document trainer.
        
        Args:
            chatgpt_config: ChatGPT API configuration
            trainer_config: Training process configuration
        """
        self.chatgpt_config = chatgpt_config
        self.trainer_config = trainer_config
        
        # Initialize services
        self.file_processor = FileProcessor(
            supported_formats=trainer_config.supported_formats,
            max_file_size_mb=trainer_config.max_file_size_mb
        )
        self.chatgpt_client = ChatGPTClient(chatgpt_config)
        
        # Training state
        self.stats = TrainingStats()
        self.processed_files: List[ProcessingResult] = []
        
        self.logger.info(
            "DocumentTrainer initialized",
            input_directory=str(trainer_config.input_directory),
            processing_mode="sequential",
            dry_run=trainer_config.dry_run
        )
    
    async def train_from_directory(self) -> TrainingStats:
        """
        Train from documents in the configured directory.
        
        Returns:
            Training statistics
            
        Raises:
            Exception: If training process fails
        """
        self.stats.start_time = datetime.now()
        
        try:
            self.logger.info("Starting document training process")
            
            # Discover files
            files = await self._discover_files()
            self.stats.total_files = len(files)
            
            if not files:
                self.logger.warning("No files found to process")
                return self.stats
            
            # Log processing plan
            file_stats = self.file_processor.get_processing_stats(files)
            self.logger.info(
                "Files discovered for processing",
                **file_stats
            )
            
            # Process files sequentially
            await self._process_files_sequentially(files)
            
            # Generate final statistics
            self._finalize_stats()
            
            self.logger.info(
                "Training completed",
                processed_files=self.stats.processed_files,
                failed_files=self.stats.failed_files,
                total_tokens=self.stats.total_tokens_used,
                processing_time=self.stats.total_processing_time
            )
            
            return self.stats
            
        except Exception as e:
            self.logger.error("Training process failed", error=str(e))
            raise
        finally:
            self.stats.end_time = datetime.now()
    
    async def _discover_files(self) -> List[FileInfo]:
        """
        Discover files to process.
        
        Returns:
            List of file information objects
        """
        self.logger.info("Discovering files", directory=str(self.trainer_config.input_directory))
        
        files = []
        try:
            for file_info in self.file_processor.discover_files(
                directory=self.trainer_config.input_directory,
                resume_from=self.trainer_config.resume_from
            ):
                # Additional format validation
                if self.file_processor.validate_file_format(file_info):
                    files.append(file_info)
                else:
                    self.stats.skipped_files += 1
                    self.logger.debug("File skipped: format validation failed", file=file_info.name)
            
            return files
            
        except Exception as e:
            self.logger.error("File discovery failed", error=str(e))
            raise
    
    async def _process_files_sequentially(self, files: List[FileInfo]) -> None:
        """
        Process files sequentially one by one.
        
        Args:
            files: List of files to process
        """
        total_files = len(files)
        
        def log_output(text: str):
            """Output to both console and log file."""
            print(text)
            if FileProcessingLogger._log_file:
                FileProcessingLogger._log_file.write(text + '\n')
                FileProcessingLogger._log_file.flush()
        
        log_output(f"\n{'='*60}")
        log_output(f"Starting batch processing: {total_files} files")
        log_output(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        log_output(f"{'='*60}\n")
        
        for file_index, file_info in enumerate(files, 1):
            # Process single file with file number context
            result = await self._process_single_file(file_info, file_index, total_files)
            self.processed_files.append(result)
            
            # Update statistics
            if result.success:
                self.stats.processed_files += 1
                self.stats.total_tokens_used += result.tokens_used
                self.stats.total_processing_time += result.processing_time
            else:
                self.stats.failed_files += 1
        
        # Print final summary
        log_output(f"\n{'='*60}")
        log_output(f"Batch processing complete")
        log_output(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        log_output(f"  Processed: {self.stats.processed_files}/{total_files}")
        log_output(f"  Failed: {self.stats.failed_files}")
        log_output(f"  Documents stored: {self.stats.documents_stored}")
        log_output(f"  Total tokens: {self.stats.total_tokens_used}")
        log_output(f"{'='*60}\n")
        
        # Run field promotion service at the end of training
        await self._run_field_promotion(log_output)
    
    
    async def _process_single_file(
        self, 
        file_info: FileInfo, 
        file_number: int = 0, 
        total_files: int = 0
    ) -> ProcessingResult:
        """
        Process a single document file with structured logging.
        
        Args:
            file_info: File information
            file_number: Current file number in batch
            total_files: Total files in batch
            
        Returns:
            Processing result
        """
        import time
        start_time = time.time()
        
        # Initialize structured logger for this file
        plog = FileProcessingLogger(file_info.name, file_number, total_files)
        plog.start(file_type=file_info.extension)
        
        try:
            # Read file content
            with open(file_info.path, 'rb') as f:
                file_content = f.read()
            
            plog.log_step("File content loaded", size_mb=f"{file_info.size_mb:.2f}")
            
            # Step 1: Fetch all existing document types
            existing_types = await self._get_all_document_types()
            plog.log_step(f"Fetched {len(existing_types)} existing document types")
            
            # Step 2: AI Call #1 - Classify document type
            type_response = await self.chatgpt_client.classify_document_type(
                file_content, file_info.name, existing_types
            )
            
            if not type_response.success:
                plog.log_error(f"Document type classification failed: {type_response.error}")
                plog.finish(success=False, tokens_used=type_response.tokens_used)
                return ProcessingResult(
                    file_info=file_info,
                    success=False,
                    error=f"Document type classification failed: {type_response.error}",
                    processing_time=time.time() - start_time,
                    tokens_used=type_response.tokens_used
                )
            
            document_type = type_response.data.get('document_type')
            if not document_type:
                plog.log_error("No document type returned from API")
                plog.finish(success=False, tokens_used=type_response.tokens_used)
                return ProcessingResult(
                    file_info=file_info,
                    success=False,
                    error="No document type returned from API",
                    processing_time=time.time() - start_time,
                    tokens_used=type_response.tokens_used
                )
            
            is_new_type = type_response.data.get('is_new_type', False)
            confidence = type_response.data.get('confidence', 0)
            plog.log_document_type(document_type, confidence)
            if is_new_type:
                plog.log_step(f"NEW document type: {document_type}")
            
            total_tokens = type_response.tokens_used
            
            # Step 3: Get or create document template
            template, was_created = await self._get_or_create_template_with_status(
                document_type, type_response.data
            )
            plog.log_template(str(template.template_id), document_type, created=was_created)
            
            # Step 4: Extract known fields from template (merge canonical + custom)
            known_fields = self._extract_known_fields_from_template(template.document_schema)
            plog.log_step(f"Extracted {len(known_fields)} known fields from template")
            
            # Step 5: AI Call #2 - Extract fields with known fields list
            fields_response = await self.chatgpt_client.extract_all_fields(
                file_content, file_info.name, document_type,
                known_fields=known_fields
            )
            
            extracted_data = {}
            if fields_response.success and fields_response.data:
                extracted_data = self._flatten_fields(fields_response.data)
                total_tokens += fields_response.tokens_used
            
            # Step 6: Map fields to canonical and custom
            canonical_data, custom_fields = await self._map_fields_to_canonical(extracted_data, document_type)
            
            canonical_fields_count = len(canonical_data)
            custom_fields_count = len(custom_fields)
            
            plog.log_field_extraction(
                total_fields=len(extracted_data),
                canonical=canonical_fields_count,
                custom=custom_fields_count
            )
            
            # Step 5: Store the document with enrichment
            document_id = await self._store_document_with_logging(
                plog=plog,
                template_id=template.template_id,
                filename=file_info.name,
                extracted_data=extracted_data,
                canonical_data=canonical_data,
                custom_fields=custom_fields,
                document_type=document_type
            )
            
            processing_time = time.time() - start_time
            plog.finish(success=True, tokens_used=total_tokens)
            
            return ProcessingResult(
                file_info=file_info,
                success=True,
                document_type=document_type,
                canonical_fields_count=canonical_fields_count,
                custom_fields_count=custom_fields_count,
                processing_time=processing_time,
                tokens_used=total_tokens
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            plog.log_error(str(e))
            plog.finish(success=False)
            
            return ProcessingResult(
                file_info=file_info,
                success=False,
                error=str(e),
                processing_time=processing_time
            )
    
    async def _get_or_create_template(self, document_type: str, type_data: Dict[str, Any]) -> 'DocumentTemplate':
        """Get or create document template (returns template only)."""
        template, _ = await self._get_or_create_template_with_status(document_type, type_data)
        return template
    
    async def _get_or_create_template_with_status(
        self, 
        document_type: str, 
        type_data: Dict[str, Any]
    ) -> tuple['DocumentTemplate', bool]:
        """
        Get or create document template with creation status.
        
        New templates inherit from base_document if it exists.
        """
        if self.trainer_config.dry_run:
            from ..models.document_template import DocumentTemplate
            import uuid
            mock_template = DocumentTemplate()
            mock_template.template_id = uuid.uuid4()
            mock_template.document_type = document_type
            return mock_template, True
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                repo = DocumentTemplateRepository(session)
                
                # Check if template already exists
                existing = await repo.get_by_document_type(document_type)
                if existing:
                    return existing, False
                
                # Try to get base_document template for schema inheritance
                base_template = await repo.get_base_template()
                
                # Create schema - inherit core_fields from base if available
                base_core_fields = {}
                if base_template and base_template.document_schema:
                    base_sections = base_template.document_schema.get('sections', {})
                    raw_core = base_sections.get('core_fields', {})
                    # Handle both dict and list formats for backward compatibility
                    if isinstance(raw_core, dict):
                        base_core_fields = dict(raw_core)
                    elif isinstance(raw_core, list):
                        base_core_fields = {f: {"name": f, "data_type": "string"} for f in raw_core}
                
                default_schema = {
                    "sections": {
                        "core_fields": base_core_fields,  # Inherit from base
                        "custom_fields": {}  # Will be populated as documents are processed
                    },
                    "mandatory_fields": [],
                    "document_type": document_type,
                    "confidence": type_data.get('confidence', 0),
                    "reasoning": type_data.get('reasoning', '')
                }
                
                # Create template
                template = await repo.create(
                    document_type=document_type,
                    document_schema=default_schema,
                    tags=[document_type]
                )
                await session.commit()
                
                self.logger.info(
                    "New template created",
                    document_type=document_type,
                    template_id=str(template.template_id)
                )
                
                return template, True
                
        except Exception as e:
            self.logger.error(
                "Failed to get/create template",
                document_type=document_type,
                error=str(e)
            )
            raise
    
    def _extract_known_fields_from_template(self, document_schema: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Extract all known fields from template schema with descriptions (merge canonical + custom fields).
        
        Args:
            document_schema: Template document_schema
            
        Returns:
            List of dicts with: name, data_type, description
        """
        if not document_schema:
            return []
        
        known_fields = []
        seen_names = set()
        sections = document_schema.get('sections', {})
        
        # Iterate through all sections and collect field definitions
        for section_name, section_data in sections.items():
            if isinstance(section_data, dict):
                # Section contains field definitions
                for field_name, field_def in section_data.items():
                    if field_name not in seen_names:
                        seen_names.add(field_name)
                        
                        # Extract field metadata
                        if isinstance(field_def, dict):
                            known_fields.append({
                                'name': field_name,
                                'data_type': field_def.get('data_type', 'string'),
                                'description': field_def.get('description', '')
                            })
                        else:
                            # Fallback for simple field names
                            known_fields.append({
                                'name': field_name,
                                'data_type': 'string',
                                'description': ''
                            })
            elif isinstance(section_data, list):
                # Section is a list of field names (legacy format)
                for field_name in section_data:
                    if field_name not in seen_names:
                        seen_names.add(field_name)
                        known_fields.append({
                            'name': field_name,
                            'data_type': 'string',
                            'description': ''
                        })
        
        self.logger.debug(
            "Extracted known fields from template",
            count=len(known_fields),
            fields=[f['name'] for f in known_fields]
        )
        
        return known_fields
    
    async def _get_all_document_types(self) -> List[str]:
        """
        Fetch all existing document types (excluding base_document).
        
        Returns list of document type strings.
        """
        if self.trainer_config.dry_run:
            return []
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                from sqlalchemy import select
                from ..models.document_template import DocumentTemplate
                
                # Get all templates except base_document
                stmt = select(DocumentTemplate.document_type).where(
                    DocumentTemplate.document_type != 'base_document'
                )
                result = await session.execute(stmt)
                types = [row[0] for row in result.all()]
                
                self.logger.debug(
                    "Fetched document types",
                    count=len(types),
                    types=types
                )
                return types
                
        except Exception as e:
            self.logger.warning(
                "Failed to fetch document types, proceeding without",
                error=str(e)
            )
            return []
    
    async def _get_all_templates(self) -> List[Dict[str, Any]]:
        """
        Fetch all existing document templates (excluding base_document).
        
        Returns list of dicts with: document_type, document_schema
        """
        if self.trainer_config.dry_run:
            return []
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                from sqlalchemy import select
                from ..models.document_template import DocumentTemplate
                
                # Get all templates except base_document
                stmt = select(DocumentTemplate).where(
                    DocumentTemplate.document_type != 'base_document'
                )
                result = await session.execute(stmt)
                templates = result.scalars().all()
                
                # Convert to list of dicts
                templates_list = []
                for template in templates:
                    templates_list.append({
                        'document_type': template.document_type,
                        'document_schema': template.document_schema
                    })
                
                self.logger.debug(
                    "Fetched all templates",
                    count=len(templates_list)
                )
                return templates_list
                
        except Exception as e:
            self.logger.warning(
                "Failed to fetch templates, proceeding without",
                error=str(e)
            )
            return []
    
    async def _get_canonical_fields_for_extraction(self, document_type: str) -> List[Dict[str, str]]:
        """
        Fetch canonical fields (global + type-specific) to guide AI extraction.
        
        Returns list of dicts with: canonical_key, data_type, description
        """
        if self.trainer_config.dry_run:
            return []
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                from ..repositories.canonical_field_repository import CanonicalFieldRepository
                
                repo = CanonicalFieldRepository(session)
                
                # Get global fields (*) and type-specific fields
                global_fields = await repo.get_all_by_document_type('*')
                type_fields = await repo.get_all_by_document_type(document_type)
                
                # Combine and deduplicate (type-specific takes precedence)
                fields_map = {}
                for field in global_fields:
                    fields_map[field.canonical_key] = {
                        'canonical_key': field.canonical_key,
                        'data_type': self._infer_data_type(field.canonical_key, field.section),
                        'description': field.description or ''
                    }
                for field in type_fields:
                    fields_map[field.canonical_key] = {
                        'canonical_key': field.canonical_key,
                        'data_type': self._infer_data_type(field.canonical_key, field.section),
                        'description': field.description or ''
                    }
                
                result = list(fields_map.values())
                self.logger.debug(
                    "Fetched canonical fields for extraction",
                    document_type=document_type,
                    field_count=len(result)
                )
                return result
                
        except Exception as e:
            self.logger.warning(
                "Failed to fetch canonical fields, proceeding without priority",
                document_type=document_type,
                error=str(e)
            )
            return []
    
    def _infer_data_type(self, field_name: str, section: str) -> str:
        """Infer data type from field name patterns."""
        name_lower = field_name.lower()
        if 'date' in name_lower:
            return 'date'
        if name_lower in ('authors', 'contributors', 'recipients'):
            return 'array'
        if name_lower.endswith('_list'):
            return 'array'
        return 'string'
    
    async def _map_fields_to_canonical(self, extracted_data: Dict[str, Any], document_type: str) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Map extracted fields to canonical and custom fields using synonyms.
        
        Also ensures all core fields from template are present in canonical_data (with null if missing).
        """
        if self.trainer_config.dry_run:
            # In dry run, just split arbitrarily
            return extracted_data, {}
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                # Pass document_type to repository for type-specific synonym lookup
                repo = FieldSynonymRepository(session, document_type=document_type)
                canonical_data, custom_fields = await repo.map_fields_to_canonical(extracted_data)
                
                # Get template to ensure all core fields are present in canonical_data
                template_repo = DocumentTemplateRepository(session)
                template = await template_repo.get_by_document_type(document_type)
                
                if template and template.document_schema:
                    sections = template.document_schema.get('sections', {})
                    core_fields = sections.get('core_fields', {})
                    
                    # Add missing core fields with null value
                    if isinstance(core_fields, dict):
                        for field_name in core_fields.keys():
                            if field_name not in canonical_data:
                                canonical_data[field_name] = None
                    elif isinstance(core_fields, list):
                        for field_name in core_fields:
                            if field_name not in canonical_data:
                                canonical_data[field_name] = None
                
                self.logger.info(
                    "Fields mapped",
                    document_type=document_type,
                    canonical_count=len(canonical_data),
                    custom_count=len(custom_fields)
                )
                
                return canonical_data, custom_fields
                
        except Exception as e:
            self.logger.error("Failed to map fields", error=str(e))
            # On error, treat all as custom
            return {}, extracted_data
    
    async def _store_document(
        self,
        template_id: UUID,
        filename: str,
        extracted_data: Dict[str, Any],
        canonical_data: Dict[str, Any],
        custom_fields: Dict[str, Any],
        document_type: str
    ) -> Optional[str]:
        """Store processed document in database with template enrichment."""
        return await self._store_document_with_logging(
            plog=None,
            template_id=template_id,
            filename=filename,
            extracted_data=extracted_data,
            canonical_data=canonical_data,
            custom_fields=custom_fields,
            document_type=document_type
        )
    
    async def _store_document_with_logging(
        self,
        plog: Optional[FileProcessingLogger],
        template_id: UUID,
        filename: str,
        extracted_data: Dict[str, Any],
        canonical_data: Dict[str, Any],
        custom_fields: Dict[str, Any],
        document_type: str
    ) -> Optional[str]:
        """Store processed document in database with structured logging."""
        if self.trainer_config.dry_run:
            if plog:
                plog.log_step("DRY RUN: Would store document")
            return None
        
        try:
            db_manager = get_database_manager()
            async with db_manager.get_session() as session:
                # Get current registry version for this document type
                version_repo = RegistryVersionRepository(session, document_type=document_type)
                registry_version = await version_repo.get_current_version_tag(document_type)
                
                # Store the document
                doc_repo = DocumentRepository(session)
                document = await doc_repo.create(
                    template_id=template_id,
                    filename=filename,
                    extracted_data=extracted_data,
                    canonical_data=canonical_data,
                    custom_fields=custom_fields,
                    registry_version=registry_version
                )
                
                if plog:
                    plog.log_db_insert(
                        table="document",
                        record_id=str(document.document_id),
                        filename=filename,
                        template_id=str(template_id)[:8] + "...",
                        extracted_fields=len(extracted_data),
                        canonical_fields=len(canonical_data),
                        custom_fields=len(custom_fields),
                        registry_version=registry_version
                    )
                
                # Initialize template repo for schema updates
                template_repo = DocumentTemplateRepository(session)
                
                # Step 7: Template Auto-Enrichment - add new custom fields to template with metadata
                if custom_fields:
                    await template_repo.add_custom_fields_to_schema(
                        template_id=str(template_id),
                        new_custom_fields=list(custom_fields.keys()),
                        field_metadata=custom_fields  # Pass full field data for metadata
                    )
                    
                    if plog:
                        plog.log_db_update(
                            table="document_template",
                            record_id=str(template_id),
                            document_type=document_type,
                            custom_fields_added=len(custom_fields),
                            fields_list=list(custom_fields.keys())
                        )
                
                # Also add canonical fields to core_fields in template
                if canonical_data:
                    await template_repo.add_core_fields_to_schema(
                        template_id=str(template_id),
                        core_fields=list(canonical_data.keys()),
                        field_metadata=canonical_data
                    )
                
                # Step 9: Track custom field frequency for promotion candidates
                if custom_fields:
                    freq_repo = CustomFieldFrequencyRepository(session)
                    for field_name in custom_fields.keys():
                        await freq_repo.increment_or_create(field_name, document_type)
                    
                    # Mark pending changes for promotion service
                    promotion_status_repo = PromotionStatusRepository(session)
                    await promotion_status_repo.mark_pending_changes(
                        document_type=document_type,
                        field_count=len(custom_fields)
                    )
                    
                    if plog:
                        plog.log_custom_field_tracking(
                            fields=list(custom_fields.keys()),
                            doc_type=document_type
                        )
                
                await session.commit()
                
                self.stats.documents_stored += 1
                
                return str(document.document_id)
                
        except Exception as e:
            self.logger.error(
                "Failed to store document",
                filename=filename,
                error=str(e)
            )
            raise
    
    def _flatten_fields(self, fields_data: Dict[str, Any]) -> Dict[str, Any]:
        """Flatten nested sections data into a simple key-value dict with clean values."""
        result = {}
        sections = fields_data.get('sections', {})
        
        for section_name, section_fields in sections.items():
            if isinstance(section_fields, dict):
                for field_key, field_data in section_fields.items():
                    result[field_key] = self._extract_clean_value(field_data)
        
        return result
    
    def _extract_clean_value(self, field_data: Any) -> Any:
        """
        Recursively extract clean values from AI response structure.
        
        Handles:
        - Direct values (string, number, etc.)
        - AI response format: {value: ..., data_type: ..., confidence: ..., description: ...}
        - Nested objects with AI response format for each field
        - Arrays of values or objects
        """
        if not isinstance(field_data, dict):
            return field_data
        
        # Check if this is an AI response format (has 'value' key with metadata)
        if 'value' in field_data and any(k in field_data for k in ('data_type', 'confidence', 'description')):
            return field_data['value']
        
        # Check if this is a nested object where each field has AI response format
        # e.g., {"actor": {"value": "...", "data_type": "..."}, "action": {"value": "...", ...}}
        cleaned = {}
        has_ai_format_children = False
        
        for key, val in field_data.items():
            if isinstance(val, dict) and 'value' in val and any(k in val for k in ('data_type', 'confidence', 'description')):
                cleaned[key] = val['value']
                has_ai_format_children = True
            elif isinstance(val, dict):
                # Recursively clean nested objects
                cleaned[key] = self._extract_clean_value(val)
            elif isinstance(val, list):
                # Handle arrays
                cleaned[key] = [self._extract_clean_value(item) for item in val]
            else:
                cleaned[key] = val
        
        # If we found AI format children, return the cleaned version
        # Otherwise, return original (it might be a regular nested object)
        return cleaned if has_ai_format_children else field_data
    
    async def _run_field_promotion(self, log_output) -> None:
        """
        Run field promotion service at the end of training.
        
        Checks for promotion candidates and promotes eligible fields.
        """
        if self.trainer_config.dry_run:
            log_output("\n[DRY RUN] Skipping field promotion")
            return
        
        try:
            log_output(f"\n{'='*60}")
            log_output("FIELD PROMOTION CHECK")
            log_output(f"{'='*60}\n")
            
            promotion_service = FieldPromotionService(
                min_occurrences=3,
                chatgpt_config=self.chatgpt_config  # Pass config for AI synonym discovery
            )
            
            # Get candidates
            candidates = await promotion_service.get_promotion_candidates()
            
            if not candidates:
                log_output("No fields eligible for promotion")
                log_output("(Requires: 3+ occurrences within the same document type)")
                log_output(f"{'='*60}\n")
                return
            
            log_output(f"Found {len(candidates)} promotion candidates:\n")
            
            for i, c in enumerate(candidates, 1):
                doc_types_str = ', '.join(c.document_types)
                log_output(f"  {i}. Field: {c.field_name}")
                log_output(f"     occurrences: {c.occurrence_count}")
                log_output(f"     document_types: {doc_types_str}")
            
            # Auto-promote candidates
            log_output(f"\nPromoting fields...\n")
            results = await promotion_service.auto_promote_candidates()
            
            successful = sum(1 for r in results if r.success)
            failed = len(results) - successful
            
            log_output(f"Promotion complete:")
            log_output(f"  promoted: {successful}")
            log_output(f"  failed: {failed}\n")
            
            for i, r in enumerate(results, 1):
                if r.success:
                    log_output(f"  {i}. Promoted [{r.field_name}]")
                    log_output(f"     canonical_key: {r.canonical_key}")
                    log_output(f"     status: success")
                else:
                    log_output(f"  {i}. Failed [{r.field_name}]")
                    log_output(f"     error: {r.error}")
            
            log_output(f"\n{'='*60}\n")
            
        except Exception as e:
            log_output(f"\n  Field promotion error: {str(e)}")
            self.logger.error("Field promotion failed", error=str(e))
    
    def _finalize_stats(self) -> None:
        """Finalize training statistics."""
        if self.stats.start_time and self.stats.end_time:
            total_duration = (self.stats.end_time - self.stats.start_time).total_seconds()
            self.stats.total_processing_time = total_duration
        
        # Count unique document types
        unique_types = set()
        for result in self.processed_files:
            if result.success and result.document_type:
                unique_types.add(result.document_type)
        self.stats.document_types_discovered = len(unique_types)
