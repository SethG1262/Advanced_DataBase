# Deploy the sales warehouse and run the cloud drill

Group 6 deployed the warehouse to Neon PostgreSQL 18.7 and tested recovery on a separate branch on December 5, 2026. The local PostgreSQL 18.6 rehearsal is documented separately in [recovery_local.json](recovery_local.json).

## Load the warehouse

1. Select a team-owned Neon project. Record the actual plan, region, PostgreSQL version, compute configuration and who can access the project. Assign one owner to deploy and restore. Give each analyst their own read-only login. Keep the member access matrix in team storage.
2. Use a direct PostgreSQL connection over TLS. Save connection settings in a private libpq service and supply its password using your OS credential store or a private passfile. Configure server certificate verification using a trusted CA and `sslmode=verify-full`. Confirm the destination by running `SELECT current_database(), current_user, version();`. Only use a fresh, dedicated course database.
3. From the Phase 4 directory, with `PGSERVICE` set to the target owner service, load the delivered, synthetic-data-only warehouse archive. This target needs standard PostgreSQL. The pgvector extension belongs to the upstream Phase 3 source.

```powershell
pg_restore --no-owner --no-privileges --exit-on-error --single-transaction --dbname="service=$env:PGSERVICE" Cloud_Deployment/tre_dw_local.backup
psql -X -v ON_ERROR_STOP=1 -f Cloud_Deployment/roles.sql
psql -X --csv -v ON_ERROR_STOP=1 -f Cloud_Deployment/check.sql
```

