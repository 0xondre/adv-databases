from pathlib import Path
import oracledb

root = Path(__file__).parent
sql_dir = root / 'sql'
plan_dir = root / 'plans'
plan_dir.mkdir(exist_ok=True)
with oracledb.connect(user='LOYALTY', password='LoyaltyDev123', dsn='localhost:1521/FREEPDB1') as conn:
    with conn.cursor() as cur:
        cur.execute('select banner from v$version where rownum = 1')
        version = cur.fetchone()[0]
        (plan_dir / 'oracle_version.txt').write_text(version + '\n')
        for name in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6'):
            sql = (sql_dir / f'{name}.sql').read_text().strip().rstrip(';')
            statement_id = 'E5_' + name.upper()
            cur.execute('DELETE FROM plan_table WHERE statement_id = :id', id=statement_id)
            try:
                cur.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{statement_id}' FOR {sql}")
                cur.execute("SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', :id, 'TYPICAL +PREDICATE +ALIAS +NOTE'))", id=statement_id)
                lines = [r[0] for r in cur]
                (plan_dir / f'{name}.txt').write_text('\n'.join(lines) + '\n')
                print(name, 'OK', len(lines), 'lines')
            except Exception as exc:
                (plan_dir / f'{name}.error.txt').write_text(str(exc) + '\n')
                print(name, 'ERROR', exc)
            conn.rollback()
