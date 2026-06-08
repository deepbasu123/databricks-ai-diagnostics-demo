-- =============================================================================
-- BRONZE: raw ingestion, no business logic.
--   * Structured CSVs ingested with Auto Loader (read_files).
--   * Unstructured PDFs ingested as raw bytes, then parsed with ai_parse_document.
-- =============================================================================

-- ---- Structured sources --------------------------------------------------

-- Note: Auto Loader (STREAM read_files) reads a *directory*, so we point each
-- table at the structured/ folder and pick its file with pathGlobFilter.

CREATE OR REFRESH STREAMING TABLE bronze_error_codes
COMMENT 'Raw error-code catalogue (CSV).'
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('${source_volume}/structured/',
                       format => 'csv', header => true, inferColumnTypes => true,
                       pathGlobFilter => 'error_codes.csv');

CREATE OR REFRESH STREAMING TABLE bronze_devices
COMMENT 'Raw charger inventory (CSV).'
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('${source_volume}/structured/',
                       format => 'csv', header => true, inferColumnTypes => true,
                       pathGlobFilter => 'devices.csv');

CREATE OR REFRESH STREAMING TABLE bronze_fault_events
COMMENT 'Raw fault events / tickets (CSV).'
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('${source_volume}/structured/',
                       format => 'csv', header => true, inferColumnTypes => true,
                       pathGlobFilter => 'fault_events.csv');

-- ---- Unstructured source -------------------------------------------------

-- Land the PDFs as raw bytes.
CREATE OR REFRESH STREAMING TABLE bronze_documents_raw
COMMENT 'Field-service-report PDFs ingested as raw binary.'
AS SELECT path, content, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('${source_volume}/unstructured/', format => 'binaryFile');

-- Parse each PDF into structured layout elements with the built-in document model.
CREATE OR REFRESH MATERIALIZED VIEW bronze_documents_parsed
COMMENT 'Parsed document layout produced by ai_parse_document().'
AS SELECT
  _source_file,
  ai_parse_document(content) AS parsed
FROM bronze_documents_raw;
