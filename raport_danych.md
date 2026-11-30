# Raport: syntetyczne dane programu lojalnościowego

**Grupa B3 — Jędrzej Ciechanowski (273146), Bartosz Iwanicki (273163)**  
**Zakres:** model z etapu 1, transakcje T1–T6 z etapu 2.  
**Silnik:** Oracle Database Free 23 w kontenerze Docker.  
**Data pomiaru:** 25 października 2026 r.; granice zapytań wynikają z `SYSDATE`.  
**Ziarno generatora:** `20261001`.

## 1. Cel i przyjęte założenia

Dane odwzorowują sieć odzieżową w Polsce z klientami, sklepami stacjonarnymi, wariantami SKU, kampaniami, zamówieniami i księgą punktową. Skala zapewnia miliony wierszy w tabelach transakcyjnych oraz wystarczająco dużo obserwacji do grupowania po miesiącu, regionie, kategorii, kanale i kampanii. Okres zamówień trwa od stycznia 2024 do końca 1 października 2026 r. włącznie. Zdarzenia punktowe i znaczniki aktualizacji również kończą się tego dnia; przyszłe `expires_at` określa wyłącznie termin ważności punktów. T1 i T5 korzystają z ostatnich 12 pełnych miesięcy kalendarzowych, T2–T4 z ostatnich 24 pełnych miesięcy, a T6 z granicy 90 dni wstecz. Na dzień pomiaru dane wypełniają te okna; ponieważ zbiór jest statyczny, z czasem liczności zapytań będą się zmieniać.

Każdy produkt to **wariant** modelu. Sześć kolejnych SKU jednego modelu ma wspólną kategorię, kolekcję, płeć docelową i cenę katalogową, ale różne pary rozmiar–kolor. Wartości pieniężne są w PLN, z dokładnością do grosza. Adresy `example.invalid` są jednoznacznie syntetyczne. Daty i identyfikatory nie reprezentują realnych osób ani transakcji.

## 2. Wolumetria wygenerowanego zbioru

| Relacja | Liczba wierszy | Dlaczego taka skala |
|---|---:|---|
| `CUSTOMER` | 400 000 | Duża baza członków programu; pozwala mierzyć nierówną aktywność klientów i percentyle T5. |
| `STORE` | 500 | Sklepy w 16 regionach; 24-miesięczny kalendarz daje rozbudowany ranking T2. |
| `PRODUCT` | 45 000 | 7 500 modeli × 6 wariantów SKU; zapewnia długi ogon bestsellerów. |
| `CAMPAIGN` | 160 | Nakładające się kampanie trzech typów w różnych kanałach. |
| `CUSTOMER_ORDER` | 2 400 000 | Około 64–110 tys. zamówień miesięcznie przez 33 miesiące. |
| `ORDER_LINE` | 6 170 930 | Średnio 2,57 pozycji na zamówienie; dużo zamówień z ≥3 pozycjami dla T1. |
| `LOYALTY_EVENT` | 3 367 731 | Jedno naliczenie za zamówienie, częstsze użycia punktów, wygaśnięcia, korekty i bonusy; o 40,3% więcej wierszy niż zamówień. |
| **Razem** | **12 384 321** | Liczność potwierdzona przez `COUNT(*)` w Oracle. |

Pliki CSV zajmują około 931 MB. Po załadowaniu `USER_SEGMENTS` pokazał około **775 MB tabel** i **251 MB indeksów utrzymywanych dla `PRIMARY KEY` i `UNIQUE`** (alokowane segmenty). Liczby wierszy pochodzą z `data/manifest.json` i zostały potwierdzone przez `COUNT(*)` w Oracle. Dodatkowych indeksów pod zapytania nadal nie ma.

## 3. Rozkłady i uzasadnienie

