"""Run the Databricks notebooks locally with PySpark on the fake data (parquet instead of Delta).

Checks that every notebook runs from start to end before spending Databricks Free Edition quota.

    python -m venv .venv-test && source .venv-test/bin/activate
    pip install pyspark==3.5.3 pandas pyarrow scikit-learn statsmodels matplotlib   # needs Java 17
    python tests/make_fake_data.py /tmp/fake/raw
    curl -sSL -o /tmp/fake/raw/reference/german_states.geo.json \
        https://raw.githubusercontent.com/isellsoap/deutschlandGeoJSON/main/2_bundeslaender/3_mittel.geo.json
    cp reference/bw_school_holidays.csv /tmp/fake/raw/reference/
    MPLBACKEND=Agg python tests/run_local.py . /tmp/fake/raw 02_setup_reference_data 03_load 04_clean \
        05_sql_analysis 06_route 07_holidays 08_rockets_feathers 09_cheapest_hour_model 10_export_dashboard
"""
import os, re, sys, types
from pyspark.sql import SparkSession, DataFrame
REPO = sys.argv[1]; FAKE = sys.argv[2]; notebooks = sys.argv[3:]
spark = (SparkSession.builder.master("local[4]").config("spark.sql.shuffle.partitions", "8")
         .config("spark.sql.warehouse.dir", "/tmp/fake/warehouse").config("spark.driver.memory", "6g")
         .enableHiveSupport().getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

class FS:
    def ls(self, path):
        path = path.replace("dbfs:", "")
        out = []
        for n in sorted(os.listdir(path)):
            p = os.path.join(path, n)
            out.append(types.SimpleNamespace(path=p + ("/" if os.path.isdir(p) else ""), name=n,
                       size=os.path.getsize(p), isDir=lambda p=p: os.path.isdir(p)))
        return out
dbutils = types.SimpleNamespace(fs=FS())
def display(x):
    if isinstance(x, DataFrame): x.show(15, truncate=60)
    else: print(x)

ns = dict(spark=spark, dbutils=dbutils, display=display, __name__="__main__")
def run(name):
    src = open(os.path.join(REPO, "notebooks", name + ".py")).read()
    cells = src.split("# COMMAND ----------")
    for i, cell in enumerate(cells):
        lines = cell.strip().splitlines()
        if not lines: continue
        if lines[0].startswith("# Databricks notebook source"): lines = lines[1:]
        if not lines: continue
        if lines[0].startswith("# MAGIC %md") : continue
        if lines[0].startswith("# MAGIC %pip"): continue
        if lines[0].startswith("# MAGIC %run"):
            run(lines[0].split("./")[1].strip()); continue
        if lines[0].startswith("# MAGIC %sql"):
            q = "\n".join(l.replace("# MAGIC", "", 1) for l in lines[1:])
            print(f"--- [{name} cell {i}] SQL"); spark.sql(q).show(20, truncate=40); continue
        code = "\n".join(lines)
        # local substitutions: Delta -> parquet, Volumes -> local folder
        code = code.replace('.format("delta")', "")
        code = code.replace('spark.sql("CREATE VOLUME IF NOT EXISTS workspace.tank_timing.raw")', "")
        code = code.replace('spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.tank_timing")', 'spark.sql("CREATE DATABASE IF NOT EXISTS tank_timing")')
        code = code.replace('spark.sql(f"USE {CATALOG}.{SCHEMA}")', 'spark.sql("USE tank_timing")')
        code = re.sub(r'spark\.sql\("DESCRIBE DETAIL prices_raw"\)\.collect\(\)\[0\]\["(\w+)"\]', '1', code)
        print(f"--- [{name} cell {i}]")
        exec(compile(code, f"{name}:cell{i}", "exec"), ns)
        if name == "00_config":
            ns["RAW_PATH"] = FAKE; ns["EXPORT_PATH"] = FAKE + "/exports"
os.chdir(os.path.join(REPO, "notebooks"))
for nb in notebooks:
    print(f"\n===================== {nb}")
    run(nb)
