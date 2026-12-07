# TotallyRealEstate · Sales analytics and cloud administration

DBAD-4000, Group 6. The Phase 4 warehouse was deployed to Neon PostgreSQL 18.7 in AWS US East (N. Virginia) on December 5, 2026. The [cloud baseline](Cloud_Deployment/baseline_neon.csv) matched all six local checks. The [pgAdmin cloud drill](Cloud_Deployment/Neon_Drill/recovery_neon.json) restored all 100 sales on an isolated Neon branch. The daily reporting targets are RPO ≤ 24 hours and RTO ≤ 60 minutes. Recovery took 6.283 seconds. The last confirmed data point was 7.321 seconds old at failure.

**Start here:** [Final technical report (PDF)](Technical_Report/TRE_Phase4_Report.pdf) · [interactive dashboard](Analytics_Dashboard/sales_dashboard.html) · [dashboard screenshot](Analytics_Dashboard/dashboard.png) · [data flow diagram](Cloud_Deployment/real_estate_data_flow.png) · [cloud runbook](Cloud_Deployment/RUNBOOK.md).

## Source and environment

The source is synthetic coursework data from the [team repository at the tested revision](https://github.com/SethG1262/Advanced_DataBase/tree/f5deb62bc08a27750d5d463c3036587708a86ec4). The test used PostgreSQL/client utilities 18.6, Python 3.12, psycopg 3.3.9, Plotly 6.9.0 and Dash 4.5.2. The source reconstruction requires the Phase 3 pgvector extension. The standalone warehouse and cloud archive use standard PostgreSQL. The dashboard uses libpq settings at runtime. Provide credentials with a private service/passfile; keep them outside the repository.

## Rebuild and validate

Start from an empty development database, or use a fresh copy of your completed Phase 3 database. Point standard libpq environment variables at that database. Commands below run from this Phase 4 directory. If working from the ZIP alone, obtain the linked team checkout for the source rebuild, or use the warehouse-only path below.

```powershell
# Only for an empty source database; skip this if tre and tre_p3 are already populated.
psql -X -v ON_ERROR_STOP=1 -f ../Phase3_Implementation/SQL_Scripts/run_all.psql

# Create the new warehouse schema once and prove the load repeats.
psql -X -v ON_ERROR_STOP=1 -f Warehouse_Schema/01_warehouse.sql
psql -X -v ON_ERROR_STOP=1 -f ETL/02_load.sql
psql -X -v ON_ERROR_STOP=1 -f ETL/verify.sql
psql -X -v ON_ERROR_STOP=1 -f ETL/02_load.sql
psql -X -v ON_ERROR_STOP=1 -f ETL/verify.sql
psql -X -v ON_ERROR_STOP=1 -f Cloud_Deployment/check.sql
```

Each refresh replaces warehouse rows in one transaction against one source snapshot. Earlier snapshots remain readable by BI users until commit. Source deletes flow through on the next refresh. Any reconciliation failure rolls back the new load. If concurrent refreshes contend, serialize jobs or retry a rolled-back serialization failure. All dimensions use stable source or date keys. Property features and agent status describe the current source snapshot (Type 1).

**Warehouse-only path.** In a fresh database, run the `pg_restore` command in the [deployment instructions](Cloud_Deployment/RUNBOOK.md) against your target service. Apply the role script and run the check. This archive contains schema, view and warehouse rows. To change the source data and refresh the ETL, use the preceding Phase 3 reconstruction.

## Open or refresh the dashboard

The live app requires the dedicated Neon login `tre_dashboard`. Supply its pooled URL privately as `TRE_BI_URL` in the process environment or in the ignored file `.env.bi.local` in this folder. A configured `PGSERVICE` or `PGHOST` bypasses that file and must use the same login. The app checks the session identity, runs read-only queries as `tre_p4_bi` and limits statements to 15 seconds. It never falls back to the owner's `DATABASE_URL`. The administrative collector uses `DATABASE_URL_UNPOOLED` separately. Keep both private files and all passwords outside shared packages.

See the [login procedure](Cloud_Deployment/RUNBOOK.md), [local test](Cloud_Deployment/bi_login_local_test.json) and [Neon access results](Cloud_Deployment/Neon_Drill/bi_access_neon.json). Both direct and pooled tests returned 100 sales through the view and denied all 13 restricted operations per connection. This service login does not establish individual team access.

Open the standalone HTML in a browser for an interactive offline copy. Choose a city in the top-right menu. All three charts and four KPIs follow the selection. Sale / ask value divides total closing prices by total asking prices. The below-ask percentage counts transactions instead. The live Python dashboard queries the warehouse on page load. With the BI service configured for the database:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Analytics_Dashboard/requirements.txt
.\.venv\Scripts\python.exe Analytics_Dashboard/dashboard.py
# Refresh the offline file after a successful load:
.\.venv\Scripts\python.exe Analytics_Dashboard/dashboard.py --export
```

The live dashboard uses loopback port 8050 by default. The published time scope covers the calendar months containing completed sales. January and August contain partial transaction months. Sale value is gross transaction consideration in CAD. Revenue, commission and profit are outside the available source fields.

## Files and evidence

| Folder | Contents |
|---|---|
| Warehouse_Schema | Fact/dimension DDL and [star diagram](Warehouse_Schema/star_schema.png) |
| ETL | Transactional load, [row-level checks](ETL/verify.sql) and [two-run results](ETL/validation_local.json) |
| Analytics_Dashboard | Plotly/Dash source, SQL, interactive export, screenshot and live/offline filter test results |
| Cloud_Deployment | Architecture, role grants, baseline check, archive, cloud collector, runbook plus local and Neon recovery evidence |
| Technical_Report | [Final technical report (PDF, 8 pages)](Technical_Report/TRE_Phase4_Report.pdf) |

The local fixture has 243 dates, 200 properties, 100 agents and 100 completed sales totalling CAD 54,205,030.00. The fixed record is sale 1 on January 21, 2026, asking CAD 283,250.00 and closing at CAD 269,087.50. The [local drill log](Cloud_Deployment/recovery_local.json) includes measured times. The [cloud runbook](Cloud_Deployment/RUNBOOK.md) links the backup and restore jobs, failure record and validation results.

## Check the submission offline

Open the HTML file locally after downloading it, or use the PNG preview above. Run `python Cloud_Deployment/verify_evidence.py` from this folder with Python 3.12. It compares the saved records offline. The [production recheck](Cloud_Deployment/Neon_Drill/production_recheck.json) includes the individual timings, TLS status, BI privileges and city ratios. The [dashboard test](Analytics_Dashboard/dashboard_validation.json) covers four selections in both versions.
