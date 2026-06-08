-- =============================================================================
-- GOLD: business-ready tables that join the structured and document-derived
-- data. These are the tables you'd point a dashboard or AI/BI Genie space at.
-- =============================================================================

-- Unified diagnostics knowledge base: the official catalogue enriched with what
-- technicians actually saw and did in the field (pulled from the PDFs).
CREATE OR REFRESH MATERIALIZED VIEW gold_diagnostics_knowledge
COMMENT 'Error catalogue enriched with field-observed causes and resolutions from service reports.'
AS SELECT
  ec.error_code,
  ec.description,
  ec.severity,
  ec.category,
  ec.recommended_action,
  dd.charger_model,
  dd.symptom            AS observed_symptom,
  dd.root_cause         AS observed_root_cause,
  dd.resolution         AS field_resolution,
  dd._source_file       AS source_report
FROM silver_error_codes ec
LEFT JOIN silver_document_diagnostics dd
  ON ec.error_code = dd.error_code;

-- Fault summary metrics per error code.
CREATE OR REFRESH MATERIALIZED VIEW gold_fault_summary
COMMENT 'Volume and resolution metrics per error code.'
AS SELECT
  ec.error_code,
  ec.category,
  ec.severity,
  count(fe.event_id)                                          AS event_count,
  round(avg(fe.resolution_hours), 1)                          AS avg_resolution_hours,
  sum(CASE WHEN fe.status = 'open' THEN 1 ELSE 0 END)         AS open_count
FROM silver_fault_events fe
JOIN silver_error_codes ec ON fe.error_code = ec.error_code
GROUP BY ec.error_code, ec.category, ec.severity;

-- Device health rollup.
CREATE OR REFRESH MATERIALIZED VIEW gold_device_health
COMMENT 'Per-device fault counts and critical-fault counts.'
AS SELECT
  d.device_id,
  d.model,
  d.site,
  count(fe.event_id)                                                          AS total_faults,
  sum(CASE WHEN ec.severity = 'Critical' THEN 1 ELSE 0 END)                   AS critical_faults,
  max(fe.reported_at)                                                         AS last_fault_date
FROM silver_devices d
LEFT JOIN silver_fault_events fe ON d.device_id = fe.device_id
LEFT JOIN silver_error_codes  ec ON fe.error_code = ec.error_code
GROUP BY d.device_id, d.model, d.site;
