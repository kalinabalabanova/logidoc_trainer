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
    inherits_from UUID REFERENCES document_template(template_id),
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
    usage_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 2.4.1 Custom Field Frequency Table (for tracking promotion candidates)
CREATE TABLE custom_field_frequency (
    field_name TEXT PRIMARY KEY,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    document_types TEXT[] NOT NULL DEFAULT '{}',
    first_seen TIMESTAMPTZ DEFAULT now(),
    last_seen TIMESTAMPTZ DEFAULT now(),
    promoted_to TEXT REFERENCES canonical_field(canonical_key)
);

-- 2.4.2 Registry Version Table (per document type)
CREATE TABLE registry_version (
    version_id SERIAL PRIMARY KEY,
    document_type TEXT NOT NULL,
    version_tag TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE (document_type, version_tag)
);

-- Insert initial registry versions for common document types
INSERT INTO registry_version (document_type, version_tag, description)
VALUES 
    ('invoice', 'v1.0', 'Initial registry version for invoices'),
    ('contract', 'v1.0', 'Initial registry version for contracts'),
    ('receipt', 'v1.0', 'Initial registry version for receipts');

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
    ts_processed TIMESTAMPTZ,
    processed BOOLEAN NOT NULL DEFAULT FALSE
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
