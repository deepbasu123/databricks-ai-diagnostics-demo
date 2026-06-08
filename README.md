# AI Diagnostics Lakehouse (Databricks demo)

A small, end-to-end example of building a medallion lakehouse over **both structured and unstructured data** on Databricks. It ingests CSV data and PDF field-service reports, parses the PDFs with `ai_parse_document`, pulls structured fault details out of them with an LLM, and runs the whole thing through a Lakeflow Declarative Pipeline (bronze -> silver -> gold).

The theme is EV-charging-station diagnostics, but nothing here is specific to that domain. Swap the data and prompts and it works for service reports, maintenance logs, claims, contracts, or any mix of tables and documents.

Everything is synthetic and generated in this repo, so it's safe to run anywhere.

## What it shows

- **Ingesting unstructured documents** as raw bytes and parsing them with the built-in `ai_parse_document` function.
- **Turning documents into structured rows** with `ai_query` and a strict JSON schema (no fragile regex).
- **A clean medallion** built with Lakeflow Declarative Pipelines (formerly Delta Live Tables): streaming tables, materialized views, and data-quality expectations.
- **Joining the two worlds**: the gold layer combines the official error-code catalogue with what technicians actually saw and did in the field.

## Architecture

```
  data/structured/*.csv ─┐
                         ├─►  BRONZE  ─►  SILVER  ─►  GOLD  ─►  dashboards / Genie
  data/unstructured/*.pdf┘   (raw +      (typed +     (joined,
                             parsed)     extracted)   aggregated)
```

| Layer  | Tables | What happens |
|--------|--------|--------------|
| Bronze | `bronze_error_codes`, `bronze_devices`, `bronze_fault_events`, `bronze_documents_raw`, `bronze_documents_parsed` | Raw CSV ingest (Auto Loader) + PDFs as bytes, then `ai_parse_document` |
| Silver | `silver_error_codes`, `silver_devices`, `silver_fault_events`, `silver_document_diagnostics` | Typed + validated (expectations); LLM extraction of fault fields from the parsed PDFs |
| Gold   | `gold_diagnostics_knowledge`, `gold_fault_summary`, `gold_device_health` | Business-ready joins and metrics |

## Prerequisites

- A Unity Catalog enabled workspace. This demo runs on **serverless** compute (the pipeline is serverless).
- The **AI functions** (`ai_parse_document`, `ai_query`) available in your region. They power the document parsing and the LLM field extraction. Check the AI functions region list if you're unsure.
- `CREATE SCHEMA` and `CREATE VOLUME` on a catalog you can use.
- The [Databricks CLI](https://docs.databricks.com/dev-tools/cli/) configured for your workspace.

## Deploy it (3 steps)

```bash
# 1. Clone
git clone https://github.com/deepbasu123/databricks-ai-diagnostics-demo.git
cd databricks-ai-diagnostics-demo

# 2. Deploy into a catalog you have access to (defaults: catalog=main, schema=ai_diagnostics_demo)
databricks bundle deploy -t dev --var="catalog=YOUR_CATALOG"

# 3. Run it (creates the schema + volume, loads the data, runs the pipeline)
databricks bundle run diagnostics_demo -t dev --var="catalog=YOUR_CATALOG"
```

That's it. When the run finishes you'll have the bronze, silver, and gold tables in `YOUR_CATALOG.ai_diagnostics_demo`.

To point a different LLM at the extraction step, override the endpoint:
`--var="model_endpoint=databricks-meta-llama-3-3-70b-instruct"`.

## Try it out

Once it's run, a few things to look at:

```sql
-- The error catalogue enriched with field-observed causes and fixes from the PDFs
SELECT * FROM YOUR_CATALOG.ai_diagnostics_demo.gold_diagnostics_knowledge;

-- Which faults happen most and how long they take to resolve
SELECT * FROM YOUR_CATALOG.ai_diagnostics_demo.gold_fault_summary ORDER BY event_count DESC;

-- The structured fields extracted from each PDF service report
SELECT _source_file, error_code, charger_model, root_cause, resolution
FROM YOUR_CATALOG.ai_diagnostics_demo.silver_document_diagnostics;
```

## Where to take it next

- Point an **AI/BI Genie space** at the gold tables and ask questions like "which faults are most common on the DC-350" or "what's the field fix for E-2008". Add column comments and a couple of example queries to sharpen Genie's answers.
- Add your own PDFs to the `unstructured` volume and re-run, the pipeline picks them up incrementally.
- Swap the extraction schema in `src/pipeline/02_silver.sql` for your own fields.

## Repo layout

```
databricks.yml                     bundle definition + variables
resources/
  diagnostics.pipeline.yml         the Lakeflow Declarative Pipeline
  diagnostics.job.yml              setup + pipeline as one job
src/
  setup/load_sample_data.py        creates schema + volume, loads sample data
  pipeline/01_bronze.sql           raw ingest + ai_parse_document
  pipeline/02_silver.sql           clean + LLM field extraction
  pipeline/03_gold.sql             joins + metrics
data/
  structured/*.csv                 synthetic error codes, devices, fault events
  unstructured/*.pdf               synthetic field service reports
scripts/generate_sample_data.py    regenerates the synthetic data
```

## A couple of notes

- `ai_parse_document` supports PDF, Office docs, and images, with limits of 100 MB and 500 pages per file. It runs on serverless or Databricks Runtime 17.3+.
- LLM extraction is probabilistic. For anything safety-critical, validate the extracted fields before treating them as ground truth. (`ai_parse_document` also returns a per-element confidence score you can use as a quality signal.)
- These AI functions are billed usage under the `AI_FUNCTIONS` SKU (`ai_query` per token, `ai_parse_document` per page), so cost scales with how many documents you process.
