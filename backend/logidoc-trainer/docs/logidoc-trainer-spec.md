# LogiDoc Trainer Service Specification

## Overview

**LogiDoc Trainer** is a Python command line service that analyzes documents using AI to extract canonical and custom fields, automatically identifying document types and building a knowledge base for the ChronoDocs platform. The service processes files from directories, leverages ChatGPT with Gemini models for document analysis, and stores extracted metadata in a localhost logidoc database.

### Purpose
- Automatically identify document types from uploaded files
- Extract canonical fields that should appear in all templates of a document type
- Discover custom fields that may be useful for specific document templates
- Build and maintain a knowledge base of document field patterns
- Support the ChronoDocs platform's document processing capabilities

### Scope
The service operates as a standalone command line tool that can be run manually or scheduled to process document directories. It focuses on field extraction and document type classification, not real-time document processing.

## Functional Requirements

### FR1: Document Type Identification
- **FR1.1**: Read files from specified directories recursively
- **FR1.2**: Call ChatGPT API to determine document type from file content
- **FR1.3**: Create new document types in database if they don't exist
- **FR1.4**: Support multiple document formats (PDF, images, text files)

### FR2: Canonical Field Extraction
- **FR2.1**: Extract canonical fields that should appear in all document templates of a type
- **FR2.2**: Group fields into logical sections (e.g., "Personal Information", "Financial Details")
- **FR2.3**: Store canonical fields in database with proper relationships
- **FR2.4**: Avoid duplicate canonical field creation by checking existing records

### FR3: Custom Field Discovery
- **FR3.1**: Extract custom fields that may be specific to certain document instances
- **FR3.2**: Track appearance frequency of custom fields across documents
- **FR3.3**: Increment appearance counter for existing custom fields
- **FR3.4**: Support promotion of frequently appearing custom fields to canonical status

### FR4: Data Storage and Management
- **FR4.1**: Store all extracted data in logidoc PostgreSQL database at localhost
- **FR4.2**: Maintain referential integrity between document types, canonical fields, and custom fields
- **FR4.3**: Handle field synonyms for mapping alternative field names
- **FR4.4**: Log processing results and errors for audit purposes

### FR5: Command Line Interface
- **FR5.1**: Accept directory path as input parameter
- **FR5.2**: Support configuration options (batch size, AI model settings, database connection)
- **FR5.3**: Provide progress reporting and verbose logging options
- **FR5.4**: Support dry-run mode for testing without database changes

### FR6: Document Format Processing
- **FR6.1**: Convert PDF documents to images in memory for visual analysis
- **FR6.2**: Support multiple image formats (PNG, JPG, JPEG, TIFF) for direct processing
- **FR6.3**: Handle text documents through direct content extraction
- **FR6.4**: Process all document formats through ChatGPT vision API when applicable
- **FR6.5**: Validate system dependencies (poppler-utils) before PDF processing
- **FR6.6**: Provide clear error messages and installation instructions for missing dependencies

### FR7: Processing Control
- **FR7.1**: Process documents synchronously in sequential order
- **FR7.2**: Ensure only one ChatGPT API request is active at any time
- **FR7.3**: Maintain single-threaded execution for API calls
- **FR7.4**: Provide clear progress reporting for sequential processing

## Technical Requirements

### TR3: Reliability
- **TR3.1**: Implement comprehensive error handling for file access, API calls, and database operations
- **TR3.2**: Provide detailed logging with configurable log levels
- **TR3.3**: Support resume functionality for interrupted processing sessions
- **TR3.4**: Validate file formats before processing to avoid API errors

### TR4: Security
- **TR4.1**: Securely store and manage chatgpt api key
- **TR4.2**: Use local database connections
- **TR4.3**: Implement input validation for file paths and parameters
- **TR4.4**: Log security-relevant events (authentication, authorization failures)

### TR5: Database Operations
- **TR5.1**: All raw SQL statements must use SQLAlchemy text() function for security and compatibility
- **TR5.2**: Database operations must be compatible with SQLAlchemy 2.0+ requirements
- **TR5.3**: Use parameterized queries for all dynamic SQL operations
- **TR5.4**: Implement proper SQL injection prevention measures

## Technology Stack

### Core Technologies
- **Python 3.11+**: Main programming language
- **ChatGPT API**: AI/ML platform for document analysis
- **PostgreSQL**: Database for storing extracted metadata
- **SQLAlchemy**: ORM for database operations
- **Pydantic**: Data validation and settings management

### Supporting Libraries
- **Click**: Command line interface framework
- **asyncio**: Asynchronous processing support
- **aiofiles**: Asynchronous file operations
- **psycopg2**: PostgreSQL database adapter
- **python-dotenv**: Environment configuration management
- **structlog**: Structured logging
- **pdf2image**: PDF to image conversion for visual analysis
- **Pillow**: Image processing and manipulation

