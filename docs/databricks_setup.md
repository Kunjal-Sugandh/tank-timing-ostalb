# Databricks Free Edition: setup, once

1. **Sign up** at [databricks.com/learn/free-edition](https://www.databricks.com/learn/free-edition)
   (free, personal and non-commercial use only). Note your workspace URL, e.g. `https://dbc-xxxx.cloud.databricks.com`.
   Tip: verifying with LinkedIn raises some of the daily usage limits.
2. **Install the Databricks CLI on the Mac** and log in (a browser window opens):
   ```bash
   brew tap databricks/tap && brew install databricks
   databricks auth login --host https://dbc-xxxx.cloud.databricks.com
   databricks current-user me          # check: prints your user
   ```
3. **Create the schema and Volume**: open `notebooks/02_setup_reference_data` in Databricks and run the first cell only.
   It creates `workspace.tank_timing` (schema) and `workspace.tank_timing.raw` (Volume = a folder for raw files).
4. **Get the notebooks into Databricks**, either:
   - **Git folder** (after pushing to GitHub): *Workspace → Create → Git folder* → paste the repo URL. Best option,
     because `05_sql_analysis` reads `../sql/price_patterns.sql` from the repo.
   - or **upload from the Mac**:
     ```bash
     databricks workspace import-dir notebooks /Workspace/Users/<your-email>/tank-timing-ostalb/notebooks --overwrite
     databricks workspace import-dir sql /Workspace/Users/<your-email>/tank-timing-ostalb/sql --overwrite
     ```
     Only copy these two folders: `import-dir .` would also try to copy the 10 GB `data/` folder.
5. **Compute:** Free Edition only has **serverless** compute. Choose *Serverless* at the top of the notebook.
   Things that do not work on serverless: `df.rdd`, `cache()` / `persist()`, custom Spark configs (except a few like
   the time zone). The notebooks already avoid them.

## Why upload from the laptop?

Free Edition can only reach a short list of trusted internet domains, so the notebooks cannot download Tankerkönig
or FRED data themselves. We download on the Mac and copy to the Volume with `databricks fs cp`
(`scripts/upload_to_databricks.sh`).

## If you hit the daily limit

When the fair-use quota is used up, compute stops for the rest of the day (data is kept). Then:
- load one year at a time in `03_load` (change the glob to `prices/2023/*/*.csv.gz`, then `append` 2024 and 2025),
- or make the "other states" sample in `04_clean` smaller (`% 10` → `% 20`).
