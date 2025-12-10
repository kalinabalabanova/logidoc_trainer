-- =====================================================
-- Migration: Add document_type columns
-- Description: Makes canonical_field, field_synonym, and registry_version 
--              type-specific instead of global
-- Date: 2024-12-08
-- =====================================================

-- =====================================================
-- 1. Update registry_version table
-- =====================================================

-- Add document_type column
ALTER TABLE registry_version 
ADD COLUMN IF NOT EXISTS document_type TEXT;

-- Update existing records to have a default document type
-- (You may want to adjust this based on your existing data)
UPDATE registry_version 
SET document_type = 'base_document' 
WHERE document_type IS NULL;

-- Make document_type NOT NULL
ALTER TABLE registry_version 
ALTER COLUMN document_type SET NOT NULL;

-- Drop the old unique constraint on version_tag (if exists)
ALTER TABLE registry_version 
DROP CONSTRAINT IF EXISTS registry_version_version_tag_key;

-- Add new unique constraint on (document_type, version_tag)
ALTER TABLE registry_version 
ADD CONSTRAINT registry_version_document_type_version_tag_key 
UNIQUE (document_type, version_tag);

-- =====================================================
-- 2. Update field_synonym table (add document_type)
-- =====================================================

-- Add document_type column
ALTER TABLE field_synonym 
ADD COLUMN IF NOT EXISTS document_type TEXT;

-- Update existing records to be global ('*')
UPDATE field_synonym 
SET document_type = '*' 
WHERE document_type IS NULL;

-- Make document_type NOT NULL
ALTER TABLE field_synonym 
ALTER COLUMN document_type SET NOT NULL;

-- Drop the old primary key (synonym only)
ALTER TABLE field_synonym 
DROP CONSTRAINT IF EXISTS field_synonym_pkey;

-- Add new primary key on (synonym, document_type)
ALTER TABLE field_synonym 
ADD PRIMARY KEY (synonym, document_type);

-- =====================================================
-- 3. Update canonical_field table (add document_type)
-- =====================================================

-- Check if document_type column already exists
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'canonical_field' AND column_name = 'document_type'
    ) THEN
        -- Add document_type column
        ALTER TABLE canonical_field ADD COLUMN document_type TEXT;
        
        -- Update existing records to be global ('*')
        UPDATE canonical_field SET document_type = '*' WHERE document_type IS NULL;
        
        -- Make document_type NOT NULL
        ALTER TABLE canonical_field ALTER COLUMN document_type SET NOT NULL;
        
        -- Drop the old primary key (canonical_key only)
        ALTER TABLE canonical_field DROP CONSTRAINT IF EXISTS canonical_field_pkey;
        
        -- Add new primary key on (canonical_key, document_type)
        ALTER TABLE canonical_field ADD PRIMARY KEY (canonical_key, document_type);
    END IF;
END $$;

-- =====================================================
-- 4. Update foreign key references
-- =====================================================

-- Update field_synonym foreign key to canonical_field
-- First drop the old constraint
ALTER TABLE field_synonym 
DROP CONSTRAINT IF EXISTS field_synonym_canonical_key_fkey;

-- Note: Since canonical_field now has composite key, 
-- we need to ensure referential integrity differently
-- For now, we rely on application-level validation

-- =====================================================
-- 5. Insert initial registry versions for common types
-- =====================================================

-- Insert initial versions for common document types (if not exist)
INSERT INTO registry_version (document_type, version_tag, description)
VALUES 
    ('invoice', 'v1.0', 'Initial registry version for invoices'),
    ('contract', 'v1.0', 'Initial registry version for contracts'),
    ('receipt', 'v1.0', 'Initial registry version for receipts'),
    ('resume', 'v1.0', 'Initial registry version for resumes'),
    ('base_document', 'v1.0', 'Initial registry version for base documents')
ON CONFLICT (document_type, version_tag) DO NOTHING;

-- =====================================================
-- 6. Verification queries
-- =====================================================

-- Verify registry_version structure
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'registry_version'
ORDER BY ordinal_position;

-- Verify field_synonym structure
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'field_synonym'
ORDER BY ordinal_position;

-- Verify canonical_field structure
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'canonical_field'
ORDER BY ordinal_position;

-- Show current registry versions
SELECT * FROM registry_version ORDER BY document_type, version_id;