### Infrastructure
- localhost
- **PostgreSQL**: Local PostgreSQL database

## Architecture

### High-Level Architecture
```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   File System   │───▶│  LogiDoc Trainer │───▶│  PostgreSQL DB  │
│   (Documents)   │    │     Service      │    │ (logidoc)       │
                                │               └─────────────────┘
                                ▼
                       ┌──────────────────┐
                       │  ChatGPT API     │
                       └──────────────────┘
```

### Component Structure
- **CLI Module**: Command line interface and argument parsing
- **File Processor**: File reading and format validation
- **AI Analyzer**: Integration with ChatGPT API for document analysis
- **Database Manager**: Database operations and transaction management
- **Field Extractor**: Logic for processing and categorizing extracted fields
- **Configuration Manager**: Settings and credential management
- **Logger**: Structured logging and audit trail

### Processing Flow
1. **Initialization**: Load configuration, validate credentials, establish database connection
2. **File Discovery**: Recursively scan directory for supported document files
3. **Document Processing**: For each file:
   - Read and validate file format
   - Call ChatGPT API for document type identification
   - Extract canonical fields using AI analysis
   - Extract custom fields and update appearance counters
   - Store results in database with proper relationships
4. **Cleanup**: Close connections, generate processing summary

## API Contracts

### ChatGPT API Integration

#### Document Type Classification Request
```json
{
  "instances": [
    {
      "content": "base64_encoded_document_content",
      "mimeType": "application/pdf"
    }
  ],
  "parameters": {
    "temperature": 0.1,
    "maxOutputTokens": 256,
    "topP": 0.8,
    "topK": 40
  }
}
```

#### Field Extraction Request
```json
{
  "instances": [
    {
      "content": "base64_encoded_document_content",
      "document_type": "invoice",
      "extraction_mode": "canonical_fields"
    }
  ],
  "parameters": {
    "temperature": 0.1,
    "maxOutputTokens": 1024
  }
}
```

### Database Operations

#### Document Type Creation
```sql
INSERT INTO document_type (document_type_name, description, tags)
VALUES ($1, $2, $3)
RETURNING document_type_id;
```

#### Canonical Field Storage
```sql
INSERT INTO canonical_field (document_type_id, canonical_key, description, section, data_type, required, created_at)
VALUES ($1, $2, $3, $4, $5, $6, NOW())
ON CONFLICT (canonical_key) DO NOTHING;
```

**Requirement**: All canonical fields MUST be linked to their corresponding document type via the `document_type_id` foreign key.

#### Custom Field Update
```sql
INSERT INTO custom_field (document_type_id, key, description, section, data_type, created_at, appearances)
VALUES ($1, $2, $3, $4, $5, NOW(), 1)
ON CONFLICT (document_type_id, key, section) DO UPDATE SET appearances = custom_field.appearances + 1;
```

**Requirement**: All custom fields MUST be linked to their corresponding document type via the `document_type_id` foreign key.

## Data Models

### Configuration Model
```python
class TrainerConfig(BaseModel):
    input_directory: Path,


### Document Analysis Result
```python
class DocumentAnalysisResult(BaseModel):
    file_path: Path
    document_type: str
    document_type_confidence: float
    canonical_fields: List[CanonicalField]
    custom_fields: List[CustomField]
    processing_time: float
    errors: List[str] = []
```

### Field Models
```python
class CanonicalField(BaseModel):
    key: str
    description: str
    section: str
    data_type: str
    required: bool = False

class CustomField(BaseModel):
    key: str
    description: str
    section: str
    data_type: str
    confidence: float
