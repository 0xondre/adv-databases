# Program lojalnościowy odzieżowej sieci handlowej — dane testowe Oracle

Domyślny zbiór ma **12 384 321 wierszy** w siedmiu relacjach, w tym **2 400 000 zamówień** i **3 367 731 zdarzeń punktowych**. Dokładne liczności zapisuje `data/manifest.json`. Pełne uzasadnienie rozkładów, słownik atrybutów i DDL są w [raporcie](raport_danych.md); sam DDL jest też w [schema.sql](schema.sql).

## Uruchomienie

Wymagane: Docker Desktop, Python 3.9+ oraz kilka GB wolnego miejsca na obraz, pliki CSV i dane Oracle. Obraz jest wieloarchitekturowy (ARM64/AMD64).

```sh
docker compose up -d --wait
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python generate_data.py rebuild
.venv/bin/python generate_data.py validate
.venv/bin/python generate_data.py verify-sql
.venv/bin/python benchmark_workload.py
```

Połączenie: `localhost:1521/FREEPDB1`, użytkownik `LOYALTY`, hasło `LoyaltyDev123`. Hasła deweloperskie można zmienić przez `ORACLE_PASSWORD` i `APP_USER_PASSWORD` w środowisku **przed pierwszym uruchomieniem kontenera**; wtedy do `rebuild`/`validate` trzeba przekazać `--password`. Dane Oracle są utrwalone w wolumenie `oracle_data`.

## Pisanie zapytań SQL

Po uruchomieniu kontenera:

```sh
docker exec -it loyalty-oracle sqlplus LOYALTY/LoyaltyDev123@//localhost:1521/FREEPDB1
```

Przykładowe polecenia w konsoli:

```sql
SELECT COUNT(*) FROM customer_order;
DESC loyalty_event;
EXIT;
```

W DBeaverze lub Oracle SQL Developerze utwórz połączenie typu Oracle z parametrami: host `localhost`, port `1521`, typ połączenia **Service name**, nazwa usługi `FREEPDB1`, użytkownik `LOYALTY`, hasło `LoyaltyDev123`. Gotowe zapytania są w [`verify.sql`](verify.sql) oraz katalogu [`workload`](workload).

`rebuild` generuje CSV, usuwa siedem tabel projektu w schemacie `LOYALTY`, tworzy je ponownie i ładuje dane. Każde kolejne uruchomienie zaczyna więc od pustych tabel. Osobne polecenie `generate` tworzy tylko CSV, a `load` odtwarza tabele z istniejących plików. Generator CSV używa biblioteki standardowej Pythona; dostęp do Oracle wymaga `python-oracledb`. Dodatkowych indeksów pod zapytania nie ma; Oracle utrzymuje tylko indeksy wymagane przez `PRIMARY KEY` i `UNIQUE`.

## Mniejsza próbka

```sh
.venv/bin/python generate_data.py rebuild --outdir data-small --customers 2000 --orders 5000 --products 500 --stores 20 --campaigns 15 --seed 42
```

Próbka zastępuje bieżące dane w `LOYALTY`. Przy małej próbce rzadkie przekroje mogą mieć zero wierszy; do weryfikacji transakcji T1–T6 użyj domyślnej skali. CSV i `manifest.json` powstają w katalogu `data/`; katalog jest ignorowany przez Git. Zapytania do ręcznej weryfikacji są w [verify.sql](verify.sql). Okna czasowe zapytań są liczone od `SYSDATE`: T1 i T5 analizują ostatnie 12 pełnych miesięcy, T2–T4 ostatnie 24 pełne miesiące, a T6 zamówienia starsze niż 90 dni. Wygenerowany zbiór obejmuje zamówienia i zdarzenia do 1 października 2026 r. włącznie; każdy klient ma unikalny adres e-mail. Wraz z upływem czasu wyniki ruchomych okien będą się zmieniać.

Implementacje T1–T6 są w katalogu [workload](workload), a pomiar w [benchmark_workload.py](benchmark_workload.py). Benchmark wykonuje jeden przebieg rozgrzewający i trzy mierzone; transakcje zapisujące wycofuje przez `ROLLBACK`. T6 usuwa po 100 kwalifikujących się zamówień w jednej transakcji. Aktualne wyniki znajdują się w [raporcie](raport_danych.md).

Źródło informacji o obrazie Oracle Free: [repozytorium gvenzl/oci-oracle-free](https://github.com/gvenzl/oci-oracle-free/blob/main/README.md).
