-- =============================================================================
-- SILVER: cleaned, typed, validated. Structured data is conformed; the parsed
-- documents are turned into structured rows with an LLM extraction step.
-- =============================================================================

-- ---- Structured: clean + enforce quality with expectations ----------------

CREATE OR REFRESH MATERIALIZED VIEW silver_error_codes
(
  CONSTRAINT valid_error_code EXPECT (error_code IS NOT NULL) ON VIOLATION DROP ROW
)
COMMENT 'Conformed error-code catalogue.'
AS SELECT
  upper(trim(error_code))      AS error_code,
  description,
  initcap(severity)            AS severity,
  lower(trim(category))        AS category,
  recommended_action
FROM bronze_error_codes;

CREATE OR REFRESH MATERIALIZED VIEW silver_devices
(
  CONSTRAINT valid_device EXPECT (device_id IS NOT NULL) ON VIOLATION DROP ROW
)
COMMENT 'Conformed charger inventory.'
AS SELECT
  upper(trim(device_id))       AS device_id,
  model,
  site,
  CAST(install_date AS DATE)   AS install_date,
  firmware_version
FROM bronze_devices;

CREATE OR REFRESH MATERIALIZED VIEW silver_fault_events
(
  CONSTRAINT valid_event   EXPECT (event_id IS NOT NULL),
  CONSTRAINT known_status  EXPECT (status IN ('resolved','open','in_progress')) ON VIOLATION DROP ROW
)
COMMENT 'Conformed fault events with typed columns.'
AS SELECT
  event_id,
  upper(trim(device_id))                 AS device_id,
  upper(trim(error_code))                AS error_code,
  CAST(reported_at AS DATE)              AS reported_at,
  status,
  CAST(resolution_hours AS DOUBLE)       AS resolution_hours
FROM bronze_fault_events;

-- ---- Unstructured: extract structured fields from the parsed documents -----
-- 1) flatten the parsed layout elements into one text blob per document
-- 2) call the LLM with a strict JSON schema to pull out the fault fields

CREATE OR REFRESH MATERIALIZED VIEW silver_document_diagnostics
COMMENT 'Structured fault details extracted from field-service-report PDFs.'
AS
WITH doc_text AS (
  -- 1) flatten the parsed layout elements into one text blob per document
  SELECT
    _source_file,
    concat_ws('\n', collect_list(element:content::string)) AS full_text
  FROM bronze_documents_parsed
       LATERAL VIEW explode(CAST(parsed:document:elements AS ARRAY<VARIANT>)) t AS element
  GROUP BY _source_file
),
extracted AS (
  -- 2) ask the LLM for a JSON object, then parse it into a typed struct.
  --    from_json with an explicit schema is robust: missing/odd fields become
  --    NULL instead of corrupting neighbouring columns.
  SELECT
    _source_file,
    full_text,
    from_json(
      ai_query(
        '${model_endpoint}',
        concat(
          'You are reading an EV-charger field service report. ',
          'Extract the fault details. Respond with ONLY valid JSON, double quotes, no extra text. ',
          'Use the exact error code as written. Report:\n', full_text
        ),
        responseFormat => '{
          "type": "json_schema",
          "json_schema": {
            "name": "fault_extraction",
            "strict": true,
            "schema": {
              "type": "object",
              "properties": {
                "error_code":    {"type": "string"},
                "charger_model": {"type": "string"},
                "category":      {"type": "string"},
                "symptom":       {"type": "string"},
                "root_cause":    {"type": "string"},
                "resolution":    {"type": "string"}
              },
              "required": ["error_code","charger_model","category","symptom","root_cause","resolution"],
              "additionalProperties": false
            }
          }
        }'
      ),
      'STRUCT<error_code:STRING, charger_model:STRING, category:STRING, symptom:STRING, root_cause:STRING, resolution:STRING>'
    ) AS dx
  FROM doc_text
)
SELECT
  _source_file,
  upper(trim(dx.error_code))  AS error_code,
  dx.charger_model            AS charger_model,
  lower(dx.category)          AS category,
  dx.symptom                  AS symptom,
  dx.root_cause               AS root_cause,
  dx.resolution               AS resolution
FROM extracted;
