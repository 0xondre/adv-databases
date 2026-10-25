#!/usr/bin/env python3
"""Measure T1-T6 against Oracle; roll back every write transaction."""
import argparse
import statistics
import time
from pathlib import Path

from generate_data import connect


ROOT = Path(__file__).resolve().parent


def statements(path):
    sql = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines()
                    if not line.lstrip().startswith("--"))
    return [part.strip() for part in sql.split(";") if part.strip()]


def run_once(connection, number, sqls):
    cursor = connection.cursor()
    cursor.arraysize = 1000
    started = time.perf_counter_ns()
    affected = 0
    try:
        for sql in sqls:
            cursor.execute(sql)
            if number <= 3:
                affected += len(cursor.fetchall())
            else:
                affected += cursor.rowcount
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        return elapsed_ms, affected
    finally:
        if number >= 4:
            connection.rollback()
        cursor.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default="localhost:1521/FREEPDB1")
    parser.add_argument("--user", default="LOYALTY")
    parser.add_argument("--password", default="LoyaltyDev123")
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--query", choices=[f"T{i}" for i in range(1, 7)],
                        help="Measure one query; default: T1-T6")
    parser.add_argument("--skip-t6", action="store_true",
                        help="Measure T1-T5; useful when T6 exceeds a practical time limit")
    args = parser.parse_args()
    if args.repeats < 1 or args.warmup < 0:
        parser.error("--repeats must be positive and --warmup nonnegative")
    with connect(args) as connection:
        numbers = [int(args.query[1:])] if args.query else range(1, 6 if args.skip_t6 else 7)
        for number in numbers:
            sqls = statements(ROOT / "workload" / f"T{number}.sql")
            for _ in range(args.warmup):
                run_once(connection, number, sqls)
            times = []
            counts = []
            for _ in range(args.repeats):
                elapsed, affected = run_once(connection, number, sqls)
                times.append(elapsed)
                counts.append(affected)
            print(f"T{number}: rows={counts}; ms={', '.join(f'{t:.1f}' for t in times)}; "
                  f"median={statistics.median(times):.1f}; min={min(times):.1f}; "
                  f"all>=1000ms={all(t >= 1000 for t in times)}", flush=True)


if __name__ == "__main__":
    main()
