#!/usr/bin/env python3
"""Deterministic clothing loyalty data generator and Oracle bulk loader."""
import argparse
import bisect
import csv
import json
import random
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parent
TABLES = ["customer", "store", "product", "campaign", "customer_order", "order_line", "loyalty_event"]
HEADERS = {
    "customer": "customer_id registered_at birth_date city region_code customer_segment marketing_consent account_status email updated_at",
    "store": "store_id store_code city region_code store_format floor_area_m2 opened_on is_active updated_at",
    "product": "product_id sku product_name category brand product_size color material collection_name target_gender list_price unit_cost introduced_on product_status updated_at",
    "campaign": "campaign_id campaign_code campaign_name campaign_type channel starts_at ends_at budget target_segment updated_at",
    "customer_order": "order_id customer_id store_id campaign_id ordered_at order_channel order_status currency_code gross_amount discount_amount net_amount updated_at",
    "order_line": "order_id line_no product_id quantity unit_price discount_amount line_net_amount points_earned updated_at",
    "loyalty_event": "event_id customer_id order_id event_at event_type points_delta source description expires_at",
}
HEADERS = {name: fields.split() for name, fields in HEADERS.items()}
TIMESTAMPS = {"registered_at", "updated_at", "starts_at", "ends_at", "ordered_at", "event_at", "expires_at"}
DATES = {"birth_date", "opened_on", "introduced_on"}
MONEY = {"floor_area_m2", "list_price", "unit_cost", "budget", "gross_amount", "discount_amount", "net_amount", "unit_price", "line_net_amount"}
NUMBERS = {"customer_id", "store_id", "product_id", "campaign_id", "order_id", "line_no", "quantity", "points_earned", "event_id", "points_delta"}
CITIES = [
    ("Warszawa", "MAZ", 16), ("Kraków", "MAL", 9), ("Wrocław", "DOL", 8),
    ("Poznań", "WIE", 7), ("Gdańsk", "POM", 7), ("Łódź", "LOD", 6),
    ("Katowice", "SLA", 6), ("Lublin", "LUB", 4), ("Szczecin", "ZPO", 4),
    ("Bydgoszcz", "KUJ", 3), ("Białystok", "PDL", 3), ("Rzeszów", "PDK", 3),
    ("Olsztyn", "WAR", 2), ("Opole", "OPO", 2), ("Kielce", "SWI", 2),
    ("Gorzów Wielkopolski", "LUS", 2),
]
CATEGORIES = ["KURTKI", "SPODNIE", "SUKIENKI", "OBUWIE", "BLUZY", "KOSZULE", "TSHIRTY", "AKCESORIA"]
CAT_WEIGHTS = [8, 17, 13, 17, 13, 10, 17, 5]
PRICE_BASE = {"KURTKI": 329, "SPODNIE": 159, "SUKIENKI": 199, "OBUWIE": 269,
              "BLUZY": 139, "KOSZULE": 149, "TSHIRTY": 79, "AKCESORIA": 59}
COLLECTIONS = ["BAZOWA", "WIOSNA_LATO_2024", "JESIEN_ZIMA_2024", "WIOSNA_LATO_2025",
               "JESIEN_ZIMA_2025", "WIOSNA_LATO_2026", "JESIEN_ZIMA_2026"]
INTRO = [date(2022, 1, 1), date(2024, 2, 1), date(2024, 8, 1), date(2025, 2, 1),
         date(2025, 8, 1), date(2026, 2, 1), date(2026, 8, 1)]


def stamp(value):
    return value.isoformat(sep=" ", timespec="seconds") if isinstance(value, datetime) else value.isoformat()


def money(cents):
    return f"{cents / 100:.2f}"


def pick_city(rng):
    return rng.choices(CITIES, weights=[x[2] for x in CITIES], k=1)[0]


def month_index(day):
    return (day.year - 2024) * 12 + day.month - 1


