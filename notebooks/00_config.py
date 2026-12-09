# Databricks notebook source
# MAGIC %md
# MAGIC # Config: names and settings used by every notebook
# MAGIC Other notebooks load this with `%run ./00_config`.

# COMMAND ----------

# Where everything lives in Unity Catalog
CATALOG = "workspace"          # default catalog in Databricks Free Edition
SCHEMA = "tank_timing"
VOLUME = "raw"
RAW_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"           # uploaded raw files
EXPORT_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}/exports"  # CSVs for Tableau

# Project choices
START_DATE = "2023-01-01"
END_DATE = "2025-12-31"
FUELS = ["e10", "diesel"]

# Valid price range in EUR per litre (anything outside is a typo or a test value)
MIN_PRICE = 1.00
MAX_PRICE = 3.00

# A price is only trusted for this many hours without a new report (longer = station probably closed)
MAX_VALID_HOURS = 72

# Places (latitude, longitude)
AALEN = (48.8378, 10.0933)
ULM = (48.3984, 9.9916)
AALEN_RADIUS_KM = 15            # "Aalen area" = stations within 15 km of Aalen centre

# Aalen -> Ulm route via the B19 and A7 (main towns on the way, in order)
ROUTE_WAYPOINTS = [
    ("Aalen", 48.8378, 10.0933),
    ("Oberkochen", 48.7843, 10.1050),
    ("Koenigsbronn", 48.7428, 10.1130),
    ("Heidenheim", 48.6767, 10.1517),
    ("Herbrechtingen", 48.6203, 10.1747),
    ("Langenau", 48.4967, 10.1197),
    ("Ulm", 48.3984, 9.9916),
]
ROUTE_BUFFER_KM = 3             # stations at most 3 km away from the route

# Commuter for the euro numbers: Aalen -> Ulm and back on 220 working days
COMMUTE_KM_PER_YEAR = 2 * 70 * 220     # about 30,800 km
LITRES_PER_100KM = 6.0                 # typical compact car
LITRES_PER_YEAR = COMMUTE_KM_PER_YEAR * LITRES_PER_100KM / 100   # about 1,850 litres

# Spark: show local German time everywhere (hour of day, weekday)
spark.conf.set("spark.sql.session.timeZone", "Europe/Berlin")
spark.sql(f"USE {CATALOG}.{SCHEMA}")
