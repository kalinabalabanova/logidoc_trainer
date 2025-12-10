# LogiDoc Trainer

AI-powered document field extraction and training system with automatic field promotion and synonym discovery.

## Features

- 🤖 **AI-Powered Extraction**: Uses GPT-4o to extract fields from documents
- 📊 **Automatic Field Promotion**: Tracks field frequency and promotes common fields to canonical status
- 🔍 **Synonym Discovery**: Automatically discovers and maps field synonyms
- 📝 **Document Type Classification**: Intelligently classifies documents into specific types
- 🎯 **Semantic Matching**: Uses field descriptions for accurate field mapping
- 🔄 **Template Inheritance**: New document types inherit from base template
- 📈 **Progressive Learning**: System improves as more documents are processed

## Architecture

### Key Components

- **Trainer Service**: Orchestrates document processing workflow
- **ChatGPT Client**: Handles AI interactions for classification and extraction
- **Field Promotion Service**: Manages automatic field promotion (threshold: 3 occurrences)
- **Repository Layer**: Database access for templates, fields, and documents
- **PostgreSQL Database**: Stores templates, documents, and field metadata

### Database Schema

- `document_template`: Document type schemas with core and custom fields
- `canonical_field`: Promoted fields (global and type-specific)
- `field_synonym`: Field synonyms for semantic matching
- `document`: Processed documents with extracted data
- `custom_field_frequency`: Tracks field usage for promotion
- `promotion_status`: Tracks pending promotions per document type

## Installation

### Prerequisites

- Python 3.12+
- PostgreSQL 14+
- OpenAI API key

### Setup

1. Clone the repository:
```bash
git clone https://github.com/kalinabalabanova/logidoc_trainer.git
cd logidoc_trainer
```

2. Create virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
cd backend/logidoc-trainer
pip install -r requirements.txt
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your settings
```

5. Setup database:
```bash
psql -U postgres -f setup_database.sql
psql -U app -d logidoc_trainer -f reset_database.sql
```

## Usage

### Process Documents

```bash
python run_training.py
```

### Configuration

Edit `.env` file:

```env
# Database
DATABASE__HOST=localhost
DATABASE__PORT=5432
DATABASE__DATABASE=logidoc_trainer
DATABASE__USERNAME=app
DATABASE__PASSWORD=your_password

# ChatGPT API
CHATGPT__API_KEY=sk-your-openai-api-key-here
CHATGPT__MODEL=gpt-4o
CHATGPT__TEMPERATURE=0.1
CHATGPT__MAX_TOKENS=4096

# Training
TRAINER__INPUT_DIRECTORY=/path/to/documents
TRAINER__BATCH_SIZE=10
TRAINER__DRY_RUN=false
```

## How It Works

### 1. Document Classification
- AI analyzes document and suggests specific type (e.g., "change_control_note" instead of "contract")
- Checks against existing types to maintain consistency
- Creates new template if needed, inheriting from base template

### 2. Field Extraction
- AI extracts all fields from document using template schema as guide
- Field descriptions enable semantic matching
- Returns structured data with field metadata

### 3. Field Mapping
- System maps extracted fields to canonical fields (if they exist)
- Unmapped fields go to custom_fields
- Tracks occurrence count for each custom field

### 4. Field Promotion
- When custom field reaches threshold (3 occurrences), it's promoted to canonical
- Promoted fields move from custom_fields to core_fields in template
- System generates 3 synonyms for each promoted field
- Future documents map promoted fields to canonical_data

### 5. Template Evolution
```
Initial State:
  core_fields: [8 base fields]
  custom_fields: []

After 3 Documents:
  core_fields: [8 base + 4 promoted]
  custom_fields: [remaining fields]

After 10 Documents:
  core_fields: [8 base + 10 promoted]
  custom_fields: [rare fields]
```

## Base Template

All document types inherit these 8 core fields:

- `title` - The main title or name of the document
- `version` - Document version number or identifier
- `authors` - List of document authors or creators
- `status` - Current status (Draft, Final, Approved, etc.)
- `description` - Brief description or summary
- `date` - Primary document date
- `start_date` - Start/effective/creation date
- `end_date` - End/expiration/completion date

## API

### Process Single Document

```python
from logidoc_trainer.services.trainer import Trainer

trainer = Trainer(config)
result = await trainer.process_document(file_path)
```

### Run Field Promotion

```python
from logidoc_trainer.services.field_promotion_service import FieldPromotionService

service = FieldPromotionService()
await service.run_promotion_for_all_types()
```

## Documentation

- [Trainer Flow](docs/trainer-flow.md) - Detailed processing workflow
- [Specification](backend/logidoc-trainer/docs/Specification.md) - Technical specification
- [Development Plan](backend/logidoc-trainer/docs/logidoc-trainer-dev-plan.md) - Development roadmap

## Recent Updates

### Specific Document Type Names (Dec 2025)
- AI now suggests specific document types instead of generic ones
- Example: "change_control_note" instead of "contract"
- Better semantic organization and field schemas per subtype

### Field Descriptions (Dec 2025)
- All fields now include descriptions for semantic matching
- AI uses descriptions to map fields accurately
- Improved extraction accuracy

## Contributing

This is a private project. For questions or suggestions, contact the repository owner.

## License

Proprietary - All rights reserved

## Contact

Kalina Balabanova - [GitHub](https://github.com/kalinabalabanova)
