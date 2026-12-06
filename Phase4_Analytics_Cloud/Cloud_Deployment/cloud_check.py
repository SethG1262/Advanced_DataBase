"""Capture the Neon warehouse check over TLS. Connection settings come from libpq."""
import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from time import perf_counter

import certifi
from dotenv import dotenv_values
import psycopg

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["baseline", "restored"])
    parser.add_argument("evidence_dir", type=Path, help="Use a new directory for each drill.")
    args = parser.parse_args()
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    target = args.evidence_dir / (args.stage + ".json")
    reference = args.evidence_dir / "baseline.json"
    if target.exists():
        parser.error("This stage already exists. Keep the original and use a new drill directory.")
    if args.stage == "restored" and not reference.is_file():
        parser.error("Capture the cloud baseline in the same directory first.")
    reference_data = json.loads(reference.read_text(encoding="utf-8")) if args.stage == "restored" else None
    # Includes connection establishment in the first sample and reports warm timings separately.
    url = os.getenv("DATABASE_URL_UNPOOLED", "")
    if not url and not (os.getenv("PGSERVICE") or os.getenv("PGHOST")):
        url = dotenv_values(HERE.parent / ".env.local").get("DATABASE_URL_UNPOOLED") or ""
    tls = {"sslrootcert": certifi.where()} if url else {}
    started = perf_counter()
    with psycopg.connect(url, sslmode="verify-full", connect_timeout=20, **tls) as conn:
        if not conn.info.host.lower().rstrip(".").endswith(".neon.tech") or not conn.pgconn.ssl_in_use:
            raise SystemExit("Select the intended Neon TLS endpoint with a direct libpq connection.")
        sql = (HERE / "check.sql").read_text(encoding="utf-8")
        metrics = dict(conn.execute(sql).fetchall())
        first_ms = (perf_counter() - started) * 1000
        warm_ms = []
        for _ in range(3):
            started = perf_counter()
            assert dict(conn.execute(sql).fetchall()) == metrics
            warm_ms.append(round((perf_counter() - started) * 1000,2))
        db, ver, size = conn.execute("select current_database(),current_setting('server_version'),pg_database_size(current_database())").fetchone()
        database_identity = {"database":db,"host":conn.info.host}
        perf={"connect_plus_first_check_ms":round(first_ms,2),"three_warm_checks_ms":warm_ms,"database_size_bytes":size}
    with (HERE / "baseline_local.csv").open(encoding="utf-8") as f:
        fixture = {r["metric"]:r["value"] for r in csv.DictReader(f)}
    if metrics != fixture:
        raise SystemExit("Cloud content differs from the delivered course warehouse. Inspect the discrepancy.")
    if reference_data and metrics != reference_data["check"]:
        raise SystemExit("Restored output differs from the cloud baseline.")
    if reference_data and database_identity != reference_data["drill_target"]:
        raise SystemExit("Baseline and restored check must use the same drill target.")
    data = {"stage":args.stage, "verified_utc":datetime.now(timezone.utc).isoformat(), "postgres":ver,
            "drill_target":database_identity, "tls_verified":True,"check":metrics,"performance":perf}
    with target.open("x",encoding="utf-8") as f:
        json.dump(data,f,indent=2)
    print(f"Verified {args.stage}. Results saved in {target.name}.")


if __name__ == "__main__":
    main()