def month_start(index):
    return datetime(2024 + index // 12, index % 12 + 1, 1)


def collection_for(day):
    if day.year < 2024:
        return 0
    if day.month == 1:
        return max(0, 2 * (day.year - 2024))
    return min(6, 1 + 2 * (day.year - 2024) + (1 if day.month >= 8 else 0))


def generate(outdir, customers, orders, products, stores, campaigns, seed,
             campaign_assignment_rate, bonus_campaign_share):
    if min(customers, orders, products, stores, campaigns) <= 0:
        raise ValueError("All scale parameters must be positive")
    if not 0 <= campaign_assignment_rate <= 1 or not 0 <= bonus_campaign_share <= 1:
        raise ValueError("Campaign proportions must be in [0, 1]")
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "manifest.json").unlink(missing_ok=True)
    rng = random.Random(seed)
    handles = {t: (outdir / (t + ".csv")).open("w", newline="", encoding="utf-8") for t in TABLES}
    writers = {t: csv.writer(handles[t]) for t in TABLES}
    for table in TABLES:
        writers[table].writerow(HEADERS[table])
    counts = Counter()

    def emit(table, values):
        writers[table].writerow(values)
        counts[table] += 1

    try:
        # IDs follow registration time, allowing an efficient eligible-customer prefix.
        registrations = sorted(datetime(2022, 1, 1) + timedelta(
            seconds=rng.randrange((datetime(2026, 9, 1) - datetime(2022, 1, 1)).days * 86400))
            for _ in range(customers))
        customer_status = []
        customer_segment = []
        for cid, reg in enumerate(registrations, 1):
            city, region, _ = pick_city(rng)
            status = rng.choices(["ACTIVE", "SUSPENDED", "CLOSED"], [92, 3, 5])[0]
            segment = "VIP" if rng.random() < 0.055 else "STANDARD"
            customer_status.append(status)
            customer_segment.append(segment)
            birth = date(reg.year - rng.randint(18, 72), rng.randint(1, 12), rng.randint(1, 28)) if rng.random() < .72 else ""
            updated = reg + timedelta(days=rng.randint(0, min(300, (datetime(2026, 10, 1) - reg).days)))
            emit("customer", [cid, stamp(reg), stamp(birth) if birth else "", city if rng.random() < .90 else "",
                              region if rng.random() < .90 else "", segment, "Y" if rng.random() < .64 else "N",
                              status, f"klient{cid}@example.invalid", stamp(updated)])

        store_weights = []
        for sid in range(1, stores + 1):
            city, region, weight = pick_city(rng)
            fmt = rng.choices(["MALL", "STREET", "OUTLET", "FLAGSHIP"], [51, 29, 15, 5])[0]
            area = int(rng.uniform(85, 350) * 100) if fmt != "FLAGSHIP" else int(rng.uniform(500, 1100) * 100)
            opened = date(2012, 1, 1) + timedelta(days=rng.randrange(4300))
            active = "Y" if rng.random() < .94 else "N"
            store_weights.append(weight * (area / 20000) ** .35 * rng.uniform(.7, 1.3))
            emit("store", [sid, f"PL{sid:04d}", city, region, fmt, money(area) if rng.random() < .97 else "",
                           stamp(opened), active, "2026-10-01 00:00:00"])
        store_weight_total = sum(store_weights)
        store_cumulative = []
        subtotal = 0.0
        for weight in store_weights:
            subtotal += weight
            store_cumulative.append(subtotal)

        product_prices = [0]
        product_buckets = [[] for _ in COLLECTIONS]
        for pid in range(1, products + 1):
            if (pid - 1) % 6 == 0:
                category = rng.choices(CATEGORIES, CAT_WEIGHTS)[0]
                coll = rng.choices(range(len(COLLECTIONS)), [18, 12, 13, 14, 14, 16, 13])[0]
                gender = rng.choices(["WOMEN", "MEN", "KIDS", "UNISEX"], [48, 35, 10, 7])[0]
                sizes = (["36", "37", "38", "39", "40", "41", "42", "43", "44", "45"] if category == "OBUWIE"
                         else ["ONE_SIZE"] if category == "AKCESORIA" else ["XS", "S", "M", "L", "XL", "XXL"])
                colors = ["CZARNY", "GRANATOWY", "BIALY", "BEZOWY", "SZARY", "CZERWONY", "ZIELONY"]
                variants = [(size, color) for size in sizes for color in colors]
                rng.shuffle(variants)
                cents = max(1999, int(PRICE_BASE[category] * rng.lognormvariate(0, .28)) * 100 + 99)
                introduced = INTRO[coll] if coll else date(2022, 1, 1) + timedelta(days=rng.randrange(600))
                status = "ACTIVE" if coll >= 5 or coll == 0 else rng.choice(["OUT_OF_SEASON", "DISCONTINUED"])
                brand = rng.choice(["ModaNova", "UrbanLine", "BasicWear", "North&South"]) if rng.random() < .94 else ""
                material = rng.choice(["BAWELNA", "POLIESTER", "WISKOZA", "SKORA", "MIESZANKA"]) if rng.random() < .86 else ""
            size, color = variants[(pid - 1) % 6]
            product_prices.append(cents)
            product_buckets[coll].append(pid)
            emit("product", [pid, f"SKU{pid:08d}", f"{category.title()} model {1 + (pid - 1) // 6}", category,
                             brand, size, color, material,
                             COLLECTIONS[coll], gender, money(cents), money(int(cents * rng.uniform(.35, .62))) if rng.random() < .90 else "",
                             stamp(introduced), status, "2026-10-01 00:00:00"])

        campaign_data = []
        for camp_id in range(1, campaigns + 1):
            start = datetime(2024, 1, 1) + timedelta(days=rng.randrange(930), hours=rng.randrange(12))
            end = start + timedelta(days=rng.randint(14, 75))
            kind = rng.choices(["DISCOUNT", "SEASON_SALE", "BONUS_POINTS"],
                               [(1 - bonus_campaign_share) * 2 / 3,
                                (1 - bonus_campaign_share) / 3, bonus_campaign_share])[0]
            channel = rng.choice(["APP", "EMAIL", "WEB", "IN_STORE"])
            segment = rng.choice(["STANDARD", "VIP"]) if rng.random() < .7 else ""
            campaign_data.append((camp_id, start, end, kind, channel, segment))
            emit("campaign", [camp_id, f"CMP{camp_id:05d}", f"{kind.title().replace('_', ' ')} {start:%Y-%m} #{camp_id}",
                              kind, channel, stamp(start), stamp(end), money(rng.randint(1000000, 30000000)) if rng.random() < .9 else "",
                              segment, stamp(start)])
        campaign_days = [[] for _ in range((date(2026, 10, 2) - date(2024, 1, 1)).days)]
        for campaign in campaign_data:
            first = max(0, (campaign[1].date() - date(2024, 1, 1)).days)
            last = min(len(campaign_days) - 1, (campaign[2].date() - date(2024, 1, 1)).days)
            for day_index in range(first, last + 1):
                campaign_days[day_index].append(campaign)

        # Weighted calendar: late autumn and December have more clothing sales.
        month_weights = [1.0] * 34
        for i in range(34):
            m = i % 12 + 1
            month_weights[i] = {1: 1.2, 7: 1.25, 8: 1.15, 11: 1.7, 12: 1.45}.get(m, 1.0)
        # Only 1 October 2026 is included from the final month.
        month_weights[-1] /= 31
        month_total = sum(month_weights)
        month_cumulative = []
        subtotal = 0.0
        for weight in month_weights:
            subtotal += weight
            month_cumulative.append(subtotal)
        order_dates = []
        for _ in range(orders):
            mi = bisect.bisect_left(month_cumulative, rng.random() * month_total)
            start, stop = month_start(mi), min(month_start(mi + 1), datetime(2026, 10, 2))
            order_dates.append(start + timedelta(seconds=rng.randrange(int((stop - start).total_seconds()))))
        order_dates.sort()
        activity_end = datetime(2026, 10, 1, 23, 59, 59)
        balances = [0] * (customers + 1)
        eid = 0

        def event(cid, oid, at, typ, delta, source, description="", expiry=""):
            nonlocal eid
            eid += 1
            emit("loyalty_event", [eid, cid, oid or "", stamp(min(at, activity_end)), typ, delta, source, description,
                                   stamp(expiry) if expiry else ""])

        for oid, ordered in enumerate(order_dates, 1):
            eligible = max(1, bisect.bisect_right(registrations, ordered))
            u = rng.random()
            cid = 1 + int(eligible * (u ** 2.2 if rng.random() < .45 else u))
            cid = min(cid, eligible)
            channel = rng.choices(["STORE", "WEB", "MOBILE"], [59, 25, 16])[0]
            sid = 1 + bisect.bisect_left(store_cumulative, rng.random() * store_weight_total) if channel == "STORE" else ""
            status = rng.choices(["COMPLETED", "CANCELLED", "RETURNED"], [89, 7, 4])[0]
            compatible = [c for c in campaign_days[(ordered.date() - date(2024, 1, 1)).days]
                          if c[1] <= ordered < c[2] and
                          ((channel == "STORE" and c[4] == "IN_STORE") or
                           (channel == "WEB" and c[4] in ("WEB", "EMAIL")) or
                           (channel == "MOBILE" and c[4] in ("APP", "EMAIL")))]
            campaign = rng.choice(compatible) if compatible and rng.random() < campaign_assignment_rate else None
            coll = collection_for(ordered.date())
            choices = [coll, 0, max(0, coll - 1)]
            chosen_coll = rng.choices(choices, [75, 15, 10])[0]
            bucket = product_buckets[chosen_coll] or product_buckets[0] or list(range(1, products + 1))
            line_count = rng.choices([1, 2, 3, 4, 5, 6], [25, 29, 23, 13, 7, 3])[0]
            gross = discount_total = points_total = 0
            lines = []
            for line_no in range(1, line_count + 1):
                pid = bucket[min(len(bucket) - 1, int(len(bucket) * rng.random() ** 2.0))]
                quantity = rng.choices([1, 2, 3, 4], [84, 12, 3, 1])[0]
                unit = max(999, int(product_prices[pid] * rng.uniform(.88, 1.04) / 100) * 100 + 99)
                line_gross = quantity * unit
                rate = (rng.uniform(.10, .35) if campaign and campaign[3] != "BONUS_POINTS" else
                        rng.uniform(.05, .20) if rng.random() < .12 else 0.0)
                discount = min(line_gross, int(line_gross * rate / 100) * 100)
                net = line_gross - discount
                points = net // 1000 if status == "COMPLETED" else 0
                gross += line_gross
                discount_total += discount
                points_total += points
                lines.append((oid, line_no, pid, quantity, money(unit), money(discount), money(net), points,
                              stamp(min(ordered + timedelta(hours=1), activity_end))))
            emit("customer_order", [oid, cid, sid, campaign[0] if campaign else "", stamp(ordered), channel, status,
                                    "PLN", money(gross), money(discount_total), money(gross - discount_total),
                                    stamp(min(ordered + timedelta(hours=1), activity_end))])
            for line in lines:
                emit("order_line", line)
            if status == "COMPLETED" and points_total:
                # Points are redeemed from the balance available before this purchase.
                if balances[cid] >= 30 and rng.random() < .70:
                    redeem = min(balances[cid], rng.choices([30, 50, 75, 100], [40, 35, 20, 5])[0])
                    event(cid, oid, ordered + timedelta(minutes=5), "REDEEM", -redeem,
                          "ORDER", "Wykorzystanie punktow")
                    balances[cid] -= redeem
                event(cid, oid, ordered + timedelta(hours=2), "EARN", points_total,
                      "ORDER", "Punkty za zakup", ordered + timedelta(days=365))
                balances[cid] += points_total
                if campaign and campaign[3] == "BONUS_POINTS" and rng.random() < .25:
                    multiplier = 2 if campaign[5] and campaign[5] == customer_segment[cid - 1] else 1
                    bonus = points_total * multiplier
                    event(cid, oid, ordered + timedelta(hours=3), "EARN", bonus, "CAMPAIGN", "Bonus za kampanie",
                          ordered + timedelta(days=365))
                    balances[cid] += bonus
                if balances[cid] >= 50 and rng.random() < .008:
                    expired = min(balances[cid], rng.randint(20, 100))
                    event(cid, None, ordered + timedelta(hours=5), "EXPIRE", -expired, "EXPIRATION", "Wygasniecie punktow")
                    balances[cid] -= expired
                if rng.random() < .004:
                    adjustment = rng.randint(10, 80)
                    if balances[cid] >= adjustment and rng.random() < .5:
                        adjustment = -adjustment
                    event(cid, None, ordered + timedelta(hours=6), "ADJUST", adjustment, "MANUAL", "Korekta obslugi klienta")
                    balances[cid] += adjustment
            if oid % max(10000, orders // 32) == 0:
                print(f"generated {oid:,}/{orders:,} orders", flush=True)
    finally:
        for handle in handles.values():
            handle.close()
    manifest = {"seed": seed, "order_end_inclusive": "2026-10-01",
                "rows": {t: counts[t] for t in TABLES}, "parameters": {
        "customers": customers, "orders": orders, "products": products, "stores": stores,
        "campaigns": campaigns, "campaign_assignment_rate": campaign_assignment_rate,
        "bonus_campaign_share": bonus_campaign_share}}
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


def connect(args):
    try:
        import oracledb
    except ImportError as exc:
        raise SystemExit("Install requirements first: python3 -m pip install -r requirements.txt") from exc
    return oracledb.connect(user=args.user, password=args.password, dsn=args.dsn)


def load(args):
    from decimal import Decimal
    required = [args.outdir / "manifest.json"] + [args.outdir / f"{table}.csv" for table in TABLES]
    missing = [path.name for path in required if not path.is_file() or path.stat().st_size == 0]
    if missing:
        raise SystemExit(f"Incomplete generated data: {', '.join(missing)}")
    with connect(args) as connection:
        cursor = connection.cursor()
        cursor.execute("ALTER SESSION SET NLS_NUMERIC_CHARACTERS = '.,'")
        # A load is a reproducible rebuild of the seven project tables.
        for table in reversed(TABLES):
            try:
                cursor.execute(f"DROP TABLE {table} CASCADE CONSTRAINTS PURGE")
            except Exception as exc:
                if getattr(exc.args[0], "code", None) != 942:  # ORA-00942: table absent
                    raise
        for statement in (ROOT / "schema.sql").read_text(encoding="utf-8").split(";"):
            if statement.strip():
                cursor.execute(statement)
        for table in TABLES:
            file = args.outdir / (table + ".csv")
            with file.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                cols = HEADERS[table]
                binds = ",".join(f":{i}" for i in range(1, len(cols) + 1))
                sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({binds})"
                batch = []
                loaded = 0
                for row in reader:
                    converted = []
                    for col in cols:
                        value = row[col]
                        if value == "":
                            converted.append(None)
                        elif col in TIMESTAMPS:
                            converted.append(datetime.fromisoformat(value))
                        elif col in DATES:
                            converted.append(date.fromisoformat(value))
                        elif col in MONEY:
                            converted.append(Decimal(value))
                        elif col in NUMBERS:
                            converted.append(int(value))
                        else:
                            converted.append(value)
                    batch.append(tuple(converted))
                    if len(batch) >= args.batch_size:
                        cursor.executemany(sql, batch)
                        connection.commit()
                        loaded += len(batch)
                        batch.clear()
                if batch:
                    cursor.executemany(sql, batch)
                    connection.commit()
                    loaded += len(batch)
            print(f"{table}: {loaded:,} rows loaded", flush=True)
        cursor.execute("BEGIN DBMS_STATS.GATHER_SCHEMA_STATS(USER); END;")
        connection.commit()


def validate(args):
    expected_file = args.outdir / "manifest.json"
    manifest = json.loads(expected_file.read_text(encoding="utf-8")) if expected_file.exists() else {}
    expected = manifest.get("rows", {})
    with connect(args) as connection:
        cursor = connection.cursor()
        for table in TABLES:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            actual = cursor.fetchone()[0]
            print(f"{table}: {actual:,}" + (f" (expected {expected[table]:,})" if table in expected else ""))
            if table in expected and actual != expected[table]:
                raise SystemExit(f"Row count mismatch in {table}")
        checks = {
            "missing email": "SELECT COUNT(*) FROM customer WHERE email IS NULL",
            "order totals": "SELECT COUNT(*) FROM customer_order WHERE net_amount <> gross_amount - discount_amount",
            "line totals": "SELECT COUNT(*) FROM order_line WHERE line_net_amount <> quantity * unit_price - discount_amount",
            "order/line reconciliation": "SELECT COUNT(*) FROM customer_order o JOIN (SELECT order_id, SUM(quantity*unit_price) gross, SUM(discount_amount) discount, SUM(line_net_amount) net FROM order_line GROUP BY order_id) l ON l.order_id=o.order_id WHERE o.gross_amount<>l.gross OR o.discount_amount<>l.discount OR o.net_amount<>l.net",
            "event owner": "SELECT COUNT(*) FROM loyalty_event e JOIN customer_order o ON o.order_id=e.order_id WHERE e.customer_id<>o.customer_id",
            "campaign outside dates": "SELECT COUNT(*) FROM customer_order o JOIN campaign c ON c.campaign_id=o.campaign_id WHERE o.ordered_at<c.starts_at OR o.ordered_at>=c.ends_at",
            "orders before registration": "SELECT COUNT(*) FROM customer_order o JOIN customer c ON c.customer_id=o.customer_id WHERE o.ordered_at<c.registered_at",
            "order channel/store": "SELECT COUNT(*) FROM customer_order WHERE (order_channel='STORE' AND store_id IS NULL) OR (order_channel<>'STORE' AND store_id IS NOT NULL)",
            "campaign channel": "SELECT COUNT(*) FROM customer_order o JOIN campaign c ON c.campaign_id=o.campaign_id WHERE (o.order_channel='STORE' AND c.channel<>'IN_STORE') OR (o.order_channel='WEB' AND c.channel NOT IN ('WEB','EMAIL')) OR (o.order_channel='MOBILE' AND c.channel NOT IN ('APP','EMAIL'))",
            "order earnings": """SELECT COUNT(*) FROM (
                SELECT l.order_id, SUM(l.points_earned) expected_points,
                       NVL(MAX(e.actual_points),0) actual_points,
                       NVL(MAX(e.event_count),0) event_count
                FROM order_line l LEFT JOIN (
                    SELECT order_id, SUM(points_delta) actual_points, COUNT(*) event_count
                    FROM loyalty_event WHERE event_type='EARN' AND source='ORDER'
                    GROUP BY order_id
                ) e ON e.order_id=l.order_id
                GROUP BY l.order_id
                HAVING SUM(l.points_earned)<>NVL(MAX(e.actual_points),0)
                    OR NVL(MAX(e.event_count),0)>1
            )""",
        }
        for label, sql in checks.items():
            cursor.execute(sql)
            bad = cursor.fetchone()[0]
            print(f"{label}: {bad} violations")
            if bad:
                raise SystemExit(1)
        if "order_end_inclusive" in manifest:
            end_exclusive = datetime.combine(date.fromisoformat(manifest["order_end_inclusive"]) + timedelta(days=1),
                                             datetime.min.time())
            for table, column in (("customer_order", "ordered_at"),
                                  ("customer_order", "updated_at"),
                                  ("order_line", "updated_at"),
                                  ("loyalty_event", "event_at")):
                cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} >= :end_exclusive",
                               end_exclusive=end_exclusive)
                bad = cursor.fetchone()[0]
                print(f"{table}.{column} after dataset end: {bad} violations")
                if bad:
                    raise SystemExit(1)


