# PMT Planer — aplikacja webowa (budowa wersji finalnej)

Zasady od właściciela: silnik liczenia delegacji przenosimy W CAŁOŚCI z programu (nic nie zmieniamy);
NIE wypuszczamy na GitHub do czasu testów i zielonego światła (nie commitować, nie pushować, nie tworzyć PR);
bez płatnych rozwiązań; nr rejestracyjnych nie wprowadzamy; bez zbędnych informacji; jeden ekran bez przewijania;
przełożony = „Kierownik regionu" (nazwisko tylko z menedzer.txt/PMT_MENEDZER, nigdy w kodzie); PESEL tylko po stronie klienta;
sekretów (sekret.txt, pmt_kod.txt, PMT_SEKRET) nigdy do plików ani do repo.
Wygląd: makieta w ../scratchpad .../proto/i/final (Ciekłe szkło: bento + zorza; motywy Noc/Dzień) — wzorzec wyglądu.

## Architektura (zdecydowana)
- Silnik = ORYGINALNY kod Pythona z PMT_Delegacje.py, wyciągnięty DOSŁOWNIE narzędziem narzedzia/wyciagnij_silnik.py
  do silnik/pmt_silnik.py (AST: tylko węzły bez PyQt6, plus wywołania inicjalizujące moduł). Nie edytować ręcznie.
- Uruchamiany w przeglądarce przez Pyodide (Python 3.13 w WebAssembly) w Web Workerze; PDF-y: fpdf2 + Pillow + fonttools
  (paczki w vendor/paczki, czcionki Liberation Sans w silnik/fonty — metrycznie jak Arial; silnik szuka ich w tych samych ścieżkach co na Linuksie).
- Warstwa „host" (nie silnik): silnik/boot.py — sztuczki środowiskowe (HTTPSConnection, urlopen przez synchroniczny XHR w workerze,
  trwały dysk IDBFS dla cache'ów ~/.pmt_*.json) + silnik/most.py — odpowiednik GeneratorThread.run / _dane_do_generacji (klej, nie rachunek).
- Zgodność: testy/zgodnosc_silnika.py (oryginał kontra wyciąg: bajt w bajt), testy/pyodide_zgodnosc.mjs (niezmienniki w Pyodide).
  UWAGA ZNANA: wynik silnika zależy od ostatniego bitu funkcji matematycznych (glibc/musl/MSVC) — te same dane dają na różnych
  platformach INNY dobór miejscowości, ale ZAWSZE tę samą kwotę co do grosza, liczbę dni i limity. Nie do uniknięcia także między Windows a Linux.

## Stan (aktualizacja po pierwszej kompletnej wersji testowej)
- [x] wyciąg silnika (241 węzłów) identyczny z oryginałem na 3 scenariuszach (testy/zgodnosc_silnika.py)
- [x] silnik w Pyodide: generuj_trasy + generuj_pdfy; most.py/boot.py/worker/API; testy/silnik_przegladarka.js
- [x] interfejs z makiety „Ciekłe szkło" na prawdziwych danych: przed generowaniem (kwota, tryb, silnik, dni wolne w kalendarzu), generowanie
      z przerwaniem, miesiąc (kalendarz, kurtyna, dzień z trasą, dokumenty, kontrola, termin), Moje dane, nawigacja miesięcy, od nowa
- [x] podpis: pobierz → podpisz na gov.pl → wgraj (PDF z /ByteRange albo .xades/.xml/.sig/.p7s/.p7m); wysyłka: udostępnianie plików (telefon)
      albo pobranie + mailto (komputer); stan wysłane z cofnięciem
- [x] PWA: manifest, ikony, service worker (python narzedzia/zbuduj_sw.py po każdej zmianie plików); praca bez internetu sprawdzona
- [x] testy: silnik_przegladarka, przeplyw_app, uklad_app (8 rozdzielczości × 2 motywy), telefon_app, podpis_offline_app, przerwanie_i_od_nowa
- [x] PLAN WIZYT / „Dziś": import listy sklepów (.xlsx/.csv, kolumny rozpoznawane jak w programie), układanie planu silnikiem
      (planuj_wizyty / planuj_cyklicznie), kafel „Dziś" z listą wizyt, godzinami szacunkowymi, odhaczaniem (trwałe) i przyciskiem „Nawiguj"
      (Mapy Google, bez klucza); testy/plan_app.js (komputer i telefon: W=390 H=844 MOB=1)
- [x] LOGOWANIE i backend (Apps Script): js/dostep.js — ten sam backend i te same reguły co program (logowanie kod+hasło albo telefon,
      puls, rejestr sesji, zmiana i reset hasła; podpis HMAC sekretem z pliku sekret.txt; skrót hasła SHA-256 „PMT|kod|hasło”;
      bez sieci wchodzi tylko znane konto, do 45 dni od ostatniego kontaktu z serwerem). Dane rozdzielone na konta (każdy login ma
      własny profil, plan, dokumenty). Testy: testy/logowanie_app.js + testy/backend_mock.js (zamiennik reguł Apps Script).
      NIE SPRAWDZONE na prawdziwym Google (sandbox nie ma do niego dostępu) — pierwszy test na żywo patrz CZYTAJ_TO.txt.
- [x] widok Rok: klik w nazwę miesiąca → 12 miesięcy roku ze stanem (do wygenerowania / do podpisu / do wysłania / wysłane) i kwotą
- [x] wdrożenie na GitHub Pages: .github/workflows/web-pages.yml (tylko ręczny start — Actions → Run workflow, po scaleniu do głównej gałęzi; sekrety PMT_SEKRET i PMT_MENEDZER z sekretów repo)
- [x] JEDNA PEŁNA WERSJA wizualna (decyzja właściciela: bez wyboru trybów animacji; ruch zawsze włączony; zorza dwuprzebiegowa z wygładzaniem bikubicznym — bez pikselozy)
- [x] ŻYWY INTERFEJS (js/zywe.js, sygnały „pmt:*” z aplikacji): suwak kwoty, podgląd cieczy w dniach, lupa i fala w kalendarzu, malowanie dni wolnych,
      teatr trasy (▶, pojazd, przewijanie osi), duchy w pustych stanach, bąbelki w probówkach, podpowiedzi w Kontroli, paleta poleceń (Ctrl+K),
      wycieczka po aplikacji, przesuwanie zakładek na telefonie, akcenty kolorystyczne kafli. Test: testy/zywe_app.js
- [x] service worker: kod aplikacji (strona, skrypty, style) zawsze z sieci, gdy jest internet (kopia z pamięci tylko offline) — koniec ze starą wersją po aktualizacji
- [x] kwota wpisywana (suwak wyłączony stałą SUWAK_KWOTY) + arkusz „Sprawdź, zanim wygeneruję” przed generowaniem; testy używają pomocnika generuj() z testy/wspolne.js
- [x] adres bez ulicy: przełącznik rodzaju adresu w „Moich danych”, pytanie przy niejednoznacznej nazwie (jak w programie), profil.typ_adresu → wymus_typ w silniku (silnik/most.py niesie to_wies i nazwa_do_pytania); test testy/adres_app.js
- [x] jakość i płynność (decyzja właściciela: ta sama najwyższa jakość dla każdego, bez wpływu użytkownika i bez automatycznych obniżek): usunięta adaptacja poziomów; tło w natywnej rozdzielczości ekranu
      (do 8,4 mln px), pole zorzy 0,3 px CSS (pomiar błędu względem pełnej rozdzielczości w CZYTAJ_TO), paralaksa co klatkę przeglądarki, wykrycie grafiki programowej + jednorazowa instrukcja;
      ?diag pokazuje klatki/s, kartę, wersję i rozdzielczość tła. Test: testy/jakosc_app.js (jakość nie zmienia się przy małej liczbie klatek)
- [x] bez stawek i przeliczników w interfejsie (arkusz potwierdzenia, hero, kafel dnia, paleta) — to sprawa programu; limity (dnia, polecenia) zostają
- [x] BENTO (inspiracja: bento grid): każdy kafel w swoim kolorze (szkło zalane kolorem, pastelowe w motywie jasnym), ciaśniejsze odstępy i większe zaokrąglenia, ognisty kafel „Dziś” z wielką datą w tle
      i zapowiedzią listy w pustym stanie, pływająca etykieta przy pojeździe w teatrze trasy
- [x] WYDAJNOŚĆ (uwaga „muli i przycina”): pomiar wykazał, że głównym kosztem był backdrop-filter pod szkłem (każda klatka tła = ponowne rozmycie całej sceny pod szkłem). Usunięty z kafli, pigułek i okien
      (szkło barwione, przezroczyste; ?szklo=blur przywraca stare do porównań). Regulator tła (RUCH w js/aplikacja.js): wspólna bramka 30/s dla zorzy i kurtyny, wstrzymanie na czas pisania,
      rzadziej pod oknem i po 60 s bezczynności, schodzenie do 20/15/10 klatek/s tylko gdy strona realnie nie nadąża; jakość klatki stała. Skończone liczby iteracji animacji CSS.
      UWAGA: pomiary w SwiftShader (grafika programowa) — proporcje, nie liczby bezwzględne; prawdziwa karta/Edge niezmierzone.
- [x] Tydzień = pierwszy i domyślny tryb pracy (trybDom: „Wieczory” tylko po świadomym wyborze, także dla starych profili)
- [x] menedzer.txt: odczyt w chwili użycia (cache: no-store), ponowna próba bez odświeżania, wykrycie „.txt.txt”, arkusz z adresem i statusem odpowiedzi; test testy/menedzer_app.js
- [x] kolory kafli wyraziste (bento v2, oba motywy; reguły jasnego motywu w podwójnej postaci: data-theme + prefers-color-scheme)
- [x] zmiana motywu: fala + pierścień światła z iskrami (View Transitions: koło odsłaniające nowy wygląd; bez VT: niebo nowego motywu w kole); test testy/motyw_app.js
      (ścieżka VT niesprawdzalna w SwiftShader — Chromium przerywa przejście przez timeout; sprawdzona logicznie i w ścieżce ręcznej)
- [x] samouczek rozszerzony (Dziś w terenie, Noc czy Dzień, Ważne informacje, Uwagi/telefon/wygląd)
- [x] Trasa dnia 2.0: siatka, poziomice, radar, opisy z obwódką bez nakładania, kamera zbliżająca się do pojazdu z miękkimi brzegami kadru, etykieta celu, ślad pojazdu
- [x] odhaczanie wizyt: wiersze nie wyciekają poza kafel (w przejściu View Transitions nazwane są tylko w pełni widoczne wiersze), fanfary po 100% dnia (konfetti na jednym canvasie, napis, poświata)
- [x] instalacja na telefonie (js/pomoc.js): przycisk w menu konta i palecie, kroki dla Androida/iOS/komputera, kod QR (vendor/qr, MIT), ikony maskable, manifest, meta Apple; „Napisz uwagę” z danymi technicznymi
- [x] iOS/Safari: test w prawdziwym WebKit (testy/webkit_app.py, xvfb + webkit2gtk-driver) — komputer i 390×844; naprawiony błąd w sprawdzAdres. NIE sprawdzone: fizyczny iPhone (pamięć iOS dla Pyodide,
      instalacja jako aplikacja, pobieranie PDF, czyszczenie danych po 7 dniach bez instalacji). Minimum praktyczne: iOS 16.4+.
- [x] okno „Sprawdź, zanim wygeneruję”: pełny adres startu i mety + PESEL (do sprawdzenia przed generowaniem)
- [x] okna (arkusze, menu, paleta, wycieczka, komunikaty) w kolorze panelu (fiolet–granat–turkus; w Dniu pastele) zamiast czerni
- [x] dokumenty do podpisu (js/podpis.js, js/pliki.js): siatka kart, „Pobierz wszystkie” = jeden ZIP, bez „Wgraj podpisany” na etapie przed podpisem; podpis elektroniczny (wgranie wszystkich podpisanych plików naraz,
      dopasowanie po zawartości/nazwie/kolejności) i wydruk + podpis odręczny (jeden PDF do druku — własne scalanie PDF, skany naraz); wysyłka na adres z odbiorca.txt (Web Share na telefonie, ZIP + mailto na komputerze).
      NIE zrobione (świadomie): wysyłka bez poczty użytkownika przez Apps Script — wymaga Twojej zgody (dokumenty z PESEL przeszłyby przez Twoje konto Google).
- [x] „cel wyjazdu” na PDF = Biedronka + Żabka + 3–4 sieci losowane z silnik/sieci_cel.txt (lista właściciela), alfabetycznie po polsku, osobno na każdym poleceniu, losowanie powtarzalne
      (silnik/most.py — podklasa PDFReport; silnik bez zmian). Test testy/cel_app.js na prawdziwych PDF-ach. Wcześniejsza wersja „odwiedzone sklepy z planu” została usunięta (zła interpretacja).
