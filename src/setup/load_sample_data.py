# Databricks notebook source
# MAGIC %md
# MAGIC # Setup: create schema + volume and load the sample data
# MAGIC
# MAGIC This notebook is step 1 of the demo job. It:
# MAGIC 1. Creates the target schema (in your catalog) if it doesn't exist.
# MAGIC 2. Creates a managed Volume called `raw` for the sample files.
# MAGIC 3. Copies the bundled sample data (CSVs + service-report PDFs) into that Volume.
# MAGIC
# MAGIC The bronze -> silver -> gold pipeline (step 2) reads everything from the Volume.

# COMMAND ----------

dbutils.widgets.text("catalog", "main")
dbutils.widgets.text("schema", "ai_diagnostics_demo")
dbutils.widgets.text("bundle_root", "")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
bundle_root = dbutils.widgets.get("bundle_root")

print(f"catalog={catalog}  schema={schema}")
print(f"bundle_root={bundle_root}")

# COMMAND ----------

spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.`{schema}`")
spark.sql(f"CREATE VOLUME IF NOT EXISTS `{catalog}`.`{schema}`.`raw`")

volume_root = f"/Volumes/{catalog}/{schema}/raw"
print("Volume ready:", volume_root)

# COMMAND ----------

import os, shutil

# Source data lives inside the deployed bundle (workspace files).
src_root = f"/Workspace{bundle_root}/data" if not bundle_root.startswith("/Workspace") else f"{bundle_root}/data"

def copy_tree(rel):
    src = os.path.join(src_root, rel)
    dst = os.path.join(volume_root, rel)
    os.makedirs(dst, exist_ok=True)
    n = 0
    for fname in sorted(os.listdir(src)):
        s, d = os.path.join(src, fname), os.path.join(dst, fname)
        if os.path.isfile(s):
            shutil.copyfile(s, d)
            n += 1
    print(f"copied {n} files -> {dst}")

copy_tree("structured")
copy_tree("unstructured")

# COMMAND ----------

print("Structured files in volume:")
display(dbutils.fs.ls(f"{volume_root}/structured"))
print("Unstructured files in volume:")
display(dbutils.fs.ls(f"{volume_root}/unstructured"))
