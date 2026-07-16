-- Migration: Add dataset cleaning metadata columns
-- Run this migration to add cleaning status tracking to datasets table

BEGIN;

-- Add cleaning metadata columns to datasets table
ALTER TABLE datasets
ADD COLUMN IF NOT EXISTS is_cleaned BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS clean_type VARCHAR(20) DEFAULT NULL,
ADD COLUMN IF NOT EXISTS parent_file_id VARCHAR(50) DEFAULT NULL,
ADD COLUMN IF NOT EXISTS cleaning_details JSONB DEFAULT NULL,
ADD COLUMN IF NOT EXISTS cleaned_at TIMESTAMP DEFAULT NULL;

-- Add foreign key constraint for parent_file_id (references original dataset)
ALTER TABLE datasets
ADD CONSTRAINT fk_datasets_parent
FOREIGN KEY (parent_file_id) REFERENCES datasets(file_id) ON DELETE SET NULL;

-- Create index for faster queries on cleaned datasets
CREATE INDEX IF NOT EXISTS idx_datasets_is_cleaned ON datasets(is_cleaned);
CREATE INDEX IF NOT EXISTS idx_datasets_clean_type ON datasets(clean_type);
CREATE INDEX IF NOT EXISTS idx_datasets_parent_id ON datasets(parent_file_id);

-- Add comment for documentation
COMMENT ON COLUMN datasets.is_cleaned IS 'TRUE if this dataset has been processed through data cleaning';
COMMENT ON COLUMN datasets.clean_type IS 'Type of cleaning applied: conservative, aggressive, or NULL for raw datasets';
COMMENT ON COLUMN datasets.parent_file_id IS 'Reference to original dataset file_id (for cleaned datasets)';
COMMENT ON COLUMN datasets.cleaning_details IS 'JSON containing cleaning statistics and changes applied';
COMMENT ON COLUMN datasets.cleaned_at IS 'Timestamp when the dataset was cleaned';

COMMIT;