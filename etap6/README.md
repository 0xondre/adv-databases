# Etap 6 — automatyczny pomiar T1–T6

Raport z pięciu wykonanych przebiegów znajduje się w `raport.tex`.

Archiwum `etap5/baseline_data.tar.gz` jest przechowywane poza Gitem. Przed pomiarem umieść je w tej ścieżce i rozpakuj do `data/`; skrypt sprawdza sumy SHA-256 archiwum i danych.

Uruchom z katalogu projektu, po zainstalowaniu `requirements.txt` i uruchomieniu Docker Desktop:

```sh
.venv/bin/python etap6/benchmark.py
```

Skrypt wykonuje **pięć pełnych przebiegów**. Każdy przebieg zaczyna się od ponownego utworzenia siedmiu tabel i wczytania identycznych plików CSV z `data/`; przed pierwszą zmianą sprawdza ich sumy SHA-256 względem `etap5/baseline_sha256.txt`. Po załadowaniu zbiera pełne statystyki bez histogramów, aby statystyki optymalizatora były powtarzalne. Następnie przed **każdym** T1–T6 restartuje kontener, więc kolejne zapytanie nie dziedziczy bufora danych ani współdzielonej puli Oracle po poprzednim. Stała data w SQL etapu 5 utrzymuje identyczne okna czasowe. Po T4–T6 następuje `ROLLBACK`; dla spójności wykonywany jest też po odczytach. Każde zapytanie jest wykonywane **jeden raz na przebieg**, bez rozgrzewki. Zmierzony czas obejmuje `execute` oraz pełny odczyt wyników SELECT, ale nie obejmuje `ROLLBACK`, planowania ani restartu. Koszt pochodzi z oszacowanego `EXPLAIN PLAN` i nie jest liczbą milisekund.

Wyniki zapisują się w nowym katalogu `etap6/results/<czas UTC>/`: `runs.csv` zawiera każdą próbę, `summary.csv` ma kolumny `query`, `min_ms`, `max_ms`, `runs`, `cost`, a `plans/passN_T*.txt` zawiera tekstowe plany. Jeśli koszt zmieni się między przebiegami, tabela pokazuje `varies`; szczegóły są w `runs.csv`.

**Uwaga operacyjna:** odtwarzanie tabel usuwa bieżące dane i dodatkowe indeksy w schemacie `LOYALTY`. Użyj projektowej bazy testowej. Restart kontenera czyści pamięć Oracle, ale nie gwarantuje opróżnienia cache systemu gospodarza ani identycznego obciążenia CPU i dysku. Pełny reset `docker compose down -v` usuwałby także wolumen i nie jest potrzebny do przywrócenia stanu tabel; nie jest wykonywany. Ponowne uruchomienie całego skryptu podczas prezentacji przy prowadzącym tworzy osobny katalog wyników.
