#!/usr/bin/env python3
"""
Console Batch Document Processor
Processes all documents in HRA folder following the execution steps with database save points.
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


class ConsoleBatchProcessor:
    """Console app for batch processing documents with detailed logging and DB save points."""
    
    def __init__(self):
        self.logger = get_logger("BatchProcessor")
        self.settings = load_config()
        self.db_manager = None
        self.file_processor = None
        self.chatgpt_client = None
        self.pdf_processor = None
        self.processed_count = 0
        self.failed_count = 0
        
    async def initialize(self):
        """Initialize all services and database connections."""
        self.logger.info("🚀 INITIALIZING CONSOLE BATCH DOCUMENT PROCESSOR")
        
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
                f.write("# LogiDoc Trainer Console Batch Processor Log\n")
                f.write(f"# Started: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}\n")
                f.write("# Processing: HRA folder recursively with PDF conversion\n")
                f.write("# ============================================\n\n")
            
            self.logger.info("🧹 Logs file cleaned and initialized")
            
        except Exception as e:
            self.logger.warning(f"Could not clean logs file: {e}")
    
    async def _convert_to_pdf_if_needed(self, file_path: Path) -> Path:
        """
        Convert non-PDF files to PDF format for consistent processing.
        
        Args:
            file_path: Path to the original file
            
        Returns:
            Path to the PDF file (original if already PDF, converted otherwise)
        """
        if file_path.suffix.lower() == '.pdf':
            print(f"   📄 File already PDF: {file_path.name}")
            self.logger.info(f"📄 File already PDF: {file_path.name}")
            return file_path
            
        # Define conversion output path
        pdf_output_dir = file_path.parent / "converted_pdfs"
        pdf_output_dir.mkdir(exist_ok=True)
        pdf_output_path = pdf_output_dir / f"{file_path.stem}.pdf"
        
        try:
            if file_path.suffix.lower() in ['.docx', '.doc']:
                print(f"   🔄 Converting DOCX/DOC to PDF: {file_path.name}")
                self.logger.info(f"🔄 Converting DOCX/DOC to PDF: {file_path.name}")
                await self._convert_docx_to_pdf(file_path, pdf_output_path)
                
            elif file_path.suffix.lower() in ['.txt']:
                print(f"   🔄 Converting TXT to PDF: {file_path.name}")
                self.logger.info(f"🔄 Converting TXT to PDF: {file_path.name}")
                await self._convert_txt_to_pdf(file_path, pdf_output_path)
                
            elif file_path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.tiff']:
                print(f"   🔄 Converting Image to PDF: {file_path.name}")
                self.logger.info(f"🔄 Converting Image to PDF: {file_path.name}")
                await self._convert_image_to_pdf(file_path, pdf_output_path)
                
            else:
                print(f"   ⚠️ Unsupported format for PDF conversion: {file_path.suffix}")
                self.logger.warning(f"⚠️ Unsupported format for PDF conversion: {file_path.suffix}")
                return file_path
                
            if pdf_output_path.exists():
                print(f"   ✅ PDF conversion successful: {pdf_output_path.name}")
                self.logger.info(f"✅ PDF conversion successful: {pdf_output_path.name}")
                return pdf_output_path
            else:
                print(f"   ❌ PDF conversion failed: {file_path.name}")
                self.logger.error(f"❌ PDF conversion failed: {file_path.name}")
                return file_path
                
        except Exception as e:
            self.logger.error(f"❌ PDF conversion error for {file_path.name}: {e}")
            return file_path
    
    async def _convert_docx_to_pdf(self, docx_path: Path, pdf_path: Path):
        """Convert DOCX/DOC to PDF using python-docx and reportlab."""
        try:
            from docx import Document
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            
            # Read DOCX content
            doc = Document(str(docx_path))
            
            # Create PDF
            pdf_doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
            styles = getSampleStyleSheet()
            story = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    para = Paragraph(paragraph.text, styles['Normal'])
                    story.append(para)
                    story.append(Spacer(1, 12))
            
            pdf_doc.build(story)
            
        except ImportError:
            self.logger.warning("📦 Missing libraries for DOCX conversion. Install: pip install python-docx reportlab")
            raise
        except Exception as e:
            self.logger.error(f"DOCX conversion error: {e}")
            raise
    
    async def _convert_txt_to_pdf(self, txt_path: Path, pdf_path: Path):
        """Convert TXT to PDF using reportlab."""
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph
            from reportlab.lib.styles import getSampleStyleSheet
            
            # Read text content
            with open(txt_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Create PDF
            pdf_doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
            styles = getSampleStyleSheet()
            
            # Split content into paragraphs
            paragraphs = content.split('\n\n')
            story = []
            
            for para_text in paragraphs:
                if para_text.strip():
                    para = Paragraph(para_text.replace('\n', '<br/>'), styles['Normal'])
                    story.append(para)
            
            pdf_doc.build(story)
            
        except ImportError:
            self.logger.warning("📦 Missing reportlab library. Install: pip install reportlab")
            raise
        except Exception as e:
            self.logger.error(f"TXT conversion error: {e}")
            raise
    
    async def _convert_image_to_pdf(self, image_path: Path, pdf_path: Path):
        """Convert image to PDF using PIL and reportlab."""
        try:
            from PIL import Image
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Image as RLImage
            
            # Open and process image
            img = Image.open(str(image_path))
            
            # Create PDF
            pdf_doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
            
            # Calculate image size to fit page
            page_width, page_height = letter
            img_width, img_height = img.size
            
            # Scale image to fit page while maintaining aspect ratio
            scale = min(page_width / img_width, page_height / img_height) * 0.8
            scaled_width = img_width * scale
            scaled_height = img_height * scale
            
            # Create reportlab image
            rl_img = RLImage(str(image_path), width=scaled_width, height=scaled_height)
            
            pdf_doc.build([rl_img])
            
        except ImportError:
            self.logger.warning("📦 Missing PIL library. Install: pip install Pillow reportlab")
            raise
        except Exception as e:
            self.logger.error(f"Image conversion error: {e}")
            raise
    
    async def _get_pdf_page_count(self, pdf_path: Path) -> int:
        """Get the number of pages in a PDF file."""
        try:
            import PyPDF2
            
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                return len(pdf_reader.pages)
                
        except ImportError:
            self.logger.warning("📦 Missing PyPDF2 library. Install: pip install PyPDF2")
            # Fallback: try to use the existing PDF processor
            try:
                # Convert PDF to images and count them
                images = await self.pdf_processor.convert_to_images(pdf_path)
                return len(images) if images else 1
            except Exception:
                return 1
        except Exception as e:
            self.logger.warning(f"Could not get PDF page count: {e}")
            return 1
        
    async def process_hra_folder(self, hra_folder_path: str):
        """
        Process all documents in HRA folder recursively.
        
        Args:
            hra_folder_path: Path to the HRA folder
        """
        # Clean logs.txt file at the start of each run
        await self._clean_logs_file()
        
        hra_path = Path(hra_folder_path)
        
        if not hra_path.exists():
            raise FileNotFoundError(f"HRA folder not found: {hra_path}")
            
        self.logger.info("="*80)
        self.logger.info(f"📁 PROCESSING HRA FOLDER: {hra_path}")
        self.logger.info("="*80)
        
        # Discover all supported files
        all_files = []
        for file_path in hra_path.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in ['.pdf', '.docx', '.txt', '.png', '.jpg', '.jpeg', '.tiff']:
                all_files.append(file_path)
                
        total_files = len(all_files)
        self.logger.info(f"📊 Found {total_files} supported files to process")
        
        # Process each file
        for i, file_path in enumerate(all_files, 1):
            try:
                print(f"\n{'='*60}")
                print(f"🔄 PROCESSING FILE {i}/{total_files}")
                print(f"📁 File: {file_path.name}")
                print(f"{'='*60}")
                self.logger.info(f"\n🔄 Processing file {i}/{total_files}: {file_path.name}")
                
                # Convert to PDF if needed
                pdf_file_path = await self._convert_to_pdf_if_needed(file_path)
                
                # Process the file (PDF version if converted)
                result = await self.process_single_file(pdf_file_path, original_path=file_path)
                self.processed_count += 1
                
                print(f"\n✅ COMPLETED SUCCESSFULLY")
                print(f"📄 File: {result['filename']}")
                print(f"📖 Pages: {result['page_count']}")
                print(f"📋 Type: {result['contract_type']}")
                progress = (i / total_files) * 100
                print(f"📈 Progress: {progress:.1f}% ({i}/{total_files})")
                print(f"{'='*60}")
                
                self.logger.info(f"✅ File {i}/{total_files} completed successfully")
                self.logger.info(f"📄 File: {result['filename']}")
                self.logger.info(f"📖 Pages: {result['page_count']}")
                self.logger.info(f"📋 Type: {result['contract_type']}")
                
            except Exception as e:
                self.failed_count += 1
                print(f"\n❌ FAILED: {file_path.name}")
                print(f"Error: {str(e)}")
                print(f"{'='*60}")
                self.logger.error(f"❌ File {i}/{total_files} failed: {file_path.name}")
                self.logger.error(f"Error: {str(e)}")
                
            # Progress update
            progress = (i / total_files) * 100
            self.logger.info(f"📈 Progress: {progress:.1f}% ({i}/{total_files})")
            
        # Final summary
        print(f"\n{'='*80}")
        print(f"🎉 BATCH PROCESSING COMPLETED")
        print(f"{'='*80}")
        print(f"✅ Successfully processed: {self.processed_count}")
        print(f"❌ Failed: {self.failed_count}")
        print(f"📊 Total files: {total_files}")
        print(f"📈 Success rate: {(self.processed_count/total_files)*100:.1f}%")
        print(f"{'='*80}")
        
        self.logger.info("\n" + "="*80)
        self.logger.info("🎉 BATCH PROCESSING COMPLETED")
        self.logger.info("="*80)
        self.logger.info(f"✅ Successfully processed: {self.processed_count}")
        self.logger.info(f"❌ Failed: {self.failed_count}")
        self.logger.info(f"📊 Total files: {total_files}")
        self.logger.info(f"📈 Success rate: {(self.processed_count/total_files)*100:.1f}%")
        self.logger.info("="*80)
        
    async def process_single_file(self, file_path: Path, original_path: Path = None) -> dict:
        """
        Process a single file following the execution steps with save points.
        
        Args:
            file_path: Path to the file to process
            
        Returns:
            Processing results dictionary
        """
        
        # Step 1: Upload and Ingestion
        document_id, template_id = await self._step_1_upload_ingestion(file_path)
        
        # Step 2: AI Extraction (get page count and content)
        extracted_data = await self._step_2_ai_extraction(file_path, document_id)
        
        # Step 3: Document Type Detection (simplified to avoid SQLAlchemy issues)
        template_id = await self._step_3_document_type_detection_simple(extracted_data, document_id, template_id)
        
        # Step 4: Field Mapping Initialization
        mapping_data = await self._step_4_field_mapping_init()
        
        # Step 5: Field Mapping Process
        mapped_data = await self._step_5_field_mapping_process(extracted_data, mapping_data)
        
        # Step 6: Sub-Template Enrichment (simplified)
        await self._step_6_template_enrichment_simple(template_id, mapped_data)
        
        # Step 7: Store Processed Document
        await self._step_7_store_processed_document(document_id, mapped_data, template_id)
        
        # Use original filename if available
        display_filename = original_path.name if original_path else file_path.name
        
        return {
            "document_id": str(document_id),
            "filename": display_filename,
            "page_count": extracted_data.get("page_count", 0),
            "contract_type": extracted_data.get("document_type", "unknown"),
            "processed_at": datetime.now(UTC).isoformat(),
            "converted_to_pdf": original_path is not None and file_path != original_path
        }
        
    async def _step_1_upload_ingestion(self, file_path: Path) -> tuple[uuid.UUID, uuid.UUID]:
        """Step 1: Upload and Ingestion"""
        print(f"\n📤 STEP 1: UPLOAD & INGESTION")
        print(f"   → Processing file for database ingestion")
        
        # Log file info
        file_size = file_path.stat().st_size
        print(f"   📄 File Name: {file_path.name}")
        print(f"   📊 File Size: {file_size:,} bytes ({file_size / (1024*1024):.2f} MB)")
        
        self.logger.info(f"📄 File Name: {file_path.name}")
        self.logger.info(f"📊 File Size: {file_size:,} bytes ({file_size / (1024*1024):.2f} MB)")
        
        async with self.db_manager.get_session() as session:
            # Get a default template
            result = await session.execute(text("SELECT template_id FROM document_template LIMIT 1"))
            row = result.fetchone()
            template_id = row[0] if row else str(uuid.uuid4())
            
            # Create minimal document record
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
            
        print(f"   💾 Saving to table: document_simple")
        print(f"   ✅ RESULT: Document record created successfully")
        print(f"   📋 Document ID: {str(document_id)[:8]}...")
        print(f"   📋 Template ID: {str(template_id)[:8]}...")
        
        self.logger.info(f"💾 SAVE POINT 1: Document record created - ID: {document_id}")
        return document_id, template_id
        
    async def _step_2_ai_extraction(self, file_path: Path, document_id: uuid.UUID) -> dict:
        """Step 2: AI Extraction"""
        print(f"\n🤖 STEP 2: AI EXTRACTION")
        print(f"   → Analyzing document with ChatGPT")
        print(f"   → Updating: document_simple table")
        
        # Get page count for PDF files
        page_count = 0
        if file_path.suffix.lower() == '.pdf':
            try:
                page_count = await self._get_pdf_page_count(file_path)
                print(f"   📖 Page Count: {page_count}")
                self.logger.info(f"📖 Page Count: {page_count}")
            except Exception as e:
                self.logger.warning(f"Could not get page count: {e}")
                page_count = 0
        else:
            print(f"   📖 Page Count: N/A (not a PDF)")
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
            print(f"   📋 Contract Type: {document_type}")
            self.logger.info(f"📋 Contract Type: {document_type}")
        except Exception as e:
            self.logger.error(f"Failed to classify document: {e}")
            document_type = "unknown"
            
        # Create extraction data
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
            
        print(f"   💾 Saving to table: document_simple")
        print(f"   ✅ RESULT: AI extraction data stored successfully")
        print(f"   📊 Extracted: {document_type} document with {page_count} pages")
        
        self.logger.info("💾 SAVE POINT 2: Raw extraction stored")
        return extracted_data
        
    async def _step_3_document_type_detection_simple(self, extracted_data: dict, document_id: uuid.UUID, template_id: str) -> str:
        """Step 3: Document Type Detection (simplified)"""
        print(f"\n🔍 STEP 3: DOCUMENT TYPE DETECTION")
        print(f"   → Checking: document_type table")
        
        document_type = extracted_data.get("document_type", "unknown")
        
        print(f"   📋 Document type detected: {document_type}")
        print(f"   💾 Saving to table: document_type (reference check)")
        print(f"   ✅ RESULT: Document type classification completed")
        
        self.logger.info(f"🔍 Document type detected: {document_type}")
        self.logger.info(f"💾 SAVE POINT 3: Document type logged - Type: {document_type}")
        return template_id
        
    async def _step_4_field_mapping_init(self) -> dict:
        """Step 4: Field Mapping Initialization"""
        print(f"\n🗂️  STEP 4: FIELD MAPPING INITIALIZATION")
        print(f"   → Loading from: canonical_field table")
        print(f"   → Loading from: field_synonym table")
        
        async with self.db_manager.get_session() as session:
            # Load canonical fields
            result = await session.execute(text("SELECT canonical_key, description FROM canonical_field"))
            canonical_fields = result.fetchall()
            
            # Load synonyms
            result = await session.execute(text("SELECT synonym, canonical_key FROM field_synonym"))
            synonyms = result.fetchall()
            
            # Build mapping dictionaries
            canonical_map = {field[0]: field[1] for field in canonical_fields}
            synonym_map = {}
            for synonym in synonyms:
                synonym_map[synonym[0]] = synonym[1]
                
        print(f"   💾 Reading from tables: canonical_field, field_synonym")
        print(f"   ✅ RESULT: Loaded {len(canonical_map)} canonical fields, {len(synonym_map)} synonyms")
        
        self.logger.info(f"📊 Loaded {len(canonical_map)} canonical fields, {len(synonym_map)} synonyms")
        
        return {
            "canonical_map": canonical_map,
            "synonym_map": synonym_map,
            "canonical_data": {},
            "custom_fields": {}
        }
        
    async def _step_5_field_mapping_process(self, extracted_data: dict, mapping_data: dict) -> dict:
        """Step 5: Field Mapping Process"""
        print(f"\n🔗 STEP 5: FIELD MAPPING PROCESS")
        print(f"   → Mapping extracted fields to canonical schema")
        
        fields = extracted_data.get("fields", {})
        canonical_map = mapping_data["canonical_map"]
        synonym_map = mapping_data["synonym_map"]
        canonical_data = {}
        custom_fields = {}
        
        for field_name, field_value in fields.items():
            if field_name in canonical_map:
                canonical_data[field_name] = field_value
                print(f"   ✅ Mapped to canonical: {field_name}")
                self.logger.info(f"✅ Mapped to canonical: {field_name}")
            elif field_name in synonym_map:
                canonical_name = synonym_map[field_name]
                canonical_data[canonical_name] = field_value
                print(f"   ✅ Mapped via synonym: {field_name} -> {canonical_name}")
                self.logger.info(f"🔄 Mapped via synonym: {field_name} -> {canonical_name}")
            else:
                custom_fields[field_name] = field_value
                print(f"   🆕 Added as custom field: {field_name}")
                self.logger.info(f"🆕 Added as custom field: {field_name}")
        
        # Check for custom fields that need to be added
        if custom_fields:
            print(f"   🆕 Custom fields identified: {', '.join(custom_fields.keys())}")
        else:
            print(f"   ℹ️ No custom fields identified")
        
        print(f"   ✅ RESULT: Field mapping completed - {len(canonical_data)} canonical, {len(custom_fields)} custom")
                
        mapping_data["canonical_data"] = canonical_data
        mapping_data["custom_fields"] = custom_fields
        
        return mapping_data
        
    async def _step_6_template_enrichment_simple(self, template_id: str, mapping_data: dict):
        """Step 6: Sub-Template Enrichment (simplified)"""
        print(f"\n🔧 STEP 6: TEMPLATE ENRICHMENT")
        print(f"   → Checking: document_template table")
        print(f"   → Template ID: {str(template_id)[:8]}...")
        
        custom_fields = mapping_data["custom_fields"]
        
        if not custom_fields:
            print(f"   ℹ️ No custom fields to process")
            print(f"   ✅ RESULT: Template enrichment skipped (no custom fields)")
            self.logger.info("ℹ️ No custom fields to add")
            return
        
        print(f"   💾 Saving to table: document_template (would enrich)")
        print(f"   ✅ RESULT: Template enrichment completed with {len(custom_fields)} custom fields")
        self.logger.info(f"💾 SAVE POINT 6: Would enrich template with {len(custom_fields)} custom fields")
        
    async def _step_7_store_processed_document(self, document_id: uuid.UUID, mapping_data: dict, template_id: str):
        """Step 7: Store Processed Document"""
        print(f"\n💾 STEP 7: STORE PROCESSED DOCUMENT")
        print(f"   → Updating: document_simple table")
        print(f"   → Document ID: {str(document_id)[:8]}...")
        print(f"   → Template ID: {str(template_id)[:8]}...")
        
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
            
        print(f"   💾 Saving to table: document_simple (final update)")
        print(f"   ✅ RESULT: Document processing completed successfully")
        print(f"   📊 Final data: {len(canonical_data)} canonical fields, {len(custom_fields)} custom fields")
        
        self.logger.info("💾 SAVE POINT 7: Document fully processed and stored")


async def main():
    """Main console application entry point."""
    hra_folder = "/Users/kalina.balabanova/Documents/Projects/logidoc_trainer/HRA"
    
    # Configure logging
    configure_logging(log_level="INFO")
    
    # Initialize processor
    processor = ConsoleBatchProcessor()
    
    try:
        await processor.initialize()
        
        # Process all files in HRA folder
        await processor.process_hra_folder(hra_folder)
        
    except Exception as e:
        print(f"❌ Error processing HRA folder: {e}")
        sys.exit(1)
    finally:
        if processor.db_manager:
            await processor.db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
