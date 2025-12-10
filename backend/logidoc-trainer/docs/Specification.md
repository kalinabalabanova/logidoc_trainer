# LogiDoc Trainer - Technical Specification

## Overview

LogiDoc Trainer is a document processing system that:
1. Extracts structured data from documents using AI (ChatGPT)
2. Classifies documents into types
3. Maps extracted fields to canonical fields or custom fields
4. Learns and evolves document templates over time
5. Promotes frequently used custom fields to canonical fields

---

## Data Flow Specification

### Phase 1: Document Processing (Trainer Service)

#### Step 1: Document Retrieval from Local Folder

**Trigger:** `DocumentTrainer.train_from_directory()` or `run_training.py`

**Input:** Local folder path (e.g., `/HRA`)

**Process:**
1. `FileProcessor.discover_files()` scans the folder recursively
2. Filters files by supported formats: `.pdf`, `.docx`, `.doc`, `.xlsx`, `.xls`, `.txt`, `.png`, `.jpg`, `.jpeg`, `.tiff`
3. Validates file size (max 50MB by default)
4. Returns list of `FileInfo` objects

**Output:** List of files to process

**Database Changes:** None

---

#### Step 2: Document Content Parsing

**Trigger:** For each file in the list

**Input:** File path and content (bytes)

**Process:**
1. `DocumentParser.parse()` extracts text from document
2. Supports multiple formats:
   - **PDF**: Uses `pdfplumber` for text + table extraction
   - **DOCX**: Uses `python-docx` for paragraphs + tables
   - **DOC**: Uses `antiword` or `catdoc` (external tools)
   - **XLSX/XLS**: Uses `openpyxl` for all sheets
   - **TXT**: Direct text read with encoding detection
3. Returns `ParsedDocument` with text content

**Output:** Extracted text content

**Database Changes:** None

---

#### Step 3: AI Document Type Classification

**Trigger:** After content parsing

**Input:** Document content + filename

**Process:**
1. `ChatGPTClient.classify_document_type()` sends content to GPT-4
2. AI analyzes content and returns:
   - `document_type`: e.g., "invoice", "contract", "report"
   - `confidence`: 0.0 - 1.0
   - `reasoning`: Explanation for classification

**Output:** Document type classification

**Database Changes:** None

---

#### Step 4: Template Resolution

**Trigger:** After document type is detected

**Input:** Document type string

**Process:**
1. `DocumentTemplateRepository.get_by_document_type()` checks if template exists
2. **If template exists:** Load and return it
3. **If template does NOT exist:**
   - Look for `base_contract` template for inheritance
   - Create new template with:
     - `document_schema.sections.core_fields`: Inherited from base
     - `document_schema.sections.custom_fields`: Empty (will be populated)

**Output:** `DocumentTemplate` object

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `document_template` | INSERT (if new) | `template_id`, `document_type`, `document_schema`, `created_at` |

---

#### Step 5: AI Field Extraction (Single Call)

**Trigger:** After template is resolved

**Input:** Document content + document type

**Process:**
1. `ChatGPTClient.extract_all_fields()` sends content to GPT-4
2. AI extracts ALL key-value pairs from document (no classification)
3. Returns structured JSON with sections and fields

> **Note:** Previously used separate `extract_canonical_fields()` and `extract_custom_fields()` calls.
> These are now **deprecated**. Field classification is done via code logic in Step 6-7.

**Output:** Extracted fields dictionary (all fields, unclassified)

**Database Changes:** None

---

#### Step 6: Field Mapping Initialization

**Trigger:** After fields are extracted

**Input:** Extracted fields dictionary

**Process:**
1. Load `canonical_field` table (all canonical keys)
2. Load `field_synonym` table (synonym → canonical mappings)
3. Initialize empty containers:
   - `canonical_data = {}`
   - `custom_fields = {}`

**Output:** Initialized mapping containers

**Database Changes:** None (read-only)

---

#### Step 7: Field Mapping Process

**Trigger:** After initialization

**Input:** Extracted fields + canonical registry + synonyms

**Process:**
For each field in `extracted_data`:
1. **Check canonical registry:** If field name exists in `canonical_field` → add to `canonical_data`
2. **Check synonym table:** If field name exists in `field_synonym` → map to canonical key → add to `canonical_data`
3. **No match found:** Add to `custom_fields` (unknown field)

**Output:** 
- `canonical_data`: Fields mapped to canonical keys
- `custom_fields`: Unmapped/unknown fields

**Database Changes:** None

---

#### Step 8: Sub-Template Enrichment

**Trigger:** After field mapping

**Input:** `custom_fields` + template

**Process:**
1. `DocumentTemplateRepository.add_custom_fields_to_schema()` is called
2. For each field in `custom_fields`:
   - Check if field already exists in `template.document_schema.sections.custom_fields`
   - If NOT exists → add with metadata:
     - `name`: Field name
     - `sample_value`: First 100 chars of value
     - `data_type`: Detected type (string, number, date)
     - `occurrence_count`: 1 (incremented on subsequent docs)
   - If exists → increment `occurrence_count`
3. Also adds canonical fields to `core_fields` section

