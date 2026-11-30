#!/usr/bin/env python3
"""Five isolated Oracle benchmark passes for the frozen stage-5 workload."""

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from generate_data import connect, load  # noqa: E402
from etap5.verify_baseline import TABLES, verify_files  # noqa: E402

QUERIES = tuple(f"T{i}" for i in range(1, 7))
PLAN_FORMAT = "TYPICAL +PREDICATE +ALIAS +NOTE"


def command(*args):
    print("$", " ".join(args), flush=True)
    subprocess.run(args, cwd=ROOT, check=True)


def wait_for_oracle(timeout=600):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Health.Status}}", "loyalty-oracle"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        if result.returncode == 0 and result.stdout.strip() == "healthy":
            return
        time.sleep(5)
    raise TimeoutError("Oracle did not become healthy after the container restart")


def restart_oracle():
    command("docker", "compose", "restart", "oracle")
    wait_for_oracle()


def sql_for(name):
    sql = (ROOT / "etap5" / "sql" / f"{name}.sql").read_text(encoding="utf-8").strip()
    if sql.endswith(";"):
        sql = sql[:-1].rstrip()
    if ";" in sql:
        raise ValueError(f"{name}: expected exactly one SQL statement")
    return sql


def explain(connection, sql, statement_id, path):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM plan_table WHERE statement_id = :id", id=statement_id)
        cursor.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{statement_id}' FOR {sql}")
        cursor.execute(
            "SELECT cost FROM plan_table WHERE statement_id = :id AND id = 0",
            id=statement_id,
        )
        row = cursor.fetchone()
        if row is None or row[0] is None:
            raise RuntimeError(f"Missing root optimizer cost for {statement_id}")
        cost = int(row[0])
        cursor.execute(
            "SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', :id, :fmt))",
            id=statement_id, fmt=PLAN_FORMAT,
        )
        lines = [item[0] for item in cursor]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        cursor.execute("DELETE FROM plan_table WHERE statement_id = :id", id=statement_id)
    connection.commit()  # Only plan-table cleanup, never benchmark DML.
    return cost


def measure(connection, name, sql):
    with connection.cursor() as cursor:
        cursor.arraysize = 1000
        started = time.perf_counter_ns()
        try:
            cursor.execute(sql)
            if name in ("T1", "T2", "T3"):
                rows = 0
                while True:
                    batch = cursor.fetchmany()
                    if not batch:
                        break
                    rows += len(batch)
            else:
                rows = cursor.rowcount
            elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
            return elapsed_ms, rows
        finally:
            # Outside the clock; also runs on SQL/fetch errors.
            connection.rollback()


def check_counts(connection, expected):
    with connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            actual = cursor.fetchone()[0]
            if actual != expected[table]:
                raise RuntimeError(f"{table}: {actual} rows, expected {expected[table]}")


def deterministic_stats(connection):
    # The loader's default AUTO_SAMPLE_SIZE can vary between reloads.
    with connection.cursor() as cursor:
        cursor.execute("""BEGIN
          DBMS_STATS.GATHER_SCHEMA_STATS(
            ownname => USER, estimate_percent => 100,
            method_opt => 'FOR ALL COLUMNS SIZE 1', degree => 1,
            cascade => TRUE, options => 'GATHER');
        END;""")
    connection.commit()


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default="localhost:1521/FREEPDB1")
    parser.add_argument("--user", default="LOYALTY")
    parser.add_argument("--password", default=os.environ.get("APP_USER_PASSWORD", "LoyaltyDev123"))
    parser.add_argument("--output", type=Path, help="new result directory; defaults to etap6/results/<UTC timestamp>")
    args = parser.parse_args()

    # Fail before any destructive reload if the baseline differs from stage 5.
    verify_files()
    expected = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))["rows"]
    sqls = {name: sql_for(name) for name in QUERIES}
    output = args.output or ROOT / "etap6" / "results" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "plans").mkdir()
    (output / "metadata.json").write_text(json.dumps({
        "source": "etap5/sql/T1.sql ... T6.sql",
        "baseline_hashes": "etap5/baseline_sha256.txt",
        "reset": "reload seven tables from frozen CSV before each pass; restart Oracle before every query",
        "statistics": "DBMS_STATS full scan, no histograms, degree 1, after each reload",
        "clock": "execute plus full fetch for SELECT; execute for DML; rollback excluded",
        "passes": 5,
        "query_order": QUERIES,
        "plan": "EXPLAIN PLAN / DBMS_XPLAN.DISPLAY; cost is an optimizer estimate",
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    command("docker", "compose", "up", "-d", "--wait", "oracle")
    rows = []
    detail_fields = ("pass", "query", "elapsed_ms", "rows", "cost", "plan_file")
    for number in range(1, 6):
        print(f"Pass {number}/5: restoring frozen CSV", flush=True)
        load(SimpleNamespace(outdir=ROOT / "data", dsn=args.dsn, user=args.user,
                             password=args.password, batch_size=5000))
        with connect(args) as connection:
            deterministic_stats(connection)
            check_counts(connection, expected)
        for name in QUERIES:
            restart_oracle()  # Clears the SGA, including buffer and shared-pool caches.
            plan_file = output / "plans" / f"pass{number}_{name}.txt"
            statement_id = f"E6_{number}_{name}"
            with connect(args) as connection:
                cost = explain(connection, sqls[name], statement_id, plan_file)
                elapsed_ms, affected = measure(connection, name, sqls[name])
            row = {"pass": number, "query": name, "elapsed_ms": f"{elapsed_ms:.3f}",
                   "rows": affected, "cost": cost, "plan_file": str(plan_file.relative_to(output))}
            rows.append(row)
            write_csv(output / "runs.csv", rows, detail_fields)
            print(f"  {name}: {elapsed_ms:.3f} ms; rows={affected}; cost={cost}", flush=True)
        with connect(args) as connection:
            check_counts(connection, expected)

    summary = []
    for name in QUERIES:
        selected = [row for row in rows if row["query"] == name]
        costs = {row["cost"] for row in selected}
        summary.append({"query": name, "min_ms": f"{min(float(row['elapsed_ms']) for row in selected):.3f}",
                        "max_ms": f"{max(float(row['elapsed_ms']) for row in selected):.3f}",
                        "runs": len(selected), "cost": next(iter(costs)) if len(costs) == 1 else "varies"})
    write_csv(output / "summary.csv", summary, ("query", "min_ms", "max_ms", "runs", "cost"))
    print(f"Results: {output}", flush=True)


if __name__ == "__main__":
    main()
