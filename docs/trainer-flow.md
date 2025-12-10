# LogiDoc Trainer - Complete Flow Documentation

## Overview

The LogiDoc Trainer is a document processing system that uses AI (ChatGPT) to:
- Analyze documents and classify their types
- Extract structured data from documents
- Build a knowledge base of document templates
- Learn and promote frequently used fields to canonical status
- Maintain type-specific field registries with versioning

---

## Table of Contents

1. [Database Schema](#database-schema)
2. [Table Relationships](#table-relationships)
3. [Main Training Flow](#main-training-flow)
4. [Field Promotion Flow](#field-promotion-flow)
5. [AI Calls Summary](#ai-calls-summary)
6. [Complete Flow Diagrams](#complete-flow-diagrams)
7. [Key Files Reference](#key-files-reference)
8. [Key Design Decisions](#key-design-decisions)
9. [Base Template Schema](#base-template-schema)

---

## Database Schema

### Core Tables

| Table | Purpose | Primary Key |
|-------|---------|-------------|
| **`document`** | Stores processed documents with extracted data | `document_id` (UUID) |
| **`document_template`** | Stores document type schemas (core + custom fields) | `template_id` (UUID) |
| **`canonical_field`** | Registry of standard field definitions per document type | `(canonical_key, document_type)` |
| **`field_synonym`** | Maps alternative field names to canonical keys per type | `(synonym, document_type)` |
| **`custom_field_frequency`** | Tracks custom field usage for promotion candidates | `field_name` |
| **`registry_version`** | Tracks schema version changes per document type | `version_id` |
| **`app`** | Application definitions (multi-tenant) | `app_id` (UUID) |
| **`app_document_template`** | Links apps to templates | `(app_id, template_id)` |

### Service Coordination Tables

| Table | Purpose | Primary Key |
|-------|---------|-------------|
| **`promotion_status`** | Tracks pending changes for decoupled promotion service | `document_type` |

---

## Table Relationships

```
┌──────────────────┐         ┌──────────────────┐         ┌──────────────────┐
│       app        │         │  document_template│         │     document     │
├──────────────────┤         ├──────────────────┤         ├──────────────────┤
│ app_id (PK)      │◄───┐    │ template_id (PK) │◄────────│ template_id (FK) │
│ app_name         │    │    │ document_type    │         │ document_id (PK) │
│ api_key          │    │    │ document_schema  │         │ filename         │
│ is_enabled       │    │    │ inherits_from    │─┐       │ extracted_data   │
└──────────────────┘    │    │ tags             │ │       │ canonical_data   │
                        │    └──────────────────┘ │       │ custom_fields    │
                        │             ▲           │       │ registry_version │
┌──────────────────┐    │             │           │       └──────────────────┘
│app_document_template│  │             └───────────┘
├──────────────────┤    │        (self-reference)
│ app_id (FK)      │────┘
│ template_id (FK) │─────────────────────────────────────────────────────────┐
└──────────────────┘                                                         │
                                                                             │
┌──────────────────┐         ┌──────────────────┐                            │
│  canonical_field │         │  field_synonym   │                            │
├──────────────────┤         ├──────────────────┤                            │
│ canonical_key(PK)│◄────────│ canonical_key    │                            │
│ document_type(PK)│         │ synonym (PK)     │                            │
│ description      │         │ document_type(PK)│                            │
│ section          │         └──────────────────┘                            │
└──────────────────┘                                                         │
        ▲                                                                    │
        │                    ┌──────────────────┐                            │
        │                    │custom_field_freq │                            │
        │                    ├──────────────────┤                            │
        └────────────────────│ promoted_to      │                            │
                             │ field_name (PK)  │                            │
                             │ occurrence_count │                            │
                             │ document_types[] │                            │
                             └──────────────────┘                            │
                                                                             │
┌──────────────────┐                                                         │
│ registry_version │◄────────────────────────────────────────────────────────┘
├──────────────────┤         (document.registry_version references
│ version_id (PK)  │          registry_version.version_tag for
│ document_type    │          the same document_type)
│ version_tag      │
│ description      │
└──────────────────┘
```

### Key Relationships

| From | To | Relationship | Description |
|------|----|--------------|--------------| 
| `document` | `document_template` | Many-to-One | Each document belongs to one template |
| `document_template` | `document_template` | Self-reference | Template inheritance |
| `app_document_template` | `app` | Many-to-One | Link table for app-template access |
| `app_document_template` | `document_template` | Many-to-One | Link table for app-template access |
| `field_synonym` | `canonical_field` | Many-to-One | Multiple synonyms per canonical field |
| `custom_field_frequency` | `canonical_field` | One-to-One | When promoted |
| `document` | `registry_version` | Logical | Via `registry_version` text field |

---

## Main Training Flow

### High-Level Overview

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                           TRAINING FLOW                                        │
├───────────────────────────────────────────────────────────────────────────────┤
│  1. Discover Files → 2. Classify Type (AI) → 3. Get/Create Template           │
│  → 4. Extract Fields (AI) → 5. Map to Canonical/Custom                        │
│  → 6. Store Document → 7. Enrich Template → 8. Track Field Frequency          │
│  → 9. Field Promotion (end of batch)                                          │
└───────────────────────────────────────────────────────────────────────────────┘
```

---

### Step 1: File Discovery

**Entry Point:** `DocumentTrainer.train_from_directory()` or `run_training.py`

**Process:**
- Scans configured input directory recursively
- Filters by supported formats: PDF, DOCX, DOC, XLSX, TXT, JPG, PNG
- Validates file size (max configurable, default 50MB)
- Creates `FileInfo` objects with metadata

**Database:** None

**Output:** List of `FileInfo` objects

---

### Step 2: Fetch All Existing Document Types

**Service:** `Trainer._get_all_document_types()`

**Purpose:** Fetch list of existing document types to guide AI classification.

**Database Operations:**

| Operation | Table | Filter |
|-----------|-------|--------|
| `SELECT` | `document_template` | Exclude `base_document` |

**Output:** List of type strings: `["invoice", "contract", "report", ...]`

---

### Step 3: Document Type Classification

**Service:** `ChatGPTClient.classify_document_type()`

**🤖 AI Call #1: Document Classification**

| Aspect | Detail |
|--------|--------|
| **Input** | Document content + **existing types list** |
| **Model** | GPT-4o |
| **Output** | `document_type`, `is_new_type`, `confidence`, `reasoning` |
| **Tokens** | ~500-1000 per document |

**Prompt Structure:**
```
EXISTING DOCUMENT TYPES IN DATABASE:
- change_control_note
- project_status_report
- requirements_catalogue
- service_level_agreement

IMPORTANT: If this document matches any existing type above, 
use that EXACT type name. Only suggest a new type if truly different.

Instructions:
1. Check if it matches any existing type
2. If YES: Use exact type name
3. If NO: Suggest new SPECIFIC and DESCRIPTIVE type name

GUIDELINES FOR NEW TYPES:
- Be SPECIFIC, not generic
- Good: "change_control_note" instead of "contract"
- Good: "project_status_report" instead of "report"
- Avoid: "contract", "report", "document", "form"
- Use the most precise type name that describes the document

Return JSON: {
  document_type, is_new_type, confidence, reasoning
}
```

**Benefits:**
- AI sees current database state
- Consistent type naming (reuses existing types)
- `is_new_type` flag for tracking
- Lightweight (just type names, not full schemas)
- **Specific over generic:** AI encouraged to use precise type names (e.g., "change_control_note" instead of "contract")
- **Better organization:** Each document subtype gets its own schema and promoted fields

**Database:** None (AI call only)

---

### Step 4: Get or Create Document Template

**Repository:** `DocumentTemplateRepository`

**Database Operations:**

| Scenario | Operation | Table |
|----------|-----------|-------|
| Template exists | `SELECT` | `document_template` |
| Template not found | `INSERT` | `document_template` |

---

### Step 4: Extract Known Fields from Template

**Service:** `Trainer._extract_known_fields_from_template()`

**Purpose:** Merge ALL fields from template (canonical + custom) with descriptions for AI.

**Logic:**
- Iterate through all sections in `document_schema`
- Extract field name, data_type, and description
- Return list of field definitions (no canonical/custom separation)

**Output Format:**
```python
[
  {
    "name": "title",
    "data_type": "string",
    "description": "The main title or name of the document"
  },
  {
    "name": "total_amount",
    "data_type": "number",
    "description": "The total monetary value of the transaction"
  }
]
```

**Benefits:**
- Descriptions enable semantic matching (not just name matching)
- AI understands field meaning, not just field name
- No artificial separation for AI
- Reduces ambiguity (e.g., "date" vs "delivery_date")

---

### Step 5: Field Extraction with Known Fields

**Service:** `ChatGPTClient.extract_all_fields()`

**🤖 AI Call #2: Field Extraction**

| Aspect | Detail |
|--------|--------|
| **Input** | Document content + document_type + **known fields list** |
| **Model** | GPT-4o |
| **Output** | All fields organized by sections |
| **Tokens** | ~1000-3000 per document |

**Prompt Structure:**
```
KNOWN FIELDS FOR THIS DOCUMENT TYPE:
  - title (string): The main title or name of the document
  - version (string): Document version number or identifier
  - start_date (date): Start date, effective date, or creation date
  - total_amount (number): The total monetary value of the transaction
  - payment_method (string): How the payment was made (cash, card, transfer)
  ...

IMPORTANT:
- If you find data matching any known field (by MEANING, not just name), use that EXACT field name
- The descriptions help you understand what each field means
- Extract ALL known fields that exist in the document
- Also extract any additional fields you find (not in the list)

Instructions:
1. Look for all known fields - match by MEANING using descriptions
2. Use the exact field names from the known fields list
3. Extract any additional fields you find
4. Group fields into logical sections
```

**Benefits:**
- **Semantic matching** - AI matches by meaning, not just field name
- Descriptions clarify field purpose (e.g., "start_date" vs "end_date")
- Reduces false matches (e.g., "total_amount" vs "total_items")
- Simple merged list (no canonical/custom separation)
- Separation happens AFTER extraction (in database only)

**Database:** None (AI call only)

---

### Step 6: Flatten Fields

**Service:** `Trainer._flatten_fields()`

**Purpose:** Extract clean field values from AI response (remove metadata like `confidence`, `description`).

---

### Step 7: Map Fields to Canonical vs Custom

**Repository:** `FieldSynonymRepository.map_fields_to_canonical()`

**Flow:**
```
                    ┌─────────────────────┐
                    │  For each extracted │
                    │  field_name         │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  Check field_synonym│
                    │  WHERE synonym = ?  │
                    │  AND doc_type = ?   │
                    └──────────┬──────────┘
                               │
              ┌────────────────┴────────────────┐
              │ FOUND                           │ NOT FOUND
              ▼                                 ▼
     ┌─────────────────┐              ┌─────────────────────┐
     │  Map to         │              │  Check if field     │
     │  canonical_data │              │  IS canonical_field │
     │  (mapped key)   │              │  (type-specific)    │
     └─────────────────┘              └──────────┬──────────┘
                                                 │
                                    ┌────────────┴────────────┐
                                    │ IS CANONICAL            │ NOT
                                    ▼                         ▼
                           ┌─────────────────┐      ┌─────────────────┐
                           │  canonical_data │      │  custom_fields  │
                           │  (original key) │      │                 │
                           └─────────────────┘      └─────────────────┘
```

**⚠️ Important:** Only type-specific lookups. NO global (`*`) fallback.

**Output:**
- `canonical_data`: Dict of fields mapped to canonical keys
- `custom_fields`: Dict of unmapped fields

---

### Step 7: Store Document

**Repository:** `DocumentRepository.create()`

**Database Operations:**

| Operation | Table | Data |
|-----------|-------|------|
| `SELECT` | `registry_version` | Get current version for doc_type |
| `INSERT` | `document` | Full document record |

---

### Step 8: Template Auto-Enrichment

**Repository:** `DocumentTemplateRepository`

**Flow:**
```
                    ┌─────────────────────┐
                    │  Has custom_fields? │
                    └──────────┬──────────┘
                               │
              ┌────────────────┴────────────────┐
              │ YES                             │ NO
              ▼                                 ▼
     ┌─────────────────┐              ┌─────────────────┐
     │  For each       │              │  Skip           │
     │  custom field   │              │                 │
     └────────┬────────┘              └─────────────────┘
              │
              ▼
     ┌─────────────────┐
     │  Field in       │
     │  template?      │
     └────────┬────────┘
              │
     ┌────────┴────────┐
     │ YES             │ NO
     ▼                 ▼
┌──────────────┐  ┌──────────────┐
│ INCREMENT    │  │ ADD field    │
│ occurrence   │  │ to schema    │
│ count        │  │ with metadata│
└──────────────┘  └──────────────┘
              │                 │
              └────────┬────────┘
                       │
                       ▼
              ┌─────────────────┐
              │  UPDATE template│
              │  document_schema│
              └─────────────────┘
```

---

### Step 9: Track Custom Field Frequency

**Repository:** `CustomFieldFrequencyRepository.increment_or_create()`

**Flow:**
```
                    ┌─────────────────────┐
                    │  For each           │
                    │  custom field       │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  SELECT from        │
                    │  custom_field_freq  │
                    │  WHERE field_name=? │
                    └──────────┬──────────┘
                               │
              ┌────────────────┴────────────────┐
              │ EXISTS                          │ NOT EXISTS
              ▼                                 ▼
     ┌─────────────────┐              ┌─────────────────┐
     │  UPDATE         │              │  INSERT         │
     │  - increment    │              │  - count = 1    │
     │    count        │              │  - doc_types    │
     │  - add doc_type │              │    = [type]     │
     │    if new       │              │                 │
     └─────────────────┘              └─────────────────┘
              │                                 │
              └────────────────┬────────────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  UPSERT             │
                    │  promotion_status   │
                    │  has_pending = TRUE │
                    └─────────────────────┘
```

**Database Operations:**

| Operation | Table | Purpose |
|-----------|-------|---------|
| `INSERT/UPDATE` | `custom_field_frequency` | Track field occurrence |
| `UPSERT` | `promotion_status` | Mark pending changes for promotion service |

---

## Field Promotion Flow

### Overview

Runs **only when there are pending changes** (checked via `promotion_status` table). Can run as a separate service or scheduled job.

### Promotion Criteria

| Criterion | Threshold | Purpose |
|-----------|-----------|--------|
| `min_occurrences` | ≥ 3 | Field must appear 3+ times within the same document type |
| `promoted_to` | IS NULL | Field not already promoted |

### Complete Promotion Flow

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                         FIELD PROMOTION FLOW                                   │
└───────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────────┐
                    │  Check              │
                    │  promotion_status   │
                    │  has_pending_changes│
                    └──────────┬──────────┘
                               │
              ┌────────────────┴────────────────┐
              │ NO pending                      │ YES pending
              ▼                                 ▼
     ┌─────────────────┐              ┌─────────────────────┐
     │  EXIT           │              │  Get promotion      │
     │  (no work)      │              │  candidates         │
     └─────────────────┘              │  (occurrence >= 5,  │
                                      │   types >= 2)       │
                                      └──────────┬──────────┘
                                                 │
                                                 ▼
                                      ┌─────────────────────┐
                                      │  Candidates found?  │
                                      └──────────┬──────────┘
                                                 │
                                    ┌────────────┴────────────┐
                                    │ NO                      │ YES
                                    ▼                         ▼
                           ┌─────────────────┐      ┌─────────────────┐
                           │  Clear pending  │      │  For each       │
                           │  flags & EXIT   │      │  candidate      │
                           └─────────────────┘      └────────┬────────┘
                                                             │
                                                             ▼
                                                   ┌─────────────────┐
                                                   │  For each       │
                                                   │  document_type  │
                                                   └────────┬────────┘
                                                            │
                         ┌──────────────────────────────────┼───────────────────┐
                         │                                  │                   │
                         ▼                                  ▼                   ▼
                ┌─────────────────┐              ┌─────────────────┐  ┌─────────────────┐
                │  1. INSERT      │              │  2. INSERT      │  │  3. 🤖 AI #3    │
                │  canonical_field│              │  field_synonym  │  │  find_synonyms  │
                └─────────────────┘              └─────────────────┘  └────────┬────────┘
                                                                               │
                                                                               ▼
                                                                      ┌─────────────────┐
                                                                      │  4. INSERT      │
                                                                      │  AI synonyms    │
                                                                      └─────────────────┘
                         │                                  │                   │
                         └──────────────────────────────────┼───────────────────┘
                                                            │
                                                            ▼
                                                   ┌─────────────────┐
                                                   │  5. UPDATE      │
                                                   │  custom_field_  │
                                                   │  frequency      │
                                                   │  (promoted_to)  │
                                                   └────────┬────────┘
                                                            │
                                                            ▼
                                                   ┌─────────────────┐
                                                   │  6. UPDATE      │
                                                   │  document_      │
                                                   │  template       │
                                                   └────────┬────────┘
                                                            │
                                                            ▼
                                                   ┌─────────────────┐
                                                   │  7. INSERT      │
                                                   │  registry_      │
                                                   │  version        │
                                                   └────────┬────────┘
                                                            │
                                                            ▼
                                                   ┌─────────────────┐
                                                   │  8. CLEAR       │
                                                   │  promotion_     │
                                                   │  status flags   │
                                                   └─────────────────┘
```

### Promotion Database Operations

| Step | Operation | Table | Per Type? |
|------|-----------|-------|----------|
| 0 | `SELECT` | `promotion_status` | Check if pending changes exist |
| 1 | `INSERT` | `canonical_field` | ✅ Yes |
| 2 | `INSERT` | `field_synonym` | ✅ Yes |
| 3 | AI Call | - | ✅ Yes |
| 4 | `INSERT` (multiple) | `field_synonym` | ✅ Yes |
| 5 | `UPDATE` | `custom_field_frequency` | ❌ Once |
| 6 | `UPDATE` | `document_template` | ✅ Yes |
| 7 | `INSERT` | `registry_version` | ✅ Yes |
| 8 | `UPDATE` | `document` | Align historical documents (move from custom_fields to canonical_data, or add null) |
| 9 | `UPDATE` | `promotion_status` | Clear pending flags |

---

## AI Calls Summary

### Overview

| AI Call | When | Purpose | Tokens |
|---------|------|---------|--------|
| **#1** | Per document | Classify document type | 500-1000 |
| **#2** | Per document | Extract all fields | 1000-3000 |
| **#3** | Per promotion per type | Discover synonyms | 200-500 |

### AI Call #1: Document Classification

**Prompt Summary:**
```
EXISTING DOCUMENT TYPES IN DATABASE:
- invoice
- contract
- report
- requirements_catalogue

IMPORTANT: If this document matches any existing type, 
use that EXACT type name.

Instructions:
1. Check if it matches any existing type
2. If YES: Use exact type name
3. If NO: Suggest new type name

Return JSON: {document_type, is_new_type, confidence, reasoning}
```

**Benefits:**
- AI sees current database state (types fetched fresh)
- Consistent type naming (reuses existing types)
- `is_new_type` flag prevents confusion
- Lightweight prompt (just type names)

**Output Example:**
```json
{
  "document_type": "invoice",
  "is_new_type": false,
  "confidence": 0.95,
  "reasoning": "Contains invoice number, line items, total amount"
}
```

### AI Call #2: Field Extraction with Descriptions

**Prompt Summary:**
```
Extract ALL fields from this {document_type} document.

KNOWN FIELDS FOR THIS DOCUMENT TYPE:
  - title (string): The main title or name of the document
  - version (string): Document version number or identifier
  - start_date (date): Start date, effective date, or creation date
  - total_amount (number): The total monetary value of the transaction
  - payment_method (string): How the payment was made

IMPORTANT:
- If you find data matching any known field (by MEANING, not just name), use that EXACT field name
- The descriptions help you understand what each field means
- Extract ALL known fields that exist in the document
- Also extract any additional fields you find

Instructions:
1. Look for all known fields - match by MEANING using descriptions
2. Use the exact field names from the known fields list
3. Extract any additional fields you find
4. Group fields into logical sections

Return JSON with sections containing field objects.
```

**Benefits:**
- **Semantic matching** - AI understands field meaning via descriptions
- Reduces ambiguity (e.g., "date" vs "start_date" vs "end_date")
- Prevents false matches (e.g., "total_amount" vs "total_items")
- Simple merged list (canonical + custom combined)
- Template fetched fresh from DB (after type confirmed)
- Separation into canonical/custom happens AFTER extraction

**Output Example:**
```json
{
  "sections": {
    "core_fields": {
      "invoice_number": {"value": "INV-001", "data_type": "string"},
      "total_amount": {"value": 5000, "data_type": "number"}
    },
    "custom_fields": {
      "payment_method": {"value": "Credit Card", "data_type": "string"}
    }
  }
}
```

### AI Call #3: Synonym Discovery

**Prompt Summary:**
```
You are a document field naming expert.
Given canonical field name and document type,
suggest synonyms specific to this document type.

Canonical field: {field_name}
Document type: {document_type}

Return JSON: {canonical_key, document_type, synonyms[], reasoning}
```

**Output Example:**
```json
{
  "canonical_key": "payment_terms",
  "document_type": "invoice",
  "synonyms": [
    "payment_conditions", "terms_of_payment",
    "pay_terms", "billing_terms", "net_terms"
  ],
  "reasoning": "Common invoice payment terminology"
}
```

---

## Complete Flow Diagrams

### Database Operations by Step

| Step | Tables Read | Tables Written |
|------|-------------|----------------|
| 1. File Discovery | - | - |
| 2. Fetch Types | `document_template` | - |
| 3. Classify (AI) | - | - |
| 4. Get/Create Template | `document_template` | `document_template` (if new) |
| 5. Extract Known Fields | - | - |
| 6. Extract Fields (AI) | - | - |
| 7. Flatten Fields | - | - |
| 8. Map Fields | `field_synonym`, `canonical_field` | - |
| 9. Store Document | `registry_version` | `document` |
| 10. Enrich Template | `document_template` | `document_template` |
| 11. Track Frequency | `custom_field_frequency` | `custom_field_frequency`, `promotion_status` |
| 12. Field Promotion | `promotion_status`, `custom_field_frequency` | `canonical_field`, `field_synonym`, `document_template`, `registry_version`, `promotion_status` |

### Data Flow Summary

```
INPUT FILES
    │
    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PER DOCUMENT PROCESSING                                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐                                                        │
│  │  Read File      │                                                        │
│  │  Content (once) │                                                        │
│  └────────┬────────┘                                                        │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────────────┐  │
│  │ 🤖 AI #1        │───▶│ Get/Create      │───▶│ 🤖 AI #2                │  │
│  │ Classify        │    │ Template        │    │ Extract All Fields      │  │
│  │ (uses content)  │    │                 │    │ (reuses same content)   │  │
│  └─────────────────┘    └─────────────────┘    └───────────┬─────────────┘  │
│                                                            │                │
│                                                            ▼                │
│                                               ┌─────────────────────────┐   │
│                                               │  Map Fields             │   │
│                                               │  Canonical vs Custom    │   │
│                                               └───────────┬─────────────┘   │
│                                                           │                 │
│                                                           ▼                 │
│                          ┌──────────────────────────────────────────────┐   │
│                          │  STORE & ENRICH                              │   │
│                          ├──────────────────────────────────────────────┤   │
│                          │  • INSERT document                           │   │
│                          │  • UPDATE template schema                    │   │
│                          │  • INSERT/UPDATE field frequency             │   │
│                          │  • UPSERT promotion_status (pending=TRUE)    │   │
│                          └──────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  FIELD PROMOTION (runs only if promotion_status.has_pending_changes=TRUE)   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐    ┌─────────────────────────────────────────────┐    │
│  │ Check pending   │───▶│  FOR EACH CANDIDATE, FOR EACH DOC_TYPE      │    │
│  │ Get Candidates  │    ├─────────────────────────────────────────────┤    │
│  │ (freq >= 5,     │    │  • INSERT canonical_field                   │    │
│  │  types >= 2)    │    │  • INSERT field_synonym                     │    │
│  └─────────────────┘    │  • 🤖 AI #3: Discover synonyms              │    │
│                         │  • INSERT AI synonyms                       │    │
│                         │  • UPDATE template (move field)             │    │
│                         │  • INSERT registry_version                  │    │
│                         │  • CLEAR promotion_status (pending=FALSE)   │    │
│                         └─────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Key Files Reference

| File | Purpose |
|------|---------|
| `run_training.py` | Entry point script |
| `services/trainer.py` | Main orchestration logic |
| `services/chatgpt_client.py` | AI integration (3 AI calls) |
| `services/field_promotion_service.py` | Promotion logic |
| `repositories/document_repository.py` | Document CRUD |
| `repositories/document_template_repository.py` | Template CRUD + enrichment |
| `repositories/field_synonym_repository.py` | Field mapping (type-specific) |
| `repositories/canonical_field_repository.py` | Canonical field CRUD |
| `repositories/custom_field_frequency_repository.py` | Frequency tracking |
| `repositories/registry_version_repository.py` | Version management |
| `repositories/promotion_status_repository.py` | Pending changes flag management |

---

## Key Design Decisions

### Type-Specific vs Global

| Entity | Scope | Rationale |
|--------|-------|-----------|
| `canonical_field` | Per document type | Same field may have different meanings in different doc types |
| `field_synonym` | Per document type | Synonyms are context-dependent |
| `registry_version` | Per document type | Changes to one type shouldn't affect others |

### No Global Fallback

When looking up synonyms or canonical fields:
- ✅ Only type-specific records are considered
- ❌ Global (`*`) records are NOT used as fallback

This ensures:
- Clear separation between document types
- No accidental cross-type field mapping
- Predictable behavior

### Decoupled Promotion Service

The promotion service is designed to run independently:
- **Trainer** marks pending changes in `promotion_status` table
- **Promotion Service** checks for pending changes before running
- Can run as a separate microservice or scheduled job
- No direct communication needed between services

---

## Base Template Schema

The `base_document` template defines the core fields that all document types inherit. Templates store only field structure (name, data_type), not actual data values.

### Schema Structure

```json
{
  "sections": {
    "core_fields": {
      "title": {"name": "title", "data_type": "string"},
      "version": {"name": "version", "data_type": "string"},
      "authors": {"name": "authors", "data_type": "array"},
      "status": {"name": "status", "data_type": "string"},
      "description": {"name": "description", "data_type": "text"},
      "start_date": {"name": "start_date", "data_type": "date"},
      "end_date": {"name": "end_date", "data_type": "date"}
    },
    "custom_fields": {}
  },
  "mandatory_fields": ["title"]
}
```

### Supported Data Types

| Type | Description | Example Values |
|------|-------------|----------------|
| `string` | Short text | "Invoice #123", "John Doe" |
| `text` | Long text content | Descriptions, notes |
| `number` | Integers and decimals | 100, 99.99 |
| `boolean` | True/false values | true, false |
| `date` | Date (ISO format) | "2024-01-15" |
| `datetime` | Timestamp (ISO format) | "2024-01-15T10:30:00Z" |
| `array` | JSON arrays | ["item1", "item2"] |
| `object` | Nested structure | See nested fields below |

### Field Structure

Each field in the template contains:
- **`name`**: The field identifier
- **`data_type`**: One of the supported types above
- **`nested_fields`**: (Optional) For `object` type, contains nested field definitions

### Nested Fields Example

For fields with nested structure (e.g., `step_1` with `actor` and `action`):

```json
{
  "step_1": {
    "name": "step_1",
    "data_type": "object",
    "nested_fields": {
      "actor": {"name": "actor", "data_type": "string"},
      "action": {"name": "action", "data_type": "string"}
    }
  }
}
```

### Canonical Data Completeness

The `canonical_data` column in the `document` table always includes **all core fields** from the template, even if not extracted from the document. Missing fields are stored with `null` values.

**Note:** Actual data values are stored in the `document` table columns (`extracted_data`, `canonical_data`, `custom_fields`), not in the template schema.

---

## New Tables (Added for Service Decoupling)

### `promotion_status`

Enables the field promotion service to run independently from the trainer.

```sql
CREATE TABLE promotion_status (
    document_type TEXT PRIMARY KEY,
    has_pending_changes BOOLEAN DEFAULT FALSE,
    last_document_processed_at TIMESTAMPTZ,
    last_promotion_run_at TIMESTAMPTZ,
    pending_field_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);
```

| Column | Purpose |
|--------|---------|
| `document_type` | Document type this status applies to |
| `has_pending_changes` | `TRUE` when trainer has processed new custom fields |
| `last_document_processed_at` | When the last document was processed |
| `last_promotion_run_at` | When promotion service last ran |
| `pending_field_count` | Count of custom field updates since last promotion |

**Flow:**
```
TRAINER                              PROMOTION SERVICE
───────                              ─────────────────
Process document                     
    │                                Check has_pending_changes
    ▼                                    │
Track custom fields                  NO ─┴─ YES
    │                                   │     │
    ▼                                   │     ▼
SET has_pending_changes = TRUE          │  Run promotion
SET pending_field_count++               │     │
                                        │     ▼
                                        │  SET has_pending_changes = FALSE
                                        │  SET pending_field_count = 0
                                        ▼
                                     EXIT
```