| Obszar | Mechanizm generatora | Faktyczny wynik i oczekiwanie w SQL |
|---|---|---|
| Rejestracje | Jednostajnie losowany czas od 2022 do sierpnia 2026; identyfikatory rosną z datą. | Każde zamówienie powstaje po rejestracji klienta. Wczesne kohorty mają więcej okazji do zakupów. |
| Aktywność klientów | 55% losowań klienta jest z rozkładu jednostajnego, 45% z potęgowego `u^2,2` wśród zarejestrowanych. | Wielu klientów ma jedno zamówienie, a mniejsza grupa powraca często; daje rozróżnialne rankingi i percentyle. |
| Segment/status | `VIP` początkowo ok. 5,5%; statusy losowane ok. 92/3/5% dla `ACTIVE/SUSPENDED/CLOSED`. | 377 813 `STANDARD`, 22 187 `VIP`; 368 323 aktywnych, 11 876 zawieszonych, 19 801 zamkniętych. T5 może zmienić segment na podstawie wydatków i punktów. |
| Zgoda i profil | Zgoda marketingowa z prawdopodobieństwem 64%; data urodzenia znana w 72%, e-mail u wszystkich klientów, lokalizacja w ok. 90%. | 256 532 zgody `Y`; data urodzenia i lokalizacja mogą mieć wartość NULL. Każdy z 400 000 klientów ma unikalny e-mail. |
| Geografia | Miasta są losowane z wagami ludnościowymi; Warszawa, Kraków i Wrocław mają większy udział. | Regiony mają różną liczbę klientów i sklepów, więc rankingi regionalne nie są identyczne. |
| Sklepy | Wagi formatów 51/29/15/5% (`MALL/STREET/OUTLET/FLAGSHIP`), powierzchnia zależy od formatu, 94% aktywnych. | 267 `MALL`, 148 `STREET`, 72 `OUTLET`, 13 `FLAGSHIP`; 466 aktywnych. Większe sklepy dostają nieco więcej zamówień, lecz obrót na m² pozostaje zróżnicowany. |
| Produkty | Wagi kategorii odpowiadają asortymentowi; model ma 6 wariantów. Cena bazowa jest zależna od kategorii i mnożona przez rozkład lognormalny. | Najwięcej wariantów obuwia (7 860), T-shirtów (7 728) i spodni (7 722); akcesoriów jest 2 154. W obrębie kolekcji wybór SKU jest skośny, więc powstaje top bestsellerów i długi ogon. |
| Kolekcje i sezon | 18% modeli bazowych; pozostałe należą do sezonów 2024–2026. Zamówienie wybiera zwykle kolekcję bieżącą (75%), czasem bazową (15%) lub poprzednią (10%). | Brak sprzedaży produktu przed wprowadzeniem. Kolekcja bazowa ma 8 214 SKU, a wiosna–lato 2026 ma 7 578 SKU. Sezonowość jest widoczna w sprzedaży pozycji. |
| Kampanie | Starty w okresie 2024–2026, czas 14–75 dni, kanał i segment opcjonalny. Zamówienie dostaje najwyżej jedną główną, aktywną i zgodną kanałowo kampanię z prawdopodobieństwem 60%, jeśli kampania pasuje do daty i kanału. | 67 `DISCOUNT`, 37 `SEASON_SALE`, 56 `BONUS_POINTS`; 1 246 606 zamówień ma kampanię. Udział punktowych kampanii daje 169 856 kandydatów do T4 w 24 pełnych miesiącach przed pomiarem. |
| Kalendarz zakupów | Losowanie miesiąca z wagą 1,7 w listopadzie, 1,45 w grudniu, 1,25 w lipcu i 1,2 w styczniu; pozostałe miesiące mają wagę około 1; pojedynczy dzień października ma wagę 1/31. | Zwykły miesiąc ma ok. 64–65 tys. zamówień, listopad ok. 110 tys. i grudzień ok. 94 tys. Dnia 1.10.2026 są 2 157 zamówienia; ostatnie ma czas 23:59:42, a ostatnie zdarzenie 23:59:59. |
| Kanał i status | Kanały losowane 59/25/16% (`STORE/WEB/MOBILE`); statusy 89/7/4% (`COMPLETED/CANCELLED/RETURNED`). | 1 416 082 stacjonarne, 599 133 webowe, 384 785 mobilnych; 2 135 935 ukończonych, 168 213 anulowanych, 95 852 zwrócone. Sklep jest obecny wyłącznie dla `STORE`. |
| Koszyk i kwoty | Liczba pozycji 1–6 z wagami 25/29/23/13/7/3%; ilość 1 szt. w 84%. Cena transakcyjna lekko odbiega od katalogowej. Rabat 10–35% przy kampanii rabatowej, czasem 5–20% bez niej. | Średnio 2,57 pozycji na zamówienie; **1 105 179** koszyków mają ≥3 pozycje. Kwoty nagłówka są sumami pozycji; `net = gross − discount` dokładnie co do grosza. |
| Punkty | Zrealizowana pozycja daje `floor(line_net/10 PLN)` punktów; anulowana lub zwrócona daje zero. Za zrealizowany zakup powstaje najwyżej jedno naliczenie `EARN/ORDER` równe sumie punktów pozycji. Przy saldzie co najmniej 30 punktów klient może użyć 30, 50, 75 lub 100 punktów z prawdopodobieństwem 70%; obciążenie księguje się przed naliczeniem za bieżący zakup. Rzadziej występują `EXPIRE` i `ADJUST`. | 2 135 935 `EARN/ORDER`, 91 490 `EARN/CAMPAIGN`, 1 118 315 `REDEEM`, 13 452 `EXPIRE`, 8 539 `ADJUST`. `LOYALTY_EVENT` ma 1,403 wiersza na zamówienie; kontrola jednego naliczenia i zgodności z sumą punktów pozycji zwróciła zero naruszeń. |