**Output:** Updated template schema

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `document_template` | UPDATE | `document_schema`, `updated_at` |

---

#### Step 9: Store Processed Document

**Trigger:** After template enrichment

**Input:** All processed data

**Process:**
1. `DocumentRepository.create()` inserts new document record
2. `RegistryVersionRepository.get_current_version_tag()` gets current version

**Output:** Created document record

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `document` | INSERT | `document_id`, `template_id`, `filename`, `extracted_data`, `canonical_data`, `custom_fields`, `registry_version`, `ts_uploaded`, `ts_processed`, `processed=TRUE` |

---

#### Step 10: Custom Field Frequency Tracking

**Trigger:** After document is stored

**Input:** `custom_fields` + document type

**Process:**
1. `CustomFieldFrequencyRepository.increment_or_create()` for each custom field
2. **If field is new:** Create record with `occurrence_count=1`
3. **If field exists:** Increment `occurrence_count`, add document type to array

**Output:** Updated frequency records

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `custom_field_frequency` | INSERT or UPDATE | `field_name`, `occurrence_count`, `document_types[]`, `last_seen` |

---

### Phase 2: Field Promotion (Separate Service)

#### Step 11: Get Promotion Candidates

**Trigger:** `FieldPromotionService.get_promotion_candidates()` (manual or scheduled)

**Input:** Threshold parameters:
- `min_occurrences`: Default 5
- `min_document_types`: Default 2

**Process:**
1. Query `custom_field_frequency` for fields meeting thresholds
2. Filter out already promoted fields (`promoted_to IS NULL`)

**Output:** List of `PromotionCandidate` objects

**Database Changes:** None (read-only)

---

#### Step 12: Promote Field to Canonical

**Trigger:** `FieldPromotionService.promote_field()` or `auto_promote_candidates()`

**Input:** Field name + optional canonical key

**Process:**
1. **Add to canonical registry:**
   - `CanonicalFieldRepository.get_or_create()` creates canonical field
2. **Add synonym mapping (original field name):**
   - `FieldSynonymRepository.create_synonym()` links old name to canonical key
3. **AI Synonym Discovery:**
   - `ChatGPTClient.find_field_synonyms()` discovers additional synonyms
   - AI suggests 5-15 common alternative names for the field
   - Each discovered synonym is added to `field_synonym` table
4. **Mark as promoted:**
   - `CustomFieldFrequencyRepository.mark_as_promoted()` sets `promoted_to`
5. **Update all affected templates:**
   - For each document type that uses this field:
   - `DocumentTemplateRepository.promote_field_in_schema()`:
     - Remove from `document_schema.sections.custom_fields`
     - Add to `document_schema.sections.core_fields` with `status: "promoted"`
6. **Create new registry version:**
   - `RegistryVersionRepository.create_new_version()`

**Output:** `PromotionResult` with success status

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `canonical_field` | INSERT | `canonical_key`, `description`, `section`, `created_at` |
| `field_synonym` | INSERT (multiple) | `synonym`, `canonical_key` (original + AI-discovered) |
| `custom_field_frequency` | UPDATE | `promoted_to` |
| `document_template` | UPDATE (multiple) | `document_schema`, `updated_at` |
| `registry_version` | INSERT | `version_tag`, `description`, `created_at` |

---

#### Step 13: Historical Data Alignment (Optional)

**Trigger:** `FieldPromotionService.align_historical_data()` or `promote_and_align()`

**Input:** Field name + canonical key

**Process:**
1. Query all documents where `custom_fields` contains the promoted field
2. For each document:
   - Move value from `custom_fields` to `canonical_data` (using canonical key)
   - Remove from `custom_fields`
3. Create new registry version

**Output:** Count of updated documents

**Database Changes:**
| Table | Action | Fields |
|-------|--------|--------|
| `document` | UPDATE (multiple) | `canonical_data`, `custom_fields` |
| `registry_version` | INSERT | `version_tag`, `description`, `created_at` |

---

## Database Schema Summary

### Tables

| Table | Purpose |
|-------|---------|
| `app` | Client applications with API keys |
| `document_template` | Document type schemas with core/custom fields |
| `app_document_template` | Many-to-many: apps ↔ templates |
| `canonical_field` | Registry of standardized field names |
| `field_synonym` | Mappings: alternate names → canonical keys |
| `document` | Processed documents with extracted data |
| `custom_field_frequency` | Tracks custom field usage for promotion |
| `registry_version` | Schema version history |

### Key Relationships

```
app ←→ app_document_template ←→ document_template
                                      ↓
                                  document
                                      
canonical_field ← field_synonym
       ↑
custom_field_frequency (promoted_to)
```

---

## Processing Log Output

Each file processing generates structured log output:

