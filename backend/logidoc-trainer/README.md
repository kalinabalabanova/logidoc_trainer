# LogiDoc Trainer

A Python command line service that analyzes documents using ChatGPT API to extract canonical and custom fields, automatically identifying document types and building a knowledge base for the ChronoDocs platform.

## Features

- **Document Type Classification**: Automatically identifies document types using AI analysis
- **Field Extraction**: Extracts both canonical (standard) and custom (document-specific) fields
- **Knowledge Base Building**: Tracks field frequency and builds document processing intelligence
- **Batch Processing**: Processes multiple documents efficiently with configurable batch sizes
- **Resume Capability**: Can resume interrupted processing sessions
- **Comprehensive Logging**: Detailed logging with document type detection, database operation statistics, and structured output
- **Dry Run Mode**: Test processing without making database changes

## Installation

### Prerequisites

- Python 3.11 or higher
- PostgreSQL 12 or higher
- OpenAI API key with GPT-4o access
- System dependencies for PDF processing (poppler-utils)

### System Dependencies

**Install poppler-utils for PDF processing:**

**macOS:**
```bash
brew install poppler
```

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install poppler-utils
```

**CentOS/RHEL:**
```bash
sudo yum install poppler-utils
```

### Setup

1. **Clone and navigate to the project:**
   ```bash
   cd /path/to/logidoc_trainer/backend/logidoc-trainer
   ```

2. **Create and activate virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up PostgreSQL database:**
   ```sql
   CREATE DATABASE GenericConcept;
   CREATE USER logidoc_user WITH PASSWORD 'your_password';
   GRANT ALL PRIVILEGES ON DATABASE GenericConcept TO logidoc_user;
   ```

5. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env file with your configuration
   ```

6. **Run database migrations:**
   ```bash
   # TODO: Add Alembic migration commands when implemented
   ```

## Configuration

Create a `.env` file based on `.env.example`:

```env
# Database Configuration
DATABASE__HOST=localhost
DATABASE__PORT=5432
DATABASE__DATABASE=GenericConcept
DATABASE__USERNAME=logidoc_user
DATABASE__PASSWORD=your_db_password

# ChatGPT API Configuration
CHATGPT__API_KEY=your_openai_api_key_here
CHATGPT__MODEL=gpt-4o
CHATGPT__TEMPERATURE=0.1
CHATGPT__MAX_TOKENS=1024

# Training Configuration
TRAINER__INPUT_DIRECTORY=/path/to/your/documents
TRAINER__BATCH_SIZE=10
TRAINER__LOG_LEVEL=INFO
TRAINER__MAX_FILE_SIZE_MB=50
```

## Usage

### Basic Usage

Process documents in a directory:
```bash
python src/main.py train /path/to/documents
```

### Advanced Usage

```bash
# Use custom configuration file
python src/main.py train /path/to/documents --config /path/to/.env

# Dry run (no database changes)
python src/main.py train /path/to/documents --dry-run

# Verbose logging
python src/main.py train /path/to/documents --verbose

# Sequential processing (default mode)
python src/main.py train /path/to/documents

# Resume from specific file
python src/main.py train /path/to/documents --resume-from "document.pdf"

# Set log level
python src/main.py train /path/to/documents --log-level DEBUG
```

### Health Checks

Check configuration:
```bash
python src/main.py check-config --config .env
```

Check database connectivity and table existence:
```bash
python src/main.py check-database --config .env
```

**Note**: This command validates both database connectivity and verifies that all required tables exist in the `public` schema.

Check ChatGPT API connectivity:
```bash
python src/main.py check-api --config .env
```

## Supported Document Formats

- **PDF**: `.pdf` - Converted to images for visual analysis via ChatGPT vision API
- **Images**: `.png`, `.jpg`, `.jpeg`, `.tiff` - Direct visual analysis via ChatGPT vision API
- **Text**: `.txt` - Direct text content analysis
- **Word Documents**: `.docx` - Text extraction (requires implementation)

## Architecture

### Core Components

- **CLI Module**: Command line interface and argument parsing
- **File Processor**: File discovery, validation, and metadata extraction
- **ChatGPT Client**: AI API integration with retry logic and rate limiting
- **PDF Processor**: In-memory PDF to image conversion for visual analysis
- **Document Trainer**: Main orchestration service for the training workflow
- **Database Models**: SQLAlchemy models for document types and fields
- **Repository Layer**: Database access layer with CRUD operations and business logic
- **Configuration Manager**: Settings and credential management