Losowe dane nie są próbką statystyczną rzeczywistych klientów. Rozkłady służą ćwiczeniu zapytań i analizie planów wykonania; dodatkowe indeksy będą przedmiotem późniejszego etapu. W szczególności ceny, koszty oraz zgody marketingowe są fikcyjne. `customer_segment` przechowuje stan bieżący, więc T3 nie odtwarza historycznego segmentu klienta na dzień kampanii — to ograniczenie modelu źródłowego.

## 4. Oczekiwane wartości atrybutów

| Relacja | Atrybuty i semantyka danych |
|---|---|
| `CUSTOMER` | `customer_id`: kolejny PK; `registered_at`: data rejestracji; `birth_date`: 18–72 lat przed rejestracją lub NULL; `city`, `region_code`: polska lokalizacja lub NULL; `customer_segment`: `STANDARD/VIP`; `marketing_consent`: `Y/N`; `account_status`: `ACTIVE/SUSPENDED/CLOSED`; `email`: obowiązkowy, unikalny adres fikcyjny; `updated_at`: nie wcześniejszy od rejestracji. |
| `STORE` | `store_id`: PK; `store_code`: unikalny kod PL; `city`, `region_code`: lokalizacja; `store_format`: jeden z czterech formatów; `floor_area_m2`: dodatnia powierzchnia lub NULL; `opened_on`: data otwarcia; `is_active`: `Y/N`; `updated_at`: data stanu rekordu. |
| `PRODUCT` | `product_id`: PK wariantu; `sku`: unikalny; `product_name`: wspólna nazwa sześciu wariantów; `category`, `brand`, `product_size`, `color`, `material`, `collection_name`, `target_gender`: cechy odzieżowe, przy czym `brand` i `material` mogą być NULL; `list_price`: dodatnia cena; `unit_cost`: koszt niższy od ceny lub NULL; `introduced_on`: data wprowadzenia; `product_status`: `ACTIVE/OUT_OF_SEASON/DISCONTINUED`; `updated_at`: data stanu rekordu. |
| `CAMPAIGN` | `campaign_id`, `campaign_code`: PK i unikalny kod; `campaign_name`: czytelna nazwa; `campaign_type`: `DISCOUNT/SEASON_SALE/BONUS_POINTS`; `channel`: `APP/EMAIL/WEB/IN_STORE`; `starts_at`, `ends_at`: zamknięty początek i otwarty koniec; `budget`: dodatnia kwota lub NULL; `target_segment`: `STANDARD/VIP` lub NULL; `updated_at`: data modyfikacji. |
| `CUSTOMER_ORDER` | `order_id`: PK; `customer_id`: właściciel; `store_id`: FK dla kanału `STORE`, NULL online; `campaign_id`: opcjonalna główna kampania; `ordered_at`: czas zakupu; `order_channel`, `order_status`: wartości kontrolowane CHECK; `currency_code`: zawsze `PLN`; `gross_amount`, `discount_amount`, `net_amount`: sumy pozycji w PLN; `updated_at`: późniejszy od zakupu. |
| `ORDER_LINE` | `(order_id,line_no)`: złożony PK; `product_id`: zakupiony wariant; `quantity`: 1–4 szt.; `unit_price`: cena historyczna za sztukę; `discount_amount`: rabat pozycji; `line_net_amount`: `quantity × unit_price − discount_amount`; `points_earned`: zero dla zamówień anulowanych i zwróconych, nieujemne dla zrealizowanych; `updated_at`: czas zapisu pozycji. |
| `LOYALTY_EVENT` | `event_id`: PK; `customer_id`: właściciel salda; `order_id`: FK lub NULL przy wygaśnięciu i ręcznej korekcie; `event_at`: czas księgowania; `event_type`: `EARN/REDEEM/EXPIRE/ADJUST`; `points_delta`: dodatnie dla naliczeń, ujemne dla użycia i wygaśnięcia, dowolny niezerowy znak dla korekty; `source`: `ORDER/CAMPAIGN/MANUAL/EXPIRATION`; `description`: opis; `expires_at`: termin przyznanych punktów lub NULL. |