- [x] pierwsze uruchomienie: przykładowy, pełny miesiąc zamiast pustego programu (przyklad/*.json z prawdziwego silnika; lista „Dziś” z lok_test.xlsx przez narzedzia/przygotuj_liste_przykladu.py + zbuduj_przyklad.js);
      dane pokazowe nie wchodzą w liczenie delegacji (guard w generuj()), po pierwszym wygenerowaniu przykład znika z menu i palety; testy/przyklad_app.js
- [x] kwota: da się ją wpisać od pierwszego ekranu (klik w dużą kwotę w przykładzie → własny miesiąc z kursorem w polu) i zmienić po wygenerowaniu (klik w kwotę → „Zmienić kwotę?” → usunięcie dokumentów)
- [x] DOKUMENTY DO PODPISU: ścieżka pobierz → podpisz (gov.pl lub odręcznie) → wgraj → SPRAWDZENIE → wyślij (js/podpis.js), kolorowe kroki i karty ze stanem (zamiast płaskich list); wycofane partie po 5 plików
      i zapis do folderu (po uwadze właściciela, że niewiele dają); gov.pl: 5 plików po 25 MB — okno tylko podpowiada liczbę tur. Automatyczna wysyłka na gov.pl NIE jest możliwa (zabezpieczenia przeglądarki).
- [x] sprawdzanie podpisów elektronicznych w przeglądarce (js/weryfikacja.js): PAdES (CMS/PKCS#7: skrót zakresu, podpis RSA/RSA-PSS/ECDSA, pokrycie całości, tożsamość dokumentu), XAdES (skrót pliku,
      własna kanonizacja XML sprawdzona względem lxml), imię i nazwisko + PESEL z certyfikatu; bez weryfikacji łańcucha zaufania. Testy na PDF-ach podpisanych pyHankiem i kontrola poppler (pdfsig).
- [x] podpis odręczny na skanie (js/podpis_reczny.js): silnik zapisuje współrzędne miejsca „podpis pracownika” (silnik/most.py), przeglądarka wycina ten fragment i szuka śladu pisma (pomija proste
      kreski); 40/40 sztucznych skanów z podpisem i 40/40 bez (0 fałszywych alarmów), PDF ze skanem wielostronicowym rozdzielany na dokumenty; ręczne potwierdzenie jako zabezpieczenie.
- [x] pulpit: kafel „Na telefon” z kodem QR (pomoc.js + index.html + css), komputer ≥1100×520 (do v3.25.1: ≥1180×780, przez co kafel znikał w zwykłym oknie laptopa), obok „Kontroli”.
- [ ] panel koordynatora (wymaga rozszerzenia backendu)
- [x] nazwisko przełożonego: decyzja właściciela — menedzer.txt z sekretu repozytorium, jak w programie (na stronie będzie publicznie czytelny)
- [ ] test na prawdziwym telefonie (Android i iPhone), w Edge z kartą graficzną i w Firefoksie (tu Chromium z grafiką programową i WebKit na Linuksie); wdrożenie na GitHub Pages dopiero po zielonym świetle

- [x] NAZWY PLIKÓW Z PODPISEM (js/podpis.js: docelowe/zapiszPliki): plik wracający pod dowolną nazwą jest rozpoznawany (PDF po zawartości, .xades po skrócie dokumentu, skan po nazwie/kolejności) i zapisywany
      pod nazwą z generowania (PDF, PDF.xades, skan = nazwa + .jpg / _str01.jpg); pierwotne nazwy w rekordzie miesiąca (pierwotneNazwy); kontrola „nazwa” w szczegółach; załączniki pod tymi nazwami; stare zapisy przemianowane przy otwarciu okna.
- [x] http: własna kryptografia do sprawdzania podpisów (js/krypto_js.js) gdy brak Web Crypto; krypto_js_test (30 sprawdzeń vs Web Crypto), weryfikacja_test z BEZ_WEBCRYPTO=1, cały obieg podpisów na http://pmt.example;
      WDROZENIE.txt (instrukcja); szablon Pages uzupełniony o przyklad/, vendor/qr, odbiorca.txt, uwagi.txt (+ opcjonalny sekret PMT_ODBIORCA), sprawdzony symulacją kroku „Przygotuj paczkę strony”.

- [x] KALENDARZ v4 i WYKRES DNI v4 (po uwadze „kalendarz mi się nie podoba, słupki przypominają fiolki”): kolorowe karty dni (skala n1…n5 = kwota dnia wobec limitu), płaskie białe słupki w pomarańczowym
      panelu obok niebieskiego pola kwoty, wybrany dzień niebieski; wykres WebGL (kurtyna) usunięty — DOM; podgląd kwoty w dniach roboczych to płaskie wypełnienie. Test: testy/wykres_kalendarz_app.js
      (komputer Noc/Dzień, telefon). Na telefonie wykres dni dalej jest ukryty (jak dotąd).
- [x] KOLORY v3 (wzór bento grid): nasycone, kryjące kafle, białe pastylki, kolorowe kroki podpisów — patrz CZYTAJ_TO.txt, sekcja KOLORY.

- [x] MOZAIKA PULPITU (po uwadze „na wzorze pola były w pionie i w poziomie”): siatka 12×6 na komputerach ≥1100×520 (do v3.25.1: ≥1180×700 — w oknie przeglądarki laptopa wracał stary układ poziomych rzędów; test web/testy/mozaika_app.js) — „Dziś” pionowo z lewej (4 wiersze), kwota z wykresem poziomo (7 kolumn × 3 wiersze), Dokumenty pionowo
      z prawej (2 kolumny × 3 wiersze), Kalendarz i Dzień na dole, Kontrola i „Na telefon” (pionowy) pod „Dziś”; barwy sąsiadów rozdzielone (kalendarz turkusowy, Dziś czerwono-pomarańczowe, Kontrola złota);
      dopasowania wnętrz w wąskich kaflach (container queries). Mniejsze okna i telefon bez zmian.

## Po pierwszym teście właściciela (Firefox)
- [x] „brak życia”: najprawdopodobniejsza przyczyna — system zgłasza „ogranicz animacje” (Windows: Ustawienia → Ułatwienia dostępu → Efekty wizualne → Efekty animacji; zdalny pulpit też to wymusza), a aplikacja to szanuje i wyłącza cały ruch.
      Dodane: menu konta → Animacje (System / Pełne / Oszczędne), jednorazowa podpowiedź, klasa html.spokoj zamiast media query.
- [x] przejścia bez View Transitions (Firefox, starsze Safari): przejscieReczne() na Web Animations — zmiana dnia (klon wyjścia + przesunięcie pierścienia), miesiąc/generowanie (kafle wchodzą po kolei),
      rozwinięcie kafla (odsłonięcie), zakładki na telefonie, lista Dziś, motyw (tło przygasa, kolory płyną).
- [x] reakcje na dotyk: fala przy kliknięciu, iskry przy odhaczeniu wizyty, wejście/wyjście okien, potrząśnięcie przy błędzie, powitanie, podpowiedzi przy ikonach.
- [x] nakładanie tekstu: pismo (html font-size) maleje w niskich i wąskich oknach (wcześniej twarda dolna granica 12,5 px powodowała zachodzenie); układ kart (jak na telefonie) już od szerokości < 900 px;
      poprawki: legenda kalendarza, „Wygeneruj od nowa” na telefonie, termin w nagłówku, liczba sklepów przy Plan, lista Kontroli. Test: testy/nakladanie_app.js (STRES=1 symuluje szersze pismo Firefoksa).
- [x] kolejne uwagi właściciela: autologowanie po wpisaniu hasła (jak w programie), usunięte „Silnik auta” i „Tryb pracy” z Moich danych (zmienne co miesiąc), „do 900 cm³” zamiast „poniżej”,
      usunięta linia „N dni roboczych · stawka · maks.” (zostają tylko komunikaty o błędach), zmiana motywu trwa ok. 3 s,
      wydajność: tryby ruchu (Auto/Pełne/Lekkie/Brak) z automatycznym przejściem na lekki; połysk krawędzi aktualizuje tylko kafle w zasięgu kursora (wcześniej przemalowywał wszystkie przy każdym ruchu myszy);
      zorza w trybie lekkim: niższa rozdzielczość, mniej kroków, odstęp klatek dopasowany do możliwości.
- [x] tryb lekki: zorza CSS zamiast shadera WebGL (po uwadze o „pikselozie”), światło kursora jednym elementem, unoszenie kafli, pulsy tylko na transformie; test w testy/ruch_app.js
- [x] jakość „Płynne” = zorza wypieczona z prawdziwego shadera (pieczona: 6 klatek, przenikanie + dryf, rozmiar klatki dobierany do szybkości komputera), nie CSS-owy zamiennik; CSS-owa zorza zostaje tylko jako zapas
      do czasu wypieczenia i przy braku WebGL. Nazwy trybów: Auto / Maksymalne / Płynne / Spokojne. Drabinka w trybie auto (Maksymalne → Płynne → Płynne bez rozmycia tła) z próbnikiem płynności.
      Nowe efekty: pył gwiezdny za kursorem, magnetyczne przyciski, rozbłysk zorzy przy przejściach i akcjach, filmowe wejście okna logowania, powolne „wschodzenie” sceny.
- [x] decyzja właściciela: użytkownik NIE wybiera trybu animacji. Usunięty przełącznik (logowanie, menu konta); do testów zostaje ukryty adres ?ruch=pelny|lekki|brak|auto oraz ?diag (nakładka z trybem i klatkami/s).
- [x] DECYZJA WŁAŚCICIELA (ostateczna na czas testów): JEDNA PEŁNA WERSJA — usunięte tryby (Auto/Maksymalne/Płynne/Spokojne), wypieczona i CSS-owa zorza, drabinka jakości, próbnik płynności,
      automatyczne obniżanie szkła (strazKlatek) i respektowanie „ogranicz animacje”. Zostaje: ?diag (klatki/s + nazwa grafiki). Kopie sprzed usunięcia: /tmp nie jest trwałe — w razie powrotu do trybów odtworzyć z historii rozmowy.
      Zostają nowe efekty: pył gwiezdny, magnes, rozbłysk zorzy przy przejściach, filmowe wejście logowania, przejścia bez View Transitions, połysk krawędzi tylko w kaflach w zasięgu kursora (ten sam wygląd, mniej przemalowań).

## Po kolejnym teście właściciela (Firefox, Edge)
- [x] logowanie przy KAŻDYM uruchomieniu (znacznik sesji karty w sessionStorage; F5 nie pyta, nowa karta pyta) — Edge nie „pamięta” już poprzednio zalogowanego bez pytania; podpowiada tylko login.
- [x] ważność dostępu sprawdzana od razu po poprawnym haśle (wczesny puls, limit 12 s); konto z pustym/przeszłym „Ważne do” jest odrzucane w oknie logowania z czytelnym komunikatem (dawniej: wejście, prośba o zmianę hasła i po chwili powrót do logowania).
      NIEZWERYFIKOWANE na prawdziwym backendzie (brak dostępu do arkusza) — przyczyna dobrana z kodu Apps Script (puls: wygasla przy pustej/przeszłej dacie) i zachowania programu na komputerze.
- [x] kod QR na kaflu „Na telefon” od razu: serwer_lokalny.py podaje adres komputera w sieci (/__adres.json), aplikacja rysuje QR bez pytania (test qr_kafel_app.js).
- [x] odhaczanie wizyt: klucz wizyty adres#n — powtórzony adres w planie nie odhacza wszystkich naraz; baner „Gratulacje! Dzień zrobiony” także w trybie spokojnym (test plan_app.js).
- [x] pulpit pod otwartym oknem blaknie i rozmywa się (html.okno; test okno_tlo_app.js).
- [x] kod QR „Na telefon” niezależny od komputera: prowadzi pod stały adres publiczny z adres_aplikacji.txt (szablon wdrożenia GitHub Pages wpisuje go sam; opcjonalnie sekret PMT_ADRES = własna domena).
      Bez tego adresu (przed wdrożeniem) zostaje adres strony / adres komputera w sieci (wymaga włączonego komputera). Test: qr_kafel_app.js z odczytem kodu dekoderem OpenCV.
      NIEZWERYFIKOWANE: sam workflow (krok zapisujący adres) sprawdziłem tylko składniowo i fragment powłoki osobno — nie był uruchomiony na GitHubie.

## Audyt bezpieczeństwa danych (zob. BEZPIECZENSTWO.txt)
- [x] BACKEND (apps_script_POPRAWIONY_v2.gs): formuły z danych klienta w arkuszu (=IMPORTXML… = wyciek arkusza) — naprawione; limity zgadywania haseł (8/15 min, 25/6 h na login); puls z nieznanego kodu nie zakłada
      kont; rejestr sesji i dzienniki z limitami; walidacja kodu; ogólny komunikat błędu; opcja PULS_DANE_TYLKO_PO_LOGOWANIU (domyślnie wyłączona). Test na prawdziwym pliku .gs: testy/backend_gs_test.js.
- [x] STRONA: CSP + referrer + ochrona przed ramką; test wstrzykiwania kodu na wszystkich ekranach (xss_app.js) — ucieczka była poprawna, dodano apostrof; brak inline onclick.
- [x] URZĄDZENIE: pamięć silnika czyszczona przy zmianie konta i wylogowaniu; „Usuń dane z urządzenia” w „Moje dane”; service worker nie trzyma starych plików ustawień.
- [x] NARZĘDZIA: serwer_lokalny.py bez listy katalogów i z trybem „lokalnie”; zbuduj_zip.py wyklucza kopie plików poufnych i przerywa przy napisie w kształcie sekretu.
- [ ] DECYZJE WŁAŚCICIELA: wymiana sekretu z historii repozytorium (stary sekret jest w publicznej historii), wdrożenie za logowaniem, jeśli menedzer.txt nie może być publiczny.
      (Tokeny sesji i szyfrowanie na urządzeniu — zrobione w wersji web; program na komputerze zostaje bez szyfrowania, bo ma być zastąpiony wersją web.)
- NIEZWERYFIKOWANE: prawdziwy backend (brak dostępu do script.google.com z tego środowiska) — zachowanie apostrofu w komórce i CacheService sprawdzić po wdrożeniu; program na komputerze nie testowany.
- [x] PULS I SESJA WYMAGAJĄ HASŁA (podpis kluczem pochodnym od hasła: HMAC, klucz = skrót hasła z kolumny „Haslo hash”): backend (WYMAGAJ_HASLA_W_PULSIE), aplikacja web (js/dostep.js),
      program na komputerze (PMT_Delegacje.py: _podpisz_zadanie, online_synchronizuj z polem „pelne”); testy: backend_gs_test.js, logowanie_app.js, testy_pmt.py (903/903).
- [x] SZYFROWANIE DANYCH NA URZĄDZENIU: js/sejf.js (AES-256-CTR + HMAC-SHA256, PBKDF2 600 000, klucz danych w sejfie chronionym hasłem), js/magazyn.js (localStorage i IndexedDB zaszyfrowane,
      migracja danych sprzed szyfrowania), js/dostep.js (skrót hasła tylko w sessionStorage, sejf otwiera logowanie offline i autologowanie), okno odzyskiwania po zmianie hasła, wykrywanie
      uszkodzonych danych. Testy: sejf_test.js, szyfrowanie_app.js. Zapomniane hasło = utrata danych lokalnych (świadomie, bez tylnych drzwi).
- [x] PRZEJŚCIE UŻYTKOWNIKÓW Z PROGRAMU NA KOMPUTERZE NA WEB (przygotowane, NIE wdrożone, nic nie wypchnięte): program 3.25.0 (ostatnia wersja na komputer) czyta z wersja.txt wiersze web= (adres; jest włącznikiem)
      i wygaszenie= (data) i pokazuje przed logowaniem okno z informacją (raz dziennie do terminu, od terminu przy każdym starcie i zamknięcie); build.yml zachowuje te wiersze przy podbiciu wersji;
      przygotuj_przejscie.py robi z adresu i daty gotowe wiersze i wiadomości; PRZEJSCIE_NA_WEB.txt = procedura (kolejność, kontrola, hamulec). Testy: sekcja 3b w testy_pmt.py (964/964 w trybie --szybko).
      NIEZWERYFIKOWANE: wygląd okna na prawdziwym Windows; budowanie na GitHubie z nowym kodem build.yml (sprawdzony tylko fragment w bashu); rzeczywiste dotarcie wiadomości do ludzi.
      Dane z programu przenosi plik (patrz niżej: PRZENIESIENIE DANYCH); historia miesięcy i wygenerowane wcześniej trasy nie przenoszą się.
- [x] OKNO „DOKUMENTY DO PODPISU” (uwaga właściciela): pole przeciągania leży między krokiem 3 a 4; dodany krok 5 „Wyślij” — szary i nieaktywny, dopóki wszystkie dokumenty nie są wgrane i sprawdzone (potem się zapala; przycisk
      z data-akcja="wyslij" jest tylko w aktywnym kroku, stopka ma samo „Zamknij”). podpis.js, aplikacja.css; testy: podpis_offline_app.js (pięć kroków, zapalenie kroku 5), ustawienia_po_generowaniu_app.js.
- [x] TRYB PRACY I SILNIK PO WYGENEROWANIU (uwaga właściciela: „to może się zmieniać”): znaczek „auto … ✎” i krok „Ustaw ✎” otwierają arkusz „Tryb pracy i auto” (wybór → „Zmień i usuń dokumenty”, z potwierdzeniem jak przy
      zmianie kwoty); wybór idzie do profilu jako domyślny na kolejne miesiące. Test: testy/ustawienia_po_generowaniu_app.js. NIE sprawdzone na prawdziwym telefonie (znaczek schowany na wąskich ekranach, krok „Ustaw” działa).
- [~] PROGRAM NA KOMPUTERZE: szyfrowania danych lokalnych (PESEL, plan, skrót hasła) NIE robię — decyzja właściciela: program zostaje zastąpiony wersją web. Zbudowana i przetestowana w części próba
      (sejf stdlib: PBKDF2 + HMAC-CTR, dane per konto, odzyskiwanie po zmianie hasła, kopia zapasowa) została odłożona poza repozytorium. Zostaje tylko podpis pulsu hasłem (zgodność z backendem).
- [x] FIREFOX vs EDGE (uwaga właściciela: „mozilla pokazuje inny wygląd niż explorer”): zrzuty i obliczone style wszystkich elementów porównane w Firefoksie 159 (Xvfb + WebGL) i Chromium; poprawione: pierścień postępu
      (calc bez jednostki w stroke-dasharray), znikająca nazwa na mapie (obrys wliczany do prostokąta tekstu SVG), zamazane polskie litery na mapie (osobny napis-obrys zamiast paint-order), próg
      procent/kwot pod wykresem dni (58 → 60 rem). NIEZWERYFIKOWANE: prawdziwy Firefox na Windows (inne czcionki systemowe, DPI), Safari; „ciekłe szkło” celowo tylko w Chromium.
- [x] ŻYCIE KALENDARZA I FIOLEK (uwaga właściciela: „dni mogłyby pulsować, fiolki kołysać cieczą — nadaj życia”): tylko te dwa kafle mają ciągły ruch mimo trybu spokojnego (animacje „zycie-…” w css/aplikacja.css,
      klasa html.zyje, przełącznik `const zycie` w js/aplikacja.js, wyłączane przez „Ogranicz ruch”); przy okazji naprawione bąbelki w fiolkach (nigdy się nie tworzyły przy pierwszym rysowaniu).
      Test: testy/zycie_app.js (17 sprawdzeń); spokoj_app.js i reszta testów działają z wyłączonym „życiem”. NIE zmierzone: płynność na prawdziwym komputerze.
- [x] PRZENIESIENIE DANYCH PROGRAM → WEB (decyzja właściciela: „robimy przenoszenie danych”, wczytywanie z Excela zostaje dla nowych użytkowników): program 3.25.0, w oknie informacji o przejściu, ma przycisk „Przenieś dane” —
      zapisuje plik .pmtdane (Moje dane + lista sklepów) zaszyfrowany kodem i hasłem konta (PBKDF2-HMAC-SHA256 100 tys. iteracji z skrótu hasła, strumień HMAC-SHA256, podpis HMAC; moduł pmt_przeniesienie.py, tylko stdlib).
      Aplikacja web (js/przeniesienie.js, okno „Moje dane” → „Wczytaj dane z programu na komputerze”) odczytuje plik, wypełnia formularz (nic nie zapisuje się bez „Zapisz”), a listę sklepów odkłada na okno „Plan”.
      Przenosi się: imię, PESEL, adres, stanowisko, pojemność silnika, lista sklepów, plan wizyt i odhaczenia (od 31 dni wstecz; v3.25.1). NIE przenosi się: notatki, historia miesięcy i wygenerowane trasy (dokumenty zostają na dysku).
      Testy: testy_pmt.py sekcja 3d (1001/1001 w trybie --szybko), web/testy/przeniesienie_test.js (zgodność Python↔JS, odrzucenia, oczyszczanie), web/testy/przeniesienie_app.js (przepływ w przeglądarce).
      NIEZWERYFIKOWANE: wygląd okna i wybór pliku na prawdziwym Windows; użytkownicy bez zapamiętanego skrótu hasła (program wtedy pyta o hasło — pomyłka = plik, którego aplikacja nie odczyta, z czytelnym komunikatem);
      szyfrowanie opiera się na skrócie hasła, który zna też backend (administrator arkusza + plik mógłby go odczytać) — dla danych leżących na komputerze użytkownika to akceptowalne, ale to nie jest tajemnica wobec administratora.
- [x] POPRAWKI PO TEŚCIE WŁAŚCICIELA (program 3.25.1; 5 uwag z zrzutów): (1) okno przejścia ucinało „Otwórz aplikację” — przyciski mają minimalną szerokość z napisu, a okno rośnie, gdy trzeba;
      „Przenieś dane” jest osobnym, zielonym przyciskiem akcji (QPushButton#akcja). (2) PRYWATNOŚĆ: okno „Przenieś dane” nie pokazuje już listy kont z kodami (każdy mógł pobrać cudze dane) — pyta o WŁASNY
      kod i hasło i sprawdza je ze skrótem zapisanym na komputerze (trzy próby, komunikaty bez ujawniania, czy konto istnieje); zbierane są dane tego jednego konta. (3) „Otwórz aplikację” otwiera przeglądarkę
      i zamyka program (wcześniej okno zostawało nad stroną). (4) po wczytaniu pliku aplikacja nie jest goła: plik niesie plan wizyt i odhaczenia (od dziś−31 dni), silnik (plan_z_programu w most.py) dolicza
      sumy i godziny, a po „Zapisz” kafel Dziś ma wizyty; plik bez planu → okno „Plan” otwiera się samo z gotową listą. Wygenerowane wcześniej trasy i historia miesięcy NIE przenoszą się (zostają na dysku). (5) kod QR: kafel „Na telefon” znikał w zainstalowanej aplikacji na komputerze (okno standalone) — teraz chowa się tylko na telefonie/iOS (przyczyna to hipoteza, do potwierdzenia
      przez właściciela). Testy: testy_pmt.py sekcja 3d, przeniesienie_test.js, przeniesienie_app.js (dwa scenariusze), qr_kafel_app.js.
      NIEZWERYFIKOWANE: wygląd okna na prawdziwym Windows; przejście na produkcyjną stronę github.io; 3.25.0 już rozesłane zawiera lukę z listą kont — dlatego wymagana jest 3.25.1 (min=3.25.1 w wersja.txt, na wyraźne polecenie).
- [x] WYSYŁKA ZAHASŁOWANĄ PACZKĄ (po uwagach właściciela: zahasłować dokumenty z PESEL-em, zapanować nad spamem; wszystko ustawia administrator w arkuszu; jeden moduł w oknie dokumentów, bez opcji
      dodatkowych; status automatyczny): krok 5 „Wyślij” w oknie „Dokumenty do podpisu” pobiera ze skryptu (akcja haslo_paczki; zakładka „Ustawienia”: haslo_paczki, haslo_paczki_wazne_do, adres_odbiorcy; po
      terminie skrypt hasła nie wydaje; bez któregoś z trzech wysyłka wyłączona), robi jedną paczkę ZIP z klasycznym szyfrem + deflate (js/zipklasyczny.js; wcześniej AES-256 w js/zipaes.js — Eksplorator Windows go nie otwiera, błąd 0x80004005; hasło tylko ASCII) i plik wiadomości .eml z adresatem, tematem „[PMT] Delegacje — …”, krótką treścią
      i załącznikiem (js/poczta.js, nagłówek X-Unsent: 1); na telefonie systemowe udostępnianie. Samo kliknięcie „Wyślij” ustawia status „Wysłane” (kafel pulpitu + „chmurki” dokumentów: „Wysłano” z datą zamiast
      „Otwórz”; „Cofnij wysłanie” przywraca) — aplikacja nie widzi, czy wiadomość wyszła z poczty. Adres odbiorcy już NIE leży na stronie (odbiorca.txt usunięty z wdrożenia i sekretu PMT_ODBIORCA).
      Spam: stały początek tematu → reguła w poczcie odbiorcy. Testy: paczka_test.js (zipfile Pythona + pyzipper + prawdziwy 7-Zip + parser poczty), backend_gs_test.js (sekcja 7), podpis_offline_app.js. NIEZWERYFIKOWANE:
      otwieranie .eml w prawdziwym Outlooku/Thunderbirdzie/Poczcie Windows (poczta w przeglądarce go nie otworzy — kto nie może, wysyła pliki sam); backend na prawdziwym Apps Script (wymaga wklejenia nowej
      wersji skryptu i „Wdróż → Nowa wersja”); prawdziwy Eksplorator Windows (format standardowy i czytany przez zipfile oraz 7-Zip, ale nie próbowany na Windows); ZipCrypto jest słabszy niż AES (atak na tekst jawny) — świadomy kompromis właściciela. NIE zrobione (świadomie): kolejka na serwerze z wysyłką o stałej godzinie.
- [x] WIDOK 3D DOKUMENTÓW (uwaga właściciela: „efekt wow”, atrapa dokumentu z danymi, powiększanie): opcja w oknie „Dokumenty do podpisu” (przełącznik „Karty | Widok 3D”, domyślnie lista, wybór pamiętany) —
      karty na obracanym pierścieniu, na każdej atrapa dokumentu z danych wyniku silnika (silnik oddaje teraz też „przelozony”), dostępna zaraz po generowaniu (stan „czeka”, indygo; zielony/bursztynowy/czerwony
      jak na liście), powiększony podgląd po kliknięciu (cały dokument, pełny PESEL, panel stanu), pieczęć „Wysłano”. Kafel „Dokumenty” (probówki) bez zmian. Pliki: js/karuzela.js, js/dokument_atrapa.js,
      podpis.js, aplikacja.css (.k3-*, .da-*); testy: atrapa_test.js, karty3d_app.js (także z ZYCIE=tak), podpis_offline_app.js (stany i „Wysłano” w 3D). Atrapa jest repliką układu, nie zdjęciem pliku.
- [x] WIDOWISKO GENEROWANIA + „ŻYCIE” PODPISÓW (uwaga właściciela: punkty 1 i 2 z propozycji ożywienia): panel z postępem silnika (GPS → trasa → stos kartek) i wachlarzem prawdziwych dokumentów z kwotami po
      wyniku; podpis „rysuje się”, zły dokument drży, pieczęć „Wysłano” opada; klik w probówkę prowadzi do jej dokumentu. Ruch dla wszystkich (html.zyje, animacje „zycie-…” z !important przebijają tryb spokojny),
      wyjątek: „Ogranicz ruch” w systemie. Pliki: js/widowisko.js, podpis.js, dokument_atrapa.js, aplikacja.css; testy: widowisko_app.js (+ karty3d_app, podpis_offline_app także z ZYCIE=tak).
      Odrzucone przez właściciela: miesiąc jako pierścień dni (nie robimy).

## Pełny przegląd (listopad 2026): błędy, bezpieczeństwo, dane osobowe
Przegląd w obszarach (aplikacja web, podpisy, dostęp i sejf, backend, silnik, CI, program, bezpieczeństwo), każde zgłoszenie sprawdzone przez osobnego weryfikatora
(ok. 110 zgłoszeń, większość potwierdzona), poprawki w pakietach z recenzją diffu. Część web — zrobiona:
- [x] APLIKACJA: zmiana miesiąca w trakcie generowania nie przenosi dokumentów (miesiąc zapamiętany przed pierwszym await, strzałki wyłączone); komunikaty widoczne w trybie spokojnym;
      okna trzymają fokus (pulpit pod spodem inert); tryb i auto wybrane przed „Moimi danymi” zostają; „Wieczory” bez profilu liczą soboty; dni wolne, tryb i auto miesiąca bez rekordu
      pamiętane na urządzeniu jak kwota ('wolne-RRRR-MM', 'ust-RRRR-MM'; „od nowa” i zmiana trybu po wygenerowaniu nie wracają do profilu po wizycie w innym miesiącu); w trakcie
      generowania tryb, auto i dni wolne zablokowane; „Dziś” po północy; błąd zapisu (pełna pamięć) nie zostawia „generowania” ani połowy plików; nazwy miejscowości jako tekst;
      szybkie strzałki liczą od wczytywanego miesiąca; okno odzyskiwania sejfu pyta przed usunięciem (bezpieczny przycisk w miejscu tego, który otwiera ostrzeżenie).
- [x] PODPISY: zmiany zapisane w PDF-ie PRZED podpisem (strona zamalowana, adnotacja, podmieniony strumień, też w /ObjStm) → odrzucone; atrybuty strony porównywane z dziedziczeniem
      (iText/OpenPDF wpisują odziedziczony MediaBox i „/Rotate 0” — to nie zmiana); certyfikat samopodpisany → „uwaga”; ponowny skan zastępuje pliki tylko dokumentu jednostronicowego;
      wznowienie przerwanego sprawdzania; Android bez udostępniania ZIP-ów: pobranie + odnośnik „Otwórz wiadomość”.
- [x] DOSTĘP I SEJF: klucz danych i skrót hasła tylko w pamięci strony; do sessionStorage trafiają wyłącznie przy ZAMIERZONYM odświeżeniu (F5, Ctrl+R, przeładowanie przez aplikację),
      nie przy zamknięciu karty (sessionStorage leży na dysku); pamięć silnika (współrzędne domu, trasy) w zaszyfrowanym magazynie konta zamiast jawnej bazy IDBFS (kasowanej);
      blokada konta przeżywa wylogowanie; normalizacja hasła (spacje, telefon); czas serwera koryguje zegar urządzenia; autologowanie bez PBKDF2 po pauzie i najwyżej jedna automatyczna
      próba nieznanego hasła (limit prób na serwerze); niepodzielna instalacja service workera; „Usuń dane” kasuje też login ze statusu; wymuszone wylogowanie czyści silnik.
- Testy: naprawy_aplikacja_app.js (nowy), weryfikacja_test.js (+ nowe pliki w dane/podpisy), karuzela_test.js, dostep_test.js, sw_instalacja_app.js, szyfrowanie_app.js, logowanie_app.js,
  dane_na_urzadzeniu_app.js, podpis_offline_app.js, przeplyw_app.js, xss_app.js, widowisko_app.js, zywe_app.js — wszystkie przechodzą. Testy odświeżające stronę bez gotowej sesji udają F5.
Część backend / silnik / program / CI — zrobiona (każdy pakiet z recenzją i poprawkami po niej):
- [x] BACKEND (apps_script_POPRAWIONY_v2.gs, WYMAGA WDROŻENIA NOWEJ WERSJI SKRYPTU): złe podpisy hasłem (puls, sesja, hasło paczki) 150 / 6 h na kod — koniec wyroczni do zgadywania
      hasła; ochrona przed formułami także przy wartościach zapisywanych z powrotem; reset hasła w stałym oknie + odblokujKonta() z edytora; dzienniki z osobnymi przydziałami
      (zdarzenia po uwierzytelnieniu, odmowy na istniejące konta) i najwyżej 20 wpisów odmów bez hasła na zdarzenie na godzinę; nieistniejące kody bez kluczy w CacheService;
      logowanie i zmiana hasła nie zdradzają, czy telefon pasuje do kodu; „Serwer zajety” zamiast pracy bez blokady; daty tekstowe DD.MM.RRRR / RRRR-MM-DD; hasło paczki tylko
      z tekstu/liczby całkowitej; aplikacja web (pole klient: "web") zwolniona z bramki wersji programu. Web: po „pelne: false” karta nie podpisuje odrzuconym skrótem.
- [x] SILNIK (PMT_Delegacje.py → ponowny wyciąg web/silnik/pmt_silnik.py; zgodność program ↔ web potwierdzona): plan wizyt — miejscowości spoza bazy offline do „bez lokalizacji”
      (nie Warszawa), każdy dzień od domu; jedna awaria sieci nie wyłącza OSRM/geokodowania do końca życia workera; baza bez sieci = miejscowość lub poczta zgodna z województwem
      (nie stolica; web bez żadnej pozycji odmawia generowania); CSV z polskiego Excela (cp1250, UTF-16); grudzień od 2025 — trzy niedziele handlowe; województwa dla kodów
      z pogranicza; adres: „Bielsko-Biała”, „Jana Pawła II”, „Nakło nad Notecią”; PESEL — także data urodzenia; wieczory — powrót najpóźniej o 22:00.
      Do decyzji (pominięte): „maks.” kwoty miesiąca zawyżony względem tego, co silnik rozpisze; kwoty < ok. 300 zł czasem niedobite (zgłaszane).
- [x] PROGRAM (do niewydanej 3.25.1): „Tylko podpisane” nie dołącza niepodpisanego oryginału (tylko Podpisane + kontrola sumy); kopia zapasowa tylko z danymi tego konta, bez wspólnej
      pamięci adresów, odtworzenie nie kasuje innych kont; skrót hasła tylko w pamięci (na dysku weryfikator PBKDF2); log_error bez abortu; updater_folder.bat — sukces tylko po fladze,
      wiszący proces zamykany przed przywróceniem kopii, „!” w ścieżce; updater.sh — paczki folderowe macOS/Linux; „Przenieś dane” po zmianie hasła w webie (serwer potwierdza
      bieżące hasło; w webie pole „Hasło z programu na komputerze” dla pliku ze starszym hasłem); „Wskaż plik” odrzuca niepodpisaną kopię i pyta o dokument.
      Do decyzji (pominięte): sprzątanie PESEL-i z ~/.pmt_uzytkownicy.json po przeniesieniu; panel „Ustawienia” widoczny dla każdego zalogowanego; „&” w ścieżce programu.
      UWAGA: poprawione updater_folder.bat / updater.sh programy pobierają z gałęzi main — działają dopiero po scaleniu do main.
- [x] CI: domyślnie contents: read, zapis tylko w jobach wydania bez pip; bez zewnętrznej akcji z tokenem (gh release); wydanie z tagu dopiero po zielonych testach (testy.yml
      przez workflow_call); wersja.txt zachowuje min=/blokada=/web=/wygaszenie=, nie rusza po anulowaniu, ponowne uruchomienie nie odkręca hamulca, podbicie tylko dla wydania
      „Latest”; filtr ścieżek testów obejmuje wszystkie moduły paczki. Do zrobienia przez właściciela: przypięcie akcji do SHA (+ ewentualnie dependabot), opcjonalnie
      Settings → Actions → „Read repository contents” jako domyślne uprawnienie.
- [x] UWAGI WŁAŚCICIELA PO TEŚCIE (4.11): (1) NA DOKUMENCIE (delegacja, rozliczenie, raport tras HTML) nie ma już dopisku o źródle odległości („Odległości: szacunek / realne drogi / drogi z pamięci”) —
      program i aplikacja nadal wiedzą, skąd są kilometry (okno programu, komunikat po generowaniu w aplikacji „Kilometry z szacunku…”), ale dokument milczy; układ strony bez zmian (ta sama wysokość nagłówka).
      Tacka programu dla miesiąca z dysku pokazuje wtedy zwykłe „KILOMETRY” (dawne PDF-y z dopiskiem nadal się czytają). Atrapa dokumentu w aplikacji też bez dopisku. wyciagnij_silnik.py ma teraz w korzeniach
      stan_zrodla_odleglosci i zeruj_zrodlo_odleglosci (most.py ich używa, a PDF już ich nie wciąga). (2) FIOLKI SIĘ NIE KOŁYSZĄ: zniknęło bujanie probówki, chlupot powierzchni cieczy i chlupot za kursorem;
      zamiast tego ciecz napełnia się od dołu do swojego poziomu (animacja „zycie-napelnij”, każda fiolka po kolei, przy każdym narysowaniu fiolek) i idzie więcej, wyraźniejszych bąbelków (8 na fiolkę).
      Przy okazji naprawiony błąd: rejestracja `@property --sw` (liczba, dla chlupotu) zerowała szerokość łączników na osi podróży (.pr-odc, .pr-km) i wyłączała poświatę fali przy zmianie motywu —
      `--sw` ma w pliku trzy znaczenia, więc nie wolno go rejestrować (komentarz w CSS). Testy: zycie_app.js (napełnianie sprawdzane na wybranych klatkach animacji), zywe_app.js, atrapa_test.js, testy_pmt.py.
- [x] PODPIS ZAUFANY Z GOV.PL — fałszywy „błąd podpisu” (zgłoszone po teście właściciela, 4.11; sprawdzone na prawdziwym pliku z gov.pl): (1) KRYPTOGRAFIA: pieczęć podpisu zaufanego
      zapisuje RSA PKCS#1 v1.5 z DigestInfo BEZ pola NULL po identyfikatorze skrótu. Podpis jest poprawny (po odszyfrowaniu kluczem z certyfikatu wychodzi SHA-256 podpisanych atrybutów,
      a messageDigest = SHA-256 zakresów pliku), ale OpenSSL, NSS/Poppler i Web Crypto są ścisłe i go odrzucają — urzędowy walidator (Java) przyjmuje. weryfikacja.js: gdy ścisłe
      sprawdzenie mówi „nie”, sprawdza jeszcze własna kryptografia (krypto_js.js), która porównuje CAŁY blok 00 01 FF…FF 00 DigestInfo skrót w obu zapisach (z NULL i bez);
      blok z dopisanymi bajtami albo zmieniony podpis nadal odpada. (2) OSOBA: certyfikatem jest PIECZĘĆ Ministra („Minister do spraw informatyzacji — pieczęć podpisu zaufanego”,
      Ministerstwo Cyfryzacji, VATPL-5252955037), a osoba jest tylko w słowniku podpisu: /Name i /Reason „…w imieniu: IMIĘ NAZWISKO, PESEL: …” (leży w podpisanym zakresie).
      Dla takiej pieczęci (nie samopodpisanej) imię i PESEL do kontroli „czy to ta osoba” bierzemy ze słownika; /Name musi zgadzać się z imieniem w powodzie; bez wskazania osoby
      stan „uwaga”, nie „podpisała inna osoba: Minister”. Komunikat: „Podpis zaufany w imieniu: …”. UWAGA: łańcucha zaufania nadal nie sprawdzamy (robi to urzędowy walidator) —
      aplikacja ufa nazwie certyfikatu pieczęci, więc to wygodna kontrola, nie podpis prawny. (3) CZAS: pieczęć nie niesie atrybutu czasu — czas z pola /M słownika podpisu.
      Testy: weryfikacja_test.js (+9 plików testowych z podpisem „jak z gov.pl”: pieczec_ministra*.pdf, rsa_bez_null*.pdf; generuj_podpisy.py / podpisy_lib.py), krypto_js_test.js
      (DigestInfo bez NULL dla SHA-1/256/384/512 + blok z dopisanymi bajtami), oba także w trybie BEZ_WEBCRYPTO. Prawdziwego pliku z gov.pl NIE ma w repozytorium (zawiera PESEL).
- [x] WYSYŁKA DOKUMENTÓW — SPOSOBY (uwagi właściciela 4–5.11): na komputerze cztery sposoby przełączane przyciskiem „Zmień sposób” (wybór pamiętany; domyślny pierwszy dostępny): szkic w Outlooku (Microsoft Graph, uśpiony do wpisania
      identyfikatora aplikacji — WDROZENIE.txt p. 7), zapis na pulpicie (showSaveFilePicker ze startIn: 'desktop', tylko Chrome/Edge: okno „Zapisz jako” na Pulpicie, ikona .eml z załącznikiem w środku), otwarcie poczty (mailto: —
      adres, temat, treść; paczka ZIP w Pobranych do dołączenia, bo mailto: nie umie dołączać plików) i zwykłe pobranie .eml. Telefon bez zmian (udostępnianie). Załącznik w wersji roboczej wchodzi tylko przez szkic w Outlooku albo plik .eml.
      Testy: outlook_test.js, podpis_offline_app.js (okno logowania Microsoft i atrapa Graph, mailto:, przełączanie sposobów, duża paczka przez sesję wysyłania, atrapa showSaveFilePicker). Natywnego okna zapisu w teście
      nie da się obsłużyć — wspolne.js je wyłącza, a scenariusz podstawia atrapę; zachowanie prawdziwego okna i Outlooka z plikiem .eml sprawdza dopiero właściciel.
- [x] WYSYŁKA — PLIK .eml DOMYŚLNY (decyzja właściciela 5.11: „tylko plik .eml”, bez rejestracji w Microsoft i bez IT): kolejka sposobów na komputerze: szkic w Outlooku (tylko z identyfikatorem) → plik .eml → pulpit → mailto:.
      Po pierwszym pobraniu .eml jednorazowa wskazówka w kroku 5 (3 kroki + makieta menu): prawy przycisk na pliku w okienku pobierania → „Zawsze otwieraj pliki tego typu” (Firefox: „…podobne pliki”);
      od tej pory „Wyślij” od razu pokazuje okno poczty z gotową wiadomością. „Zrobione” chowa ją na stałe (localStorage pmt-ui-eml-auto), potem w komunikacie przycisk „Jak sprawić, żeby otwierała się sama?”.
      Plik .eml zbudowany jak wiadomość zapisana przez Outlook: multipart/mixed → multipart/alternative (tekst + HTML) + ZIP, nagłówki Date i Message-ID (zgłoszenia: nowy Outlook dla Windows gubi treść/załącznik
      przy samym zwykłym tekście albo bez Message-ID — NIE sprawdzone na prawdziwym nowym Outlooku). Testy: paczka_test.js (budowa MIME, HTML, Date, Message-ID), podpis_offline_app.js (kolejność, wskazówka).
- [x] ADRES ODBIORCY NIEWIDOCZNY DLA UŻYTKOWNIKA (uwaga właściciela 5.11): opis kroku 5, komunikaty po wysyłce (Outlook, mailto, pulpit, .eml, telefon) i odnośniki nie pokazują adresu; przycisk „Otwórz wiadomość” jest przyciskiem
      (adres mailto: trzymany w pamięci, nie w kodzie strony). Adres jest tylko w polu „Do” gotowej wiadomości (poczta musi go pokazać) i w zaszyfrowanym koncie. Telefon: udostępnianie systemowe nie wpisuje adresata, więc
      zawsze pobranie paczki + mailto: (adresat, temat, treść wpisane; paczkę dołącza się z Pobranych). Test: podpis_offline_app.js (bezAdresu(): brak adresu w tekście, HTML i odnośnikach okna po każdym sposobie).
- [x] EDGE/CHROME BLOKOWAŁ POBRANY .eml (zgłoszenie właściciela 5.11: „Niepotwierdzony ….crdownload”, „plik jest niebezpieczny”; Firefox bez problemu). PRZYCZYNA (lista typów plików Chromium,
      components/safe_browsing/content/resources/download_file_types): rozszerzenie „eml” ma na Windows danger_level ALLOW_ON_USER_GESTURE („otwiera się w Outlooku, może być wykorzystane”, CVE-2015-6172) — Chromium puszcza je
      bez ostrzeżenia tylko wtedy, gdy pobranie następuje w ciągu ok. 5 s od kliknięcia i strona jest znana z historii; u nas kliknięcie czekało na serwer hasła (Apps Script), czytanie plików i szyfrowanie.
      POPRAWKA: hasło/adres/termin z pamięci okna (pobrane przy otwarciu kroku 5, ≤10 min, niewygasłe) zamiast pytania serwera w trakcie kliknięcia, a po wysyłce sprawdzenie w tle (zmiana hasła → ostrzeżenie „Cofnij wysłanie”);
      gdy mimo to minęło >5 s (navigator.userActivation.isActive === false) — przycisk „Zapisz wiadomość” (osobne kliknięcie) zamiast pobrania; wskazówka „Zachowaj” dla Edge/Chrome. NIE zweryfikowane na prawdziwym Edge
      (SmartScreen / polityki firmy mogą dodatkowo ostrzegać) — rezerwa: „Zmień sposób” → „otwórz pocztę” albo szkic w Outlooku (rejestracja aplikacji Microsoft, WDROZENIE.txt p. 7).
      DRUGA PRZYCZYNA / POPRAWKA (zgłoszenie właściciela 10.11: „Explorer dalej daje komunikat o zagrożeniu przy przygotowanym @”): w źródłach Chromium (download_target_determiner.cc) pobrany .eml z danger_level
      ALLOW_ON_USER_GESTURE przechodzi bez ostrzeżenia tylko gdy jest gest użytkownika ORAZ strona była w historii przeglądarki odwiedzona dzień wcześniej lub dawniej (czyszczenie historii, tryb InPrivate,
      polityki firmy — ostrzeżenie zawsze); okno „Zapisz jako” (showSaveFilePicker) pyta o taki plik ZAWSZE (crbug 40059513). Tego strona nie obejdzie. Nowy sposób wysyłki „folder” (js/podpis.js, domyślny na
      komputerze, gdy folder „delegacje” jest wskazany): ten sam plik .eml zapisany WPROST do folderu przez File System Access API, bez mechanizmu pobierania — bez ostrzeżenia o „niebezpiecznym pliku”; użytkownik
      klika plik dwukrotnie w folderze (Chromium oznacza zapisany plik znacznikiem pochodzenia z internetu, jak pobrany). Bez folderu zostaje pobranie .eml + wskazówka „wskaż folder”. Znacznik wyboru sposobu
      pmt-ui-poczta-v = 3 (jednorazowe wyzerowanie, żeby nowy domyślny sposób obowiązywał wszystkich). Test: testy/folder_app.js (plik w OPFS: nagłówki szkicu, ZIP w załączniku, zero zdarzeń „download”, bez adresu
      w komunikacie), paczka_test.js. NIE sprawdzone na prawdziwym Edge (otwarcie .eml z folderu w Outlooku/Poczcie Windows — też dopiero właściciel).
      UPROSZCZENIE PRZEPŁYWU Z FOLDEREM (prośba właściciela 10.11: „zbyt dużo przeskakiwania i kroków dla laika”, wariant A): w przeglądarkach z folderem (Chrome/Edge na komputerze) okno podpisu ma TRZY kroki (1 Podpisz,
      2 Sprawdzenie, 3 Wyślij) — ręczne wgrywanie (skany, pliki z innego miejsca) jest schowane pod linkiem „Wgraj ręcznie”; jedna główna akcja naraz (najpierw „Wskaż miejsce”, po zapisie dokumentów „Otwórz gov.pl”, bez
      wyszarzonych przycisków); opis mówi, które pliki wybrać na gov.pl (tylko polecenia — rozliczenie bez podpisu — i w jakich turach po 5); podpisane pliki są wczytywane od razu po powrocie na kartę (zdarzenia
      focus/visibilitychange; plik starszy niż 4 s bez czekania na drugi odczyt); po sprawdzeniu wszystkich okno przewija do „Wyślij”; opcjonalna jednolinijkowa podpowiedź (znika po „Ukryj” i po pierwszym wczytanym pliku):
      ustaw raz w przeglądarce „Pobrane → Lokalizacja” na folder „delegacje” — wtedy podpisane pliki z gov.pl trafiają tam same (strona nie może tego zmienić, a przeglądarka nie pozwala czytać folderu Pobrane; firma może
      zablokować zmianę — NIE sprawdzone na prawdziwej przeglądarce). Test: testy/folder_app.js. Bez folderu (telefon, Firefox, Safari) — bez zmian, cztery kroki.
      ASYSTENT PODPISU (prośba właściciela 10.11: „dalej zbyt dużo klikania, laik nie wie co zrobić”): w przeglądarkach z folderem okno „Dokumenty do podpisu” to jeden asystent (js/podpis.js: htmlAsystenta) — pasek
      „Folder · Podpis · Wysyłka”, tytuł, 2–3 krótkie kroki, JEDEN duży przycisk („Wskaż folder” → „Otwórz gov.pl” → „Wyślij”) i postęp na żywo („Wczytano 2 z 6 podpisanych poleceń”, nazwy plików do wybrania na gov.pl
      w turach po 5). Stan wynika z tego, co aplikacja sama wykryła; nic się nie przełącza ręcznie. Odręcznie, ręczne wgrywanie, pobieranie osobno, sposób wysyłki i zmiana folderu są pod „Inne sposoby i szczegóły”.
      Karty dokumentów zostają pod spodem. Bez folderu (telefon, Firefox, Safari) — dawne cztery kroki (widokKlasyczny). BŁĄD NAPRAWIONY przy okazji: poprzednia podpowiedź kazała ustawić pobieranie na folder „delegacje”,
      a aplikacja obserwowała tylko podfolder miesiąca — teraz obserwuje oba (folder główny i miesiąc). Test: testy/folder_app.js (38 kontroli; PMT_ZRZUTY=katalog zapisuje zrzuty stanów).
      PODPIS ODRĘCZNY W ASYSTENCIE (uwaga właściciela 10.11: „rozmawiamy tylko o gov.pl, a chciałbym analogicznego rozwiązania dla podpisu ręcznego”): po folderze asystent pyta JEDNYM ekranem „Jak chcesz podpisać
      dokumenty?” (dwie karty: Elektronicznie — gov.pl / Odręcznie — wydruk i skan); wybór jest zapamiętany na urządzeniu (pmt-ui-sposob-podpisu), a odnośniki „Wolę podpisać …” przełączają w obie strony. Ścieżka odręczna
      ma tę samą budowę co gov.pl: trzy krótkie kroki (wydruk — rozliczenia nie podpisujesz; podpis długopisem w miejscu „podpis pracownika”; skan zapisany w folderze „delegacje” albo przeciągnięty), JEDEN duży
      przycisk „Wydrukuj dokumenty” (+ „pobierz PDF do wydruku”), strefa na skany i postęp na żywo; skany z folderu aplikacja sama wczytuje i sprawdza (rozpoznanie podpisu odręcznego jak przy ręcznym wgraniu).
      Dawna sekcja „Wolę podpisać odręcznie” z „Inne sposoby” zniknęła (to zwykła ścieżka). Test: testy/folder_reczny_app.js (sztuczne skany z dane/skanuj_pliki.py zapisane do folderu), folder_app.js. NIE sprawdzone
      na prawdziwym skanerze/aplikacji skanującej (skany ze zdjęć pod kątem są odrzucane tak jak dotąd).
      ASYSTENT W KAŻDEJ PRZEGLĄDARCE + WYCIŚNIĘCIE RESZTY (zlecenie właściciela 11.11: „wyciśnij z tego wszystko, pamiętaj, że użytkownicy mogą mieć różne przeglądarki; podpowiedz, która jest najlepsza”):
      • Firefox, Safari, telefon (bez dostępu do folderów) dostają TEN SAM asystent (dawne cztery kroki są pod przełącznikiem „Pokaż wszystkie kroki naraz”, pmt-ui-widok-podpisu = klasyczny; w Chrome/Edge
        asystent jest zawsze). Pasek „Dokumenty · Podpis · Wysyłka”; gov.pl: „Pobierz dokumenty do podpisu” (jeden przycisk; od 12.11 pobiera polecenia ORAZ rozliczenie wydatków — rozliczenia się nie podpisuje, ale ma trafić do folderu Pobrane) → „Podpisz dokumenty na
        gov.pl” (link, pliki tury, duża strefa na podpisane pliki, pasek „0 z 6”); odręcznie: „Wydrukuj dokumenty” → skany. Na telefonie zamiast pola przeciągania jest przycisk „Wybierz podpisane pliki”.
        Rozliczenie wydatków przyjmuje się samo (też w Chrome/Edge: bez śladu na liście dopasowań).
      • „Wskaż folder (np. Pobrane)”: zwykły wybór folderu (<input webkitdirectory>, działa w Chrome, Edge, Firefox, Safari na komputerze) — aplikacja z całego folderu odsiewa po cichu tylko podpisane dokumenty
        TEGO miesiąca (plik nie starszy niż pierwsze pobranie/wydruk, 21 dni gdy nie było; podpisany PDF musi zawierać nasz oryginał albo nosić nazwę dokumentu; .xades musi dotyczyć naszego dokumentu; skany i obrazy
        tylko przy podpisie odręcznym; niepodpisane oryginały, cudze podpisane PDF-y, notatki i pliki Worda pomijane bez komunikatów). Gdy nic nie pasuje — informacja „Nie widzę tu nowych podpisanych plików…”.
        Odnośnik jest też w Chrome/Edge (gdy firma blokuje zmianę „Pobrane → Lokalizacja”).
      • Upuszczanie plików i FOLDERÓW w DOWOLNYM miejscu okna (js/upuszczanie.js: webkitGetAsEntry, odczyt partiami, głębokość 4, limit 600; wpisy pobierane synchronicznie w drop): pliki wprost idą do zwykłego
        wgrywania, z upuszczonego folderu — tylko wyglądające na podpisane dokumenty (jak wyżej). Podświetlenie całego okna „Upuść tutaj…”.
      • Chrome/Edge: obserwacja folderu działa także, gdy karta aplikacji jest w tle (użytkownik na gov.pl) — po powrocie wszystko jest wczytane, a w tytule karty jest znacznik „✔ 3/6” (znika po powrocie);
        przy prośbie o zgodę podpowiedź „Zezwalaj przy każdej wizycie” (pytanie nie wraca).
      • Podpowiedź o przeglądarce (tylko komputer, tylko przeglądarki bez folderów, zamykana): „W Microsoft Edge albo Google Chrome na komputerze robię to za Ciebie — wystarczy raz wskazać folder”; Brave
        domyślnie blokuje dostęp do folderów (brave://flags/#file-system-access-api).
      Testy: testy/asystent_pobieranie_app.js (26 kontroli: UA Firefoksa, pobranie, folder „Pobrane” z odsiewem, skany, upuszczenie pliku i folderu, widok klasyczny, wysyłka), testy/asystent_telefon_app.js
      (10: telefon 390 px), testy/upuszczanie_test.js (8: wpisy folderów), testy/folder_app.js (42: praca w tle, tytuł karty). Zestaw testów domyślnie ustawia widok klasyczny (opcja widokPodpisu w wspolne.js;
      widokPodpisu: null = prawdziwy domyślny asystent). NIE sprawdzone: prawdziwy Firefox i Safari (w tym środowisku nie ma ich silników — logika stoi na standardowych interfejsach: webkitGetAsEntry,
      webkitdirectory, DataTransfer), prawdziwe okno wyboru folderu „Pobrane” w Chrome/Edge (przeglądarka może odmówić wskazania folderu z „wrażliwych” miejsc), polityki firmowe.
      Wycieczka po aplikacji („samouczek”): flaga „pokazana” zapisywana przy pierwszym samoczynnym wyświetleniu (wcześniej dopiero po zamknięciu — kto wylogował się bez zamknięcia, widział ją przy każdym logowaniu).
      Testy: podpis_offline_app.js (wolny serwer, zmiana hasła, brak aktywności użytkownika), zywe_app.js.
- [x] EDGE OTWIERAŁ POCZTĘ BEZ ZAŁĄCZNIKA (zgłoszenie właściciela 5.11, po poprawce pobierania): najprawdopodobniej zapamiętany w Edge sposób „otwarcie poczty” (mailto: nie umie dołączyć pliku) — wybór jest osobny w każdej
      przeglądarce i został po próbach, gdy Edge blokował .eml. Poprawka: obok „Wyślij” widać „Sposób: …” (przy mailto: „samo otwarcie poczty — paczkę dołączysz sam”); jednorazowe wyzerowanie dawnego wyboru
      (znacznik pmt-ui-poczta-v = 2, od zmiany „folder” = 3, js/poczta.js wczytajSposobWysylki; test jednostkowy w paczka_test.js). Gdyby przyczyną był nowy Outlook (gubi załącznik w .eml z X-Unsent) — sposób „szkic w Outlooku” (WDROZENIE.txt p. 7).
- [x] DŹWIĘKI I PODKŁAD (podkład usunięty 28.11 — patrz wyżej; prośba właściciela 5.11; wybór: wszystkie cztery grupy efektów, dźwięk domyślnie włączony, własny podkład retro-futurystyczny w kodzie): js/dzwiek.js — synteza w Web Audio (bez plików i licencji; „viralowe”
      utwory z TikToka/Instagrama odpadają: prawa autorskie, strona publiczna). Efekty: klik, okno/okno-zam, motyw, ok/zle/wszystkie (podpisy), wyslano, gen-start/gen-koniec, odhacz/odhacz-wyl. Podkład: Am–F–C–G, 96 BPM,
      pad + arpeggio z echem + bas + cicha perkusja, melodia w drugiej połowie pętli; planowany z wyprzedzeniem (setInterval 90 ms). Przyciski: #dzwiek i #muzyka w nagłówku (desktop), sekcja „Dźwięk” w menu konta
      (telefon); krok wycieczki „Dźwięk i muzyka”. Kontekst audio powstaje przy pierwszym geście; karta w tle jest zawieszana. Testy: dzwiek_test.js (renderowanie offline do liczb), dzwiek_app.js, plan_app.js (odhaczanie),
      podpis_offline_app.js (podpisy, wysyłka). NIE sprawdzone: jak to brzmi na prawdziwych głośnikach (poziomy i proporcje pasm zmierzone, nie wysłuchane) i zachowanie iOS przy wyciszonym dzwonku.
- [x] WERSJA WEB W ARKUSZU (uwaga właściciela 5.11: panel administracji nie pokazuje nikogo na najwyższej wersji; web miał inny numer niż program): aplikacja web zgłaszała stały numer silnika „web 3.24.0”,
      więc w zakładkach Uzytkownicy i Sesje wyglądała na starszą od programu 3.25.1. Teraz js/dostep.js WERSJA = numer najnowszego programu (WERSJA_PROGRAMU w PMT_Delegacje.py) → w arkuszu „web 3.25.1”;
      dostep_test.js pilnuje zgodności (przy nowym wydaniu programu trzeba podbić oba numery). Numer programu w kolumnie „Wersja” zmienia się dopiero po uruchomieniu programu, aktualizacji i logowaniu.
- [x] DŹWIĘKI v2 (na pytanie właściciela „czy może być jeszcze lepiej”): wspólny tor zbudujTor() — pogłos (splot z syntetyczną odpowiedzią impulsową małej sali, tylko dla dzwonków i okien; klik, odhaczenie i błąd
      zostają suche), kompresor i limiter; podkład stereo (pad rozstawiony w panoramie, echo „ping-pong”), „pompowanie” padu i arpeggia w rytm stopy, filtr otwierający się w ciągu 8 taktów, vibrato w melodii, dzwoneczek
      na początku pętli i wypełnienie przed jej końcem; muzyka cichnie o ok. 40% na czas efektu (przygluszMuzyke). Odsłuch A/B: pliki *_v2.wav. Testy: dzwiek_test.js (pogłos zanika, stereo, przyciszanie, poziomy w pełnym torze).
- [x] DŹWIĘKI v3 — FINALNY SZLIF (po „Fajne”, prośba o ostatnie dopracowanie): pętla podkładu 16 taktów (ok. 40 s) zamiast 8: Am F C G (akompaniament) → Am F C G (z melodią) → F C G Am (inny kierunek) → F G Am E
      (E-dur: napięcie przed powrotem), mocniejsze wypełnienie przed końcem pętli, dzwoneczek na jej początku; odrobina „ludzkiego” wykonania w arpeggiu (opóźnienie do 7 ms, głośność ±8% — dźwięk nie jest identyczny przy każdym
      przejściu); suwak „Głośność” w menu konta (0–100%, domyślnie 70% = poziom wzorcowy, 100% ≈ +3 dB; limiter pilnuje przesterowania; zapamiętany: pmt-ui-glosnosc; przy puszczeniu suwaka krótki dźwięk próbny).
      Pełna regresja (21 zestawów) zielona. NIE sprawdzone: brzmienie na prawdziwych głośnikach/słuchawkach (poziomy zmierzone, nie wysłuchane przeze mnie), iOS z wyciszonym dzwonkiem.
- [x] 9.11 — czwarta porcja zmian (prośba właściciela): (1) PACZKA OTWIERANA W EKSPLORATORZE: klasyczny ZIP (ZipCrypto + deflate, js/zipklasyczny.js) jako szyfr podstawowy (obowiązuje od razu po wdrożeniu); AES-256 (js/zipaes.js) nadal działa i wybiera się go w arkuszu
      (Ustawienia → format_paczki: klasyczny | aes; brak/puste/starszy skrypt = klasyczny); hasło tylko ASCII przy klasycznym (przy „aes” dowolne); wiadomość przy „aes” mówi odbiorcy o 7-Zip/WinRAR. (2) DŹWIĘKI: podkład domyślnie WŁĄCZONY (rusza przy pierwszym geście;
      jednorazowa podpowiedź; kto wyłączy, ma wybór zapamiętany; przycisk nutki odzwierciedla WYBÓR, nie to, czy już gra) oraz nuta dla każdego punktu trasy w pokazie generowania (7 nut z akordu, wznoszące się, w rytm siatki ósemek podkładu albo same).
      (3) PODPIS ODRĘCZNY wymagany tylko na poleceniach wyjazdu: rozliczenie wydatków bez podpisu pod tabelą nie jest już „błędem podpisu” (stan poprawny, komunikat „Rozliczenie przyjęte — podpis odręczny nie jest na nim wymagany”; skan nadal trzeba wgrać);
      wcześniej oceniona na czerwono jest sprawdzana ponownie przy otwarciu okna. Podpis elektroniczny sprawdzany jak dotąd na każdym dokumencie. NIE sprawdzone: Eksplorator Windows na prawdziwym komputerze, brzmienie nut na głośnikach.
- [x] 9.11 — piąta porcja zmian (prośby właściciela): (1) SIECI „cel wyjazdu” bez stacji paliw (Stacja Paliw/Moya/Shell) i bez Kauflandu (silnik/sieci_cel.txt, dane przykładowe web/przyklad/*). (2) OKNO PODPISU: cztery kroki
      (dawny krok „Pobierz dokumenty”/ZIP usunięty); w kroku „Podpisz” dokumenty pobiera się pojedynczo jako PDF, a „Otwórz gov.pl” odblokowuje się po pobraniu (publicznej strony gov.pl nie da się otworzyć z wgranymi plikami; jedyna droga to oficjalna integracja z Podpisem Zaufanym — formalności i serwer, warunków nie sprawdzałem). (3) ROZLICZENIE bez podpisu w całym obiegu: sprawdzanie (skan bez podpisu i PDF bez zmian = „przyjęte”), podglądy 3D (pole „niewymagany”, bez rysowanego podpisu i znaczków), etykiety („czeka na plik”,
      „przyjęte”). (4) ADRES w pięciu polach w „Moich danych” (sama nazwa ulicy — „ul.” dopisuje program; przełącznik Ulica / wieś; podgląd „Na dokumentach”; podpowiedź przy znanej wsi; sprawdzenie na mapie z „Zapisz mimo to”; nr mieszkania opcjonalny), PDF bez zmian, migracja starych profili, pasek „Zapisz” przyklejony do dołu okna. (4a) FOLDER „delegacje” (Chrome/Edge): aplikacja sama tworzy w miejscu wskazanym raz folder „delegacje” z podfolderami miesięcy („wrzesień 2026”) i od razu zapisuje w nim dokumenty (niski blok w kroku „Podpisz”), aplikacja sama zauważa podpisane pliki zapisane tam po podpisie na gov.pl, wczytuje je i sprawdza w tle, potem zapala „Wyślij”; bez tego API zostaje
      pobieranie pojedynczych PDF-ów i ręczne wgrywanie (js/folder.js, podpis.js, testy/folder_test.js, testy/folder_app.js). NIE sprawdzone na prawdziwym Chrome/Edge z oknem wyboru folderu (w teście podstawiona prywatna pamięć przeglądarki). (5) ANALIZA „3 delegacje → 2” (tylko raport, bez zmian
      w kodzie): silnik dzieli dni zachłannie wg MAX_KWOTA_DOKUMENTU 986,34 zł i 30 wierszy; 575,91+726,33+614,76=1917,00 zł, a dwa sąsiednie polecenia razem to ≥1302,24 zł — więc scalenie nie jest możliwe bez zmiany SAMYCH DNI.
      (6) NAGŁÓWEK POLECENIA: pieczątka podpisu zaufanego z gov.pl (prawy górny róg 1. strony, do ok. 28 mm od góry) zasłaniała numer centrum kosztów nad napisem „Centrum” — odstęp po bloku firmy/NIP 3→10 mm (PMT_Delegacje.py, wyciąg silnika odświeżony), całe polecenie jest o 7 mm niżej (pełny dokument, 30 wierszy trasy, kończy się ok. 270 mm, a strona łamie się przy 277 mm); test układu w testy/folder_app.js (pdftotext -bbox).
- [x] 12.11 — poprawki po teście właściciela (Firefox, Edge; 11 punktów):
      (1) SAMOUCZEK: przycisk „Dalej” wychodził poza ekran (trzynaście kropek obok trzech przycisków w jednym wierszu) — karta jest teraz kolumną z ograniczoną wysokością, opis przewija się wewnątrz, kropki w osobnym
      wierszu nad przyciskami (css/aplikacja.css .wyc-*). Test: testy/wycieczka_uklad_app.js (komputer, niskie okno, telefon 390×700 i 360×560; każdy krok: karta i przyciski w całości na ekranie).
      (2) MOJE DANE: pola ulicy, miejscowości i numerów nie przyjmują już cyfr tam, gdzie ich nie ma — ulica: bez cyfr (przedrostek ul./al./pl./os. zostaje, numer budynku jest w osobnym polu; wyjątek: nazwy typu
      „3 Maja”, „1000-lecia”), miejscowość i wieś: bez cyfr; krótkie wyjaśnienie pod polem (js/adres.js: miejscowoscWTrakcieWpisywania, ulicaWTrakcieWpisywania; filtrujPole w js/aplikacja.js; testy: adres_pola_test.js, adres_app.js).
      (3) DŹWIĘK GENEROWANIA zsynchronizowany z kropkami: dotąd wszystkie kropki zapalały się naraz (skok postępu silnika), a nuty szły co ósemkę podkładu — kilka kropek świeciło bez dźwięku. Teraz kropki zapalają się
      JEDNA PO DRUGIEJ (kolejka w js/widowisko.js), każda dokładnie w chwili swojej nuty: dzwiek.punkt(i, n) zwraca, za ile ms nuta zabrzmi (−1: nic nie zagra → kropki co 330 ms), odstęp między nutami to zawsze ósemka
      (312,5 ms, także bez podkładu); pokaz wyników czeka na ostatnią kropkę (kliknięcie/Esc pomija), a dzwonek „koniec” gra dopiero po niej (opcja naKoniec). Testy: widowisko_app.js (odchyłka kropka↔nuta ≤ 120 ms,
      0 w teście), dzwiek_test.js, dzwiek_app.js (7 kropek i 7 nut, odstęp ≥ 280 ms).
      (4) 1917 zł = DWA polecenia, nie trzy (silnik PMT_Delegacje.py → web/silnik/pmt_silnik.py): liczba poleceń wynika z sufitu kwoty (ile_dokumentow). Dni dzielone na dokumenty z mnożnikiem drogi PER DOKUMENT,
      a gdy to nie wystarcza — retry z dłuższymi skokami między miejscowościami (PROBY_LICZBY_POLECEN), zdejmowanie do 4 dni i zamiana dwóch dni datami. W teście 1917 zł przy 10 kombinacjach (pięć baz × dwa PESEL-e)
      dwa polecenia wychodzą w 9. KWOTY BLISKIE SUFITU (np. 1972 zł przy 1972,68 zł) i niektóre odległe układy (np. Kielce przy PESEL …345: dni po 8 wierszy) mogą nadal dać trzy polecenia — to NIE jest błąd sum
      (każde polecenie mieści się w limicie kwoty i 30 wierszy), tylko brak układu w dwóch. Czas generowania: do kilku dodatkowych przebiegów tylko wtedy, gdy pierwszy układ nie mieści się w liczbie poleceń z kwoty.
      testy_pmt.py: 1334 z 1335 (jedyne niepowodzenie: fontTools bez modułów natywnych — środowiskowe).
      (5) ROZLICZENIE WYDATKÓW trafia do użytkownika także w trybie pobierania (Firefox, Safari, telefon): „Pobierz dokumenty” pobiera polecenia i rozliczenie (7 PDF-ów); w trybie folderu zapisywało się od początku.
      (6) FOLDER „delegacje” NA PULPICIE: w Chrome/Edge zostaje jak było (okno wyboru otwiera się na Pulpicie, „Nowy folder” → „delegacje”; przeglądarka nie pozwala aplikacji sama założyć folderu — zob. wyżej).
      W Firefoksie/Safari dodana zwinięta podpowiedź w kroku „Pobierz dokumenty”: jak raz ustawić folder pobierania na Pulpit\delegacje (menu przeglądarki).
      (7) Test w Firefoksie: wszystkie powyższe poprawki dotyczą też trybu pobierania; NIE sprawdzone na prawdziwym Firefoksie ani Safari (testy idą w Chromium z podstawionym brakiem File System Access).
      (8) RĘCZNE POTWIERDZENIE PODPISU w każdym stanie: dla odręcznego (skan) jedno kliknięcie jak dotąd; dla podpisu elektronicznego odrzuconego przez program (cudzy podpis, zmieniony dokument, brak podpisu,
      plik nie do odczytu) — „Potwierdź ręcznie mimo ostrzeżenia…” → ramka z ostrzeżeniem → „Tak, potwierdzam podpis” / „Anuluj”; zapisuje się ślad „potwierdzone ręcznie MIMO ostrzeżenia programu”
      (weryfikacja.potwierdzoneMimoOstrzezenia). ZMIANA wcześniejszej decyzji: do 12.11 cudzego podpisu nie dało się potwierdzić wcale; jeśli ma wrócić — wystarczy zawęzić maProblem() w js/podpis.js.
      (9) gov.pl nie działa u właściciela: po stronie aplikacji nic do naprawy (adres bez zmian: gov.pl/web/gov/podpisz-dokument-elektronicznie-wykorzystaj-podpis-zaufany; nie mam jak go otworzyć z tego środowiska). W kroku gov.pl
      dodana podpowiedź „gov.pl się nie otwiera albo nie działa? … spróbuj później albo podpisz odręcznie”; wszystkie dokumenty można też potwierdzić ręcznie (pkt 8).
      (10) WYBÓR PRZEGLĄDARKI: podpowiedź w oknie podpisu wskazuje Microsoft Edge (jest w Windows) albo Google Chrome na komputerze — tam aplikacja sama zapisuje dokumenty w folderze „delegacje” i wczytuje podpisane
      pliki; w Firefoksie/Safari/na telefonie wszystko działa, ale pliki pobiera się i wskazuje ręcznie.
- [x] 15.11 — PRZESZKLENIE KAFLI (prośba właściciela; wybrany wariant „S2”): kolorowe bloki zostają w pełni kryjące (BENTO v3, bez rozmycia tła — to było kosztowne w każdej klatce), ale dostały „szkło”: skośny odblask w rogu
      (--sz-polysk), trzy miękkie, jaśniejsze „chmury” wewnątrz kafla (--sz-mgla) i grubszą, jaśniejszą krawędź (jasna linia od góry i z lewej, światło wpadające od góry, poświata od spodu). Czyste gradienty i cienie — bez kosztu
      dla karty graficznej; wygląd jest taki sam w Nocy i w Dniu (kafle mają wspólny biały tekst na kolorze). Reguła: css/aplikacja.css, blok „BENTO v3”. Test wykres_kalendarz_app.js czyta teraz kolor BAZOWY kafla (ostatni
      gradient), bo wyżej leżą białe warstwy przeszklenia. ODRZUCONE po podglądzie: chmury w tle sceny (zbyt ciężkie, na pulpicie zasłonięte kaflami; wymagałyby wyłączania na słabszych komputerach) oraz wersja
      półprzezroczysta z rozmyciem tła (brudne kolory, gorszy kontrast tekstu, koszt).
- [x] 29.11 (wieczór) — DELEGACYJAI v2 (uwagi właściciela po wdrożeniu, ze zrzutem: „to miejsce byłoby lepsze, ale obawiam się, że nadal mało widoczne; powoli pulsował; przedstawił się po uruchomieniu; okno czatu po tej samej stronie ekranu co ikona”). NIE WDROŻONY — czeka na zgodę po obejrzeniu zrzutów.
      (1) MIEJSCE: domyślnie po prawej (24 px od krawędzi), środkiem na 67,5 % wysokości okna (≈ miejsce ze zrzutu właściciela: po prawej, w pustej części kafla trasy, nad etykietami); na ekranach niższych niż 700 px nadal nisko (nad paskiem zakładek na telefonie), bo wyżej zasłaniało przyciski „Plan” i strzałki kalendarza.
      Nowe położenie zdejmuje też znane ograniczenie ze strzałką hologramu na telefonie (390×844: strzałka od y = 603, przycisk do y = 604).
      (2) POWOLNE PULSOWANIE: pierścień rozchodzi się od przycisku (zycie-ai-puls, 3,6 s: obwódka 4 px, skala 1 → 1,9, opacity .95 → 0) i przycisk „oddycha” (zycie-ai-oddech, właściwość scale 1 → 1,08, ten sam okres). Tylko pod html.zyje i bez „Ogranicz ruch”; stoi, gdy przycisk jest niesiony, schowany albo rozmowa jest otwarta;
      przy słabej grafice (render programowy: data-lekko, ta sama zasada co lekki deszcz 0/1) go nie ma. Kto otworzył rozmowę ≥ 3 razy, widzi pulsowanie tylko przez pierwsze 25 s po uruchomieniu (żeby nie męczyło na stałe — zmiana to jedna linia w js/rozmowa.js). Koszt: animowane tylko opacity/scale (kompozytor);
      pomiar w tym środowisku (render programowy): bez życia 0 %, z życiem bez pulsu ≈ 380 % rdzenia, z pulsem ≈ 380–389 % — różnica w granicach szumu.
      (3) PRZEDSTAWIENIE SIĘ: po uruchomieniu (gdy aplikacja skończy wchodzić, nie ma otwartego okna, wycieczki ani palety; ≈ 1,5 s po tym) przy przycisku pojawia się bąbel „Cześć[, Imię]! Jestem DelegAI. Podpowiem, ile zostało do limitu, gdzie jedziesz i co czeka na podpis. Kliknij mnie i zapytaj.” z przyciskami „Zapytaj” i „Później” i krzyżykiem.
      Pokazuje się przy najwyżej 3 uruchomieniach (licznik pmt-ui-ai-intro) i wcale, gdy ktoś już otworzył rozmowę (licznik pmt-ui-ai-uzycia); znika sam po 18 s (nie, gdy kursor jest nad nim); po tej samej stronie ekranu co przycisk (nad nim albo pod), z ogonkiem. W testach wyłączony (wspolne.js: opcja intro: true go włącza; window.__aiIntro skraca czasy).
      (4) OKNO ROZMOWY po stronie przycisku: to już NIE jest wspólny arkusz (wyśrodkowany, modalny), tylko panel niemodalny (#ai-okno, role=dialog aria-modal=false) przyczepiony do przycisku: prawy przycisk → panel po prawej (prawe krawędzie równo), lewy → po lewej; nad przyciskiem, gdy jest miejsce (zostawia ≈ 72 px na nagłówek, żeby nie zasłaniać wyszukiwarki, dzwonka i konta),
      inaczej pod nim; szerokość 400 px (na telefonie szerokość ekranu − 16); podąża za przyciskiem przy przeciąganiu i przy zmianie rozmiaru okna; reszta aplikacji zostaje aktywna (można rozmawiać, patrząc na kalendarz). Przycisk przełącza panel (aria-expanded), ✕ i Esc zamykają (fokus wraca na przycisk); pod modalnymi oknami (podpis, uwagi, logowanie) panel i przycisk się chowają i wracają z zachowaną rozmową.
      Tło panelu i bąbla: prawie nieprzezroczyste (0,94 / 0,95) — reguła html:not(.soczewka) .szklo podmieniała przyciemnienie na przezroczyste i tekst było widać „przez” kafle; aplikacja nie rozmywa tła (przełącznik html.szklo-blur jest wyłączony), więc czytelność daje samo przyciemnienie.
      Testy: testy/delegacyjai_app.js (≈ 100 kontroli: położenie panelu przy przeciąganiu w 4 miejsca, nad/pod, zmiana rozmiaru okna, pulsowanie i jego wyłączanie, powitanie: pojawianie się, strona, licznik, auto-ukrycie, ponowne pokazanie, „Zapytaj”, krzyżyk, telefon).
- [x] 29.11 — DELEGACYJAI: LOKALNY ASYSTENT ROZMOWY, WARIANT A (prośba właściciela: „robimy takiego chatbota”, wybór: bez zewnętrznego modelu). WDROŻONY jako PR #26 (07af5da, 29.11); poniżej opis pierwszej wersji — POZYCJA DOMYŚLNA, OKNO ROZMOWY, PULSOWANIE i POWITANIE zmienia wpis „v2” powyżej (2 cm wyżej i okno modalne są nieaktualne).
      GDZIE JEST (dwie rundy uwag właściciela: „ikonka niewidoczna” → „w prawym dolnym rogu, okrągła, trochę większa, zawieszona, do przesuwania w każde miejsce ekranu, zielona albo biała”): PŁYWAJĄCY OKRĄGŁY PRZYCISK 68 px (position: fixed, z-index 50 — nad kaflami,
      pod oknami/paletą/wycieczką), domyślnie w prawym dolnym rogu, 24 px od prawej i 2 cm (≈ 75,6 px CSS) wyżej niż sam róg — odstęp od dołu ≈ 100 px (prośba właściciela „przenieś go 2 cm wyżej”; na telefonie tak samo wyżej niż wcześniej, czyli 2 cm nad paskiem zakładek).
      Na ekranach niższych niż 700 px (np. 360×640) domyślnie zostaje NIŻEJ (bez 2 cm), bo tam 2 cm zasłaniało przyciski „Plan” i strzałki kalendarza (test delegacyjai_app.js sprawdza, że w pozycji domyślnej przycisk nie zasłania żadnego przycisku przy 6 rozmiarach ekranu).
      ZNANE OGRANICZENIE: na telefonie w zakładce „Dokumenty” prawa strzałka hologramu leży w prawym dolnym rogu kafla, więc domyślne miejsce przycisku zasłania ją częściowo (390×844: ≈37 %, 430×932: ≈79 %); odsłania ją przeciągnięcie przycisku, a kartki obraca też klik w kartkę i klawisze ←/→.
      Zielony gradient (--ziel) z białą chmurką z trzema kropkami — WYBRANY przez właściciela („zielony przycisk z białą chmurką jest ok”); wariant biały (klasa .bialy) został w CSS, ale jest nieużywany. PRZESUWANIE: mysz, dotyk i pióro (pointer events; próg 6 px odróżnia kliknięcie od przeciągnięcia; wskaźnik jest przechwytywany OD RAZU przy naciśnięciu, bo szybki ruch wychodził poza przycisk i przeciąganie się nie zaczynało; preventDefault na pointerdown/dragstart/selectstart,
      bo Chromium potrafił przerwać przeciąganie pointercancel); przycisk nie wychodzi poza okno (margines 8 px); pozycja to ułamki zakresu ruchu zapisywane w localStorage (pmt-ui-ai-poz), więc po zmianie rozmiaru okna zostaje w tym samym „miejscu” i w całości na ekranie; z klawiatury Shift + strzałki (24 px).
      Po kliknięciu otwiera rozmowę (po przeciągnięciu przeglądarka wysyła jeszcze click — ignorowany przez 400 ms); pod otwartym oknem (rozmowa, podpis, logowanie) jest schowany (MutationObserver na #arkusz-tlo). ROŚNIE, gdy zbliża się kursor (jak ikona w doku, do ≈1,3× nad nim; --ai-skala ustawia js/rozmowa.js, tylko mysz,
      tylko transform, jedna klatka na ruch, nasłuch w fazie przechwytywania, przy „Ogranicz ruch” wcale) — świadomy wyjątek od trybu spokojnego. Dawny chip w nagłówku i okrągły przycisk obok paska zakładek zostały USUNIĘTE (pasek zakładek jest bez zmian); wejście zostaje też w palecie Ctrl+K.
      CO TO JEST: okno rozmowy, które odpowiada z DANYCH NA URZĄDZENIU: limity poleceń (reszta, procent, pasek zużycia), dni i trasy
      (dziś, jutro, „w piątek”, „16.09”, „16 września”, następna delegacja), plan wizyt (postęp dnia), suma i kilometry, podpisy, wysyłka, miejscowości, dni wolne, koniec miesiąca, a także krótkie poradniki (generowanie, podpis, wysyłka,
      urlop, kwota, usuwanie dokumentów, pliki i „Pobrane”, instalacja, hasło, dane, motyw, tryb pracy). Przyciski pod odpowiedzią wykonuje aplikacja (otwórz podpisywanie, Moje dane, uwagę, instalację, przełącz motyw, pokaż dzień).
      JAK DZIAŁA: js/delegacyjai.js to CZYSTA FUNKCJA odpowiedz(pytanie, migawka) — rozumie pytanie przez normalizację (bez polskich znaków), przedrostki słów (limit/limitu/limicie) i ważone reguły; poniżej progu mówi uczciwie „Tego nie wiem
      na pewno” i podaje podpowiedzi + „Napisz uwagę” (zamiast zgadywać). Migawkę buduje aplikacja (kontekstRozmowy() w js/aplikacja.js): miesiąc na ekranie, plan wizyt (przykład z okolicy domu jest „dzisiaj”, jak na kaflu Dziś, i oznaczony jako
      przykład), limity — BEZ PESEL-u, adresu i punktów trasy (test to sprawdza). js/rozmowa.js to interfejs w sztandarowym arkuszu aplikacji; css/rozmowa.css. Rozmowa żyje tylko w pamięci strony (znika po odświeżeniu i po „Wyczyść rozmowę”),
      nic nie jest zapisywane ani wysyłane — test sprawdza, że rozmowa nie wykonała ANI JEDNEGO żądania sieciowego. Odpowiedzi nie mają form rodzaju (test przegląda kod).
      RUCH: dopisywanie wiadomości i kropki „pisze…” (420 ms) to animacje „zycie-ai-*” tylko pod html.zyje i bez „ogranicz ruch”; w trybie spokojnym odpowiedź jest od razu; animowane wyłącznie opacity i transform.
      GRANICE (świadome): to NIE jest model językowy — nie zna spraw spoza listy, nie prowadzi dialogu z pamięcią kontekstu („a jutro?” działa jako nowe pytanie z datą, nie jako dopowiedzenie), nie zmienia danych (poza motywem na prośbę).
      WARIANT B (nieprzyjęty): prawdziwy model przez Apps Script — klucz po stronie serwera, koszt za wiadomość, dane wychodzą na zewnątrz (trzeba by wysyłać kontekst bez PESEL-u i limitować użycie na osobę).
      Testy: testy/delegacyjai_test.js (silnik, 51 kontroli, Node), testy/delegacyjai_app.js (okno, odpowiedzi z przykładu, akcje, paleta, telefon, życie, migawka z prawdziwej aplikacji, brak ruchu w sieci).
- [x] 29.11 — POPRAWKI PO PRÓBIE (właściciel, 3 zrzuty): (1) PUSTY STAN HOLOGRAMU BYŁ UCIĘTY: puste kartki miały klasę .duch, która zderzała się z globalną regułą .duch z aplikacji (position:absolute; top:50%; translate:0 -50%; na telefonie display:none) — kartki były przesunięte o pół wysokości w górę, a na telefonie
      ukryte. Klasa zmieniona na .pustka (js/holo.js, css/holo.css, testy); pusty stan ma mniejszą i niższą scenę (.holo.pusty: --cw min(34cqi,36cqh), --cy 39cqh; środek pierścienia to teraz zmienna --cy). Test: żadna kartka nie wychodzi poza okno ani pod podpis, brak dziedziczenia translate/display.
      (2) DESZCZ 0/1: BARDZIEJ ZIELONY I W PRZESTRZENI: kolor Matrixa (głowa #d6ffe3, tułów rgb 30 255 100), kontener .gen-deszcz z perspective:520px, każda kolumna na innej głębokości (--z −260…+160 px w translate3d; dalej: mniejsza, wolniejsza 9,5 s, ciemniejsza; bliżej: większa, szybsza 4,5 s, jaśniejsza). Nadal tylko transform. Test: zróżnicowanie głębi, korelacja z prędkością, zielony kolor.
      (3) DLACZEGO TRASY WYPADŁY W KAŻDY PIĄTEK (październik 2026: 2, 9, 16, 23, 30 + 6, 13, 14, 19, 27)? Nie ma żadnej reguły o piątkach (sprawdzone w PMT_Delegacje.py: dzień tygodnia nie wpływa na wybór dni poza sobotami/niedzielami w trybie wieczornym). Przyczyna: generuj_trasy wybiera dni „równomiernie po INDEKSACH dni roboczych”
      (krok = liczba dni roboczych / potrzebna liczba dni, int(i*krok)), a tydzień ma 5 dni roboczych, więc krok bliski 2,5 albo 5 „zahacza” o te same dni tygodnia (np. 22 dni robocze i 9 dni: poniedziałki ×4, środy ×4, ani jednego wtorku i piątku); potem dni, które się nie układają, są zastępowane kolejnymi z listy,
      a przycinanie do kwoty zdejmuje najdłuższe dni — i zostają te same dni tygodnia. Pomiar silnika (22 przebiegi, 4 bazy × 3 kwoty + 10 losowych PESEL-i, wrzesień/październik): ogółem 20–21 % piątków, ale w 3 z 22 przebiegów 4 piątki, w jednym 5 z 15. Wrześniowy przykład nie ma ani jednego piątku.
      ZNANE OGRANICZENIE, NIE NAPRAWIONE (zmienia dni przy ponownym wygenerowaniu miesiąca, więc wymaga decyzji właściciela). Propozycja: rozkład po tygodniach (liczba dni na tydzień proporcjonalna do dni roboczych tygodnia) i rotacja dnia tygodnia między tygodniami z przesunięciem zależnym od PESEL-u (przy okazji koledzy jeżdżą w różne dni).
- [x] 28.11 — USUNIĘTO KOMUNIKAT „ANIMACJE MOGĄ BYĆ WOLNE” (właściciel: „nie chcę takiego komunikatu dla użytkowników”): js/aplikacja.js bez ostrzezGrafike() i jej wywołania (dawniej okno po 3,5 s na grafice liczonej procesorem, raz na konto).
      Zostaje cicha detekcja grafikaProgramowa() (SwiftShader/llvmpipe/Basic Render): na jej podstawie aplikacja sama dobiera lżejszy ruch — dziś cyfrowy deszcz w pokazie generowania (kilkanaście kolumn zamiast kilkudziesięciu, bez migotania). Test: spokoj_app.js sprawdza, że po 4,5 s nic nie wyskakuje.
- [x] 28.11 — CYFROWY DESZCZ ZER I JEDYNEK W PANELU POKAZU LICZENIA TRAS (prośba właściciela: „coś jak w matrixie”, ale zero-jedynkowe; po pierwszej wersji w tle całego ekranu doprecyzował: ma być W TYM POLU, czyli w panelu „Układam trasy…”, bo to pole było puste):
      js/widowisko.js (zbudujDeszcz) + css/aplikacja.css (.gen-deszcz, .gen-kol, zycie-gen-deszcz). Kolumny cyfr 0/1 przesuwają się w dół WEWNĄTRZ panelu (pierwsze dziecko .gen-panel, przycięte do zaokrąglonych rogów), pod napisami i krzywą trasy; każda kolumna z jasną „głową” i gasnącym ogonem;
      u góry panelu stała poświata (::after), żeby tytuł i etapy były czytelne. Jaśnieje z fazami (GPS .5 → trasy .75 → druk .95), po wynikach znika. Zasłona .gen-tlo bez zmian (pierwsza wersja ją przyciemniała — cofnięte).
      KOSZT: tylko transform (kolumna = jedna animacja zycie-gen-deszcz; pętla bez szwu: dwie identyczne połowy o wysokości = wielokrotność okresu wzoru jasności), bez canvasa na pełny ekran, bez filtrów i masek na kontenerze; pełny wariant 23 kolumny + migotanie 2 kolumn co 0,32 s,
      lekki (grafika programowa) 12 kolumn bez migotania. Działa tylko przy html.zyje (jak cały pokaz; przy „Ogranicz ruch” pokazu nie ma). Testy: widowisko_app.js (nowe kontrole deszczu).
- [x] 28.11 — HOLOGRAM DOKUMENTÓW ZAMIAST PROBÓWEK (prośba właściciela po trzech odrzuconych makietach: „szukam czegoś spektakularnego”; z trzech kierunków — reaktor, konstelacja, hologram — wybrał hologram, a dodatkowo wskazał, że kafel może dostać więcej miejsca):
      NOWE: js/holo.js (moduł, ~250 linii) + css/holo.css. Kafel „Dokumenty” (#kF, kontener nadal #fiolki, karty nadal .fiolka[data-pol][data-dok], rozliczenie .fiolka.rozl) to ciemne „okno” z pierścieniem sześciu (n+1) kartek 3D na świecącej podłodze.
      Kartka: okres, kwota, pasek zużycia limitu polecenia (złoty od 85 %, jak dawne „blisko limitu”), miejsce na podpis (po podpisaniu rysuje się podpis odręczny: krzywa z pętlami, inna dla każdej kartki), status; rozliczenie: „nie wymaga podpisu”.
      Podłoga: siatka w perspektywie + pierścień z łukiem na każdy dokument (zapala się po podpisie). Z przodu jest zawsze pierwsza niepodpisana kartka; strzałki w dolnych rogach i klawisze ←/→ obracają pierścień, klik w kartkę obraca ją do przodu i otwiera okno podpisu (jak dawna probówka).
      Zdarzenia (tylko przy html.zyje): podpis → pierścień obraca kartkę do przodu → rysuje się podpis → skan → kartka zielenieje + fala na podłodze; komplet → pełny obrót z falą blasku; wysłanie → kartki zsuwają się w paczkę „N dokumentów”, która odlatuje; kafel „Wysłano dd.mm”. Zdarzenia z okna podpisu odtwarzają się po jego zamknięciu (kolejka; hurtowo szybciej).
      Bez życia/„Ogranicz ruch”: stany ustawiają się od razu (przejścia CSS zostają, animacji zdarzeń brak). Pusty stan (bez wygenerowanych dokumentów): pierścień pięciu pustych kartek i napis.
      UKŁAD: mozaika komputerowa (≥1100×520): kwota 6 kolumn (było 7), Dokumenty 3 kolumny (było 2) — pomiar 1440×900: kafel 342 px zamiast 224, kwota 698 px zamiast 815, nic się nie nakłada (przy 4 kolumnach kroki procesu zachodziły na podpowiedź — odrzucone). Scena skaluje się jednostkami kontenera (cqi/cqh); telefon: kafel na całą szerokość, wysokość clamp(17rem,76cqi,23rem).
      KOSZT RUCHU: 12 cząstek światła (translateY+opacity) i migotanie kilku gwiazd — jedyny ciągły ruch (18 animacji, wszystkie nazwy zycie-holo-*, tylko transform/opacity; pierścień się NIE kołysze). Zniknęły: bąbelki (40 animacji), napełnianie cieczy (animowało liczbę --fp), połysk, duchy pustych probówek, @property --fp.
      USUNIĘTE: budujFiolki (stara), reguły .fiolki/.f-*/.lim-leg/.duch-fiolki/.babel w css/aplikacja.css (−62 linie), blok FIOLKI w js/zywe.js, legenda limitu pod probówkami (limit jest na kartkach i w kaflu „Kontrola”). Hak testowy: window.__pmtHolo (tylko przy window.__testy).
      POMIAR (renderer w bezczynności, grafika programowa, 1440×900, 2 serie po 10 s): hologram z cząstkami i gwiazdami 4–5 % rdzenia, ten sam kafel ukryty 3 %, hologram bez animacji 2–3 % — koszt ruchu kafla ok. +1–2 punkty procentowe (dawny podkład muzyczny: +12).
      TELEFON (zakładka „Dokumenty”): okno sceny wypełnia to, co zostaje w kaflu pod nagłówkiem (flex:1, min. 9,5 rem), bez przewijania strony; przy niskim kaflu znika miejsce na podpis, a przy bardzo niskim także opis limitu (@container w css/holo.css).
      SKUTEK UBOCZNY WĘŻSZEJ KWOTY (6 kolumn): oś dni i etykiety poleceń w wykresie kafla kwoty nachodziły na siebie w niskich oknach (1280×590, 1100×640) — .ku-os i .ku-pol mają flex:none, a przy szerokości kafla ≤ 560 px krótkie polecenia (do 2 dni) są tylko kreską.
      WYNIKI TESTÓW (28.11, po wszystkich zmianach): holo_app 34, widowisko_app 32, zycie_app 16, mozaika_app 55, uklad_app 28, nakladanie_app 69 (wszystkie 13 rozmiarów okna, kafel z przodu pierścienia sprawdzany, kartki z boków pomijane), zywe_app 71, karty3d_app 39, spokoj_app 11, przeplyw_app 18, wycieczka_uklad_app 4, wykres_kalendarz_app 14, okno_tlo_app 6 — bez błędów.
      TESTY: nowy holo_app.js; zaktualizowane zycie_app.js (sekcja hologramu), zywe_app.js (pusty pierścień, kartki z limitem), karty3d_app.js (kliknięcia w kartki z tyłu pierścienia idą przez dispatchEvent — myszą trafia się w kartkę z przodu).
- [x] 28.11 — USUNIĘTO PODKŁAD MUZYCZNY (decyzja właściciela: „muzykę możemy wyłączyć”; koszt: pomiar renderera w bezczynności 15 % rdzenia z grającym podkładem wobec 2,7 % bez — +12 punktów procentowych, stale):
      js/dzwiek.js: bez zbudujMuzyke, przygluszMuzyke, pętli 16 taktów, zegara planowania (setInterval 90 ms), przycisku nutki (#muzyka), przełącznika „Muzyka” w menu konta i jednorazowej podpowiedzi o muzyce; zbudujTor bez wysyłki podkładu do pogłosu.
      ZOSTAJĄ krótkie efekty i nuty punktów trasy w pokazie generowania (siedem nut z akordu Am, kolejne co najmniej ODSTEP_PUNKTOW = 0,3125 s, dawna ósemka — tempo kropek bez zmian; dotąd nuty wpadały na siatkę podkładu, teraz grają od razu).
      Stare klucze pmt-ui-muzyka i pmt-ui-muzyka-info są kasowane przy starcie. Menu konta: sekcja „Dźwięk” ma jeden przełącznik „Efekty” na całą szerokość (.przel: auto-fit kolumn). Testy: dzwiek_test.js (31 kontroli; nowe: brak API/eksportów podkładu, sprzątanie starych kluczy),
      dzwiek_app.js (20; brak #muzyka i [data-dzwiek="muzyka"]), widowisko_app.js (27), zywe_app.js (71), spokoj_app.js (10), uklad_app.js (28), menu_konta_uklad.js (3). Starsze wpisy o dźwiękach (5.11, v2, v3) opisują stan SPRZED tej zmiany.
- [x] 28.11 — BŁĄD REJESTRU MIEJSCOWOŚCI ZNALEZIONY NA PRÓBIE (właściciel: zakładka „Miejscowosci” w arkuszu pusta mimo działających tras): backend przepuszczał w nazwie tylko litery, cyfry, spację, kropkę, apostrof i myślnik, a w bazie
      silnika jest 6 nazw z dopiskiem w nawiasie („Józefów (otwocki)”, „Wierzbica (radomska)”, „Zakrzew (radomski)”, „Zakrzew (lubelski)”, „Wierzbica (chełmska)”, „Józefów (biłgorajski)”). Lista miejscowości z dokumentów miesiąca zawierająca
      choć jedną z nich była odrzucana w CAŁOŚCI („Nieprawidlowa nazwa miejscowosci”), a klient uznawał odmowę za trwałą i po cichu usuwał zapis z kolejki — dla okolic Warszawy (Józefów otwocki) i Radomia rejestr nie dostawał niczego.
      Atrapa backendu nie walidowała nazw, więc testy przeglądarkowe tego nie wykryły. NAPRAWA (apps_script_POPRAWIONY_v2.gs): nawiasy dozwolone w _nazwaMiejscowosci; nieprawidłowa nazwa jest POMIJANA (odpowiedź niesie „pominieto”, w „Log” ślad),
      a nie odrzuca całej listy; lista złożona z samych nieprawidłowych nazw niczego nie zapisuje. Testy: backend_gs_test.js (220 kontroli: nawiasy, mieszana lista, błędy strukturalne), testy_pmt.py (KAŻDA nazwa z bazy przechodzi regułę backendu —
      pilnuje, żeby nowa nietypowa nazwa nie zerowała rejestru po cichu). Wpisy zapisane przed naprawą przepadły (kolejka na urządzeniu jest usuwana po odmowie) — miesiąc trzeba wygenerować ponownie („Usuń i zacznij od nowa”).
      WYMAGA ponownego wklejenia .gs i „Nowa wersja” (strona bez zmian).
- [x] 28.11 — PRZYKŁAD WZGLĘDEM ZAMIESZKANIA (prośba właściciela: „dla każdego użytkownika pojawił się jakiś przykład w tym miejscu względem zamieszkania” — kafel „Dziś”; dotąd przykład z Legionowem widział tylko ten, kto uruchamiał program pierwszy raz bez danych, a użytkownik z adresem i bez planu widział pustkę „Nie ma planu wizyt”).
      Teraz każdy, kto ma zapisany adres i nie ma planu, widzi w kaflu Dziś PRZYKŁAD UŁOŻONY DLA JEGO OKOLICY (tytuł „Przykład”, na dole kafla pasek „<miejscowość> i okolice · sklepy wymyślone, prawdziwe ułoży „Plan””): prawdziwe miejscowości z bazy gmin silnika (najbliższe do 60 km, wsie bez wpisu w bazie
      — okolica ich poczty, jak w `_wspolrzedne_zastepcze`), wymyślone sklepy (sieci i ulice z krótkich list, dom ma najwięcej), godziny, kilometry i podział na dni z PRAWDZIWEGO planera, a „Pokaż przykładowy miesiąc” (menu konta, palety) pokazuje dla takiej osoby miesiąc z trasami i dokumentami z tej samej okolicy
      (prawdziwe `generuj_trasy` z tabelą dróg, kwota 3 684,30 zł albo 70 % maksimum miesiąca). Bez adresu (pierwsze uruchomienie) zostaje dotychczasowy przykład z Legionowem. Przykład dla kogoś z własnym planem się nie pokazuje (własny plan go wypiera).
      JAK TO DZIAŁA: `most.przyklad_okolicy` (silnik/most.py) liczy plan i miesiąc w workerze silnika (nie zacina interfejsu; ~0,2–1,4 s w CPython, kilka razy dłużej w Pyodide), OFFLINE (na czas wywołania `boot.SIEC_WLACZONA = False` i przywrócenie po błędzie), BEZ PDF (nie woła `generuj_pdfy`: nazwy plików
      tylko udają komplet), bez dotykania pamięci geokodowania i dróg (`_geo_cache`, `_road_cache`), z STAŁYM PESEL-em pokazowym (przykład jest taki sam dla każdego z tej miejscowości i nie zależy od niczyich danych). Wynik (~20 kB) trafia do zaszyfrowanego magazynu konta (`ustawienia['przyklad-okolicy']`, klucz: wersja|adres|miesiąc|tryb|auto),
      więc kolejne wejścia są natychmiastowe; przelicza się tylko przy zmianie adresu, miesiąca, trybu pracy albo auta (stary przykład z tym samym adresem zostaje widoczny do czasu nowego). Wyzwalacze (`zapewnijPrzykladOkolicy` w aplikacja.js): po starcie (gdy wejście się uspokoi), po zapisaniu Moich danych, po usunięciu planu.
      Błąd, przerwanie albo brak miejscowości w bazie = bez śladu dla użytkownika (zostaje pusty stan albo przykład z Legionowem; w tej sesji nie ponawiamy).
      DANE PRZYKŁADOWE NIE WCHODZĄ W NIC: nie w liczenie delegacji (guard `M.demo` w generuj() bez zmian; przykład w kaflu Dziś nie ustawia `M.demo`, a odhaczenia wizyt żyją tylko w pamięci strony — `WIZYTY_DEMO`), nie w rejestr miejscowości, „kto złożył”, wysyłki do Apps Script ani dziennik (aplikacja nie woła przy przykładzie żadnego `dostep.*`), nie pytają map.
      „Nawiguj” w przykładzie z okolicy nie otwiera Map (adresy wymyślone) — pokazuje wyjaśnienie. Opt-out jak dotąd: `localStorage pmt-ui-przyklad = nie` wyłącza także ten przykład (testy ustawiają to domyślnie, więc cały dawny zestaw widzi stary pusty stan Dziś).
      Testy: testy/przyklad_okolica_app.js (Lublin i Płońsk: miejscowości z okolicy, brak Legionowa, brak zapytań do map i do rejestru/„kto złożył”, brak śladu w miesiącach/planie/wizytach, brak PESEL-u i imienia w zapisanym przykładzie, „Nawiguj” bez nowej karty, powrót z pamięci po odświeżeniu, „Pokaż przykładowy miesiąc”, własny plan wypiera przykład),
      testy/przyklad_app.js (zaktualizowane: po zapisaniu adresu Dziś pokazuje przykład z okolicy zamiast pustego stanu), testy_pmt.py sekcja 33 (11 kontroli silnika: bez sieci i PDF, bez zmian w pamięciach silnika, kształt jak przyklad/*.json, wszystkie sklepy w okolicy, wieś przez pocztę, adres spoza bazy i zły format → {ok:false}, tryb wieczorny, powtarzalność).
      OGRANICZENIA: dom w miejscowości bez wpisu w bazie gmin i bez poczty w bazie (rzadkie) nie dostaje przykładu (zostaje pusty stan); nazwy miejscowości są takie jak w bazie silnika (np. „Niedrzwica D.”, „Kozuchów” — te same, które silnik wpisze na dokumentach); przykład nie zna prawdziwych sklepów w okolicy.
- [x] 23.11 — „KTO ZŁOŻYŁ” (zatwierdzone przez właściciela: odbiorcą dokumentów jest księgowość, nie on, więc potrzebuje wiedzieć, kto wysłał, a kto jeszcze nie):
      CO: kliknięcie „Wyślij” w kroku 5 (każdy sposób: folder, poczta, Outlook, pulpit, telefon, plik .eml) zgłasza do backendu samo ZDARZENIE — miesiąc RRRRMM, liczbę plików w paczce, skrót SHA-256 paczki (to dokładnie
      ten plik, który jest w wiadomości) i sposób. Nigdy dokumenty, imię w zgłoszeniu, PESEL, adres odbiorcy, hasło paczki ani nazwy plików. „Cofnij wysłanie” zgłasza cofnięcie. CZEGO NIE ROBI: nie potwierdza, że list doszedł do księgowości
      (to wymagałoby wysyłki przez serwer) — to moment kliknięcia „Wyślij”, po którym poczta dostała gotową wiadomość. Skrót pozwala sprawdzić, czy paczka, która dotarła, jest tym samym plikiem.
      BACKEND (apps_script_POPRAWIONY_v2.gs): akcja „zlozono” (op zloz / cofnij; podpis aplikacji ORAZ podpis hasłem użytkownika; konto wygasłe → „wygasla”), zakładka „Zlozone” (Miesiac, Kod, Imie i nazwisko, Kiedy, Plikow,
      Skrot paczki, Sposob, Razy, Status; jeden wiersz = osoba × miesiąc, ponowne zgłoszenie aktualizuje wiersz i liczy „Razy”, cofnięcie ustawia status „cofnieto”), walidacja (miesiąc z okolic bieżącego roku, 1–60 plików, skrót 64 znaki
      szesnastkowe, sposób z listy — nic nie bywa formułą), przycinanie wpisów starszych niż 24 miesiące po 4000 wierszy, ślad w „Log” bez skrótu. RAPORT DLA WŁAŚCICIELA: funkcja odswiezKompletnosc() (uruchom w edytorze albo ustaw wyzwalacz
      czasowy) buduje zakładkę „Kompletnosc”: konta z ważnym dostępem × poprzedni i bieżący miesiąc (zlozono <data> (sposób, N plikow) / BRAK / COFNIETO), najpierw ci, którzy NIE złożyli poprzedniego miesiąca; same wartości, bez formuł.
      KLIENT: js/dostep.js (skrotPaczki, zglosZlozenie, zglosCofniecie, kolejka „zlozone” na urządzeniu po koncie i miesiącu — nowsze zastępuje starsze, wysyłka po pulsie, jak rejestr miejscowości), js/podpis.js (oznaczWyslane → zglosWyslanie,
      informacja o paczce ustawiana w wyslij()), js/aplikacja.js (cofnijWyslanie zgłasza cofnięcie). Wysyłka nigdy nie czeka na zgłoszenie i nie pokazuje jego błędów.
      Testy: testy/backend_gs_test.js (sekcja 18: zgłoszenie, aktualizacja, cofnięcie, odmowy, walidacja, formuły, raport, przycinanie; razem 218 kontroli), testy/podpis_offline_app.js (zgłoszenie po „Wyślij” ze skrótem równym SHA-256 paczki z wiadomości,
      cofnięcie, wysyłka bez internetu → kolejka → po powrocie status „zlozono”), testy_pmt.py (lista akcji backendu). WYMAGA wklejenia nowego .gs (jedno wklejenie razem z rejestrem i drogami); do tego czasu zgłoszenia czekają w kolejce na urządzeniu
      (serwer odpowiada „Nieznana akcja”; do 9.12.2026 kolejka była wtedy usuwana jako trwale odrzucona — OD 9.12 „Nieznana akcja” jest przejściowa: zgłoszenie zostaje na urządzeniu i dochodzi przy pulsie po wdrożeniu nowej wersji skryptu; to samo w rejestrze miejscowości; test w podpis_offline_app.js). NIEZWERYFIKOWANE na prawdziwym Apps Script (brak dostępu z tego środowiska).
      DECYZJA WŁAŚCICIELA (23.11): konto Google z arkuszem i skryptem jest PRYWATNE (nie Workspace), księgowość nie ma wspólnego folderu do zapisu i NIC od księgowości nie jest wymagane (ani od działu IT). Dlatego: BEZ jednej firmowej paczki
      (dokumenty z PESEL-ami nie trafiają na prywatny Dysk właściciela ani nigdzie indziej na serwerze — backend nadal nie dotyka DriveApp), BEZ wysyłki z serwera (MailApp/Gmail z prywatnego konta = dane osobowe przez prywatne konto; Microsoft Graph „Mail.Send”
      wymaga rejestracji aplikacji w Entra, czyli IT). Zostaje: pojedyncza wiadomość z zahasłowaną paczką z POCZTY każdego użytkownika (jedno kliknięcie „Wyślij” przygotowuje ją, użytkownik klika „Wyślij” w poczcie) + „kto złożył” dla właściciela.
      Gdyby kiedyś potrzebny był twardy dowód doręczenia (a nie kliknięcia), jedyna droga bez niczego od księgowości to ukryta kopia (UDW) wiadomości na skrzynkę właściciela — NIE zbudowana (przechowywałaby paczki z danymi osobowymi w jego skrzynce).
- [x] 17.11 — REALNE ODLEGŁOŚCI I CZASY (prośba właściciela: „czy nie da się bardziej realnie liczyć odległości i czasu, np. Google Maps?”) — opcja D + B:
      JAK BYŁO: aplikacja web liczyła każdy odcinek jako linię prostą × 1,28 (CSP strony pozwala łączyć się tylko z backendem Apps Script i pocztą Microsoft), program na komputerze — OSRM albo Google z płatnym kluczem.
      D. TABELA DRÓG (web/silnik/drogi.bin): droga w km i czas jazdy między każdą parą miejscowości z bazy (do 200 km w linii prostej), z OSRM na danych OpenStreetMap. Liczy ją zadanie GitHub Actions „Drogi OSRM”
      (.github/workflows/drogi-osrm.yml; skrypt web/narzedzia/drogi/zbuduj_tabele.py; start: zmiana web/narzedzia/drogi/ZLECENIE.txt i wypchnięcie — wynik i RAPORT.txt wracają commitem do gałęzi; ok. 35–60 min dla całej Polski: pobranie ok. 2 GB
      i przygotowanie OSRM). Liczy się RAZ i po każdej zmianie bazy miejscowości (web/narzedzia/drogi/eksport_miast.py → miasta.json); pary spoza tabeli silnik liczy po staremu. Aplikacja nie pyta żadnego serwisu o trasy i nie wysyła adresów.
      Silnik (PMT_Delegacje.py: wczytaj_tabele_drog, tabela_droga, predkosc_odcinka): realne km zamiast ×1,28, a z czasu — PRĘDKOŚĆ KAŻDEGO ODCINKA = 65 × v_odcinka / v_odniesienia (w granicach 0,6–1,35 średniej): autostrada szybciej,
      miasto wolniej, ale ŚREDNIA dla typowych odcinków (10–80 km) zostaje 65 km/h, więc pojemność dni i maks. kwota się nie zmieniają. Odcinek z adresu zamieszkania (spoza bazy): od najbliższej miejscowości z bazy (do 12 km), przeskalowany stosunkiem
      odległości w linii prostej (0,75–1,35), nigdy krócej niż linia prosta; odcinki < 3 km zostają szacunkiem i nie psują etykiety źródła. Źródło „drogi z tabeli OpenStreetMap” liczy się jako realne (komunikat o szacunku znika). Wartości z tabeli
      NIE trafiają do pamięci dróg zapisywanej na dysk. Bez pliku drogi.bin wszystko działa jak dotąd (stała prędkość, szacunek).
      WYNIK PIERWSZEGO LICZENIA (całe PL, 17.11, RAPORT.txt): 1492 miejscowości, 340 599 par (2,06 MB), żadna bez trasy; droga / linia prosta: mediana 1,33 (5 % — 1,16, 95 % — 1,68), więc dotychczasowe ×1,28 było nieco za niskie;
      prędkość pary 30–120 km: mediana 62,5 km/h (49–85), odniesienia 59,3 km/h; przyciągnięcie miejscowości do drogi: mediana 22 m, 95 % 339 m, maks. 1,4 km. Silnik z tabelą na 60 przypadkach (10 baz × 2500/4000/6000 zł × tydzień/wieczory):
      żaden dzień nie przekracza limitu godzin, prawie każdy odcinek jest z tabeli (w sumie 30 z ok. 6000 odcinków szacunkiem: bazy bez miejscowości w promieniu 12 km, np. Gdańsk, Kielce, Opole), kwoty 2500 i 4000 zł pełne w obu trybach.
      CENA REALIZMU: w skrajnych przypadkach pojemność miesiąca jest o ok. 2 % mniejsza — 6000 zł z Zamościa w trybie tygodniowym i z Bydgoszczy tylko wieczorami kończą się niepełne (brakuje ok. 120 i 100 zł; do tej pory wychodziły pełne);
      pozostałe skrajne przypadki 6000 zł tylko wieczorami (Radom, Kielce, Poznań, Rzeszów, Zamość, Opole) były niepełne także wcześniej. Podłoga drogi (1,15 × linia prosta) jest nakładana już przy nadawaniu dystansu odcinkowi i odcinkom dobudowanym po
      przycięciu dni — bez tego prawdziwe, krótsze drogi doliczały czas po wyznaczeniu limitu dnia (do 5 min ponad 8 h).
      UWAGA O KILOMETRACH NA DOKUMENCIE: silnik układa trasy i zawsze dobija sumą km do kwoty (kwota / stawka), więc drukowany odcinek = droga × mnożnik dnia, w granicach od 1,15 × linia prosta (podłoga) do 1,30 × droga. Realne drogi sprawiają,
      że mnożnik jest bliski 1 i proporcje odcinków są prawdziwe; nie znaczy to, że każdy odcinek ma dokładnie tyle km co mapa.
      B. GOOGLE DLA ODCINKÓW Z ADRESU ZAMIESZKANIA: akcja „droga” w backendzie (usługa Maps w Apps Script pod Twoim kontem — bez klucza i karty; limit usługi 1000 zapytań/dobę konto prywatne, 10 000 Workspace). Podpis aplikacji ORAZ hasła,
      współrzędne tylko z Polski, odcinek do 400 km, do 60 par w zapytaniu, limit 160 nowych par na konto i 480 wspólnie w oknie 6 h, pamięć skryptu do 6 h (ta sama para nie liczy się dwa razy), blokada zwalniana przed zapytaniami do Google, współrzędne nie
      trafiają do arkusza ani do Log. Aplikacja: pierwszy przebieg silnika (most.trasy_domowe) oddaje WSZYSTKIE zaplanowane postoje (końcowe przycinanie dni tylko zdejmuje postoje z planu), aplikacja pyta o drogę z domu do każdego (ok. 50–110 par,
      porcje po 12, do 4 naraz), a drugi przebieg (generuj z polem google) dostaje te km — pokrycie odcinków domowych 92–100 %, reszta z tabeli. Bez Google (brak sieci, hasła w sesji, limit, błąd) zostaje tabela. Wyniki żyją tylko w pamięci strony.
      KOSZT: jeden dodatkowy przebieg silnika i zapytania do Google (kilka–kilkanaście sekund więcej przy generowaniu). WYMAGA: wklejenia nowego .gs, uruchomienia raz w edytorze funkcji autoryzujMapy() i zatwierdzenia zgody na Mapy Google, potem Wdróż → Nowa wersja.
      Testy: testy/backend_gs_test.js (akcja droga, 191 kontroli), web/narzedzia/drogi/test_tabela.py (potok na atrapie OSRM), testy_pmt.py (tabela, prędkości, Google, bez tabeli), testy/drogi_app.js (limit, błąd serwera, normalny przebieg).
      NIEZWERYFIKOWANE: prawdziwa usługa Maps w Apps Script (brak dostępu z tego środowiska); ToS Google dotyczące przechowywania wyników — wyniki nie są zapisywane trwale (pamięć strony, pamięć skryptu do 6 h).
- [x] 17.11 — WSPÓLNY REJESTR MIEJSCOWOŚCI: KAŻDY UŻYTKOWNIK MA WŁASNĄ TRASĘ (pomysł właściciela: miejscowości wygenerowane u jednej osoby wypadają z puli innych; „pojedyncze powtórzenia mogą się zdarzyć”):
      SILNIK: generuj_trasy(..., zajete={nazwa: ilu}) — miejscowości zajęte przez innych są pomijane; gdy nie starcza, tolerancja rośnie (0 → 1 → 2 → wszystkie), na każdym poziomie najpierw większe promienie;
      własny miesiąc zawsze bez powtórek; wynik niesie wspolne_z_innymi; BUDZET_PROB_S = 40 s na próby. Bez rejestru (zajete=None) działa „klin” z PESEL-u. Symulacja 8 osób kolejno, 4000 zł: Lublin 4 osoby bez wspólnych,
      Radom i Poznań 3, Zamość 1 (potem pula się kończy: każda miejscowość u ≤1, ≤2 osób; własne powtórki 0, kwoty pełne). BACKEND (apps_script_POPRAWIONY_v2.gs): akcja „miejscowosci” (pobierz / zapisz / zwolnij), podpis
      aplikacji ORAZ podpis hasłem użytkownika (jak hasło paczki), zakładka „Miejscowosci” (jeden wiersz = osoba × miesiąc RRRRMM), walidacja nazw (litera na początku — nigdy formuła), limit 250 na osobę i miesiąc,
      przycinanie wpisów starszych niż 14 miesięcy, brak PESEL-u i adresu w arkuszu. Testy: testy/backend_gs_test.js (prawdziwy plik .gs, 165 kontroli), testy/rejestr_app.js (dwie osoby z Radomia: zero wspólnych;
      „od nowa” zwalnia; serwer wyłączony → generowanie działa, zapis czeka w kolejce i dochodzi po powrocie), testy_pmt.py (5 kontroli). KLIENT: js/dostep.js (zajeteMiejscowosci, zapiszMiejscowosci, zwolnijMiejscowosci,
      kolejka zapisów na urządzeniu, ponowienie po pulsie), aplikacja.js (pytanie leci, gdy użytkownik czyta potwierdzenie; zapis bez czekania), silnik/most.py (zajete, wspolne, miejscowosci).
      WYMAGA wklejenia nowego .gs i „Wdróż → Nowa wersja” (do tego czasu aplikacja działa po staremu). LIMIT: dwie osoby generujące DOKŁADNIE w tej samej chwili mogą dostać te same miejscowości (rejestr czyta się
      przed generowaniem, zapisuje po); program na komputerze nie zapisuje do rejestru. NIEZWERYFIKOWANE na prawdziwym Apps Script (brak dostępu do script.google.com z tego środowiska).
- [x] 16.11 — MIEJSCOWOŚĆ TYLKO RAZ W MIESIĄCU, NOWE MIEJSCOWOŚCI, PROFIL PRĘDKOŚCI W CIĄGU DOBY (prośba właściciela; silnik PMT_Delegacje.py → web/silnik/pmt_silnik.py):
      (1) ZAKAZ POWTÓREK: miejscowość (poza bazą = miejscem zamieszkania, która wraca co dzień) nie powtarza się na dokumentach jednego miesiąca. Dotąd był tylko „cooldown” (35/14/8 dni, skracany, gdy pula była mała),
      więc np. 4000 zł z Radomia dawało 78 postojów w 43 miejscowościach. Teraz _generuj_trasy_raz(_zakaz=True) odrzuca użyte miejscowości, a generuj_trasy ponawia układ z większym promieniem pętli (PROBY_PROMIENIA 1,0/1,3/1,6/2,0;
      max PROMIEN_MAKS_KM = 170 km); gdy nic nie pomaga (skrajnie wysokie kwoty w samych oknach wieczornych, baza przy granicy), zostaje układ z najmniejszą liczbą powtórek — KWOTA MA PIERWSZEŃSTWO przed zakazem
      (wynik niesie powtorzone_miejscowosci; aplikacja web dopisuje wtedy uwagę do komunikatu „Gotowe”). Na 8 bazach × kwotach 2500/4000/6000 zł (tydzień) i 2500/4000 zł (wieczory): 0 powtórek, kwoty pokryte w całości
      (6000 zł było dotąd „niepełne” w 7 z 8 baz). 1917 zł = dwa polecenia we wszystkich 10 próbach (5 baz × 2 PESEL-e). Czas: do kilku podejść po ok. 0,3 s; poprawka „1917 zł” (_podzial_dni) ograniczona do 2–4 poleceń
      (dla 7 poleceń przeszukiwała miliony kombinacji: 33 s → 2,5 s), stan źródła odległości wybranego układu przywracany migawką, bez liczenia go drugi raz.
      (2) NOWE MIEJSCOWOŚCI: 175 (po scaleniu 167 nowych wpisów; baza 1325 → 1492) z GeoNames (pakiet geonamescache z PyPI: nazwa, współrzędne, liczba mieszkańców; współrzędne zgodne z dotychczasową bazą: mediana odchyłki 0,55 km).
      Kryteria: miasta i duże miejscowości (PRZEGLĄD RĘCZNY — w GeoNames liczba mieszkańców wsi bywa zawyżona, np. Gierłoż 28 tys.), nazwa do 16 znaków, jednoznaczna w skali kraju, nie dzielnica miasta, nie miasto > 100 tys., brak w bazie
      (stała MIASTA_ROZSZERZENIE_2026_11, lista do przeglądu: web/MIEJSCOWOSCI_DODANE_2026-11.txt). „sieci” to SZACUNEK z liczby mieszkańców (<7000: 2, <20000: 3, więcej: 4) — sklepów nie sprawdzano pojedynczo (brak dostępu do danych o
      sklepach). Najwięcej doszło w województwach, gdzie baza była uboga: dolnośląskie, wielkopolskie, małopolskie, pomorskie, śląskie, podkarpackie. Istniejące nazwy dłuższe niż 16 znaków (49 z 1325) zostały bez zmian. Pominięto Kobylin i Jordanów (te same nazwy co Kobylin-Borzymy i Jordanów Śląski w bazie; test pilnuje braku „bocznych kopii”).
      (3) CZAS JAZDY WG PORY DOBY: mnożnik prędkości (PROFIL_PREDKOSCI_ROBOCZY/WOLNY): szczyt 6:30–9:00 i 15:00–18:00 = 0,85; po 18:00 = 1,05, po 20:00 = 1,10; sobota, niedziela i święta bez szczytów. Godziny odcinków na dokumencie
      rozkładają się wg tego profilu (rano i po południu odcinki trwają dłużej, wieczorem krócej), ale SUMA czasu jazdy dnia zostaje jak przy stałej prędkości 65 km/h — limit dnia (8 h, okno 16:30–22:00) jest liczony po staremu.
      To szacunek inżynierski, NIE kalibrowany pomiarami. Odległości: bez zmian (linia prosta × 1,28; web nie ma dostępu do usługi tras, CSP). Realna poprawa odległości i czasów wymagałaby usługi tras (np. OSRM w aplikacji web) albo kilku
      prawdziwych przejazdów do kalibracji — czeka na decyzję właściciela.
      (4) WŁASNA TRASA KAŻDEGO UŻYTKOWNIKA („klin”): z PESEL-u wynika przesunięcie kierunku; użytkownik dostaje tylko miejscowości z własnych 4 z 12 sektorów (SEKTORY_KLINA = 4) wokół bazy, więc dwie osoby z tej samej okolicy
      jeżdżą w różne strony. Pomiar (6 PESEL-i na jednej bazie, 3000 zł): wspólne miejscowości w parach średnio ok. 50% (bez klina 77–91%), zero powtórek, kwoty pełne. Gdy klin nie daje pełnej kwoty lub bez powtórek, silnik
      po kolei próbuje większych promieni, potem całego otoczenia, a na końcu dawnych zasad. Przy wyniku niepełnym wygrywa układ o najmniejszym braku kwoty (kubełki po 300 zł), dopiero potem liczą się powtórki.
      LIMITY: dwie osoby z tej samej okolicy i podobnym kierunkiem nadal mogą mieć wspólne miejscowości (najwięcej ok. 85%); pewność dałby tylko wspólny rejestr na serwerze (Apps Script) — nie budowany, bo trzeba by go
      udostępnić wszystkim użytkownikom. Skrajność: 6000 zł w samych oknach wieczornych z Radomia, Poznania, Rzeszowa (kwota nadal niepełna, ok. 150–480 zł brakuje, z powtórkami) i Białegostoku, Gdańska (z powtórkami).
      Test testy_pmt.py: 3 bazy × 6 osób, średnia wspólnych w parach ≤ 65%, zero powtórek, kwoty pełne.

## Tło v3 (29.11) — wdrożone
- Gwiazdy: do 4K, pył + Droga Mleczna; najjaśniejsze z miękką poświatą (bez krzyża dyfrakcyjnego).
- Zorza: miękkie, pochylone smugi zamiast równych pionowych słupków (shader FS i FS_POW).
- Góry: trzy plany (granie ze śniegiem i cieniami stoków, niższe pasmo, las z drzewami o piętrach) + mgła; pas 22% wysokości ekranu, SVG rysowany raz.
- Paralaksa sceny (świadomy wyjątek od trybu spokojnego): tylko mysz, `translate` warstw przez zmienne `--px/--py` na `.scena`; wyłączona przy „Ogranicz ruch”.

## Treść wiadomości do księgowości (2.12) — wdrożone (PR #29)
- „w załączeniu przesyłam zahasłowaną paczkę…”, liczba plików z twardą spacją, „Z góry dziękuję i pozdrawiam”.
- Stopka: „Wiadomość przygotowana automatycznie w aplikacji PMT Planer. Odpowiedź trafi bezpośrednio do nadawcy.” („przygotowana”, nie „wysłana” — wysyła sam pracownik).
  Zwykły tekst (mailto:, szkic w Outlooku, część tekstowa .eml): trzy linijki po „—”. HTML (.eml): znaczek „PMT” z samego koloru i tekstu (bez pliku graficznego — nie pojawia się jako załącznik).
  js/poczta.js (STOPKA_TEKST, trescHtml), js/podpis.js (trescWiad). Bez listy zawartości paczki (decyzja właściciela). Testy: paczka_test.js (stopka), podpis_offline_app.js.

## „Szybka instrukcja” (chmurka) przy „Otwórz gov.pl” (2.12) — wdrożone (PR #30)
- Prośba właściciela: podpowiedź w chwili przejścia na gov.pl — podpisz na gov.pl, program przeczyta podpisane pliki, potem „Wyślij”. js/chmurka.js + css/chmurka.css, podpięte w js/aplikacja.js (zainstalujChmurke).
- Pokazuje się w oknie podpisu, gdy „Otwórz gov.pl” jest aktywny (po pobraniu dokumentów) i nie wczytano jeszcze żadnego podpisu (kolejna tura — bez chmurki). Po kliknięciu przycisku podświetla krok 2. ✕ chowa do następnego miesiąca (localStorage pmt-ui-chmurka-podpis = „RRRR-MM”, „nigdy” = wyłączona; testy mają „nigdy”, opcja chmurka:true w wspolne.js).
- Wygląd: z prawej strony przycisku, niska wstążka z trzema krokami (inaczej karta nad/pod/obok); na wąskim ekranie (< 700 px, telefon) jej nie ma — karta okna pokazuje te same kroki.
- Krok 2 zależy od trybu: z dostępem do folderu (Chrome, Edge) „Wróć tu — resztę zrobię sam / sam wczytam i sprawdzę podpisane pliki”; bez folderu (Firefox, Safari) „Wróć tu i wgraj podpisane pliki / przeciągnij je albo wybierz”.
- UWAGA (do rozmowy z właścicielem): przeglądarka nie pozwala stronie czytać folderu „Pobrane” (showDirectoryPicker go blokuje), a gov.pl zapisuje tam podpisane pliki — „samo” działa tylko gdy użytkownik raz ustawi folder pobierania na „delegacje”; inaczej pliki trzeba przeciągnąć na okno (rada w oknie jest).
- Testy: testy/chmurka_test.js (kroki, tryby), testy/chmurka_app.js (bez folderu, z folderem, telefon, ✕, pamięć).

## Wczytywanie z „Pobrane” (2.12) — wdrożone (PR #30)
- Prośba właściciela: program ma sam przejąć podpisany plik (z „Pobrane”). Strona NIE może czytać ani przenosić plików z „Pobrane” (przeglądarka blokuje ten folder dla showDirectoryPicker), więc: w Chrome/Edge z folderem pod paskiem „Czekam na podpisane pliki”
  jest przycisk „Wczytaj podpisane pliki z „Pobrane”” — jedno kliknięcie otwiera okno wyboru plików od razu w „Pobrane” (showOpenFilePicker, startIn: 'downloads', id pmt-podpisane, wielokrotny wybór); użytkownik zaznacza Ctrl+A → „Otwórz”,
  a aplikacja przyjmuje i sprawdza pliki jak zawsze (niepasujące odrzuca z wyjaśnieniem). Anulowanie nic nie robi; błąd API → zwykłe okno wyboru (js/podpis.js: wybierzPliki, TYPY_PODPISANE). Firefox, Safari, telefon bez zmian.
- Podpowiedź w oknie: „Po podpisaniu: kliknij „Wczytaj…”. Bez żadnego klikania będzie, gdy jednorazowo ustawisz folder pobierania na „delegacje” (Chrome/Edge: Ustawienia → Pobrane → „Lokalizacja” → Zmień)” — z ostrzeżeniem, że trafią tam wszystkie pobierane pliki.
- Chmurka, krok 2 w trybie z folderem: „Wróć tu i wczytaj podpisane pliki — jedno kliknięcie, resztę zrobię sam”.
- NIE zrobione: kopiowanie przyjętych plików do „delegacje” (można dodać); usuwanie z „Pobrane” jest niemożliwe (strona nie kasuje plików poza folderem, który jej wskazano).
- Testy: testy/pobrane_app.js (atrapa showOpenFilePicker: startIn/typy, przyjęcie pliku, anulowanie, błąd → zwykłe okno); wspolne.js wyłącza showOpenFilePicker (natywnego okna nie da się obsłużyć). NIE sprawdzone na prawdziwym Chrome/Edge (zachowanie startIn: 'downloads' i okna).

## Kropki w pokazie generowania zapalają się, gdy linia do nich dotrze (3.12) — wdrożone (PR #31)
- Zdjęcie właściciela: przy 37 % linia była za 3. kropką, a kropki 4–7 już świeciły (wszystkie siedem „należało się” już przy 40 % postępu). Teraz i-ta kropka (leży na i/6 ścieżki) zapala się, gdy narysowana linia ją minie
  (js/widowisko.js: rysuj — f = (postęp − 10 %) / (85 % − 10 %); pierwsza kropka, gdy linia zaczyna się rysować). Dalej kolejka: po jednej, każda razem ze swoją nutą (skok linii nie zapala kilku naraz).
- Testy: testy/widowisko_app.js (kropka nigdy nie świeci przed linią — próbka co 40 ms; liczba kropek rośnie razem z linią; zaktualizowane dawne założenia „po 40 % wszystkie siedem”).

## Stały przełącznik sposobu podpisu (3.12) — wdrożone (PR #32)
- Prośba właściciela: drugi sposób (odręcznie) był schowany w małym linku. Na górze karty asystenta jest teraz zawsze widoczny przełącznik „gov.pl | Odręcznie” (js/podpis.js: as-sposoby; wybrany podświetlony, nieaktywny ma klasę as-przelacz). Dawne linki „Wolę podpisać …” usunięte. Znika po podpisaniu wszystkiego i po wysyłce.

## Zmiana nazwy asystenta: DelegacyjAI → DelegAI (4.12) — wdrożone (PR #33)
- Prośba właściciela („DelegacyjAI źle się czyta”). Nazwa w tekstach interfejsu (przycisk, okno, dymek, paleta), pomocy, testach i dokumentacji; nazwy plików (js/delegacyjai.js, testy/delegacyjai_*.js) zostały bez zmian, żeby nie ruszać importów.

## Powiadomienie przy uruchomieniu: „w pełni działa w Edge i Chrome” (5.12) — wdrożone (PR #33)
- Prośba właściciela: użytkownik ma od razu wiedzieć, że program w pełni pracuje w Edge/Chrome. js/przegladarka.js (zainstalujRadePrzegladarki), podpięte w js/aplikacja.js; styl na końcu css/aplikacja.css.
- Pokazuje się raz, po wejściu do aplikacji (gdy żadne okno nie jest otwarte), tylko na komputerze w przeglądarce BEZ dostępu do folderów (Firefox, Safari, Brave…); „Rozumiem” zapamiętuje (pmt-ui-przegl-start = 1). W Edge/Chrome i na telefonie go nie ma. Testy mają je domyślnie wyłączone (wspolne.js, opcja przegl: true).
- Testy: testy/przegladarka_test.js (treść), testy/przegladarka_app.js (z folderami, bez, telefon, „Rozumiem”, zapamiętanie).

## Wysyłka z poczty Microsoft: WYŁĄCZONA (6.12) — wracamy do sprawdzonej wysyłki (folder „delegacje” / plik .eml)
- Decyzja właściciela 6.12: „Wracamy do poprzedniego rozwiązania, które działało. Do tego kroku powrócimy, jak będzie luźniej.” Wdrożenie (.github/workflows/web-pages.yml) nie wpisuje już
  identyfikatora do poczta_microsoft.txt (PMT_MS_KLIENT: ''), więc sposobu „Microsoft” nie ma nigdzie — wysyłka działa jak przed PR #33. Zmienna repozytorium PMT_MS_KLIENT i kod (js/outlook.js) zostają;
  żeby wrócić: w web-pages.yml przywrócić PMT_MS_KLIENT: ${{ vars.PMT_MS_KLIENT }} (najpierw naprawić rejestrację, niżej).
- Stan: rejestracja w Entra (identyfikator 1854ba22-…, zmienna repozytorium PMT_MS_KLIENT) jest, ale okno logowania Microsoft kończy się błędem „AADSTS900971: No reply address provided”
  — także na żywej stronie. Wcześniejszy zrzut „Nic tu do zrobienia” z ms_powrot.html NIE był udanym logowaniem (to było samo otwarcie adresu), więc ta droga nigdy nie została sprawdzona.
  Aplikacja wysyła redirect_uri = …/pmt-planer/ms_powrot.html; do sprawdzenia w Entra: Manifest → spa.redirectUris (dokładny zapis, podejrzenie kropki na końcu) i signInAudience.
- Skutek PR #33: przy ustawionym identyfikatorze „wysyłka z Twojej poczty (Microsoft)” była PIERWSZYM, czyli domyślnym sposobem dla każdego użytkownika komputera — także z pocztą prywatną (Gmail).
- Poprawka: bez świadomego wyboru domyślny jest pierwszy sposób inny niż Microsoft (folder „delegacje”, bez folderu plik .eml) — jak przed PR #33; Microsoft zostaje w „Zmień sposób”
  (js/poczta.js: wybierzSposobWysylki; js/podpis.js: metodaWysylki). Wybór zapisuje się tylko po „Zmień sposób”, więc kto tylko klikał „Wyślij”, od razu dostaje nowy domyślny.
- Testy: testy/paczka_test.js (wybierzSposobWysylki), testy/podpis_offline_app.js (cała wysyłka, przełączanie sposobów).

## DelegAI: szersza wiedza — pogoda na trasie, słońce, kalendarz (6.12) — strona wdrożona 7.12; pogoda czeka na nowy skrypt serwera (autoryzujPogode)
- Prośba właściciela: asystent nie umiał odpowiedzieć „jaka jest prognozowana pogoda” („pogoda to tylko przykład” — chodzi o szerszą wiedzę). Wybór właściciela: rozbudowa LOKALNA (bez modelu AI, bez klucza i kosztów); pozostałe drogi
  (hybryda z modelem przez skrypt, wszystko przez model) odłożone — wrócić do nich można, gdy lista tematów okaże się za wąska.
- Nowe tematy (js/wiedza.js — czyste funkcje; js/delegacyjai.js — rozumienie pytania i odpowiedzi):
  • POGODA NA TRASIE: prognoza MET Norway (CC BY 4.0) na ok. 10 dni dla miejscowości z trasy wybranego dnia („jaka będzie pogoda jutro”, „czy będzie ślisko w poniedziałek”, „czy będzie padał śnieg”). Zakres, opad, wiatr, wiersz na miejscowość
    i ostrożne ostrzeżenia (gołoledź, przymrozek, wiatr ≥ 50 km/h, burza, mgła, obfity opad). Odpowiedź powstaje w dwóch krokach: silnik zwraca „potrzebuje” (miejscowości), okno pobiera prognozę (js/rozmowa.js → dostep.prognozaPogody)
    i dopiero opiszPogode() układa tekst. Uczciwe komunikaty: brak logowania, STARY SKRYPT na serwerze („nie jest jeszcze włączona po stronie serwera”), wygasły dostęp, brak sieci, limit, dzień spoza horyzontu.
  • SŁOŃCE (liczone na urządzeniu, algorytm NOAA, ±2 min): wschód, zachód, długość dnia; „czy wrócę przed zmrokiem” porównuje godziny wyjazdu i powrotu z dokumentów ze wschodem i zachodem (także dopisek w odpowiedzi o pogodzie).
  • KALENDARZ (na urządzeniu): najbliższe święto, „czy 24 grudnia jest wolny od pracy”, ile dni roboczych w miesiącu, ile dni do świąt, jaki dzień tygodnia. Lista świąt identyczna z silnikiem w Pythonie (test porównuje 7 lat; Wigilia wolna od 2025).
- PRYWATNOŚĆ: treść pytań nadal nie opuszcza urządzenia. Do serwera (a przez niego do MET) idą WYŁĄCZNIE współrzędne miejscowości z trasy, zaokrąglone do 0,01° (ok. 1 km) — bez adresu domowego (pierwszy i ostatni punkt trasy są pomijane),
  imienia i pytania. MIGAWKA DANYCH dla DelegAI nadal NIE ma współrzędnych (test: bez „punkty”, „lat”, „lng”): silnik dostaje je osobno, NA ŻĄDANIE, przez funkcje punktyDnia(iso) — same miejscowości z trasy, bez domu — i okolicaDomu()
  zaokrągloną do 0,1° (ok. 11 km, to nie adres; słońcu różnica < 1 min), wywoływane tylko przy pytaniu o pogodę albo słońce. (Pierwsza wersja wstawiała punkty do migawki — wykrył to istniejący test prywatności; poprawione.) Odpowiedź o prywatności i podpis nad rozmową mówią o tym wprost. Serwer nie zapisuje współrzędnych (Log: tylko liczba punktów).
- SERWER (apps_script_POPRAWIONY_v2.gs, akcja „pogoda”, wymaga WSPÓLNEGO WDROŻENIA z właścicielem, zadanie #38): podpis aplikacji i hasłem użytkownika, punkty tylko z obszaru Polski, do 12 na zapytanie, pamięć prognozy 3 h (warunek MET dla Polski;
  jedna kopia służy wszystkim), limit 80 nowych punktów na konto i 1500 wspólnie w oknie 6 h, nagłówek User-Agent z nazwą aplikacji (wymóg MET). NOWE UPRAWNIENIE (łączenie z usługami zewnętrznymi): po wklejeniu pliku uruchomić w edytorze funkcję
  autoryzujPogode() i zatwierdzić zgodę, potem Wdróż → Nowa wersja. Bez tego (albo ze starym skryptem) DelegAI odpowiada o pogodzie komunikatem o niedostępności; słońce i kalendarz działają zawsze.
- Testy: testy/wiedza_test.js (święta vs Python, dni robocze, słońce, opisy), testy/delegacyjai_test.js (76 kontroli: pogoda dwuetapowa, słońce, kalendarz, brak kolizji ze starymi pytaniami), testy/backend_gs_test.js (akcja „pogoda”: 248 kontroli),
  testy/pogoda_app.js (okno w przeglądarce z atrapą backendu, miesiąc bieżący z trasami w ciągu 10 dni: pobranie, pamięć strony, stary skrypt, limit, ponowna próba; test PADA, gdy nie ma trasy w horyzoncie, zamiast przejść gałęzią zastępczą), backend_mock.js i backend_gs_atrapa.js (UrlFetchApp).

## Aktualizacja otwartej karty: sprawdzanie nowej wersji po powrocie na kartę (7.12) — wdrożone 7.12
- Pytanie właściciela: czy po ponownym uruchomieniu przeglądarki i z przypiętej zakładki użytkownik zobaczy najnowszą wersję. Tak (service worker pobiera nową wersję w tle, aplikacja odświeża się sama albo pokazuje pasek
  „Jest nowa wersja aplikacji”) — z jedną luką: karta zostawiona otwarta na dni (przypięta, „uśpiona” przez Edge) pytała o nową wersję tylko okazjonalnie (przeglądarka robi to mniej więcej raz na dobę).
- Poprawka (js/aplikacja.js, blok service workera): po powrocie na kartę (visibilitychange), wejściu w okno (focus) albo przywróceniu strony z pamięci (pageshow) aplikacja sama wywołuje registration.update(),
  nie częściej niż raz na godzinę; ukryta karta nie pyta; brak sieci po cichu odpuszcza. Reszta jak dotąd (instalacja w tle → samoczynne odświeżenie, gdy nic nie jest otwarte, albo pasek).
- Dane użytkownika (Moje dane, dokumenty) leżą w przeglądarce osobno — aktualizacja ich nie dotyka (kasuje tylko pamięci „pmt-web-*”).
- Zostaje: ktoś, kto nie otwierał programu od 11.11 (samoodświeżanie z PR #18), zobaczy nową wersję dopiero przy drugim uruchomieniu.
- Testy: testy/aktualizacja_app.js (6 nowych kontroli: brak pytania zaraz po otwarciu, jedno pytanie po godzinie, brak powtórek w tej samej godzinie, focus, ukryta karta, powrót na widoczną).

## DelegAI przed logowaniem: „odśwież na twardo (Ctrl + F5)” + „jak mieć program na pulpicie” (7.12) — NIE wdrożone
- Prośba właściciela: przed logowaniem każdy ma zrobić twarde odświeżenie (Ctrl + F5, na laptopie Fn + Ctrl + F5), żeby było pewne, że pracuje na najnowszej wersji.
- js/odswiezanie.js (+ styl w css/chmurka.css, podpięcie w js/aplikacja.js PRZED oknem logowania): chmurka nad oknem logowania z ogonkiem do okna, w stylu chmurki przy gov.pl. Dwa stany:
  • strona otwarta zwykle (z kopii w pamięci przeglądarki — service worker; może to być starsza wersja): „ZANIM SIĘ ZALOGUJESZ — odśwież stronę na twardo: Ctrl + F5; na laptopie, gdy to nie działa: Fn + Ctrl + F5” (Mac: Cmd + Shift + R);
  • strona prosto z sieci (po Ctrl + F5 — przeglądarka pomija wtedy service workera — albo pierwsze wejście): zielone „✓ Najnowsza wersja … Możesz się logować” — użytkownik widzi, że zrobił to dobrze.
  Rozpoznanie: navigator.serviceWorker.controller (pusty = strona z sieci). Service worker rejestruje się po zalogowaniu, więc prośbę widzi każdy powracający użytkownik, a przy pierwszym wejściu jest zielone.
- Tylko na komputerze (na telefonie nie ma Ctrl + F5; tam aktualizacja przychodzi sama), tylko przy formularzu logowania (nie przy resecie hasła), znika po zalogowaniu; ✕ chowa ją na tę wizytę (przy następnym otwarciu wraca).
  Idzie za oknem, gdy ono rośnie; gdy nad oknem brak miejsca — pod nim; gdy i tam brak (bardzo niskie okno) — chowa się, nigdy nie zasłania pól.
- Uwaga: ktoś z kopią sprzed tej zmiany zobaczy chmurkę dopiero po aktualizacji, która przychodzi sama (samoodświeżanie od 11.11) — zwykle przy pierwszym otwarciu po wdrożeniu.
- Testy: testy/odswiezanie_app.js (13: pierwsze wejście, zwykłe otwarcie, twarde odświeżenie przez Page.reload ignoreCache, położenie, ✕, rośnięcie okna i powrót, reset hasła, po zalogowaniu, niskie okno, Mac, telefon).
  Regresja: logowanie_app (38), logowanie_uklad (18), menu_konta_uklad (3), aktualizacja_app (11) — OK. logowanie_auto.js pada w kroku „brak sieci po automacie” TAK SAMO na wersji wdrożonej (bez tej zmiany):
  test z 29.10 nie zna zasady z 3.11 „nieznane hasło — automat najwyżej raz na ekran logowania” (ochrona limitu prób). Do poprawy w teście, nie w programie.
- ZMIANA po uwadze właściciela („czarna chmurka nie pasuje”): zamiast osobnej chmurki bąbel DelegAI — ten sam szklany wygląd co jego powitanie, z awatarem („Cześć! Jestem DelegAI. Zanim się zalogujesz: …”). Dodana rozwijana instrukcja „Jak mieć program na pulpicie?”
  (Edge/Chrome: ikona „Zainstaluj” w pasku adresu albo menu → Zainstaluj jako aplikację, zaznaczyć skrót na pulpicie; inne przeglądarki: użyć Edge/Chrome). Gdy bąbel po rozwinięciu nie mieści się nad ani pod oknem, staje obok niego.

## Jak podpisują i jak wysyłają: statystyka dla administratora + dwa osobne okna DelegAI przed logowaniem (7.12) — NIE wdrożone
- Pytanie właściciela: którą drogą użytkownicy podpisują (gov.pl / odręcznie) i czy korzystają z „automatycznej” wysyłki. Sposób WYSYŁKI był już w zakładce „Zlozone” (kolumna „Sposob”); sposobu PODPISU serwer nie dostawał.
  Teraz zgłoszenie „Wyślij” niesie też sposób podpisu: js/podpis.js (sposobPodpisuTeraz) → js/dostep.js zglosZlozenie → pole sposob_podpisu („gov” albo „reczny”; NIE „podpis” — to pole zajmuje podpis aplikacji HMAC; kolizję wykrył test).
  Skrypt serwera: nowa 10. kolumna „Podpis” w „Zlozone” (zakładka sprzed zmiany dostaje nagłówek sama, także z 9 kolumnami; stare wiersze zostają z pustym podpisem; ponowne zgłoszenie bez sposobu nie kasuje zapisanego; cofnięcie go zachowuje)
  oraz nowa zakładka „Podsumowanie” (odswiezPodsumowanie(), wołana także przez odswiezKompletnosc — jeden wyzwalacz wystarczy): na miesiąc liczba osób, ile podpisało gov.pl / odręcznie / bez danych, ile razy użyto każdego sposobu wysyłki. Anulowane wysyłki nie są liczone. Dane od dnia wdrożenia, nie wstecz.
  Uwaga: to zapis kliknięcia „Wyślij”, nie potwierdzenie doręczenia; wysyłki automatycznej z serwera nie ma (Microsoft wyłączony).
- DelegAI przed logowaniem: zamiast jednego bąbla z rozwijaną instrukcją — DWA osobne okna (js/odswiezanie.js): nad panelem „twarde odświeżenie” (Ctrl + F5 / Fn + Ctrl + F5 / Mac Cmd + Shift + R albo ✓ najnowsza wersja), z boku „Chcesz mieć program na pulpicie?” (instrukcja zawsze widoczna, Edge/Chrome).
  Każde ma własne ✕; położenie: pierwsze wolne miejsce z listy (nad / pod / z boku), bez nakładania na panel i na siebie; brak miejsca → schowane.
- Testy: backend_gs_test.js 259 (m.in. sposób podpisu, stara zakładka z 9 kolumnami, Podsumowanie), podpis_offline_app.js 147 (zgłoszenie niesie sposob_podpisu), odswiezanie_app.js 16, logowanie_app/uklad, menu_konta_uklad OK.

## Samouczek jako instrukcje „tutaj zrób to” (8.12) — NIE wdrożone
- Uwaga właściciela: samouczek za mało intuicyjny; ma mówić „tutaj wpisz kwotę, tutaj zaznacz dni na L4…”. js/zywe.js (wycieczka): z 13 kroków-opisów funkcji zrobiło się 8 kroków-instrukcji z reflektorem na właściwym miejscu i licznikiem „Krok X z 8”:
  1) Tutaj wpisz kwotę (reflektor na samym polu kwoty), 2) Tutaj zaznacz dni wolne (urlop, zwolnienie lekarskie L4, inna nieobecność; przeciąganie; przed generowaniem), 3) Tym przyciskiem robisz resztę (generuj → podpis → wysyłka),
  4) Tutaj sprawdzisz trasę dnia, 5) Tutaj sprawdzisz dokumenty, 6) Tutaj wczytasz plan sklepów, 7) Tutaj są Twoje dane i uwagi, 8) Nie wiesz, co dalej? Zapytaj tutaj (DelegAI). Kroki o Nocy/Dniu, dźwięku i dzwonku usunięte z toru (dalej w menu konta i palecie Ctrl+K).
  Kolejność kroków 7 i 8 dobrana tak, by karta nie jechała z dołu ekranu na górę (przy takim skoku przez ok. 0,4 s wystawała o 8 px — wykrył to test układu).
- Testy: zywe_app.js (ETAP=wycieczka, 13 kontroli: tytuły kroków, L4 w opisie, brak „funkcjonalnych” kroków), wycieczka_uklad_app.js (karta i przyciski w całości na ekranie na 8 krokach, 4 układy: komputer, niskie okno, 2 telefony).

## Podpis odręczny: odczyt CZARNO-BIAŁYCH skanów PDF przez pdf.js (9.12) — NIE wdrożone
- Zgłoszenie właściciela: przy podpisie ręcznym (skan PDF) aplikacja pisała, że nie rozpozna podpisu, bo skan jest czarno-biały. Przyczyna NIE leżała w kolorze długopisu ani w rozpoznawaniu (ono i tak pracuje
  w odcieniach szarości), tylko w ODCZYCIE PDF-a: program wyjmował ze skanu wyłącznie obraz JPEG, a skaner w trybie czarno-białym zapisuje stronę jako CCITT G4, JBIG2, Flate 1-bit albo JPEG 2000.
- Rozwiązanie: pdf.js 6.5.438 (Mozilla, Apache-2.0; web/vendor/pdfjs, z JPEG 2000 i JBIG2 w wasm) rysuje stronę skanu dokładnie tak, jak wygląda — w każdym formacie, z obrotem i przycięciem strony.
  js/pdf_strony.js (ładowany dopiero przy pierwszym skanie), js/podpis_reczny.js (stronyZeSkanu: pdf.js, a dawny sposób „sam JPEG” zostaje jako zapas), js/podpis.js (rozbijanie wielostronicowego skanu
  na dokumenty i rozpoznawanie skanu w folderze — każdy PDF z obrazem strony; wygenerowane dokumenty nie mają obrazów, więc nie są brane za skan).
  Wdrożenie kopiuje web/vendor/pdfjs (web-pages.yml), service worker trzyma pliki do pracy bez sieci (+2,2 MB, ładowane tylko przy skanie).
- Testy: podpis_reczny_test.js — czarno-białe skany ze skanera: CCITT G4 (próg), Flate 1-bit (dithering), JPEG 2000, dwustronicowy CCITT; z podpisem → rozpoznany, bez → bez fałszywego alarmu;
  uszkodzony PDF → jasny powód; kolorowe skany (40 + 40 + kartka na stole) bez zmian. folder_reczny_app.js — w PRAWDZIWEJ aplikacji (CSP strony) czarno-biały PDF CCITT zapisany w folderze „delegacje”
  wczytany sam i podpis rozpoznany. Regresja: podpis_offline_app (147), asystent_pobieranie_app (28), folder_app (42).
- NIE sprawdzone na pliku: JBIG2 (popularny w skanerach HP/Canon/Ricoh, „kompaktowy PDF”) — pdf.js go obsługuje, ale w kontenerze nie było kodera JBIG2 do zrobienia pliku testowego.
- Właściciel 9.12: skan był robiony aplikacją OneDrive (tryb „Dokument”, PDF). pdf.js rysuje stronę bez względu na sposób zapisu obrazu, więc i ten przypadek obejmuje — formatu pliku z OneDrive nie sprawdzono na prawdziwym pliku (na nim jest PESEL).

## Wysyłka po zalogowaniu NUMEREM TELEFONU: jasny komunikat i przycisk „Ustaw hasło” (9.12) — NIE wdrożone
- Zgłoszenie użytkownika: w kroku „Wysyłka” komunikat „Wyloguj się i zaloguj ponownie hasłem…”; po ponownym logowaniu dalej brak pliku .eml. Przyczyna: logowanie telefonem działa tylko na koncie BEZ własnego hasła
  (pusta kolumna N „Haslo hash”), a bez niej serwer nie przyjmie żadnej czynności podpisanej hasłem (hasło do paczki, rejestr, drogi, pogoda, „kto złożył”). Po logowaniu telefonem aplikacja proponuje „Ustaw
  własne hasło”, ale z przyciskiem „Później” — kto go wybrał, utykał przy wysyłce, a ponowne logowanie telefonem powtarzało to samo.
- Poprawka: js/dostep.js pamięta w tej karcie (nie na dysku), że logowano telefonem; pobierzHasloPaczki zwraca wtedy powod „bez-hasla” z komunikatem „Logujesz się numerem telefonu… ustaw własne hasło” — bez
  zapytania do serwera (nie zużywa limitu prób). js/podpis.js pokazuje przycisk „Ustaw hasło” (okno „Ustaw własne hasło”), po którym wysyłka wraca i hasło do paczki pobiera się od nowa — bez przelogowania.
  Dawny komunikat (gdy serwer nie uznał hasła z innego powodu) mówi teraz „zaloguj ponownie swoim hasłem (nie numerem telefonu)”.
- Do sprawdzenia u administratora (arkusz „Uzytkownicy”): u tego użytkownika kolumna N pusta = logował się telefonem; w zakładce „Log” wpisy „logowanie … OK (telefon)”.
- Testy: wysylka_bez_hasla_app.js (logowanie telefonem → „Później” → jasny komunikat, serwer nie pytany; ustawienie hasła → hasło do paczki od razu), dostep_test, asystent_pobieranie_app, podpis_offline_app, logowanie_app.
  Przycisk „Ustaw hasło” w samym oknie wysyłki NIE przeszedł testu w przeglądarce (brak zestawu z podpisanymi dokumentami na koncie logowanym telefonem) — sprawdzony przeglądem kodu.
- Decyzja właściciela 9.12: hasło własne OBOWIĄZKOWO już przy logowaniu telefonem. js/aplikacja.js arkuszZmianyHasla(pierwsze): okno w stylu logowania („Ustaw własne hasło — Jeszcze jeden krok…”),
  bez „Później”, nie zamyka się Esc, tłem ani krzyżykiem; jedyne wyjście „Wyloguj się”. Tekst neutralny („Logujesz się numerem telefonu”, dawniej „Zalogowałeś”).
  Zabezpieczenie „bez-hasla” w wysyłce zostaje (na wszelki wypadek). Reset hasła BEZ administratora już jest: „Nie pamiętam hasła” na ekranie logowania (login + telefon z kartoteki → nowe hasło);
  czyszczenie „Haslo hash” w arkuszu zostaje wyjściem awaryjnym (np. zmieniony numer telefonu).
- Testy: wysylka_bez_hasla_app.js (7: obowiązkowe okno, brak „Później”, Esc/tło nie zamykają, „Wyloguj się”, po ustawieniu hasła wysyłka bez przelogowania), logowanie_auto.js (poprawiony przestarzały krok 4
  „brak sieci po automacie” — test sprzed zasady z 3.11 „automat najwyżej raz na ekran”; teraz Enter), logowanie_app (38), szyfrowanie_app (33).

## 13.12.2026 — adres zamieszkania w miejscowości o powtarzającej się nazwie (Janów)
- Zgłoszenie: adres „…, 05-082 Janów” (gm. Stare Babice, mazowieckie) dał trasy wokół Janowa Lubelskiego. Serwer map (Nominatim) na „Janów” oddawał
  inną miejscowość, a silnik nie porównywał wyniku z kodem pocztowym; baza offline przyjmowała „Janów” z indeksu (podlaski) do 250 km od stolicy województwa.
- Poprawka (web/silnik/pmt_silnik.py `pobierz_coords(..., kod=)`, `szukaj_domu`, `_wynik_w_woj`, `_miasto_w_woj`; most.py generowanie i `api_adres_mapa`):
  zapytania o DOM tylko w Polsce, z danymi adresowymi, 5 kandydatów; wynik musi leżeć w województwie z kodu pocztowego. Kolejność: pełny adres → bez lokalu →
  sam kod pocztowy (zapytanie strukturalne) → miejscowość. Pamięć domu pod kluczem „dom|…” — stare (mogły być błędne) wpisy nie są czytane, każdy adres
  sprawdza się raz od nowa. Baza offline: najpierw gmina w województwie adresu; wpis z indeksu odrzucony, gdy > 250 km od stolicy województwa albo > 150 km
  i bliżej cudzej stolicy. Bez sieci i bez gminy w bazie generowanie mówi wprost, że nie zna położenia adresu (zamiast liczyć od innego Janowa).
  Formularz „Moje dane”: ta sama kontrola — cudzy Janów daje „brak” (podpowiedź, żeby sprawdzić adres).
- Plan wizyt (sklepy z pliku) bez zmian — tam kod pocztowy nie wyznacza województwa bazy.
- Testy: testy_pmt.py sekcja 35 (9), adres_app (48), dane_na_urzadzeniu_app (19), silnik_przegladarka (11); całość testy_pmt.py 1390/1390.
- Dla użytkownika: po wdrożeniu wystarczy wygenerować dokumenty jeszcze raz (adres domu zostanie sprawdzony od nowa).

## 14.12.2026 — panel administratora (admin.html): kontrola dokumentów i paczki dla księgowości
- Decyzje właściciela: wejście = same załączniki (bez .msg/.eml), wyjście = paczka na pracownika, hasło = to samo co paczek pracowników.
- Nowe: admin.html, css/admin.css, js/admin.js, js/admin_kontrola.js, js/zip_odczyt.js (ZipCrypto + WinZip AES-256, złe hasło → BladHasla), js/pdf_z_obrazow.js (JPEG/PNG → PDF A4, obrót EXIF).
- Zmiana wspólna: js/weryfikacja.js czyTaOsoba — bez podanego PESEL-u wynik PESEL = null (nie „inny”); aplikacja pracownika zawsze podaje PESEL, więc u niej bez zmian.
- Podpis odręczny w panelu: bez oryginału nie znamy miejsca podpisu (zależy od długości tabeli) — panel nie zgaduje, tylko pokazuje dół ostatniej strony i czeka na „Potwierdź podpis”.
- Wdrożenie: web-pages.yml kopiuje web/admin.html. Testy: admin_kontrola (17), zip_odczyt (13), pdf_z_obrazow (6), admin_app (24); weryfikacja, podpis_reczny, paczka, pliki, podpis_offline_app (148) bez zmian.
- Wejście w aplikacji (prośba właściciela: bez osobnego linku): menu konta → „Panel administratora”, widoczne tylko dla loginów z „Ustawienia” → administratorzy (wpisuje właściciel; loginu nie ma w kodzie).
  Serwer: _jestAdminem(ss, kod) w .gs, puls zwraca admin:true tylko po podpisie WŁASNYM hasłem i przy ważnym dostępie; aplikacja trzyma znacznik przy koncie (dostep.czyAdmin).
  Panel w ramce na cały ekran (admin.html#w-aplikacji); hasło paczek pobiera aplikacja (haslo_paczki) i podaje ramce przez postMessage (tylko ta sama strona). „Zamknij” chowa ramkę, pliki zostają do odświeżenia.
  Testy: admin_w_aplikacji (9), backend_gs_test (266, Ustawienia mają teraz 6 wierszy).

## 14.12.2026 — autopilot: generowanie → podpis → wysyłka
- Decyzje właściciela: osobne pliki dla księgowości (bez łączenia w jeden PDF), oba sposoby podpisu, wszystkie trzy automaty.
- Potwierdzenie danych pomijane, gdy odcisk (osoba, PESEL, adres, tryb, auto) bez zmian i kwota w granicach ±50% ostatniej (magUst 'potw-odcisk').
- Po generowaniu okno podpisu otwiera się samo; bez folderu wybór „gov.pl” od razu pobiera dokumenty.
- Po komplecie podpisów: autoWyslij (folder / .eml na komputerze), raz na miesiąc (magUst 'auto-wys-…'), po „Cofnij wysłanie” ręcznie.
- Testy: autopilot_app (nowy); reszta z wyłączonym autopilotem (window.__bezAutopilota w wspolne.js).

## 28.12.2026 — przewodnik krok po kroku (js/przewodnik.js)
- Prośba właściciela: program prowadzi przez cały proces, sposób podpisu do wyboru przy każdym uruchomieniu.
- Jeden pasek Ustaw → Generuj → Podpisz → Wyślij; kreator kwoty i dni wolnych; „Jak chcesz podpisać?” raz na uruchomienie i miesiąc (sessionStorage), poprzedni wybór „ostatnio”.
- Poprawka autopilota: przygotowana wiadomość NIE oznacza już „wysłane”; status i zgłoszenie do administratora po „Wiadomość wysłana” (magUst 'wiad-RRRR-MM').
- Poprawka: podpisane pliki z poprzednich miesięcy w folderze głównym „delegacje” podpinały się do nowego miesiąca (zInnegoMiesiaca).
- Chmurka „Szybka instrukcja” tylko w widoku „wszystkie kroki naraz” (w asystencie karta mówi to samo).
- Druga runda tego samego dnia (uwagi właściciela: nie widać okna o folderze na pulpicie; po wyborze sposobu podpisu karta pytała o niego drugi raz; dopracować graficznie):
  • ekran folderu z rysunkiem okna Windows (js/przewodnik_rysunki.js) i sprawdzaniem przy każdym otwarciu (podpis.js: wznowFolder, uzupelnijFolder, folderZniknal; folder.js: saDelegacje, usunNietkniety);
  • „Pracuj bez folderu” (pmt-ui-bez-folderu) i powrót „Wolę folder”; „Zmień folder” porzuca stare miejsce dopiero po wskazaniu nowego;
  • przełącznik gov.pl/Odręcznie usunięty, wszędzie „Wstecz” (podpis.js: wroc); podpis odręczny ma dwa ekrany jak gov.pl (druk-RRRR-MM);
  • tura gov.pl trzyma się swoich plików (poGov = { nr, dok }): pierwszy wczytany plik z pięciu przerzucał kartę na „Otwórz gov.pl” z następną turą;
  • jeden szkielet okna (.arkusz.prowadzi, podkrok, .as-akcja) także dla kwoty, dni wolnych i sprawdzenia danych;
  • chmurka „Szybka instrukcja” już nigdy w asystencie (także bez autopilota); usunięty martwy wariant „folderowy”.
  Testy: folder_sprawdzanie_app (nowy), zaktualizowane folder, folder_reczny, asystent_pobieranie, asystent_telefon, pobrane, chmurka, autopilot.