```
------------------------------------------------------------
[1/10] File [invoice.pdf] processing started
------------------------------------------------------------
  1. File type: .pdf
  2. File content loaded
     size_mb: 2.5
  3. Document type detected
     document_type: invoice
     confidence: 95%
  4. Created new template / Using existing template
     template_id: abc123...
     document_type: invoice
  5. Fields extracted and mapped
     total_extracted: 15
     canonical_fields: 10
     custom_fields: 5
  6. Insert into [document]
     table: document
     record_id: doc-123...
     registry_version: v1.0
  7. Update [document_template]
     table: document_template
     custom_fields_added: 5
  8. Custom fields tracked for promotion
     fields: vendor_code, po_reference, delivery_date
     document_type: invoice
  9. File [invoice.pdf] processed successfully
     Duration: 8.5s
     Tokens used: 1500
------------------------------------------------------------
```

### Step Numbering

| Step | Description |
|------|-------------|
| 1 | File type detected |
| 2 | File content loaded |
| 3 | Document type detected |
| 4 | Template created/loaded |
| 5 | Fields extracted and mapped |
| 6 | Document inserted |
| 7 | Template updated |
| 8 | Custom fields tracked |
| 9 | Processing complete |

---

## Field Promotion Log Output

After all files are processed, the field promotion service runs and produces:

```
============================================================
FIELD PROMOTION CHECK
============================================================

Found 3 promotion candidates:

  1. Field: version
     occurrences: 10
     document_types: report, requirements_catalogue
  2. Field: project_name
     occurrences: 8
     document_types: report, requirements_catalogue
  3. Field: date
     occurrences: 7
     document_types: report, invoice

Promoting fields...

Promotion complete:
  promoted: 3
  failed: 0

  1. Promoted [version]
     canonical_key: version
     status: success
  2. Promoted [project_name]
     canonical_key: project_name
     status: success
  3. Promoted [date]
     canonical_key: date
     status: success

============================================================
```

### No Candidates Example

```
============================================================
FIELD PROMOTION CHECK
============================================================

No fields eligible for promotion
(Requires: 5+ occurrences across 2+ document types)
============================================================
```

---

## Configuration

### Environment Variables (.env)

```bash
# Database
DATABASE__HOST=localhost
DATABASE__PORT=5432
DATABASE__DATABASE=logidoc_trainer
DATABASE__USERNAME=app
DATABASE__PASSWORD=****

# ChatGPT API
CHATGPT__API_KEY=sk-****
CHATGPT__MODEL=gpt-4o
CHATGPT__TEMPERATURE=0.1
CHATGPT__MAX_TOKENS=1024

# Trainer
TRAINER__INPUT_DIRECTORY=/path/to/documents
TRAINER__BATCH_SIZE=10
TRAINER__DRY_RUN=false
```

### Promotion Thresholds

```python
FieldPromotionService(
    min_occurrences=5,      # Field must appear 5+ times
    min_document_types=2    # Field must appear in 2+ document types
)
```

---

## API Entry Points

### Document Training
```python
# Run training on folder
python run_training.py 10  # Process 10 files

# Or via CLI
python -m logidoc_trainer.cli.main train /path/to/docs --config .env
```

### Field Promotion
```python
from logidoc_trainer.services.field_promotion_service import FieldPromotionService

service = FieldPromotionService()

# Get candidates
candidates = await service.get_promotion_candidates()

# Promote single field
result = await service.promote_field("early_payment_bonus", "financial.bonus")

# Promote with historical alignment
result = await service.promote_and_align("early_payment_bonus", "financial.bonus")

# Auto-promote all candidates
results = await service.auto_promote_candidates()
```

---

## Template Evolution Example

### Initial State (New Document Type)

```json
{
  "document_type": "invoice",
  "document_schema": {
    "sections": {
      "core_fields": {},
      "custom_fields": {}
    }
  }
}
```

### After Processing 5 Invoices

```json
{
  "document_type": "invoice",
  "document_schema": {
    "sections": {
      "core_fields": {},
      "custom_fields": {
        "vendor_name": {"name": "vendor_name", "sample_value": "Acme Corp", "occurrence_count": 5},
        "invoice_total": {"name": "invoice_total", "sample_value": "1500.00", "occurrence_count": 5},
        "payment_terms": {"name": "payment_terms", "sample_value": "Net 30", "occurrence_count": 3}
      }
    }
  }
}
```

### After Promotion of `vendor_name`

```json
{
  "document_type": "invoice",
  "document_schema": {
    "sections": {
      "core_fields": {
        "party.vendor": {
          "name": "party.vendor",
          "promoted_from": "vendor_name",
          "sample_value": "Acme Corp",
          "occurrence_count": 5,
          "status": "promoted"
        }
      },
      "custom_fields": {
        "invoice_total": {"name": "invoice_total", "sample_value": "1500.00", "occurrence_count": 5},
        "payment_terms": {"name": "payment_terms", "sample_value": "Net 30", "occurrence_count": 3}
      }
    }
  }
}
```

---

## Error Handling

| Error | Handling |
|-------|----------|
| File read error | Skip file, log error, continue batch |
| AI API error | Retry up to 3 times with exponential backoff |
| Database error | Rollback transaction, log error |
| Template not found | Create new template automatically |
| Promotion conflict | Log warning, skip if canonical key exists |

---

## Version History

| Version | Description |
|---------|-------------|
| v1.0 | Initial registry version |
| v1.1+ | Auto-incremented on field promotions |