## 5. Spójność i weryfikacja SQL

Generator zapisuje najpierw wymiary, potem nagłówki, pozycje i zdarzenia. `rebuild` generuje CSV i odtwarza siedem tabel w schemacie `LOYALTY`; `load` odtwarza je z istniejących plików. Wstawianie odbywa się partiami po 5 000 wierszy, a po zakończeniu zbierane są statystyki optymalizatora. Powtarzalne odtwarzanie sprawdzono na tymczasowym schemacie: dwa kolejne uruchomienia z 2 000 i 3 000 zamówień zostawiły wyłącznie 3 000 zamówień; schemat testowy usunięto. Klucze obce, unikalności i CHECK są w DDL. Dodatkowa walidacja w Pythonie/SQL sprawdza reguły wielowierszowe, których prosty CHECK nie obejmuje: suma pozycji równa kwotom nagłówka, właściciel zdarzenia zgodny z właścicielem zamówienia, rejestracja przed zakupem, czas zamówienia wewnątrz kampanii oraz jedno zbiorcze naliczenie punktów za zamówienie. Wszystkie liczniki naruszeń w Oracle wyniosły **0**.

Plik [`verify.sql`](verify.sql) zawiera zapytania do policzenia liczności, rozkładów i naruszeń. `generate_data.py validate` wykonuje podstawowe testy bezpośrednio w Oracle. W szczególności warto sprawdzić:

```sql
SELECT COUNT(*) FROM customer_order WHERE net_amount <> gross_amount - discount_amount;
SELECT COUNT(*) FROM order_line WHERE line_net_amount <> quantity * unit_price - discount_amount;
SELECT COUNT(*) FROM customer_order o JOIN campaign c ON c.campaign_id=o.campaign_id
 WHERE o.ordered_at<c.starts_at OR o.ordered_at>=c.ends_at;
```

