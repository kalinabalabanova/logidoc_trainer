# LogiDoc Trainer Service Development Plan

## Overview

This development plan outlines the implementation of the **LogiDoc Trainer** service, a Python command line tool that analyzes documents using ChatGPT API to extract canonical and custom fields, automatically identifying document types and building a knowledge base for the ChronoDocs platform. The service will process files from local directories and store extracted metadata in a local PostgreSQL database.

### Key Deliverables
- Python CLI application with document processing capabilities
- ChatGPT API integration for document analysis and field extraction
- Local PostgreSQL database integration with proper schema
- Comprehensive error handling and logging system
- Configuration management and environment setup
- Testing framework with unit and integration tests

## Prerequisites

### Environment Setup
- **Python 3.11+** installed with virtual environment support
- **PostgreSQL 12+** installed and running locally
- **ChatGPT API key** with sufficient quota for document processing
- **Git** for version control
- **System libraries** for document processing (PDF, image handling)

### Database Prerequisites
- Local PostgreSQL instance running on localhost
- Database named `logidoc` created
- Database user with appropriate permissions
- Required PostgreSQL extensions (uuid-ossp for UUID generation)

### API Prerequisites
- Valid OpenAI API key with access to GPT-4o model
- API rate limits understood and configured
- Network access to OpenAI API endpoints

## Implementation Phases

### Phase 1: Foundation Setup (Core Infrastructure)
**Goal**: Establish basic project structure, database schema, and core configuration management.

**Deliverables**:
- Project directory structure
- Database schema and migrations
- Configuration management system
- Basic logging infrastructure
- Development environment setup

### Phase 2: Core Processing Engine (Document Analysis)
**Goal**: Implement core document processing, ChatGPT integration, and field extraction logic.

**Deliverables**:
- File discovery and validation system
- ChatGPT API integration
- Document type identification
- Field extraction and categorization
- Database operations for storing results

### Phase 3: CLI Interface and Error Handling (User Experience)
**Goal**: Create command line interface, comprehensive error handling, and operational features.

**Deliverables**:
- CLI application with argument parsing
- Progress reporting and verbose logging
- Error handling and recovery mechanisms
- Dry-run mode implementation
- Resume functionality for interrupted sessions

### Phase 4: Testing and Optimization (Quality Assurance)
**Goal**: Implement comprehensive testing, performance optimization, and production readiness.

**Deliverables**:
- Unit test suite with mocking
- Integration tests with real database
- Performance testing and optimization
- Documentation and deployment guides
- Production configuration templates

## Detailed Task List

### Phase 1: Foundation Setup

#### Task 1.1: Project Structure Setup
- Create `/backend/logidoc-trainer/` directory structure
- Set up Python virtual environment
- Create `requirements.txt` with core dependencies:
  - `click` (CLI framework)
  - `sqlalchemy` (ORM)
  - `psycopg2-binary` (PostgreSQL adapter)
  - `pydantic` (data validation)
  - `python-dotenv` (environment configuration)
  - `structlog` (structured logging)
  - `openai` (ChatGPT API client)
  - `aiofiles` (async file operations)
  - `asyncio` (async support)
- Create basic directory structure:
  ```
  /backend/logidoc-trainer/
  ├── src/
  │   ├── logidoc_trainer/
  │   │   ├── __init__.py
  │   │   ├── cli/
  │   │   ├── models/
  │   │   ├── services/
  │   │   ├── database/
  │   │   └── config/
  │   └── main.py
  ├── tests/
  ├── migrations/
  ├── config/
  ├── requirements.txt
  └── README.md
  ```

#### Task 1.2: Database Schema Implementation
- Create Alembic migration setup for schema management
- Implement database models based on business objects:
  - `DocumentType` model (document_type table)
  - `CanonicalField` model (canonical_field table) 
  - `CustomField` model (custom_field table)
  - `FieldSynonym` model (field_synonym table)
