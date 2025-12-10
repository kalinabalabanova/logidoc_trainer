-- =====================================================
-- Migration: Add promotion_status table
-- Description: Tracks pending changes for field promotion service
--              Allows decoupled promotion service to know when to run
-- Date: 2024-12-08
-- =====================================================

-- =====================================================
-- 1. Create promotion_status table
-- =====================================================

CREATE TABLE IF NOT EXISTS promotion_status (
    document_type TEXT PRIMARY KEY,
    has_pending_changes BOOLEAN DEFAULT FALSE,
    last_document_processed_at TIMESTAMPTZ,
    last_promotion_run_at TIMESTAMPTZ,
    pending_field_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Add comment for documentation
COMMENT ON TABLE promotion_status IS 'Tracks pending changes for field promotion service';
COMMENT ON COLUMN promotion_status.has_pending_changes IS 'TRUE when new custom fields have been tracked since last promotion';
COMMENT ON COLUMN promotion_status.pending_field_count IS 'Count of custom field frequency updates since last promotion';

-- =====================================================
-- 2. Create index for efficient querying
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_promotion_status_pending 
ON promotion_status (has_pending_changes) 
WHERE has_pending_changes = TRUE;

-- =====================================================
-- 3. Verification
-- =====================================================

SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns 
WHERE table_name = 'promotion_status'
ORDER BY ordinal_position;