Każde z powyższych zapytań zwróciło zero. Przy uruchomieniu 25.10.2026 w Oracle stwierdzono **7 804** zamówienia kwalifikujące się do T6 i **169 856** zamówień kwalifikujących się do bonusu T4. T6 usuwa w jednym wykonaniu pierwsze **100** z nich; w pomiarze było to **285** pozycji i **100** nagłówków. Dla T1 jest **363 781** zrealizowanych zamówień w jego oknie czasowym, które mają co najmniej trzy pozycje. T2 obejmuje **466** aktywnych sklepów i **280 465** par sklep–dzień ze sprzedażą. Dla T3 **112** kampanii w zadanym oknie mają uczestników zrealizowanych zakupów. **67** klientów ma saldo powyżej 3 000 punktów, a warunek górnych 5% wydatków daje T5 szerszą grupę. Generator i zapytania kontrolne nie modyfikują danych; benchmark wycofuje każdą próbę T4–T6.

## 6. Pomiar T1–T6 w Oracle bez dodatkowych indeksów

Granice czasu w SQL są ruchome. T1 i T5 używają przedziału `[ADD_MONTHS(TRUNC(SYSDATE,'MM'), -12), TRUNC(SYSDATE,'MM'))`, a T2–T4 analogicznego przedziału 24 miesięcy. T5 uznaje ostatni zakup starszy niż sześć miesięcy za brak aktywności, T6 wybiera zamówienia sprzed ponad 90 dni. T4 zapisuje bieżący czas naliczenia i termin wygaśnięcia po 12 miesiącach. Kalendarz T2 ma tyle dni, ile wynika z długości tego okresu, również w roku przestępnym.

Zapytania i transakcje zapisano w katalogu [`workload`](workload). Pomiar T1–T6 wykonano 25.10.2026 skryptem [`benchmark_workload.py`](benchmark_workload.py) na lokalnym Oracle w Dockerze: jeden przebieg rozgrzewający i trzy mierzone. Czas obejmuje wykonanie SQL oraz pobranie wyników dla `SELECT`; dla T4–T6 obejmuje instrukcje DML, ale nie późniejszy `ROLLBACK`. Każda próba zapisująca została wycofana. T6 działa partiami po 100 nagłówków, więc do opróżnienia całej kolejki trzeba uruchomić ją wielokrotnie.

| Transakcja | Zwrócone/zmienione wiersze | Czasy prób [ms] | Mediana [ms] | Próg 1 s? |
|---|---:|---|---:|---|
| T1 — ranking klientów | 480 | 3 859,0; 3 769,2; 3 743,0 | 3 769,2 | Tak |
| T2 — rekordowe dni sklepów | 48 | 1 911,3; 1 916,3; 1 874,1 | 1 911,3 | Tak |
| T3 — efekt kampanii | 47 | 6 423,7; 6 452,7; 5 755,6 | 6 423,7 | Tak |
| T4 — naliczenie bonusów | 169 856 | 1 358,3; 1 341,6; 1 458,8 | 1 358,3 | Tak |
| T5 — przeliczenie segmentów | 26 905 | 4 515,8; 4 280,8; 4 606,6 | 4 515,8 | Tak |
| T6 — usunięcie partii | 285 pozycji i 100 nagłówków | 7 212,5; 7 041,6; 8 407,2 | 7 212,5 | Tak |

**Wniosek:** każda z T1–T6 przekroczyła sekundę we wszystkich trzech zmierzonych próbach. Najszybsza była T4: jej najkrótsza próba trwała **1 341,6 ms**. T2 trwa około 1,9 sekundy dzięki 24-miesięcznemu kalendarzowi i 500 sklepom. Pełna partia T6 kończy się w około 7–8 sekund. Próby wycofano przez `ROLLBACK`; kontrola liczności i spójności potwierdziła brak zmian w bazie. Czasy zależą od sprzętu, pamięci podręcznej i obciążenia, więc próg należy ponownie sprawdzić w docelowym środowisku.