4. Grant the project-specific BI login membership in `tre_p4_bi`. Use the BI login to read `tre_dw.dashboard_sales`. Verify it cannot update the fact table. For a fresh snapshot after source changes, run ETL locally, archive the new warehouse and validate it in a fresh destination before switching consumers.
5. In the console, capture the region/plan, storage size and compute consumed with its unit and time window. Capture database size from SQL as a separate measure. Record the status before timing the first query. Capture a repeated run in the same session. Only label a measurement a wake-up if the console showed the compute was suspended. [Neon monitoring](https://neon.com/blog/how-to-make-the-most-of-neons-free-plan)

## Perform the pgAdmin restore drill

1. Provision a **disposable cloud drill database or branch** containing this warehouse. Register its direct endpoint in pgAdmin and independently verify its database name and branch. Keep the working warehouse available. Select the drill owner libpq service for the capture script.
2. Stop writers to the drill copy. Run the baseline capture below and save its result. Compare every warehouse table count, the total CAD and sale 1. Store the baseline and timestamps outside the database. The helper requires the Python dependencies listed under Analytics_Dashboard.

```powershell
python Cloud_Deployment/cloud_check.py baseline Cloud_Deployment/evidence/cloud-drill-01
```

3. In pgAdmin, select the **drill database → Backup → Custom**. Select `tre_dw` in Objects to archive every warehouse object and its data. Record the backup data point in UTC (for a quiesced drill, record the last confirmed source state immediately before the backup), pgAdmin version, archive size and successful job status. Store the archive in restricted, encrypted team backup storage outside the database. Do not check team database passwords, full connection strings or provider tokens into Git.
4. Only on the verified disposable cloud drill copy, record the failure time and remove the `tre_dw` schema and its contained objects. Capture the resulting failure of the check query. The working warehouse and its external backup remain available.
5. Select the same drill database in pgAdmin → Restore → select the Custom archive. Restore schema and data, excluding original ownership and privileges. Reapply `roles.sql`, then check the BI login's read-only access. Run the command below. The helper compares the restore with the baseline on the same endpoint and database.

```powershell
python Cloud_Deployment/cloud_check.py restored Cloud_Deployment/evidence/cloud-drill-01
```

6. Record the time when checks and BI access first pass. **Achieved RTO** is the duration from failure to verification. **Achieved RPO** is the failure time minus the latest confirmed data point recovered. **Lost rows** is a separate count, comparing the pre-failure fact keys to recovered fact keys. For an active writer, retain a failure-time key manifest outside the database. For the quiesced drill, record that writes were paused and retain the key list before and after (`SELECT sale_id FROM tre_dw.fact_sale ORDER BY sale_id;`). Preserve the pgAdmin job records, failure details, both check outputs and the completed log. [pgAdmin Backup](https://www.pgadmin.org/docs/pgadmin4/latest/backup_dialog.html) · [pgAdmin Restore](https://www.pgadmin.org/docs/pgadmin4/latest/restore_dialog.html)

### Cloud evidence sheet

The drill used pgAdmin 4 v9.17 background jobs on Windows. We paused writes with share locks and took a custom backup of the warehouse on the Neon child branch `tre-phase4-recovery-20261205`. We removed `tre_dw` on that branch only. The production checks and table hashes matched before and after the drill.

| Measure | December 5, 2026 result |
|---|---|
| Neon environment | Free plan, AWS US East (N. Virginia), PostgreSQL 18.7, verified TLS |
| Storage | Console showed 32.21 MB for the production branch. SQL reported 7,979,008 bytes for neondb. |
| Compute | 0.25–2 CU. The console displayed 0 CU-hours since project creation on December 5. Display precision limits interpretation. |
| Production timing | Connection plus first check took 564.81 ms. Three checks on the same connection averaged 63.55 ms. Suspension was unconfirmed. |
| Backup | [Backup job](Neon_Drill/backup_job.json) exited 0. The private local archive contains 11,404 bytes. See [archive contents](Neon_Drill/archive_toc.txt) and [backup log](Neon_Drill/backup.log). |
| Recovery point | 07:56:18.771899 UTC, last confirmed state under share locks before backup |
| Fault | 07:56:26.092641 UTC, [check failed with SQLSTATE 42P01](Neon_Drill/fault.json) |
| Recovery | [Restore job](Neon_Drill/restore_job.json) exited 0. After grants and validation, BI access passed at 07:56:32.375164 UTC. See [restore log](Neon_Drill/restore.log). |
| Integrity | [Baseline](Neon_Drill/baseline.csv) and [restored checks](Neon_Drill/restored.csv) matched. All 100 sale IDs and all four table hashes matched [before](Neon_Drill/before.json) and [after](Neon_Drill/after.json). |
| BI database access | The BI role read 100 sales and lacked UPDATE on the fact table. |
| Neon team access (December 7, 2026) | The Neon project member list confirmed effective `ADMIN` access for all four team members. Three organization Collaborators have explicit Project Admin grants. The fourth member inherits Project Admin access through the organization Admin role. |
| [Recovery metrics](Neon_Drill/recovery_neon.json) | RTO 6.283 s through verification. Conservative RPO 7.321 s from the last confirmed point to fault. Zero lost sales. |

### Operations decision

For daily reporting, the project commits to an RPO of at most 24 hours and an RTO of at most 60 minutes. This small, paused-write drill met both targets. Repeat the drill under concurrent writes at a larger scale and include detection and client cutover in the next timing. Refresh daily. The proposed schedule calls for a verified encrypted archive every 12 hours, 14 days of restricted retention and a quarterly recovery test. Alert the warehouse administrator immediately on a failed check or at 18 hours without a verified backup. Escalate at 30 minutes into an unresolved recovery. Review compute and storage weekly. These are operating targets. The current drill used a local archive with no verified at-rest encryption or recurring schedule.

### Production recheck and least privilege

On December 5 at 08:04 UTC, [a second production sample](Neon_Drill/production_recheck.json) matched the original baseline. The connection and first check took 555.39 ms. Five repeats averaged 77.35 ms with a 66.02 ms median. The client reported active TLS with certificate and hostname verification. The backend TLS version was unavailable. The BI role read 100 rows through the view. A direct fact read returned 42501. SQL reported 7,987,200 bytes for neondb. Console observations were transcribed separately from SQL.

1. Apply [roles.sql](roles.sql) as owner. For a fresh, dedicated login only, run [bi_login.sql](bi_login.sql) once. This optional script stops if the name exists. The dedicated login was [tested locally](bi_login_local_test.json) and then provisioned on Neon production. Skip creation on the existing deployment.
2. For a new deployment, set a unique random password using a provider-supported secure password prompt over verified TLS. Keep passwords out of query history and logs. Store the pooled connection privately in `TRE_BI_URL` in the process environment or a user-restricted `.env.bi.local` file. The dashboard refuses any other login. Keep the direct owner connection separate for administration.
3. Connect as the dedicated login, run [verify_bi.sql](verify_bi.sql) and confirm the view returns 100 sales with all five privilege flags false. Check the dashboard with all markets and each city. If the role switch fails, correct membership before retrying. Do not grant blanket table access.
4. Record each member's actual access in a private team register. Confirm the intended cloud project opens and the permitted task succeeds. Record date, scope and reviewer. Remove unneeded access after assessment. Check each member’s effective project permission and grant source in Neon separately from the dashboard login tests.

Before introducing real records, document purpose, approved hosting locations, permitted recipients, deletion deadlines and backup access. Verify storage encryption and restore-key custody. If a credential leaks, revoke it, rotate dependent secrets and inspect access records before bringing the dashboard back online.

### Dedicated login verification on Neon

On December 5, 2026 in Calgary (December 6 at 02:39 UTC), the [dedicated credential test](Neon_Drill/bi_access_neon.json) used two independent sessions on production, one direct and one pooled. The earlier [production recheck](Neon_Drill/production_recheck.json) records the preceding role-only test. The pgAdmin recovery drill predates the dedicated login.

| Test | Result on each connection |
|---|---|
| Authenticated identity | tre_dashboard, TLS verify-full, read-only default, 15-second statement timeout |
| Before role switch | Reading the sales view failed with 42501. NOINHERIT requires an explicit role switch. |
| After SET LOCAL ROLE tre_p4_bi | The view returned 100 sales and CAD 54,205,030.00. |
| Both identities | PostgreSQL denied direct fact SELECT, INSERT, UPDATE, DELETE, table creation in tre_dw and switching to neondb_owner. All returned 42501. |
| Data integrity | All six check.sql results matched the original baseline before and after the probes. |

Negative probes ran inside rolled-back read-write transactions so that SQL permissions were tested independently of the read-only default. DML targeted zero rows. The sales view also lacked write privileges. The dashboard starts a fresh read-only transaction and checks the login before assuming the reporting role. Run the [offline verifier](verify_evidence.py) to check recorded results without a connection.