def verify_sql(args):
    source = (ROOT / "verify.sql").read_text(encoding="utf-8")
    source = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("--"))
    with connect(args) as connection:
        cursor = connection.cursor()
        for number, statement in enumerate(source.split(";"), 1):
            if not statement.strip():
                continue
            cursor.execute(statement)
            print(f"\nQuery {number}: {', '.join(col[0] for col in cursor.description)}")
            for row in cursor.fetchmany(60):
                print(" | ".join(str(value) for value in row))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("generate", "rebuild"):
        part = sub.add_parser(command)
        part.add_argument("--outdir", type=Path, default=ROOT / "data")
        part.add_argument("--customers", type=int, default=400000)
        part.add_argument("--orders", type=int, default=2400000)
        part.add_argument("--products", type=int, default=45000)
        part.add_argument("--stores", type=int, default=500)
        part.add_argument("--campaigns", type=int, default=160)
        part.add_argument("--campaign-assignment-rate", type=float, default=.60)
        part.add_argument("--bonus-campaign-share", type=float, default=.25)
        part.add_argument("--seed", type=int, default=20261001)
        if command == "rebuild":
            part.add_argument("--dsn", default="localhost:1521/FREEPDB1")
            part.add_argument("--user", default="LOYALTY")
            part.add_argument("--password", default="LoyaltyDev123")
            part.add_argument("--batch-size", type=int, default=5000)
            part.set_defaults(func=lambda a: (generate(a.outdir, a.customers, a.orders, a.products,
                                                       a.stores, a.campaigns, a.seed,
                                                       a.campaign_assignment_rate,
                                                       a.bonus_campaign_share), load(a)))
        else:
            part.set_defaults(func=lambda a: generate(a.outdir, a.customers, a.orders, a.products,
                                                      a.stores, a.campaigns, a.seed,
                                                      a.campaign_assignment_rate,
                                                      a.bonus_campaign_share))
    for command in ("load", "validate", "verify-sql"):
        part = sub.add_parser(command)
        part.add_argument("--dsn", default="localhost:1521/FREEPDB1")
        part.add_argument("--user", default="LOYALTY")
        part.add_argument("--password", default="LoyaltyDev123")
        if command == "load":
            part.add_argument("--outdir", type=Path, default=ROOT / "data")
            part.add_argument("--batch-size", type=int, default=5000)
            part.set_defaults(func=load)
        elif command == "validate":
            part.add_argument("--outdir", type=Path, default=ROOT / "data")
            part.set_defaults(func=validate)
        else:
            part.set_defaults(func=verify_sql)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