## 7. Skrypt tworzący tabele w Oracle

Poniższy DDL jest identyczny z plikiem [`schema.sql`](schema.sql). Zbiór załadowano do jedynego schematu projektu `LOYALTY` w bazie `FREEPDB1`; stare schematy `LOYALTY` i `LOYALTY_BIG` zostały usunięte przed ponownym utworzeniem `LOYALTY`.

```sql
CREATE TABLE customer (
  customer_id NUMBER(12) PRIMARY KEY,
  registered_at TIMESTAMP NOT NULL,
  birth_date DATE,
  city VARCHAR2(80),
  region_code VARCHAR2(20),
  customer_segment VARCHAR2(20) NOT NULL,
  marketing_consent CHAR(1) NOT NULL,
  account_status VARCHAR2(16) NOT NULL,
  email VARCHAR2(254) NOT NULL UNIQUE,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_customer_segment CHECK (customer_segment IN ('STANDARD','VIP')),
  CONSTRAINT ck_customer_consent CHECK (marketing_consent IN ('Y','N')),
  CONSTRAINT ck_customer_status CHECK (account_status IN ('ACTIVE','SUSPENDED','CLOSED')),
  CONSTRAINT ck_customer_dates CHECK (updated_at >= registered_at)
);

CREATE TABLE store (
  store_id NUMBER(10) PRIMARY KEY,
  store_code VARCHAR2(20) NOT NULL UNIQUE,
  city VARCHAR2(80) NOT NULL,
  region_code VARCHAR2(20) NOT NULL,
  store_format VARCHAR2(20) NOT NULL,
  floor_area_m2 NUMBER(8,2),
  opened_on DATE NOT NULL,
  is_active CHAR(1) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_store_format CHECK (store_format IN ('MALL','STREET','OUTLET','FLAGSHIP')),
  CONSTRAINT ck_store_active CHECK (is_active IN ('Y','N')),
  CONSTRAINT ck_store_area CHECK (floor_area_m2 > 0)
);

CREATE TABLE product (
  product_id NUMBER(12) PRIMARY KEY,
  sku VARCHAR2(32) NOT NULL UNIQUE,
  product_name VARCHAR2(160) NOT NULL,
  category VARCHAR2(60) NOT NULL,
  brand VARCHAR2(80),
  product_size VARCHAR2(12) NOT NULL,
  color VARCHAR2(40) NOT NULL,
  material VARCHAR2(80),
  collection_name VARCHAR2(60) NOT NULL,
  target_gender VARCHAR2(16),
  list_price NUMBER(10,2) NOT NULL,
  unit_cost NUMBER(10,2),
  introduced_on DATE NOT NULL,
  product_status VARCHAR2(16) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_product_price CHECK (list_price > 0 AND (unit_cost IS NULL OR (unit_cost >= 0 AND unit_cost <= list_price))),
  CONSTRAINT ck_product_status CHECK (product_status IN ('ACTIVE','DISCONTINUED','OUT_OF_SEASON')),
  CONSTRAINT ck_product_gender CHECK (target_gender IN ('WOMEN','MEN','KIDS','UNISEX'))
);

CREATE TABLE campaign (
  campaign_id NUMBER(10) PRIMARY KEY,
  campaign_code VARCHAR2(30) NOT NULL UNIQUE,
  campaign_name VARCHAR2(120) NOT NULL,
  campaign_type VARCHAR2(24) NOT NULL,
  channel VARCHAR2(20) NOT NULL,
  starts_at TIMESTAMP NOT NULL,
  ends_at TIMESTAMP NOT NULL,
  budget NUMBER(12,2),
  target_segment VARCHAR2(20),
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_campaign_type CHECK (campaign_type IN ('DISCOUNT','SEASON_SALE','BONUS_POINTS')),
  CONSTRAINT ck_campaign_channel CHECK (channel IN ('APP','EMAIL','WEB','IN_STORE')),
  CONSTRAINT ck_campaign_dates CHECK (ends_at > starts_at),
  CONSTRAINT ck_campaign_budget CHECK (budget >= 0),
  CONSTRAINT ck_campaign_segment CHECK (target_segment IN ('STANDARD','VIP'))
);

CREATE TABLE customer_order (
  order_id NUMBER(14) PRIMARY KEY,
  customer_id NUMBER(12) NOT NULL REFERENCES customer(customer_id),
  store_id NUMBER(10) REFERENCES store(store_id),
  campaign_id NUMBER(10) REFERENCES campaign(campaign_id),
  ordered_at TIMESTAMP NOT NULL,
  order_channel VARCHAR2(16) NOT NULL,
  order_status VARCHAR2(16) NOT NULL,
  currency_code CHAR(3) NOT NULL,
  gross_amount NUMBER(12,2) NOT NULL,
  discount_amount NUMBER(12,2) NOT NULL,
  net_amount NUMBER(12,2) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_order_channel CHECK (order_channel IN ('STORE','WEB','MOBILE')),
  CONSTRAINT ck_order_status CHECK (order_status IN ('COMPLETED','CANCELLED','RETURNED')),
  CONSTRAINT ck_order_amount CHECK (gross_amount >= 0 AND discount_amount >= 0 AND net_amount = gross_amount - discount_amount),
  CONSTRAINT ck_order_store CHECK ((order_channel = 'STORE' AND store_id IS NOT NULL) OR (order_channel IN ('WEB','MOBILE') AND store_id IS NULL)),
  CONSTRAINT ck_order_dates CHECK (updated_at >= ordered_at)
);

CREATE TABLE order_line (
  order_id NUMBER(14) NOT NULL,
  line_no NUMBER(5) NOT NULL,
  product_id NUMBER(12) NOT NULL REFERENCES product(product_id),
  quantity NUMBER(5) NOT NULL,
  unit_price NUMBER(10,2) NOT NULL,
  discount_amount NUMBER(10,2) NOT NULL,
  line_net_amount NUMBER(12,2) NOT NULL,
  points_earned NUMBER(10) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT pk_order_line PRIMARY KEY (order_id,line_no),
  CONSTRAINT fk_order_line_order FOREIGN KEY (order_id)
    REFERENCES customer_order(order_id) ON DELETE CASCADE,
  CONSTRAINT ck_line_amount CHECK (line_no > 0 AND quantity > 0 AND unit_price > 0 AND discount_amount >= 0 AND line_net_amount = quantity * unit_price - discount_amount AND points_earned >= 0)
);

CREATE TABLE loyalty_event (
  event_id NUMBER(16) PRIMARY KEY,
  customer_id NUMBER(12) NOT NULL REFERENCES customer(customer_id),
  order_id NUMBER(14) REFERENCES customer_order(order_id),
  event_at TIMESTAMP NOT NULL,
  event_type VARCHAR2(20) NOT NULL,
  points_delta NUMBER(10) NOT NULL,
  source VARCHAR2(24) NOT NULL,
  description VARCHAR2(240),
  expires_at TIMESTAMP,
  CONSTRAINT ck_event_type CHECK (event_type IN ('EARN','REDEEM','EXPIRE','ADJUST')),
  CONSTRAINT ck_event_source CHECK (source IN ('ORDER','CAMPAIGN','MANUAL','EXPIRATION')),
  CONSTRAINT ck_event_sign CHECK ((event_type = 'EARN' AND points_delta > 0) OR (event_type IN ('REDEEM','EXPIRE') AND points_delta < 0) OR (event_type = 'ADJUST' AND points_delta <> 0)),
  CONSTRAINT ck_event_expiry CHECK (expires_at IS NULL OR expires_at > event_at)
);
```