```

## Integration Points

### Database Integration
- **Primary Database**: logidoc at localhost (PostgreSQL)
- **Tables Used**: 
  - `document_type`: Store identified document types
  - `canonical_field`: Store canonical field definitions
  - `custom_field`: Store custom field definitions with appearance tracking
  - `field_synonym`: Store alternative field names
- **Connection**: SQLAlchemy ORM with async support
- **Transactions**: Use database transactions for atomic operations

### ChatGPT API Integration
- **Service**: ChatGPT API
- **Models**: 4o for text analysis
- **Authentication**: API key
- **Rate Limiting**: Respect API quotas and implement backoff strategies
- **Error Handling**: Handle API errors, timeouts, and quota exceeded scenarios
- **Response Processing**: Must handle various response formats including markdown code blocks
- **JSON Parsing**: Implement robust JSON extraction from formatted responses
- **Format Flexibility**: Support both plain JSON and markdown-wrapped JSON responses

### File System Integration
- **Input**: Local file system directories
- **Supported Formats**: PDF, PNG, JPG, JPEG, TIFF, TXT, DOCX
- **File Validation**: Check file size, format, and readability before processing
- **Error Handling**: Skip corrupted or unsupported files with logging

## Security Considerations

### Authentication and Authorization
- **Google Cloud**: Use service account credentials with minimal required permissions
- **Database**: Use dedicated database user with limited privileges
- **Credentials**: Store sensitive credentials in environment variables or secure configuration files
- **Access Control**: Implement file system access validation

### Data Protection
- **In Transit**: Use HTTPS for all API communications
- **At Rest**: Ensure database encryption at rest
- **Logging**: Avoid logging sensitive document content or credentials
- **File Handling**: Securely handle temporary files and clean up after processing

### Input Validation
- **File Paths**: Validate and sanitize input directory paths
- **File Types**: Whitelist allowed file extensions and MIME types
- **Configuration**: Validate all configuration parameters
- **Database Inputs**: Use parameterized queries to prevent SQL injection

## Error Handling

### Error Categories
1. **File System Errors**: Permission denied, file not found, corrupted files
2. **API Errors**: ChatGPT API rate limits, authentication failures, service unavailable
3. **Database Errors**: Connection failures, constraint violations, transaction rollbacks
4. **Processing Errors**: Unsupported file formats, parsing failures, memory issues

### Error Response Strategy
- **Retry Logic**: Implement exponential backoff for transient failures
- **Graceful Degradation**: Continue processing other files when individual files fail
- **Error Logging**: Log all errors with context and stack traces
- **User Feedback**: Provide clear error messages and recovery suggestions

### Recovery Mechanisms
- **Resume Processing**: Support resuming from last successfully processed file
- **Partial Results**: Save successfully processed results even if batch fails
- **Rollback Support**: Implement transaction rollback for database consistency
- **Health Checks**: Validate system health before starting processing

## Testing Strategy

### Unit Testing
- **File Processing**: Test file reading, validation, and format detection
- **AI Integration**: Mock ChatGPT API responses for consistent testing
- **Database Operations**: Test CRUD operations with test database
- **Field Extraction**: Test field parsing and categorization logic
- **Configuration**: Test configuration loading and validation

### Integration Testing
- **End-to-End**: Test complete document processing workflow
- **Database Integration**: Test with real PostgreSQL database
- **API Integration**: Test with ChatGPT API sandbox environment
- **Error Scenarios**: Test error handling and recovery mechanisms

### Performance Testing
- **Load Testing**: Test with large document sets (1000+ files)
- **Memory Testing**: Monitor memory usage during processing
- **API Rate Limiting**: Test behavior under API rate limits
- **Concurrent Processing**: Test multi-threaded document processing

### Acceptance Testing
- **Document Type Recognition**: Verify accuracy of document classification
- **Field Extraction Quality**: Validate extracted field accuracy and completeness
- **Database Consistency**: Ensure data integrity after processing
- **User Experience**: Test command line interface usability

## Deployment

### Environment Requirements
- **Python Runtime**: Python 3.11+ with virtual environment
- **System Dependencies**: Required system libraries for document processing
- **Network Access**: Outbound HTTPS access to Google Cloud APIs
- **File System**: Read access to document directories, write access for logs

### Configuration Management
- **Environment Variables**: Database connection, Google Cloud credentials
- **Configuration Files**: Processing parameters, logging configuration
- **Secrets Management**: Secure storage of API keys and database passwords
- **Environment Separation**: Separate configurations for development, staging, production

### Deployment Process
1. **Environment Setup**: Create Python virtual environment and install dependencies
2. **Configuration**: Set up environment variables and configuration files
3. **Database Setup**: Ensure database schema is up to date
4. **Credential Setup**: Configure ChatGTP API key


### Monitoring and Maintenance
- **Logging**: Structured logs with appropriate log levels
- **Metrics**: Track processing rates, error rates, and API usage
- **Alerting**: Monitor for critical errors and performance issues
- **Backup**: Regular backup of extracted field definitions and configurations
- **Updates**: Process for updating AI models and dependencies

## Success Metrics

### Functional Metrics
- **Document Type Accuracy**: >95% correct document type classification
- **Field Extraction Completeness**: >90% of expected fields extracted
- **Processing Success Rate**: >98% of valid documents processed successfully
- **Data Quality**: <1% duplicate or invalid field entries

### Performance Metrics
- **Processing Speed**: Average 10-20 documents per minute
- **API Efficiency**: <30 seconds average response time from ChatGPT API
- **Resource Usage**: <2GB memory usage for typical processing sessions
- **Error Rate**: <2% processing errors for valid input files

### Operational Metrics
- **Uptime**: 99.9% availability for scheduled processing
- **Recovery Time**: <5 minutes to resume from failures
- **Maintenance Window**: <1 hour monthly maintenance downtime
- **Documentation Coverage**: 100% of public APIs documented
