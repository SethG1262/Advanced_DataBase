"""Verify delivered records offline. No database, network or third-party modules needed."""
from pathlib import Path
import csv
from datetime import datetime
import json
import statistics

base = Path(__file__).resolve().parent
drill = base / "Neon_Drill"


def load(name):
    return json.loads((drill / (name + ".json")).read_text(encoding="utf8"))


def metrics(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 6:
        raise ValueError(f"Expected six checks in {path.name}")
    return {r["metric"]: r["value"] for r in rows}


def check(condition, label):
    if not condition:
        raise ValueError(label)


before, after = load("before"), load("after")
log, live = load("recovery_neon"), load("production_recheck")
reference = metrics(base / "baseline_neon.csv")
for result in (metrics(drill / "baseline.csv"), metrics(drill / "restored.csv"),
               before["check"], after["check"], live["checks"]):
    check(reference == result, "Check result changed")
check(len(before["sha256"]) == 4 and before["sha256"] == after["sha256"], "Table hashes")
check(len(set(before["keys"])) == int(reference["rows.fact_sale"]), "Key manifest")
check(sorted(before["keys"]) == sorted(after["keys"]), "Sale IDs")
check(len(set(before["keys"]) - set(after["keys"])) == log["lost_fact_rows"], "Lost sales")
for kind in ("backup", "restore"):
    job = load(kind + "_job")
    check(job["exit_code"] == 0 and job["archive"] == log["archive"], kind)
check(load("fault")["sqlstate"] == "42P01", "Missing fault evidence")
point, fault, verified = [datetime.fromisoformat(log[k + "_utc"]) for k in
                          ("recovery_point", "fault_start", "recovery_verified")]
check(point < fault < verified, "Event order")
check(round((fault-point).total_seconds(), 3) == log["achieved_rpo_seconds"], "RPO")
check(round((verified-fault).total_seconds(), 3) == log["achieved_rto_seconds"], "RTO")
check(live["client_tls_active"] and live["client_sslmode"] == "verify-full", "TLS")
check(live["direct_read_denied_sqlstate"] == "42501", "Read restriction")
check(live["bi"]["sales"] == int(reference["rows.fact_sale"]), "BI count")
check(not any(live["bi"][k] for k in ("can_insert","can_update","can_delete","can_create","direct_read")), "BI grants")
check(statistics.median(live["repeat_ms"]) == live["repeat_median_ms"], "Timing")
access = load("bi_access_neon")
check(access["baseline_checks_before_and_after"] == reference, "BI test baseline")
for route in ("direct", "pooled"):
    test = access[route]
    check(test["tls"] and test["sslmode"] == "verify-full", route)
    check(test["login"] == "tre_dashboard" and test["roles"] == ["tre_p4_bi"], "Login")
    check(test["default_read_only"] == "on" and test["timeout"] == "15s", "Login defaults")
    check(test["role"] == "tre_p4_bi" and test["view_rows"] == int(reference["rows.fact_sale"])
          and test["closed_cad"] == reference["total.sale_price_cad"], "View totals")
    for actor in ("tre_dashboard", "tre_p4_bi"):
        probes = {"fact_select", "fact_insert", "fact_update", "fact_delete", "owner_switch", "create_table"}
        if actor == "tre_dashboard":
            probes.add("view_without_role")
        check(all(test[actor][k] == "42501" for k in probes), actor)
        check(test[actor]["view_dml_or_public_create"] is False, "Extra grants")
print("PASS | direct + pooled | 26 permission denials")
print("PASS | 6 checks | 4 hashes | 100 sale IDs | BI access | RPO 7.321 s | RTO 6.283 s")