### Processing Flow

1. **File Discovery**: Recursively scan directory for supported documents
2. **Sequential Processing**: Process documents one by one in order
3. **Document Classification**: Use ChatGPT to identify document type
4. **Document Type Management**: Create document type in database if missing
5. **Canonical Field Extraction**: Extract and store standard fields for document type
6. **Custom Field Extraction**: Extract and store custom fields with appearance tracking
7. **Database Persistence**: Commit all changes with proper transaction management
8. **Progress Reporting**: Provide real-time feedback and statistics

## Database Schema

### Document Types
- `document_type_id` (UUID): Unique identifier
- `document_type_name` (String): Human-readable name
- `description` (Text): Optional description
- `tags` (Array): Associated tags

### Canonical Fields
- `id` (Integer): Primary key
- `canonical_key` (String): Unique field identifier
- `description` (String): Field description
- `section` (String): Logical grouping
- `data_type` (String): Field data type
- `required` (Boolean): Whether field is required

### Custom Fields
- `id` (Integer): Primary key
- `key` (String): Field identifier
- `description` (String): Field description
- `section` (String): Logical grouping
- `appearances` (BigInteger): Frequency counter

## Development

### Project Structure

```
backend/logidoc-trainer/
├── src/
│   ├── logidoc_trainer/
│   │   ├── cli/           # Command line interface
│   │   ├── config/        # Configuration management
│   │   ├── database/      # Database connection and models
│   │   ├── models/        # SQLAlchemy models
│   │   ├── services/      # Business logic services
│   │   └── __init__.py
│   └── main.py           # Entry point
├── tests/                # Test suite
├── docs/                 # Documentation
├── requirements.txt      # Python dependencies
├── .env.example         # Configuration template
└── README.md           # This file
```

### Running Tests

```bash
# Install test dependencies
pip install -r requirements.txt

# Run tests
pytest tests/

# Run with coverage
pytest tests/ --cov=logidoc_trainer --cov-report=html
```

### Code Quality

The project follows Aurora backend coding guidelines:
- Short, simple functions with single responsibility
- Comprehensive error handling (no empty catch blocks)
- External configuration (no hardcoded values)
- DRY principle
- Proper documentation and type hints

## Monitoring and Logging

### Log Levels
- **DEBUG**: Detailed diagnostic information
- **INFO**: General operational messages
- **WARNING**: Warning messages for recoverable issues
- **ERROR**: Error messages for failures
- **CRITICAL**: Critical errors that may cause termination

### Metrics Tracked
- Files processed per minute
- API response times and token usage
- Error rates and types
- Database operation performance
- Memory and resource usage

## Troubleshooting

### Common Issues

1. **Database Connection Failed**
   - Check PostgreSQL is running
   - Verify database credentials in `.env`
   - Ensure database exists and user has permissions

2. **ChatGPT API Errors**
   - Verify API key is valid and has sufficient quota
   - Check network connectivity
   - Review rate limiting settings

3. **File Processing Errors**
   - Ensure files are readable and not corrupted
   - Check file size limits
   - Verify supported format extensions

4. **Memory Issues**
   - Reduce batch size for large files
   - Check available system memory
   - Monitor processing of very large documents

### Debug Mode

Enable debug logging for detailed troubleshooting:
```bash
python src/main.py train /path/to/documents --log-level DEBUG
```

## Performance Optimization

### Recommended Settings

- **Batch Size**: 5-20 files (depending on file sizes and system resources)
- **API Timeout**: 60-120 seconds for large documents
- **Max File Size**: 50MB or less for optimal performance
- **Concurrent Processing**: Limited by API rate limits

### Monitoring

Track these metrics for optimal performance:
- Processing speed: Target 10-20 documents per minute
- API efficiency: <30 seconds average response time
- Memory usage: <2GB for typical sessions
- Error rate: <2% for valid documents

## Security Considerations

- Store API keys securely in environment variables
- Use database connections with minimal required privileges
- Validate all file paths and inputs
- Implement proper error handling without exposing sensitive information
- Regular security updates for dependencies

## Contributing

1. Follow Aurora coding guidelines
2. Add tests for new functionality
3. Update documentation for changes
4. Ensure all health checks pass
5. Test with various document types and sizes

## License

This project is part of the ChronoDocs platform. See project license for details.