- Create initial migration with proper table definitions:
  ```sql
 
-- =====================================================
-- 1️⃣ Drop tables if exist (for clean recreation)
-- =====================================================
DROP TABLE IF EXISTS field_synonym CASCADE;
DROP TABLE IF EXISTS canonical_field CASCADE;
DROP TABLE IF EXISTS document CASCADE;
DROP TABLE IF EXISTS app_document_template CASCADE;
DROP TABLE IF EXISTS document_template CASCADE;
DROP TABLE IF EXISTS app CASCADE;

-- =====================================================
-- 2️⃣ Create Tables
-- =====================================================

-- 2.1 App Table
CREATE TABLE app (
    app_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_name VARCHAR(255) NOT NULL UNIQUE,
    api_key VARCHAR(128) NOT NULL UNIQUE,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT
);

-- 2.2 Document Template Table
CREATE TABLE document_template (
    template_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_type TEXT NOT NULL,
    draft BOOLEAN NOT NULL DEFAULT FALSE,
    tags TEXT[] NOT NULL DEFAULT '{}',
    document_schema JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- 2.3 App-Document Template Link Table
CREATE TABLE app_document_template (
    app_id UUID NOT NULL REFERENCES app(app_id),
    template_id UUID NOT NULL REFERENCES document_template(template_id),
    PRIMARY KEY (app_id, template_id)
);

-- 2.4 Canonical Field Table
CREATE TABLE canonical_field (
    canonical_key TEXT PRIMARY KEY,
    description TEXT,
    section TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 2.5 Field Synonym Table
CREATE TABLE field_synonym (
    synonym TEXT PRIMARY KEY,
    canonical_key TEXT NOT NULL REFERENCES canonical_field(canonical_key)
);

-- 2.6 Document Table
CREATE TABLE document (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id UUID NOT NULL REFERENCES document_template(template_id),
    filename TEXT NOT NULL,
    extracted_data JSONB NOT NULL,
    canonical_data JSONB,
    custom_fields JSONB,
    registry_version TEXT,
    ts_uploaded TIMESTAMPTZ DEFAULT now(),
    ts_processed TIMESTAMPTZ
);

-- =====================================================
-- 3️⃣ Insert Example Data
-- =====================================================

-- 3.1 Apps
INSERT INTO app (app_id, app_name, api_key, is_enabled, description)
VALUES
  (gen_random_uuid(), 'InvoiceProcessor', 'APIKEY_123456', TRUE, 'Processes invoices'),
  (gen_random_uuid(), 'ContractAnalyzer', 'APIKEY_ABCDEF', TRUE, 'Analyzes contracts and legal documents');

-- 3.2 Base Template
INSERT INTO document_template (template_id, document_type, draft, tags, document_schema)
VALUES
  (gen_random_uuid(), 'base_contract', FALSE, '{"contract","finance","legal"}',
  '{
    "sections": {
      "core_fields": ["contract_id","contract_type","title","description"],
      "parties": ["party.name","party.role","party.address","party.contact_email"],
      "financial_terms": ["financial.amount","financial.currency","financial.discount","financial.payment_terms","financial.bonus","financial.tax","financial.penalty"],
      "dates": ["contract.effective_date","contract.expiration_date","contract.sign_date","contract.renewal_date"],
      "miscellaneous": ["custom_fields"]
    },
    "mandatory_fields": ["contract_id","contract_type","title","party.name","financial.amount","financial.currency","contract.effective_date"]
  }'::jsonb
);

-- 3.3 App-Template Link
INSERT INTO app_document_template (app_id, template_id)
SELECT a.app_id, t.template_id
FROM app a, document_template t
WHERE a.app_name = 'InvoiceProcessor' AND t.document_type = 'base_contract';

-- 3.4 Canonical Fields
INSERT INTO canonical_field (canonical_key, description, section)
VALUES
  ('financial.amount', 'Total monetary amount', 'financial_terms'),
  ('financial.currency', 'Currency of financial amount', 'financial_terms'),
  ('contract.effective_date', 'Contract start or invoice date', 'dates'),
  ('party.name', 'Name of party involved in the contract', 'parties'),
  ('financial.discount', 'Discount applied', 'financial_terms'),
  ('financial.payment_terms', 'Payment terms or conditions', 'financial_terms'),
  ('financial.bonus', 'Bonus or incentive applied', 'financial_terms'),
  ('custom_fields', 'Catch-all for unknown or rare fields', 'miscellaneous');

-- 3.5 Field Synonyms
INSERT INTO field_synonym (synonym, canonical_key)
VALUES
  ('invoice_total','financial.amount'),
  ('total_amount_due','financial.amount'),
  ('po_amount','financial.amount'),
  ('contract_value','financial.amount'),
  ('currency','financial.currency'),
  ('curr','financial.currency'),
  ('payment_currency','financial.currency'),
  ('invoice_date','contract.effective_date'),
  ('start_date','contract.effective_date'),
  ('date_signed','contract.effective_date'),
  ('vendor_name','party.name'),
  ('customer_name','party.name'),
  ('client','party.name'),
  ('special_discount','financial.discount'),
  ('early_discount','financial.discount'),
  ('discount_rate','financial.discount'),
  ('payment_terms','financial.payment_terms'),
  ('payment_conditions','financial.payment_terms');

-- 3.6 Example Documents

-- Invoice #1
INSERT INTO document (document_id, template_id, filename, extracted_data, canonical_data, custom_fields, registry_version, ts_uploaded, ts_processed)
VALUES
(
  gen_random_uuid(),
  (SELECT template_id FROM document_template WHERE document_type = 'base_contract'),
  'invoice1.pdf',
  '{
    "invoice_total": 5000,
    "currency": "USD",
    "vendor_name": "Acme Corp",
    "invoice_date": "2025-10-01",
    "payment_terms": "Net 30",
    "special_discount": "10%"
  }'::jsonb,
  '{
    "financial.amount": 5000,
    "financial.currency": "USD",
    "contract.effective_date": "2025-10-01",
    "party.name": "Acme Corp"
  }'::jsonb,
  '{
    "payment_terms": "Net 30",
    "special_discount": "10%"
  }'::jsonb,
  'v1.0',
  now(),
  now()
);

-- Invoice #2
INSERT INTO document (document_id, template_id, filename, extracted_data, canonical_data, custom_fields, registry_version, ts_uploaded, ts_processed)
VALUES
(
  gen_random_uuid(),
  (SELECT template_id FROM document_template WHERE document_type = 'base_contract'),
  'invoice2.pdf',
  '{
    "invoice_total": 7500,
    "currency": "EUR",
    "vendor_name": "Beta LLC",
    "invoice_date": "2025-10-05",
    "early_payment_bonus": "2%"
  }'::jsonb,
  '{
    "financial.amount": 7500,
    "financial.currency": "EUR",
    "contract.effective_date": "2025-10-05",
    "party.name": "Beta LLC"
  }'::jsonb,
  '{
    "early_payment_bonus": "2%"
  }'::jsonb,
  'v1.0',
  now(),
  now()
);



- Set up database connection configuration
- Create database initialization script

#### Task 1.3: Configuration Management System
- Create `config/settings.py` with Pydantic models:
  ```python
  class DatabaseConfig(BaseModel):
      host: str = "localhost"
      port: int = 5432
      database: str = "logidoc"
      username: str
      password: str
      
  class ChatGPTConfig(BaseModel):
      api_key: str
      model: str = "gpt-4o"
      temperature: float = 0.1
      max_tokens: int = 1024
      
  class TrainerConfig(BaseModel):
      input_directory: Path
      batch_size: int = 10
      log_level: str = "INFO"
      dry_run: bool = False
      resume_from: Optional[str] = None
      supported_formats: List[str] = [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".txt", ".docx"]
      
  class AppConfig(BaseModel):
      database: DatabaseConfig
      chatgpt: ChatGPTConfig
      trainer: TrainerConfig
  ```
- Create `.env.example` template file
- Implement configuration loading with environment variable support
- Add configuration validation and error handling

#### Task 1.4: Logging Infrastructure
- Set up structured logging with `structlog`
- Create log configuration with multiple levels (DEBUG, INFO, WARNING, ERROR)
- Implement log formatting for CLI output and file logging
- Create audit logging for processing results
- Set up log rotation and file management

#### Task 1.5: Database Connection and ORM Setup
- Create SQLAlchemy engine configuration with async support
- Implement database session management
- Create base repository pattern for database operations
- Add connection pooling and error handling
- Implement database health checks

#### Task 1.6: Implementation steps
Execution Steps with Database Save Points
 
1. Upload and Ingestion
1.	Receive file upload from client app.
2.	Validate api_key and associate with app_id.
3.	Save to document table:
o	document_id (new UUID)
o	filename
o	template_id → initially null or linked to base template
o	ts_uploaded
o	extracted_data → initially empty (will fill after AI extraction)
4.	Store file in storage bucket.
Save point: minimal document record exists to track upload.
 
2. AI Extraction
1.	Send the file to Vertex / LLM for field extraction.
2.	Receive JSON output with all key-value pairs.
3.	Update document.extracted_data with the raw JSON.
Save point: raw extraction is stored before mapping.
 
3. Document Type Detection
1.	Detect document type (e.g., invoice).
2.	Check if a template exists in document_template:
o	If template exists: load it.
o	If template does not exist:
	Create a new sub-template that inherits from base_contract.
	Save new template in document_template.
	Optionally link to apps in app_document_template.
3.	Record template_id in the document.
Save point: document.template_id now points to the relevant template.
 
4. Field Mapping Initialization
1.	Load canonical registry (canonical_field).
2.	Load synonyms table (field_synonym).
3.	Initialize containers:
o	canonical_data
o	custom_fields
No DB save yet — just preparing for mapping.
 
5. Field Mapping Process
1.	Iterate over each field in document.extracted_data:
o	If field exists in canonical registry → map to canonical_data.
o	If field matches synonym → map to canonical key in canonical_data.
o	Else → mark as custom, add to custom_fields.
No DB save yet — just preparing structured data.
 
6. Sub-Template Enrichment
1.	For each field in custom_fields:
o	Check if field already exists in template.document_schema.custom_fields.
o	If not → add field to custom_fields array in the template JSON.
2.	Update template in document_template if new fields were added.
Save point: template now reflects all new custom fields for this document type.
 
7. Store Processed Document
1.	Update document record with processed data:
o	canonical_data → mapped known fields
o	custom_fields → remaining unknowns
o	template_id → linked template
o	ts_processed → current timestamp
o	registry_version → current version of canonical registry
Save point: document is fully processed and mapped.
 
8. Continuous Schema Learning
1.	Track frequency of fields in custom_fields across documents.
2.	Identify high-frequency or cross-type fields → candidates for promotion.
No immediate save — these are analytics/statistics, used later for promotion.
 
9. Field Promotion to Canonical
1.	For each field to be promoted:
o	Insert into canonical_field.
o	Insert synonyms into field_synonym.
2.	Update templates that contain this field:
o	Remove from custom_fields.
o	Add to canonical_fields.
o	Update updated_at timestamp.
Save point: canonical registry updated; templates updated.
 
10. Historical Data Alignment (Optional)
1.	For older documents containing the promoted field in custom_fields:
o	Move values to canonical_data.
o	Remove from custom_fields.
o	Update document record.
2.	Increment registry_version.
Save point: all historical documents aligned with canonical schema.
 
11. Ongoing Learning
1.	Continue monitoring documents for new unknown fields.
2.	Automatically enrich templates and promote fields as needed.
3.	Maintain backward compatibility via synonyms.
Save point: occurs in subsequent uploads — dynamic evolution.



### Phase 2: Core Processing Engine

#### Task 2.1: File Discovery and Validation System
- Create `FileProcessor` class in `services/file_processor.py`:
  - Recursive directory scanning
  - File format validation based on extensions and MIME types
  - File size and readability checks
  - Duplicate file detection
  - File metadata extraction (size, modification date, etc.)
- Implement file filtering based on supported formats
- Add progress tracking for file discovery
- Create file validation error handling and reporting

#### Task 2.2: ChatGPT API Integration
- Create `ChatGPTClient` class in `services/chatgpt_client.py`:
  - API authentication and connection management
  - Rate limiting and quota management
  - Retry logic with exponential backoff
  - Request/response logging and monitoring
- Implement document type classification prompts:
  ```python
  def classify_document_type(self, file_content: bytes, file_name: str) -> str:
      prompt = f"""
      Analyze this document and classify its type. 
      Document filename: {file_name}
      
      Return only the document type name (e.g., "invoice", "contract", "resume", "bank_statement").
      Be specific and consistent with naming.
      """
  ```
- Implement field extraction prompts for canonical and custom fields:
  ```python
  def extract_fields(self, file_content: bytes, document_type: str, extraction_mode: str) -> Dict:
      prompt = f"""
      Extract {extraction_mode} from this {document_type} document.
      
      Return a JSON object with the following structure:
      {{
          "sections": {{
              "section_name": {{
                  "field_key": {{
                      "value": "extracted_value",
                      "data_type": "string|number|date|boolean",
                      "confidence": 0.95,
                      "description": "Field description"
                  }}
              }}
          }}
      }}
      """
  ```
- Add error handling for API failures and invalid responses

#### Task 2.3: Document Analysis Engine
- Create `DocumentAnalyzer` class in `services/document_analyzer.py`:
  - Coordinate file processing with ChatGPT API
  - Handle different document formats (PDF, images, text)
  - Implement document preprocessing (OCR for images if needed)
  - Parse and validate ChatGPT responses
  - Create structured analysis results
- Implement document type identification workflow
- Add confidence scoring for extracted data
- Create analysis result validation and sanitization

#### Task 2.4: Field Extraction and Categorization
- Create `FieldExtractor` class in `services/field_extractor.py`:
  - Process ChatGPT responses into structured field data
  - Categorize fields as canonical vs custom
  - Implement field deduplication logic
  - Handle field synonym detection and mapping
  - Validate field data types and formats
- Implement canonical field identification logic
- Create custom field appearance tracking
- Add field validation and normalization

#### Task 2.5: Database Operations and Repository Layer
- Create repository classes for each entity:
  - `DocumentTypeRepository` in `database/repositories/document_type_repository.py`
  - `CanonicalFieldRepository` in `database/repositories/canonical_field_repository.py`
  - `CustomFieldRepository` in `database/repositories/custom_field_repository.py`
  - `FieldSynonymRepository` in `database/repositories/field_synonym_repository.py`
- Implement CRUD operations for each repository:
  ```python
  class DocumentTypeRepository:
      async def create_if_not_exists(self, name: str, description: str, tags: List[str]) -> UUID
      async def get_by_name(self, name: str) -> Optional[DocumentType]
      async def get_all(self) -> List[DocumentType]
      
  class CanonicalFieldRepository:
      async def create_if_not_exists(self, key: str, description: str, section: str, data_type: str) -> int
      async def get_by_key(self, key: str) -> Optional[CanonicalField]
      async def get_by_section(self, section: str) -> List[CanonicalField]
      
  class CustomFieldRepository:
      async def increment_or_create(self, key: str, description: str, section: str, data_type: str) -> int
      async def get_by_appearances_threshold(self, min_appearances: int) -> List[CustomField]
      async def promote_to_canonical(self, custom_field_id: int) -> bool
  ```
- Add transaction management for atomic operations
- Implement database error handling and rollback logic
- Create database performance optimization (indexes, query optimization)

### Phase 3: CLI Interface and Error Handling

#### Task 3.1: Command Line Interface Implementation
- Create main CLI application in `cli/main.py` using Click framework:
  ```python
  @click.command()
  @click.argument('input_directory', type=click.Path(exists=True, file_okay=False, dir_okay=True))
  @click.option('--config', '-c', type=click.Path(exists=True), help='Configuration file path')
  @click.option('--dry-run', is_flag=True, help='Run without making database changes')
  @click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
  @click.option('--resume-from', type=str, help='Resume processing from specific file')
  @click.option('--batch-size', type=int, default=10, help='Number of files to process in batch')
  def train(input_directory, config, dry_run, verbose, resume_from, batch_size):
  ```
- Implement argument validation and help text
- Add configuration file loading and CLI option override
- Create progress reporting with file counts and processing status
- Implement verbose logging mode with detailed output

#### Task 3.2: Progress Reporting and User Feedback
- Create `ProgressReporter` class in `services/progress_reporter.py`:
  - File processing progress with percentage completion
  - Real-time status updates (current file, processing speed)
  - Summary statistics (files processed, errors, success rate)
  - Estimated time remaining calculations
- Implement console output formatting with colors and progress bars
- Add processing statistics and performance metrics
- Create summary report generation at completion

#### Task 3.3: Comprehensive Error Handling
- Create custom exception hierarchy in `exceptions.py`:
  ```python
  class LogiDocTrainerException(Exception): pass
  class FileProcessingError(LogiDocTrainerException): pass
  class ChatGPTAPIError(LogiDocTrainerException): pass
  class DatabaseError(LogiDocTrainerException): pass
  class ConfigurationError(LogiDocTrainerException): pass
  ```
- Implement error recovery strategies:
  - Skip corrupted files and continue processing
  - Retry failed API calls with exponential backoff
  - Database transaction rollback on errors
  - Graceful shutdown on critical errors
- Add detailed error logging with context and stack traces
- Create user-friendly error messages and recovery suggestions

#### Task 3.4: Dry-Run Mode Implementation
- Create dry-run functionality that simulates processing without database changes
- Implement mock database operations for testing
- Add dry-run reporting with would-be changes summary
- Create validation mode to check configuration and connectivity

#### Task 3.5: Resume Functionality
- Create processing state tracking in `services/state_manager.py`:
  - Track last successfully processed file
  - Store processing session metadata
  - Implement checkpoint creation and restoration
- Add resume-from-file capability
- Implement processing session recovery after interruption
- Create state file management and cleanup

### Phase 4: Testing and Optimization

#### Task 4.1: Unit Testing Framework
- Set up pytest testing framework with async support
- Create test fixtures for database, API mocking, and file system
- Implement unit tests for each component:
  - `test_file_processor.py`: File discovery and validation tests
  - `test_chatgpt_client.py`: API integration tests with mocking
  - `test_document_analyzer.py`: Document analysis logic tests
  - `test_field_extractor.py`: Field extraction and categorization tests
  - `test_repositories.py`: Database operation tests
  - `test_cli.py`: CLI interface and argument parsing tests
- Create mock ChatGPT responses for consistent testing
- Add test data fixtures with sample documents and expected results
- Implement test coverage reporting and quality gates

#### Task 4.2: Integration Testing
- Create integration test suite in `tests/integration/`:
  - End-to-end document processing workflow tests
  - Real database integration tests with test database
  - ChatGPT API integration tests (with rate limiting)
  - File system integration tests with various document formats
- Set up test database with proper schema and test data
- Create integration test configuration and environment setup
- Implement test data cleanup and isolation

#### Task 4.3: Performance Testing and Optimization
- Create performance test suite for:
  - Large directory processing (1000+ files)
  - Memory usage monitoring during processing
  - API rate limiting behavior testing
  - Database query performance testing
- Implement performance benchmarking and regression testing
- Add memory profiling and optimization
- Create performance monitoring and alerting

#### Task 4.4: Documentation and Deployment
- Create comprehensive README.md with:
  - Installation and setup instructions
  - Configuration guide and examples
  - Usage examples and CLI reference
  - Troubleshooting guide and FAQ
- Create deployment documentation:
  - Environment setup guide
  - Database setup and migration instructions
  - Configuration templates for different environments
  - Monitoring and maintenance procedures
- Add code documentation with docstrings and type hints
- Create API documentation for internal components

#### Task 4.5: Production Configuration and Security
- Create production configuration templates
- Implement secure credential management
- Add input validation and sanitization
- Create security audit checklist
- Implement logging security and audit trails
- Add rate limiting and resource management
- Create backup and recovery procedures

## Integration Points

### Database Integration
- **Connection**: SQLAlchemy async engine with connection pooling
- **Schema Management**: Alembic migrations for version control
- **Transaction Management**: Atomic operations with rollback support
- **Error Handling**: Database-specific error handling and recovery
- **Performance**: Query optimization and proper indexing

### ChatGPT API Integration
- **Authentication**: API key management with environment variables
- **Rate Limiting**: Respect OpenAI rate limits with backoff strategies
- **Error Handling**: API error classification and retry logic
- **Monitoring**: Request/response logging and performance tracking
- **Cost Management**: Token usage tracking and optimization

### File System Integration
- **File Discovery**: Recursive directory scanning with filtering
- **Format Support**: PDF, image, and text document processing
- **Validation**: File format, size, and accessibility checks
- **Error Handling**: Graceful handling of corrupted or inaccessible files
- **Performance**: Efficient file processing with memory management

## Testing Strategy

### Unit Testing Approach
- **Mocking Strategy**: Mock external dependencies (ChatGPT API, database)
- **Test Coverage**: Aim for >90% code coverage
- **Test Data**: Create comprehensive test fixtures and sample documents
- **Assertion Strategy**: Test both positive and negative scenarios
- **Performance Tests**: Include performance assertions for critical paths

### Integration Testing Approach
- **Test Environment**: Separate test database and configuration
- **End-to-End Tests**: Complete workflow testing with real components
- **API Testing**: Limited real API testing with proper rate limiting
- **Data Validation**: Verify data integrity and consistency
- **Error Scenario Testing**: Test error handling and recovery mechanisms

### Acceptance Testing Criteria
- **Document Classification**: >95% accuracy on test document set
- **Field Extraction**: >90% completeness for canonical fields
- **Performance**: Process 10+ documents per minute
- **Reliability**: <2% processing errors for valid documents
- **Usability**: Clear CLI interface with helpful error messages

## Deployment Notes

### Environment Setup
1. **Python Environment**: Create virtual environment with Python 3.11+
2. **Database Setup**: Install and configure PostgreSQL locally
3. **Dependencies**: Install requirements from requirements.txt
4. **Configuration**: Set up environment variables and configuration files
5. **Database Migration**: Run Alembic migrations to create schema
6. **API Setup**: Configure ChatGPT API key and test connectivity

### Configuration Management
- **Environment Variables**: Database connection, API keys, logging levels
- **Configuration Files**: Processing parameters, supported formats, thresholds
- **Secrets Management**: Secure storage of API keys and database credentials
- **Validation**: Configuration validation on startup with clear error messages

### Monitoring and Maintenance
- **Logging**: Structured logs with appropriate levels and rotation
- **Metrics**: Processing rates, error rates, API usage tracking
- **Health Checks**: Database connectivity, API availability, file system access
- **Backup**: Regular backup of field definitions and processing state
- **Updates**: Process for updating dependencies and AI model configurations

## Success Criteria

### Functional Success Metrics
- **Document Type Accuracy**: >95% correct classification on diverse document set
- **Field Extraction Completeness**: >90% of expected canonical fields extracted
- **Processing Success Rate**: >98% of valid documents processed without errors
- **Data Quality**: <1% duplicate or invalid field entries in database

### Performance Success Metrics
- **Processing Speed**: Average 10-20 documents per minute
- **API Efficiency**: <30 seconds average response time from ChatGPT API
- **Resource Usage**: <2GB memory usage for typical processing sessions
- **Error Rate**: <2% processing errors for valid input files

### Operational Success Metrics
- **Reliability**: Successful completion of processing sessions >99% of the time
- **Recovery**: <5 minutes to resume from interruption or failure
- **Usability**: Clear CLI interface with helpful progress and error reporting
- **Maintainability**: Comprehensive documentation and testing coverage

## Risk Mitigation

### Technical Risks
- **API Rate Limits**: Implement proper rate limiting and backoff strategies
- **Database Performance**: Optimize queries and implement connection pooling
- **Memory Usage**: Implement efficient file processing and memory management
- **File Format Support**: Comprehensive format validation and error handling

### Operational Risks
- **Configuration Errors**: Comprehensive validation and clear error messages
- **Data Loss**: Implement transaction management and backup procedures
- **Processing Interruption**: Resume functionality and state management
- **Security**: Secure credential management and input validation
