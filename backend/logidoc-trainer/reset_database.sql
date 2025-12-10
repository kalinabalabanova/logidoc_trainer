-- =====================================================
-- Reset Database Script
-- Clears all data and recreates with base values only
-- =====================================================

-- =====================================================
-- 1️⃣ Clear all data (TRUNCATE is faster and doesn't block on connections)
-- =====================================================
TRUNCATE TABLE field_synonym, custom_field_frequency, promotion_status, 
               registry_version, canonical_field, document, 
               app_document_template, document_template, app CASCADE;

-- =====================================================
-- 1b️⃣ Drop and recreate tables (only if schema changes needed)
-- =====================================================
-- Uncomment below if you need to recreate table structure:
-- DROP TABLE IF EXISTS field_synonym CASCADE;
-- DROP TABLE IF EXISTS custom_field_frequency CASCADE;
-- DROP TABLE IF EXISTS promotion_status CASCADE;
-- DROP TABLE IF EXISTS registry_version CASCADE;
-- DROP TABLE IF EXISTS canonical_field CASCADE;
-- DROP TABLE IF EXISTS document CASCADE;
-- DROP TABLE IF EXISTS app_document_template CASCADE;
-- DROP TABLE IF EXISTS document_template CASCADE;
-- DROP TABLE IF EXISTS app CASCADE;

-- =====================================================
-- 2️⃣ Create Tables (IF NOT EXISTS - skip if already created)
-- =====================================================

-- 2.1 App Table
CREATE TABLE IF NOT EXISTS app (
    app_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_name VARCHAR(255) NOT NULL UNIQUE,
    api_key VARCHAR(128) NOT NULL UNIQUE,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT
);

-- 2.2 Document Template Table
CREATE TABLE IF NOT EXISTS document_template (
    template_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_type TEXT NOT NULL,
    draft BOOLEAN NOT NULL DEFAULT FALSE,
    tags TEXT[] NOT NULL DEFAULT '{}',
    document_schema JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- 2.3 App-Document Template Link Table
CREATE TABLE IF NOT EXISTS app_document_template (
    app_id UUID NOT NULL REFERENCES app(app_id),
    template_id UUID NOT NULL REFERENCES document_template(template_id),
    PRIMARY KEY (app_id, template_id)
);

-- 2.4 Canonical Field Table (per document type)
CREATE TABLE IF NOT EXISTS canonical_field (
    canonical_key TEXT NOT NULL,
    document_type TEXT NOT NULL,
    description TEXT,
    section TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    PRIMARY KEY (canonical_key, document_type)
);

-- 2.5 Field Synonym Table (per document type)
CREATE TABLE IF NOT EXISTS field_synonym (
    synonym TEXT NOT NULL,
    document_type TEXT NOT NULL,
    canonical_key TEXT NOT NULL,
    PRIMARY KEY (synonym, document_type),
    FOREIGN KEY (canonical_key, document_type) REFERENCES canonical_field(canonical_key, document_type)
);

-- 2.6 Document Table
CREATE TABLE IF NOT EXISTS document (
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

-- 2.7 Custom Field Frequency Table (tracks field usage per document type for promotion)
CREATE TABLE IF NOT EXISTS custom_field_frequency (
    field_name TEXT NOT NULL,
    document_type TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    first_seen TIMESTAMPTZ DEFAULT now(),
    last_seen TIMESTAMPTZ DEFAULT now(),
    promoted_to TEXT,  -- canonical_key when promoted (no FK due to composite PK on canonical_field)
    PRIMARY KEY (field_name, document_type)
);

-- 2.8 Promotion Status Table (tracks pending changes per document type)
CREATE TABLE IF NOT EXISTS promotion_status (
    document_type TEXT PRIMARY KEY,
    has_pending_changes BOOLEAN NOT NULL DEFAULT FALSE,
    last_document_processed_at TIMESTAMPTZ,
    last_promotion_run_at TIMESTAMPTZ,
    pending_field_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- 2.9 Registry Version Table (tracks schema versions per document type)
CREATE TABLE IF NOT EXISTS registry_version (
    version_id SERIAL PRIMARY KEY,
    document_type TEXT NOT NULL,
    version_tag TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- =====================================================
-- 3️⃣ Insert Base Data
-- =====================================================

-- 3.1 Apps
INSERT INTO app (app_id, app_name, api_key, is_enabled, description)
VALUES
  (gen_random_uuid(), 'InvoiceProcessor', 'APIKEY_123456', TRUE, 'Processes invoices'),
  (gen_random_uuid(), 'ContractAnalyzer', 'APIKEY_ABCDEF', TRUE, 'Analyzes contracts and legal documents');

-- 3.2 Base Template (generic document fields with descriptions)
INSERT INTO document_template (template_id, document_type, draft, tags, document_schema)
VALUES
  (gen_random_uuid(), 'base_document', FALSE, '{"document","generic"}',
  '{
    "sections": {
      "core_fields": {
        "title": {
          "name": "title", 
          "data_type": "string",
          "description": "The main title or name of the document"
        },
        "version": {
          "name": "version", 
          "data_type": "string",
          "description": "Document version number or identifier (e.g., 1.0, v2.3, Draft)"
        },
        "authors": {
          "name": "authors", 
          "data_type": "array",
          "description": "List of document authors or creators"
        },
        "status": {
          "name": "status", 
          "data_type": "string",
          "description": "Current status of the document (e.g., Draft, Final, Approved, Rejected)"
        },
        "description": {
          "name": "description", 
          "data_type": "text",
          "description": "Brief description or summary of the document content"
        },
        "date": {
          "name": "date", 
          "data_type": "date",
          "description": "The primary date of the document (creation, issue, or effective date)"
        },
        "start_date": {
          "name": "start_date", 
          "data_type": "date",
          "description": "Start date, effective date, or creation date of the document"
        },
        "end_date": {
          "name": "end_date", 
          "data_type": "date",
          "description": "End date, expiration date, or completion date of the document"
        }
      },
      "custom_fields": {}
    },
    "mandatory_fields": ["title"]
  }'::jsonb
);

-- 3.3 App-Template Link
INSERT INTO app_document_template (app_id, template_id)
SELECT a.app_id, t.template_id
FROM app a, document_template t
WHERE a.app_name = 'InvoiceProcessor' AND t.document_type = 'base_document';

-- 3.4 Canonical Fields (global - document_type = '*' means all types)
INSERT INTO canonical_field (canonical_key, document_type, description, section)
VALUES
  ('title', '*', 'Document title', 'core'),
  ('version', '*', 'Document version', 'core'),
  ('authors', '*', 'Document authors', 'core'),
  ('status', '*', 'Document status', 'core'),
  ('description', '*', 'Document description', 'core'),
  ('date', '*', 'Primary document date', 'core'),
  ('start_date', '*', 'Start date', 'core'),
  ('end_date', '*', 'End date', 'core');

-- 3.5 Field Synonyms (global - document_type = '*' means all types)
INSERT INTO field_synonym (synonym, document_type, canonical_key)
VALUES
  ('document_title', '*', 'title'),
  ('name', '*', 'title'),
  ('doc_version', '*', 'version'),
  ('revision', '*', 'version'),
  ('author', '*', 'authors'),
  ('created_by', '*', 'authors'),
  ('owner', '*', 'authors'),
  ('state', '*', 'status'),
  ('approval_status', '*', 'status'),
  ('summary', '*', 'description'),
  ('overview', '*', 'description'),
  ('document_date', '*', 'date'),
  ('issue_date', '*', 'date'),
  ('creation_date', '*', 'date'),
  ('effective_date', '*', 'start_date'),
  ('begin_date', '*', 'start_date'),
  ('expiry_date', '*', 'end_date'),
  ('expiration_date', '*', 'end_date'),
  ('completion_date', '*', 'end_date');

-- =====================================================
-- 4️⃣ Grant Permissions
-- =====================================================
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO app;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO app;

-- =====================================================
-- 5️⃣ Summary
-- =====================================================
SELECT 'app' as table_name, COUNT(*) as records FROM app
UNION ALL SELECT 'document_template', COUNT(*) FROM document_template
UNION ALL SELECT 'app_document_template', COUNT(*) FROM app_document_template
UNION ALL SELECT 'canonical_field', COUNT(*) FROM canonical_field
UNION ALL SELECT 'field_synonym', COUNT(*) FROM field_synonym
UNION ALL SELECT 'document', COUNT(*) FROM document
UNION ALL SELECT 'custom_field_frequency', COUNT(*) FROM custom_field_frequency
UNION ALL SELECT 'promotion_status', COUNT(*) FROM promotion_status
UNION ALL SELECT 'registry_version', COUNT(*) FROM registry_version
ORDER BY table_name;
