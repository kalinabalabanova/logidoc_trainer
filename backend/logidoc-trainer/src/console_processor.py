#!/usr/bin/env python3
"""
Console Document Processor
Processes documents following the exact execution steps with database save points.
"""

import asyncio
import json
import uuid
from datetime import datetime, UTC
from pathlib import Path
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from logidoc_trainer.config.settings import load_config
from logidoc_trainer.config.logging import configure_logging, get_logger
from logidoc_trainer.database.connection import DatabaseManager
from logidoc_trainer.services.file_processor import FileProcessor
from logidoc_trainer.services.chatgpt_client import ChatGPTClient
from logidoc_trainer.services.pdf_processor import PDFProcessor
from logidoc_trainer.repositories.document_type_repository import DocumentTypeRepository
from sqlalchemy import text


class ConsoleDocumentProcessor:
    """Console app for processing documents with detailed logging and DB save points."""
    
    def __init__(self):
        self.logger = get_logger("ConsoleProcessor")
        self.settings = load_config()
        self.db_manager = None
        self.file_processor = None
        self.chatgpt_client = None
        self.pdf_processor = None
        
    async def initialize(self):
        """Initialize all services and database connections."""
        self.logger.info("🚀 INITIALIZING CONSOLE DOCUMENT PROCESSOR")
        
        # Initialize database
        self.db_manager = DatabaseManager(self.settings.database)
        # Test database connection
        health_ok = await self.db_manager.health_check()
        if not health_ok:
            raise Exception("Database health check failed")
        self.logger.info("✅ Database connection established")
        
        # Initialize services
        supported_formats = ['.pdf', '.docx', '.txt', '.png', '.jpg', '.jpeg', '.tiff']
        self.file_processor = FileProcessor(
            supported_formats=supported_formats,
            max_file_size_mb=self.settings.trainer.max_file_size_mb
        )
        self.chatgpt_client = ChatGPTClient(self.settings.chatgpt)
        self.pdf_processor = PDFProcessor()
        
        self.logger.info("✅ All services initialized")
        
    async def _clean_logs_file(self):
        """Clean the logs.txt file at the start of each run."""
        logs_file = Path("/Users/kalina.balabanova/Documents/Projects/logidoc_trainer/logs.txt")
        
        try:
            # Create a fresh logs file with header
            with open(logs_file, 'w') as f:
                f.write("# LogiDoc Trainer Console Processor Log\n")
                f.write(f"# Started: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}\n")
                f.write("# Processing: Single file with PDF conversion\n")
                f.write("# ============================================\n\n")
            
            self.logger.info("🧹 Logs file cleaned and initialized")
            
        except Exception as e:
            self.logger.warning(f"Could not clean logs file: {e}")

    async def process_single_file(self, file_path: str) -> dict:
        """
        Process a single file following the execution steps with save points.
        
        Args:
            file_path: Path to the file to process
            
        Returns:
            Processing results dictionary
        """
        # Clean logs.txt file at the start
        await self._clean_logs_file()
        
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
            
        self.logger.info("="*80)
        self.logger.info(f"📄 PROCESSING FILE: {file_path.name}")
        self.logger.info("="*80)
        
        # Step 1: Upload and Ingestion
        document_id, template_id = await self._step_1_upload_ingestion(file_path)
        
        # Step 2: AI Extraction (get page count and content)
        extracted_data = await self._step_2_ai_extraction(file_path, document_id)
        
        # Step 3: Document Type Detection
        template_id = await self._step_3_document_type_detection(extracted_data, document_id, template_id)
        
        # Step 4: Field Mapping Initialization
        mapping_data = await self._step_4_field_mapping_init()
        
        # Step 5: Field Mapping Process
        mapped_data = await self._step_5_field_mapping_process(extracted_data, mapping_data)
        
        # Step 6: Sub-Template Enrichment
        await self._step_6_template_enrichment(template_id, mapped_data)
        
        # Step 7: Store Processed Document
        await self._step_7_store_processed_document(document_id, mapped_data, template_id)
        
        self.logger.info("✅ DOCUMENT PROCESSING COMPLETED")
        self.logger.info("="*80)
        
        return {
            "document_id": str(document_id),
            "filename": file_path.name,
            "page_count": extracted_data.get("page_count", 0),
            "contract_type": extracted_data.get("document_type", "unknown"),
            "processed_at": datetime.now(UTC).isoformat()
        }
        
    async def _step_1_upload_ingestion(self, file_path: Path) -> tuple:
        """
        Step 1: Upload and Ingestion
        Save minimal document record to track upload.
        """
        self.logger.info("📥 STEP 1: UPLOAD AND INGESTION")
        
        document_id = uuid.uuid4()
        file_size = file_path.stat().st_size
        
        self.logger.info(f"📄 File Name: {file_path.name}")
        self.logger.info(f"📊 File Size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")
        
        async with self.db_manager.get_session() as session:
            # Get a default template (use the first available document_type)
            result = await session.execute(text("SELECT template_id FROM document_template LIMIT 1"))
            row = result.fetchone()
            template_id = row[0] if row else uuid.uuid4()
            
            # Create minimal document record with required fields (using simple table to avoid trigger)
            await session.execute(text("""
                INSERT INTO document_simple (document_id, template_id, filename, extracted_data, ts_uploaded)
                VALUES (:doc_id, :template_id, :filename, :extracted_data, :ts_uploaded)
            """), {
                "doc_id": str(document_id),
                "template_id": str(template_id),
                "filename": file_path.name,
                "extracted_data": '{}',
                "ts_uploaded": datetime.now(UTC)
            })
            
            await session.commit()
            
        self.logger.info(f"💾 SAVE POINT 1: Document record created - ID: {document_id}")
        return document_id, template_id
        
    async def _step_2_ai_extraction(self, file_path: Path, document_id: uuid.UUID) -> dict:
        """
        Step 2: AI Extraction
        Extract content and get page count, then save raw extraction.
        """
        self.logger.info("🤖 STEP 2: AI EXTRACTION")
        
        # Get page count for PDF files
        page_count = 0
        if file_path.suffix.lower() == '.pdf':
            try:
                page_count = await self.pdf_processor.get_page_count(file_path)
                self.logger.info(f"📖 Page Count: {page_count}")
            except Exception as e:
                self.logger.warning(f"Could not get page count: {e}")
                page_count = 0
        else:
            self.logger.info("📖 Page Count: N/A (not a PDF)")
            
        # Extract document type using ChatGPT
        try:
            # Read file content for classification
            with open(file_path, 'rb') as f:
                file_content = f.read()
            
            result = await self.chatgpt_client.classify_document_type(file_content, file_path.name)
            if result.success and result.data:
                document_type = result.data.get('document_type', 'unknown')
            else:
                document_type = 'unknown'
            self.logger.info(f"📋 Contract Type: {document_type}")
        except Exception as e:
            self.logger.error(f"Failed to classify document: {e}")
            document_type = "unknown"
            
        # Simulate field extraction (in real implementation, this would extract all fields)
        extracted_data = {
            "document_type": document_type,
            "page_count": page_count,
            "filename": file_path.name,
            "extraction_timestamp": datetime.now(UTC).isoformat(),
            "fields": {
                "contract_type": document_type,
                "page_count": page_count,
                "document_name": file_path.name
            }
        }
        
        # Save raw extraction to database
        async with self.db_manager.get_session() as session:
            await session.execute(text("""
                UPDATE document_simple 
                SET extracted_data = :extracted_data
                WHERE document_id = :doc_id
            """), {
                "extracted_data": json.dumps(extracted_data),
                "doc_id": str(document_id)
            })
            
            await session.commit()
            
        self.logger.info("💾 SAVE POINT 2: Raw extraction stored")
        return extracted_data
        
    async def _step_3_document_type_detection(self, extracted_data: dict, document_id: uuid.UUID, template_id: str) -> str:
        """
        Step 3: Document Type Detection
        Detect type and create/link template.
        """
        self.logger.info("🔍 STEP 3: DOCUMENT TYPE DETECTION")
        
        document_type = extracted_data.get("document_type", "unknown")
        
        async with self.db_manager.get_session() as session:
            doc_type_repo = DocumentTypeRepository(session)
            
            # Check if document type exists
            existing_type = await doc_type_repo.get_by_name(document_type)
            
            if not existing_type:
                # Create new document type
                self.logger.info(f"🆕 Creating new document type: {document_type}")
                new_type = await doc_type_repo.create(
                    document_type_name=document_type,
                    description=f"Auto-created type for {document_type} documents"
                )
                template_id = str(new_type.document_type_id)
            else:
                self.logger.info(f"📋 Using existing document type: {document_type}")
                template_id = str(existing_type.document_type_id)
                
            # Link document to template
            await session.execute(text("""
                UPDATE document_simple 
                SET template_id = :template_id
                WHERE document_id = :doc_id
            """), {
                "template_id": str(new_type.document_type_id if not existing_type else existing_type.document_type_id),
                "doc_id": str(document_id)
            })
            
            await session.commit()
            
        self.logger.info(f"💾 SAVE POINT 3: Document linked to template - ID: {template_id}")
        return template_id
        
    async def _step_4_field_mapping_init(self) -> dict:
        """
        Step 4: Field Mapping Initialization
        Load canonical registry and synonyms.
        """
        self.logger.info("🗺️ STEP 4: FIELD MAPPING INITIALIZATION")
        
        async with self.db_manager.get_session() as session:
            
            # Load canonical fields (using actual schema)
            result = await session.execute(text("SELECT canonical_key, description FROM canonical_field"))
            canonical_fields = result.fetchall()
            
            # Load synonyms (using actual schema)
            result = await session.execute(text("SELECT synonym, canonical_key FROM field_synonym"))
            synonyms = result.fetchall()
            
            # Build mapping dictionaries
            canonical_map = {field[0]: field[1] for field in canonical_fields}
            synonym_map = {}
            for synonym in synonyms:
                synonym_map[synonym[0]] = synonym[1]
                
        self.logger.info(f"📊 Loaded {len(canonical_map)} canonical fields")
        self.logger.info(f"📊 Loaded {len(synonym_map)} field synonyms")
        
        return {
            "canonical_map": canonical_map,
            "synonym_map": synonym_map,
            "canonical_data": {},
            "custom_fields": {}
        }
        
    async def _step_5_field_mapping_process(self, extracted_data: dict, mapping_data: dict) -> dict:
        """
        Step 5: Field Mapping Process
        Map extracted fields to canonical or custom fields.
        """
        self.logger.info("🔄 STEP 5: FIELD MAPPING PROCESS")
        
        fields = extracted_data.get("fields", {})
        canonical_map = mapping_data["canonical_map"]
        synonym_map = mapping_data["synonym_map"]
        canonical_data = {}
        custom_fields = {}
        
        for field_name, field_value in fields.items():
            if field_name in canonical_map:
                # Direct canonical match
                canonical_data[field_name] = field_value
                self.logger.info(f"✅ Mapped to canonical: {field_name} = {field_value}")
            elif field_name in synonym_map:
                # Synonym match
                canonical_name = synonym_map[field_name]
                canonical_data[canonical_name] = field_value
                self.logger.info(f"🔄 Mapped via synonym: {field_name} -> {canonical_name} = {field_value}")
            else:
                # Custom field
                custom_fields[field_name] = field_value
                self.logger.info(f"🆕 Added as custom field: {field_name} = {field_value}")
                
        mapping_data["canonical_data"] = canonical_data
        mapping_data["custom_fields"] = custom_fields
        
        self.logger.info(f"📊 Canonical fields: {len(canonical_data)}")
        self.logger.info(f"📊 Custom fields: {len(custom_fields)}")
        
        return mapping_data
        
    async def _step_6_template_enrichment(self, template_id: str, mapping_data: dict):
        """
        Step 6: Sub-Template Enrichment
        Add new custom fields to template schema.
        """
        self.logger.info("🔧 STEP 6: SUB-TEMPLATE ENRICHMENT")
        
        custom_fields = mapping_data["custom_fields"]
        
        if not custom_fields:
            self.logger.info("ℹ️ No custom fields to add to template")
            return
            
        async with self.db_manager.get_session() as session:
            # Add custom fields to the template using actual schema
            for field_name, field_value in custom_fields.items():
                await session.execute(text("""
                    INSERT INTO custom_field (document_type_id, field_name, field_type, description)
                    VALUES (:template_id, :field_name, :field_type, :description)
                    ON CONFLICT (document_type_id, field_name) DO NOTHING
                """), {
                    "template_id": template_id,
                    "field_name": field_name,
                    "field_type": "text",
                    "description": f"Auto-discovered field: {field_name}"
                })
                
            await session.commit()
            
        self.logger.info(f"💾 SAVE POINT 6: Template enriched with {len(custom_fields)} custom fields")
        
    async def _step_7_store_processed_document(self, document_id: uuid.UUID, mapping_data: dict, template_id: str):
        """
        Step 7: Store Processed Document
        Update document with final processed data.
        """
        self.logger.info("💾 STEP 7: STORE PROCESSED DOCUMENT")
        
        canonical_data = mapping_data["canonical_data"]
        custom_fields = mapping_data["custom_fields"]
        
        async with self.db_manager.get_session() as session:
            await session.execute(text("""
                UPDATE document_simple 
                SET 
                    canonical_data = :canonical_data,
                    custom_fields = :custom_fields,
                    template_id = :template_id,
                    ts_processed = :ts_processed,
                    registry_version = :registry_version
                WHERE document_id = :doc_id
            """), {
                "canonical_data": json.dumps(canonical_data),
                "custom_fields": json.dumps(custom_fields),
                "template_id": template_id,
                "ts_processed": datetime.now(UTC),
                "registry_version": "1",
                "doc_id": str(document_id)
            })
            
            await session.commit()
            
        self.logger.info("💾 SAVE POINT 7: Document fully processed and stored")
        self.logger.info(f"📊 Final canonical data: {canonical_data}")
        self.logger.info(f"📊 Final custom fields: {custom_fields}")


async def main():
    """Main console application entry point."""
    if len(sys.argv) < 2:
        print("Usage: python console_processor.py <file_path>")
        print("Example: python console_processor.py /path/to/document.pdf")
        sys.exit(1)
        
    file_path = sys.argv[1]
    
    # Configure logging
    configure_logging(log_level="INFO")
    
    # Initialize processor
    processor = ConsoleDocumentProcessor()
    
    try:
        await processor.initialize()
        
        # Process the file
        result = await processor.process_single_file(file_path)
        
        print("\n" + "="*80)
        print("🎉 PROCESSING SUMMARY")
        print("="*80)
        print(f"📄 File Name: {result['filename']}")
        print(f"📖 Page Count: {result['page_count']}")
        print(f"📋 Contract Type: {result['contract_type']}")
        print(f"🆔 Document ID: {result['document_id']}")
        print(f"⏰ Processed At: {result['processed_at']}")
        print("="*80)
        
    except Exception as e:
        print(f"❌ Error processing file: {e}")
        sys.exit(1)
    finally:
        if processor.db_manager:
            await processor.db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
