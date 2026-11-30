from pathlib import Path
root=Path(__file__).parent
specs=[
('T1','Miesięczna sprzedaż bestsellerów','2353439425','744K','3455K',r'''Dwa odczyty \texttt{CUSTOMER\_ORDER} i \texttt{ORDER\_LINE} tworzą kosztowną część planu. Predykat zakresowy \texttt{ORDERED\_AT} występuje jako \texttt{filter} przy pełnym skanie (Id 14 i 19). Porównanie miesiąca w złączeniu używa \texttt{TRUNC(ORDERED\_AT,\,'MM')} (Id 9). Indeks funkcyjny na tej funkcji jest kandydatem do sprawdzenia; do zakresu 24 miesięcy bardziej naturalny jest indeks na surowej dacie.'''),
('T2','Dni rekordowej sprzedaży sklepów','1741567176','21131','12',r'''Sprzedaż dzienna opiera się na pełnym skanie \texttt{CUSTOMER\_ORDER} (Id 15). Warunki kanału, statusu i przedziału dat są filtrami. Kalendarz daje 1094 dni, a \texttt{TRUNC(ORDERED\_AT)} tworzy klucz agregacji po dniu. Funkcyjny indeks dzienny może być testowany osobno; jego użycie nie wynika automatycznie z samej agregacji.'''),
('T3','Efekt kampanii','1894312334','29147','1',r'''Zakres \texttt{STARTS\_AT} filtruje pełny skan małej tabeli \texttt{CAMPAIGN} (Id 3). \texttt{CUSTOMER\_ORDER} jest czytane pełnym skanem co najmniej w dwóch gałęziach (Id 9 i 24), a pozycje zamówień przez \texttt{PK\_ORDER\_LINE} (Id 28). Warunki \texttt{ORDERED\_AT} są zapisane bez funkcji na kolumnie i mogą być podstawą testów indeksów złożonych.'''),
('T4','Naliczenie punktów bonusowych','720108153','53374','1',r'''Plan \texttt{INSERT ... SELECT} skanuje \texttt{LOYALTY\_EVENT} w dwóch częściach: sprawdzeniu istniejących bonusów i agregacji przyznanych punktów (Id 18 i 26). Zakres \texttt{ENDS\_AT} jest filtrem na \texttt{CAMPAIGN} (Id 16). \texttt{MAX(EVENT\_ID)} korzysta z indeksu klucza głównego (Id 3). Ta metoda przydziału identyfikatorów nie jest bezpieczna dla równoległych sesji; docelowo potrzebna jest sekwencja.'''),
('T5','Przeliczenie segmentów klientów','2415953611','89117','184K',r'''Plan aktualizacji skanuje \texttt{CUSTOMER}, \texttt{ORDER\_LINE}, \texttt{CUSTOMER\_ORDER} oraz \texttt{LOYALTY\_EVENT}. Zakres ostatnich 12 miesięcy jest filtrem na \texttt{ORDERED\_AT} (Id 12); drugi skan zamówień (Id 20) liczy ostatni zakup bez ograniczenia daty. Agregacje i percentyle mogą dominować nawet po dodaniu indeksu daty.'''),
('T6','Usunięcie kwalifikujących się zamówień','459810760','26385','12895',r'''Pojedynczy \texttt{DELETE} usuwa zamówienia, a klucz obcy \texttt{ORDER\_LINE.ORDER\_ID} z \texttt{ON DELETE CASCADE} usuwa ich pozycje. Plan skanuje zamówienia i zdarzenia. Warunek „wszystkie zamówienia klienta” jest sprawdzany w agregacji \texttt{HAVING} (Id 4), więc próg daty nie stanowi prostego ograniczenia skanu zamówień. Koszt planu nie obejmuje wprost całego kosztu kaskadowego usuwania pozycji.''')]
interpretations = {
    'T1': '\\paragraph{Wnioski z planu}\nOracle dwukrotnie skanuje \\texttt{CUSTOMER\\_ORDER} i \\texttt{ORDER\\_LINE}, a wyniki łączy metodą \\texttt{HASH JOIN}. Duża część kosztu wynika z agregacji oraz kilku sortowań potrzebnych funkcjom analitycznym; plan szacuje dla nich setki megabajtów przestrzeni tymczasowej. Warunek ostatnich 12 miesięcy i ograniczenie rankingu są nakładane dopiero na wynik obliczeń, dlatego nie zmniejszają pracy wcześniejszych etapów. W pierwszej kolejności warto porównać zwykły indeks daty ze skanem pełnym, pamiętając, że sam indeks nie wyeliminuje sortowań.',
    'T2': '\\paragraph{Wnioski z planu}\nOracle skanuje \\texttt{CUSTOMER\\_ORDER} i agreguje sprzedaż do poziomu sklepu oraz dnia. Iloczyn kalendarza i aktywnych sklepów jest zamierzony, ponieważ pozwala uwzględnić dni bez sprzedaży, choć raport planu sygnalizuje połączenie kartezjańskie. Wynik pośredni jest materializowany i ponownie odczytywany dla kilku obliczeń rankingowych. Indeks po kanale, statusie i dacie należy sprawdzić pomiarem, ponieważ szeroki przedział dat może nadal sprzyjać pełnemu skanowi.',
    'T3': '\\paragraph{Wnioski z planu}\nPełny skan niewielkiej tabeli \\texttt{CAMPAIGN} ma niski koszt, więc indeks daty kampanii nie jest pierwszym kandydatem. Większą pracę powodują dwa odczyty \\texttt{CUSTOMER\\_ORDER}, potrzebne do wyznaczenia uczestników i ich sprzedaży. Dla pozycji zamówień Oracle używa już zakresowego skanu indeksu \\texttt{PK\\_ORDER\\_LINE}. Najbardziej uzasadnione do testu są osobne indeksy \\texttt{(CAMPAIGN\\_ID, ORDERED\\_AT)} i \\texttt{(CUSTOMER\\_ID, ORDERED\\_AT)} na zamówieniach.',
    'T4': '\\paragraph{Wnioski z planu}\nPlan sprawdza brak wcześniejszego bonusu przez \\texttt{HASH JOIN ANTI}, a następnie agreguje punkty już przyznane kampaniom. Obie części czytają \\texttt{LOYALTY\\_EVENT} pełnym skanem, dlatego indeks po \\texttt{ORDER\\_ID}, \\texttt{EVENT\\_TYPE} i \\texttt{SOURCE} jest ważnym kandydatem. Odczyt maksymalnego \\texttt{EVENT\\_ID} korzysta już z indeksu klucza głównego, więc nowy indeks nie jest tam potrzebny. Szacowany jeden wiersz na początku planu nie jest pomiarem liczby faktycznie dodanych zdarzeń.',
    'T5': '\\paragraph{Wnioski z planu}\nPlan osobno agreguje wydatki, saldo punktów i datę ostatniego zakupu, wykonując pełne skany dużych tabel. Dwa sortowania okienkowe są potrzebne do wyznaczenia progów percentylowych w regionach. Filtr ostatnich 12 miesięcy znajduje się przy skanie zamówień, ale drugi odczyt tej tabeli obejmuje całą historię zakupów. Indeks daty albo indeks \\texttt{(CUSTOMER\\_ID, ORDERED\\_AT)} może zmienić dostęp do danych, lecz nie usunie kosztu agregacji i percentyli.',
    'T6': '\\paragraph{Wnioski z planu}\nOracle skanuje klientów, zamówienia i zdarzenia, aby wyznaczyć klientów spełniających warunek dotyczący wszystkich ich zamówień. Próg 90 dni jest sprawdzany wewnątrz agregacji \\texttt{HAVING}, więc indeks samej daty nie daje prostego dostępu zakresowego. Indeksy po \\texttt{CUSTOMER\\_ORDER.CUSTOMER\\_ID} i \\texttt{LOYALTY\\_EVENT.ORDER\\_ID} są kandydatami do porównania dla złączeń i kontroli powiązań. Plan \\texttt{EXPLAIN PLAN} nie pokazuje rzeczywistej liczby pozycji usuniętych przez \\texttt{ON DELETE CASCADE}; trzeba to zmierzyć przy wykonaniu z \\texttt{ROLLBACK}.',
}
parts=[r'''\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[polish]{babel}
\usepackage{geometry}
\usepackage{pdflscape}
\usepackage{xcolor}
\usepackage{listings}
\usepackage{hyperref}
\geometry{margin=2cm}
\hypersetup{colorlinks=true,linkcolor=blue}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\lstdefinestyle{sql}{basicstyle=\ttfamily\footnotesize,breaklines=true,columns=fullflexible,keepspaces=true,frame=single,showstringspaces=false}
\lstdefinestyle{plan}{basicstyle=\ttfamily\scriptsize,breaklines=true,columns=fixed,keepspaces=true,frame=single,showstringspaces=false}
\begin{document}
\begin{center}
{\Large\bfseries Zaawansowane Bazy Danych}\\[3pt]
Grupa B3\\
Jędrzej Ciechanowski (273146), Bartosz Iwanicki (273163)\\[8pt]
{\LARGE\bfseries System lojalnościowy odzieżowej sieci handlowej}\\[3pt]
{\large Etap 5: zapytania i plany wykonania}
\end{center}

\section*{Założenia i metoda}
Dokument rozwija zapytania T1--T6 z etapu 4. Wszystkie odwołania do \texttt{SYSDATE} i \texttt{SYSTIMESTAMP} zastąpiono stałą datą odniesienia 1 października 2026 r. Okna miesięczne kończą się przed tą datą. Dzięki temu późniejsze porównanie planów będzie dotyczyć tego samego zakresu danych. Data ta nie jest funkcją na kolumnie tabeli: predykat \texttt{ORDERED\_AT >= ...} pozostaje zakresem na surowej kolumnie.

Plany pobrano przez \texttt{EXPLAIN PLAN} oraz \texttt{DBMS\_XPLAN.DISPLAY} z opcją \texttt{TYPICAL +PREDICATE +ALIAS +NOTE}. Są to plany oszacowane, nie pomiary rzeczywistego wykonania. Nie uruchamiano instrukcji modyfikujących dane. Oracle Free 23.26.3.0.0; statystyki siedmiu tabel z 25 października 2026 r. W bazie są tylko indeksy wynikające z kluczy głównych i ograniczeń \texttt{UNIQUE}. Oszacowany koszt jest jednostką optymalizatora, nie czasem w sekundach.

\section*{Stały stan bazy danych}
Punktem odniesienia jest zrzut siedmiu plików CSV i \texttt{manifest.json} w archiwum \texttt{baseline\_data.tar.gz}. Generator użył ziarna \texttt{20261001}; zbiór zawiera 400~000 klientów, 2~400~000 zamówień i 6~170~930 pozycji. Plik \texttt{baseline\_sha256.txt} utrwala sumy SHA-256 schematu, manifestu i każdego CSV. Przed porównaniem należy sprawdzić sumy, odtworzyć tabele i sprawdzić ich liczności:
\begin{lstlisting}[style=sql]
tar -xzf etap5/baseline_data.tar.gz -C data
.venv/bin/python etap5/verify_baseline.py
docker compose up -d --wait
.venv/bin/python generate_data.py load --outdir data
.venv/bin/python etap5/verify_baseline.py --db
.venv/bin/python etap5/collect_plans.py
\end{lstlisting}
\texttt{load} usuwa i tworzy ponownie siedem tabel projektu, wczytuje dokładnie te same CSV oraz zbiera statystyki. Usuwa tym samym indeksy dodane na próbę. Dla każdego wariantu należy najpierw zebrać nowy plan bazowy po odtworzeniu danych, następnie utworzyć jeden testowany indeks i ponownie zebrać plan. Podczas pomiarów zapisy T4--T6 należy wycofywać poleceniem \texttt{ROLLBACK}; nie wykonywać \texttt{COMMIT}. Kontrola liczności po pomiarze wykrywa część przypadkowych zmian, a pełny reset z zamrożonych CSV przywraca dokładnie stan wyjściowy. Archiwum i plik sum kontrolnych trzeba zachować razem z raportem.

\section*{Punkt odniesienia do przyszłego porównania}
\begin{center}
\begin{tabular}{lllll}
\hline
Instrukcja & Hash planu & Koszt & Wiersze szac. & Główne źródła kosztu\\
\hline
T1 & 2353439425 & 744K & 3455K & zamówienia, pozycje, analityka\\
T2 & 1741567176 & 21131 & 12 & zamówienia, kalendarz\\
T3 & 1894312334 & 29147 & 1 & zamówienia, złączenia\\
T4 & 720108153 & 53374 & 1 & zamówienia, zdarzenia\\
T5 & 2415953611 & 89117 & 184K & agregacje, percentyle\\
T6 & 459810760 & 26385 & 12895 & zamówienia, zdarzenia\\
\hline
\end{tabular}
\end{center}

\section*{Predykaty i kandydaci na indeksy}
W sekcji \texttt{Predicate Information} planu \texttt{access} oznacza warunek użyty do dostępu lub złączenia, a \texttt{filter} warunek sprawdzany po odczycie. Kluczowe filtry zakresowe na \texttt{ORDERED\_AT}, \texttt{STARTS\_AT} i \texttt{ENDS\_AT} nie nakładają funkcji na kolumnę. Można dla nich testować zwykłe indeksy, np. \texttt{(ORDER\_STATUS, ORDERED\_AT)} lub \texttt{(ORDER\_CHANNEL, ORDER\_STATUS, ORDERED\_AT)}.

Wyrażenia \texttt{TRUNC(ORDERED\_AT, 'MM')} w T1 oraz \texttt{TRUNC(ORDERED\_AT)} w T2 są kandydatami na indeksy funkcyjne. Indeks funkcyjny ma sens wtedy, gdy predykat lub złączenie korzysta z tego samego wyrażenia. Samo zastąpienie \texttt{SYSDATE} stałą nie tworzy potrzeby indeksu funkcyjnego; usuwa zmienność granic przedziału. Dla zakresu dat na oryginalnej kolumnie należy porównać zwykły indeks z pełnym skanem. Proponowane DDL w pliku \texttt{index\_candidates.sql} nie zostało wykonane, aby zachować plan bazowy.

\section*{Uwaga do T6}
Klucz obcy \texttt{FK\_ORDER\_LINE\_ORDER} ma opcję \texttt{ON DELETE CASCADE}. T6 jest jedną instrukcją \texttt{DELETE}; Oracle usuwa odpowiadające pozycje zamówień automatycznie. Zamówienia powiązane z \texttt{LOYALTY\_EVENT} nadal nie są usuwane, ponieważ wyklucza je warunek zapytania, a ten drugi klucz obcy nie ma kaskady. Dla istniejącej bazy zmianę ograniczenia zapisano w \texttt{migrate\_cascade.sql}. Zmiana definicji ograniczenia nie zmienia danych w tabelach.
''']
for name,title,hashv,cost,rows,analysis in specs:
    sql=(root/'sql'/f'{name}.sql').read_text().strip()
    plan=(root/'plans'/f'{name}.txt').read_text().strip()
    commit_note = r'Po pomyślnym wykonaniu poza pomiarem: \texttt{COMMIT;}' if name in ('T4', 'T5', 'T6') else ''
    parts.append(f'\\clearpage\n\\section*{{{name}. {title}}}\n{analysis}\n\\subsection*{{Zapytanie}}\n\\begin{{lstlisting}}[style=sql]\n{sql}\n\\end{{lstlisting}}\n{commit_note}\n\\subsection*{{Plan zapytania i predykaty}}\n\\begin{{landscape}}\n\\begin{{lstlisting}}[style=plan]\n{plan}\n\\end{{lstlisting}}\n\\end{{landscape}}\n\n{interpretations[name]}\n')
parts.append(r'''\section*{Powtórzenie pomiaru}
Plik \texttt{collect\_plans.py} ponownie zbiera plany z bieżącej bazy bez wykonywania zapytań. Przy porównaniu po utworzeniu jednego indeksu należy odnotować DDL, statystyki, hash planu, koszt, szacowane wiersze, sposób dostępu i predykaty. Do oceny rzeczywistej wydajności potrzebny jest osobny pomiar wykonania z \texttt{DBMS\_XPLAN.DISPLAY\_CURSOR(..., 'ALLSTATS LAST')} po bezpiecznym wykonaniu zapytania.
\end{document}
''')
(root/'main.tex').write_text('\n'.join(parts))
print('main.tex',sum(len(p) for p in parts),'chars')
