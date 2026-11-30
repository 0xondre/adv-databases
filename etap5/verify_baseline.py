#!/usr/bin/env python3
"""Verify the frozen stage-5 CSV snapshot and, optionally, Oracle table counts."""
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HASH_FILE = Path(__file__).resolve().parent / 'baseline_sha256.txt'
TABLES = ('customer', 'store', 'product', 'campaign',
          'customer_order', 'order_line', 'loyalty_event')


def verify_files():
    for line in HASH_FILE.read_text().splitlines():
        expected, relative = line.split('  ', 1)
        path = ROOT / relative
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != expected:
            raise SystemExit(f'CHANGED: {relative}; expected {expected}, got {actual}')
        print(f'OK SHA-256 {relative}')


def verify_db(args):
    import oracledb
    expected = json.loads((ROOT / 'data' / 'manifest.json').read_text())['rows']
    with oracledb.connect(user=args.user, password=args.password, dsn=args.dsn) as conn:
        with conn.cursor() as cur:
            for table in TABLES:
                cur.execute(f'SELECT COUNT(*) FROM {table}')
                actual = cur.fetchone()[0]
                if actual != expected[table]:
                    raise SystemExit(f'CHANGED: {table}; expected {expected[table]}, got {actual}')
                print(f'OK rows {table}: {actual}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', action='store_true', help='also check Oracle row counts')
    parser.add_argument('--dsn', default='localhost:1521/FREEPDB1')
    parser.add_argument('--user', default='LOYALTY')
    parser.add_argument('--password', default=os.environ.get('APP_USER_PASSWORD', 'LoyaltyDev123'))
    args = parser.parse_args()
    verify_files()
    if args.db:
        verify_db(args)


if __name__ == '__main__':
    main()
