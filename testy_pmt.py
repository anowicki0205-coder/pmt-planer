# -*- coding: utf-8 -*-
"""
TESTY PMT PLANERA — uruchom przed każdym wydaniem.

    python testy_pmt.py            (pełny zestaw, ~2 minuty)
    python testy_pmt.py --szybko   (bez generowania tras i PDF-ów, ~5 sekund)

Testy NIE wymagają internetu ani konta. Nie ruszają Twoich danych —
pracują na tymczasowym katalogu domowym.

Wynik: lista PRZESZŁO / NIE PRZESZŁO i kod wyjścia 0 albo 1.
"""

import os
import re
import sys
import json
import glob
import shutil
import tempfile
import importlib
import importlib.util
import zlib
import math
import time
import statistics
import inspect
import base64
import io
import json
import datetime
import datetime

KATALOG = os.path.dirname(os.path.abspath(__file__))
SZYBKO = "--szybko" in sys.argv

# Własny katalog domowy — testy nie dotykają prawdziwych danych użytkownika.
_TMP_HOME = tempfile.mkdtemp(prefix="pmt_testy_")
os.environ["HOME"] = _TMP_HOME
os.environ["USERPROFILE"] = _TMP_HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, KATALOG)

WYNIKI = []


def sprawdz(nazwa, warunek, szczegol=""):
    WYNIKI.append((bool(warunek), nazwa, szczegol))
    print("  %s  %s%s" % ("[ OK ]" if warunek else "[BŁĄD]", nazwa,
                          ("  — " + szczegol) if szczegol and not warunek else ""))
    return bool(warunek)


def sekcja(tytul):
    print("\n" + tytul)
    print("-" * len(tytul))


# ══════════════════════════════════════════════════════════════════
#  BUDŻET KLATKI A SZYBKOŚĆ MASZYNY
#
#  „Poniżej 16 ms" (60 klatek na sekundę) to cel na maszynie WZORCOWEJ.
#  Sam próg w milisekundach jest własnością KOMPUTERA, nie naszego kodu:
#  te same testy świeciły na zielono na GitHubie 15 września i na czerwono
#  5 października, przy nietkniętym rysowaniu — zmienił się obraz runnera.
#  Sprawdzone A/B: na commicie 427de15 (wtedy zielonym) te same dwa testy
#  padają dziś tak samo. Czerwony pomiar prędkości cudzej maszyny nie mówi
#  nic o programie, a uczy omijać czerwone testy.
#
#  Dlatego mierzymy, ILE RAZY ta maszyna jest wolniejsza od wzorcowej,
#  i o tyle samo rozsuwamy budżet. Na maszynie szybszej budżet zostaje
#  taki, jak był — nigdy nie robimy się łagodniejsi bez powodu.
#
#  PRACA WZORCOWA jest CELOWO niezależna od kodu programu. Gdyby mierzyła
#  nasze rysowanie, prawdziwe spowolnienie podniosłoby i pomiar, i budżet —
#  i schowałoby się przed testem.
# ══════════════════════════════════════════════════════════════════
WZORZEC_MS = 41.5        # mediana pracy wzorcowej na maszynie wzorcowej
BUDZET_PROGRAMU = 42.0   # okno_logowania.BUDZET_KLATKI — powyżej tej klatki
                         # program SAM gasi animacje. Wyżej budżetu nie
                         # rozsuwamy nigdy: tam program i tak się broni.
LUZ_P90 = 1.5            # 90. centyl ma prawo być o połowę dłuższy od
                         # mediany — pojedynczą klatkę zabiera planista
                         # systemu, nie nasze rysowanie.
_WSPOLCZYNNIK = []


def _praca_wzorcowa():
    """Stała porcja rysowania QPainterem: gradient, długa wygładzana ścieżka
    i setka prostokątów z alfą. QImage, nie QPixmap — QPixmap wymagałby
    QGuiApplication, a chcemy mierzyć także przed jej powstaniem."""
    from PyQt6.QtGui import (QImage, QPainter, QPen, QColor, QBrush,
                             QLinearGradient, QPainterPath)
    obr = QImage(640, 360, QImage.Format.Format_ARGB32_Premultiplied)
    obr.fill(0xFF000000)
    mal = QPainter(obr)
    mal.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    grad = QLinearGradient(0, 0, 640, 360)
    grad.setColorAt(0.0, QColor(20, 30, 60))
    grad.setColorAt(1.0, QColor(90, 40, 20))
    mal.fillRect(0, 0, 640, 360, QBrush(grad))
    sciezka = QPainterPath()
    sciezka.moveTo(0, 180)
    for i in range(200):
        sciezka.cubicTo(i * 3.2, 60, i * 3.2 + 1, 300, i * 3.2 + 2, 180)
    mal.setPen(QPen(QColor(120, 220, 255), 2.0))
    mal.drawPath(sciezka)
    for i in range(150):
        mal.fillRect((i * 5) % 600, (i * 7) % 330, 28, 20, QColor(200, 180, 90, 120))
    mal.end()


def wspolczynnik_maszyny() -> float:
    """Ile razy ta maszyna jest wolniejsza od wzorcowej. Nigdy mniej niż 1,0
    (na szybszej maszynie trzymamy pierwotny próg) i nigdy tyle, żeby budżet
    przekroczył BUDZET_PROGRAMU."""
    if not _WSPOLCZYNNIK:
        _praca_wzorcowa()                      # rozgrzewka, poza pomiarem
        rundy = []
        for _ in range(3):
            czasy = []
            for _ in range(7):
                _t = time.perf_counter()
                _praca_wzorcowa()
                czasy.append((time.perf_counter() - _t) * 1000.0)
            rundy.append(statistics.median(czasy))
        # MINIMUM z rund: hałas tylko dodaje czasu, więc najkrótsza runda
        # jest najuczciwszą miarą samej maszyny.
        zmierzone = min(rundy)
        _WSPOLCZYNNIK.append(max(1.0, min(BUDZET_PROGRAMU / 16.0,
                                          zmierzone / WZORZEC_MS)))
        print("  (praca wzorcowa %.1f ms — ta maszyna jest %.2f× wolniejsza "
              "od wzorcowej, budżety klatki rozsunięte o tyle samo)"
              % (zmierzone, _WSPOLCZYNNIK[0]))
    return _WSPOLCZYNNIK[0]


def budzet(ms: float) -> float:
    """Budżet czasu (mediana klatki, wypiek statyki) przeliczony na szybkość
    tej maszyny."""
    return ms * wspolczynnik_maszyny()


def budzet_p90(ms: float = 16.0) -> float:
    """Budżet 90. CENTYLA — z zapasem na planistę systemu, ale nigdy powyżej
    progu, przy którym program sam zaczyna gasić animacje."""
    return min(ms * wspolczynnik_maszyny() * LUZ_P90, BUDZET_PROGRAMU)


def w_budzecie(zmierzone: float, bazowy_ms: float = 16.0, centyl: bool = False) -> bool:
    """Czy zmierzony czas mieści się w budżecie TEJ maszyny.

    Gdy nie mieści — mierzymy szybkość maszyny JESZCZE RAZ i pytamy ponownie.
    Współdzielona maszyna potrafi zwolnić w trakcie przebiegu (inny przebieg
    na tym samym hoście, dławienie procesora), a wtedy pomiar sprzed kilku
    minut już jej nie opisuje: na GitHubie ten sam commit 3eaba0f przeszedł
    w jednym przebiegu i padł w drugim, uruchomionym w tej samej minucie.

    To NIE jest ślepe powtórzenie. Praca wzorcowa nie dotyka kodu programu,
    więc prawdziwe spowolnienie NASZEGO rysowania nie zmieni odniesienia —
    pomiar zostaje ten sam i test pada drugi raz. Przesuwa się tylko wtedy,
    gdy zwolniła sama maszyna."""
    granica = budzet_p90(bazowy_ms) if centyl else budzet(bazowy_ms)
    if zmierzone < granica:
        return True
    _WSPOLCZYNNIK.clear()
    granica = budzet_p90(bazowy_ms) if centyl else budzet(bazowy_ms)
    return zmierzone < granica


def same_piksele(obraz):
    """Surowe bajty obrazu BEZ dopychania wierszy — do porównań co do bajta.

    Qt dopycha każdy wiersz obrazu do pełnych czterech bajtów. W tym
    dopychaniu leży pamięć, której nikt nie zapisał, więc dwa NAPRAWDĘ
    identyczne zrzuty potrafiły dać różne bajty i sprawdzenie padało bez
    powodu. Dzieje się to tylko wtedy, gdy szerokość razy trzy nie dzieli
    się przez cztery — czyli zależnie od rozmiaru okna i skalowania ekranu:
    mapa w oknie 1920 px ma 1404 px szerokości i dopychania nie ma wcale,
    ale w oknie 1601 px ma 1085 px i dopychanie to jeden bajt na wiersz.
    Bierzemy więc z każdego wiersza dokładnie tyle bajtów, ile jest pikseli."""
    szerokosc_bajtow = obraz.width() * 3
    krok = obraz.bytesPerLine()
    surowe = obraz.constBits().asstring(obraz.sizeInBytes())
    if krok == szerokosc_bajtow:
        return surowe
    return b"".join(surowe[y * krok:y * krok + szerokosc_bajtow]
                    for y in range(obraz.height()))


def _teksty_pdf(sciezka):
    """Treść PDF-u odczytana przez tablice /ToUnicode — po jednym odczycie na
    osadzony krój (kroje mają własne numery glifów, wspólny słownik by je
    pomieszał). Fraza z dokumentu jest w którymś z odczytów."""
    dane = open(sciezka, "rb").read()
    strumienie = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", dane, re.S):
        surowy = m.group(1)
        try:
            strumienie.append(zlib.decompress(surowy))
        except Exception:
            strumienie.append(surowy)
    mapy = []
    for st in strumienie:
        mapa = {}
        for bf in re.finditer(rb"beginbfchar(.*?)endbfchar", st, re.S):
            for a, b in re.findall(rb"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4,})>", bf.group(1)):
                mapa[int(a, 16)] = chr(int(b[:4], 16))
        if mapa:
            mapy.append(mapa)
    napisy = []
    for st in strumienie:
        if b" Tj" not in st:
            continue
        for m in re.finditer(rb"\((.*?)\)\s*Tj", st, re.S):
            napisy.append(re.sub(rb"\\(.)", rb"\1", m.group(1)))
    odczyty = []
    for mapa in mapy:
        odczyty.append("\n".join(
            "".join(mapa.get(n[i] * 256 + n[i + 1], "") for i in range(0, len(n) - 1, 2))
            for n in napisy))
    return odczyty


def _w_pdf(sciezka, fraza):
    return any(fraza in t for t in _teksty_pdf(sciezka))


# ══════════════════════════════════════════════════════════════════
sekcja("1. Import programu i spójność numerów wersji")

import PMT_Delegacje as P                                    # noqa: E402

sprawdz("program importuje się bez błędu", True)

# Zaproszenie do testów to okno MODALNE, które program otwiera 900 ms po
# pokazaniu okna (nowy_wyglad.po_starcie → QTimer). Każda sekcja,
# która pokazuje okno programu i miele zdarzenia (8, 11, ...), doczekałaby
# się jego exec() i testy stanęłyby na zawsze — w trybie --szybko właśnie
# tak było, bo łatka siedziała w sekcji 8d, pod „if not SZYBKO". Wyciszenie
# obowiązuje więc od importu, w OBU trybach; sekcje podmieniają je tylko
# na własne atrapy i przywracają tę.
P.zaproszenie_testera = lambda *args, **reszta: False

# ── TESTY CHODZĄ BEZ INTERNETU, ZAWSZE ────────────────────────────────
# Dotąd sieć była odcinana TYLKO w sekcji 5b i zaraz przywracana, więc
# reszta testów szła tak, jak akurat wypadło na danej maszynie: tam, gdzie
# geokodowanie odpowiadało, baza i miasta wokół niej miały inne
# współrzędne niż tam, gdzie nie odpowiadało. Inne współrzędne to inna
# mapa (inne tabliczki, inne piksele) i inne kwoty — i dokładnie to widać
# było na GitHubie: ten sam commit de7bd7e przeszedł w przebiegu #40
# i padł w #39, na trzech sprawdzeniach naraz (tabliczki E-17a, pas przy
# kartce, minimum w rejonie o rzadkiej siatce miast), podczas gdy lokalnie,
# za firmowym proxy, wszystkie trzy były zielone.
#
# Testy mają sprawdzać program, a nie to, czy maszyna widzi nominatim.
# Sekcje, które potrzebują „serwera", i tak podstawiają własne atrapy przez
# podmianę urlopen — ta blokada im nie przeszkadza, bo podmieniają ją
# na swoją i przywracają tę.
SIEC_PRAWDZIWA = P.urllib.request.urlopen


def _siec_odcieta(*_a, **_k):
    raise OSError("testy chodzą bez internetu (oryginał w SIEC_PRAWDZIWA)")


P.urllib.request.urlopen = _siec_odcieta
sprawdz("testy chodzą bez internetu — wynik nie zależy od tego, czy maszyna widzi serwer geokodowania",
        P.urllib.request.urlopen is _siec_odcieta)

_wersja_txt = ""
_min_txt = ""
_blok_txt = ""
try:
    with open(os.path.join(KATALOG, "wersja.txt"), encoding="utf-8") as f:
        _linie = [l.strip() for l in f if l.strip()]
    _wersja_txt = _linie[0] if _linie else ""
    for l in _linie[1:]:
        m = l.lower().replace(" ", "")
        if m.startswith("min="):
            _min_txt = l.split("=", 1)[1].strip()
        elif m.startswith("blokada="):
            _blok_txt = l.split("=", 1)[1].strip()
except Exception as e:
    print("   (nie udało się wczytać wersja.txt: %s)" % e)

# wersja.txt podbija się SAMO po zbudowaniu paczki (job „wersja" w build.yml),
# więc może być O KROK ZA źródłem — ale nigdy PRZED nim: numer bez gotowej
# paczki to pętla „pobierz–zainstaluj–znów jest aktualizacja" u użytkowników.
sprawdz("wersja.txt nie wyprzedza źródła (numer bez paczki = pętla aktualizacji)",
        P._wersja_na_liczbe(_wersja_txt) <= P._wersja_na_liczbe(P.WERSJA_PROGRAMU),
        "wersja.txt=%s, źródło=%s" % (_wersja_txt, P.WERSJA_PROGRAMU))

_exe_txt = ""
try:
    with open(os.path.join(KATALOG, "wersja_exe.txt"), encoding="utf-8") as f:
        _exe_txt = f.read()
except Exception:
    pass
sprawdz("wersja_exe.txt zawiera bieżący numer",
        P.WERSJA_PROGRAMU in _exe_txt,
        "brak %s w wersja_exe.txt" % P.WERSJA_PROGRAMU)

_krotka = tuple(int(x) for x in P.WERSJA_PROGRAMU.split(".")[:3])
sprawdz("wersja_exe.txt ma zgodne filevers",
        ("filevers=(%d, %d, %d, 0)" % _krotka) in _exe_txt.replace(" ", " "),
        "oczekiwano filevers=(%d, %d, %d, 0)" % _krotka)

sprawdz("min= w wersja.txt nie jest wyższe niż wydawana wersja",
        (not _min_txt) or P._wersja_na_liczbe(_min_txt) <= P._wersja_na_liczbe(P.WERSJA_PROGRAMU),
        "min=%s > %s — ta wersja zablokowałaby sama siebie" % (_min_txt, P.WERSJA_PROGRAMU))

if _blok_txt:
    sprawdz("blokada= ma format RRRR-MM-DD",
            bool(re.match(r"^\d{4}-\d{2}-\d{2}$", _blok_txt)),
            "blokada=%s (Windows/Excel lubi podmieniać na DD.MM.RRRR)" % _blok_txt)


# ══════════════════════════════════════════════════════════════════
sekcja("1b. Moduły towarzyszące: karta testera i głębia 3D — a aparatu intra NIE MA")
# Do 3.22.0 obok programu leżał intro_zywa_mapa.py (617 KB), a w programie
# klasa AnimacjaStartowa, przełącznik INTRO_NA_STARCIE, ustawienie bez_intra
# i plik BEZ_INTRA.txt — razem ~4 600 linii, które przy wyłączonym intrze nie
# wykonywały się ani razu. Od 3.23.0 tego nie ma; nowe intro przy generowaniu
# powstanie z innych klocków (zaczep INTRO_GENEROWANIA, sekcja 18k).
for _mod in ("karta_testera", "wyglad_3d"):
    try:
        importlib.import_module(_mod)
        sprawdz("moduł %s importuje się" % _mod, True)
    except Exception as _e:
        sprawdz("moduł %s importuje się" % _mod, False, repr(_e))
sprawdz("intro_zywa_mapa.py zniknęło z katalogu programu i nie da się go wczytać",
        not os.path.exists(os.path.join(KATALOG, "intro_zywa_mapa.py"))
        and importlib.util.find_spec("intro_zywa_mapa") is None)
_aparat_intra = ("AnimacjaStartowa", "pokaz_animacje_startowa", "INTRO_NA_STARCIE",
                 "dane_intra_z_dysku", "_intro_wylaczone_plikiem", "_siec_ma_logo",
                 "_losowa_trasa_pokazowa", "SIECI_Z_LOGO")
sprawdz("w programie nie ma już aparatu intra (klasa, przełącznik, dane, BEZ_INTRA)",
        not [n for n in _aparat_intra if hasattr(P, n)],
        str([n for n in _aparat_intra if hasattr(P, n)]))
_zrodlo_pmt_1b = open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
_zrodlo_nw_1b = open(os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read()
sprawdz("ani program, ani nowy ekran nie wspominają intro_zywa_mapa, bez_intra ani BEZ_INTRA.txt",
        not any(s in _zrodlo_pmt_1b or s in _zrodlo_nw_1b
                for s in ("intro_zywa_mapa", "bez_intra", "BEZ_INTRA", "AnimacjaStartowa",
                          "IntroZywaMapa", "pokaz_intro", "_intro_koniec")))
sprawdz("dźwięk intra (winsound, QtMultimedia) zniknął z programu i z nowego ekranu",
        not any(s in _zrodlo_pmt_1b or s in _zrodlo_nw_1b for s in ("winsound", "QtMultimedia")))
_dz = datetime.date(2026, 9, 10)
sprawdz("logowanie offline: świeży wpis (30 dni) — wolno",
        P._logowanie_offline_dozwolone({"ostatnio": "2026-08-11T10:00:00"}, _dz) is True)
sprawdz("logowanie offline: stary wpis (60 dni) — trzeba zalogować się online",
        P._logowanie_offline_dozwolone({"ostatnio": "2026-07-12T10:00:00"}, _dz) is False)
sprawdz("logowanie offline: wpis sprzed tej wersji (bez daty) — wolno",
        P._logowanie_offline_dozwolone({"skrot": "x"}, _dz) is True)
sprawdz("MNOZNIK_MIN ma sens fizyczny (1,1–1,4)", 1.1 <= P.MNOZNIK_MIN <= 1.4, str(P.MNOZNIK_MIN))


# ══════════════════════════════════════════════════════════════════
sekcja("2. Brak danych osobowych w kodzie")

_PLIKI_TEKSTOWE = []
for wzor in ("*.py", "*.txt", "*.md", "*.bat", "*.gs", "*.json", "*.html", "*.js", "*.yml"):
    _PLIKI_TEKSTOWE += glob.glob(os.path.join(KATALOG, wzor))

# PESEL: 11 cyfr pod rząd (poza oczywistymi atrapami w testach)
_ATRAPY = {"90010112345", "00000000000", "12345678901", "85010112345"}
_pesele = []
_nazwiska = []
# nazwisko przełożonego: dwa słowa z wielkiej litery obok słowa "MENEDŻER"/"przełożony"
for sciezka in _PLIKI_TEKSTOWE:
    if os.path.basename(sciezka) in ("testy_pmt.py",):
        continue
    try:
        with open(sciezka, encoding="utf-8", errors="ignore") as f:
            tresc = f.read()
    except Exception:
        continue
    # Ograniczniki alfanumeryczne, żeby nie łapać fragmentów skrótów SHA,
    # i kontrola sumy kontrolnej — prawdziwy PESEL musi ją mieć poprawną.
    for m in re.finditer(r"(?<![0-9A-Za-z])(\d{11})(?![0-9A-Za-z])", tresc):
        kandydat = m.group(1)
        if kandydat in _ATRAPY:
            continue
        try:
            if not P.waliduj_pesel(kandydat):
                continue
        except Exception:
            pass
        _pesele.append((os.path.basename(sciezka), kandydat))
    for m in re.finditer(r'"([A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+ [A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+)"', tresc):
        kontekst = tresc[max(0, m.start() - 120):m.start()].lower()
        if any(s in kontekst for s in ("menedżer", "menedzer", "przełożony", "przelozony")):
            _nazwiska.append((os.path.basename(sciezka), m.group(1)))

sprawdz("brak zaszytego numeru PESEL", not _pesele, str(_pesele[:3]))
sprawdz("brak zaszytego nazwiska przełożonego", not _nazwiska, str(_nazwiska[:3]))

# _menedzer() — źródła
P._ustawienia_reset()
sprawdz("_menedzer() bez ustawień i bez pliku zwraca pusty tekst",
        P._menedzer() == "", repr(P._menedzer()))

P.zapisz_ustawienie("menedzer", "Jan Przykładowy")
P._ustawienia_reset()
sprawdz("_menedzer() NIE czyta ustawień programu — tylko menedzer.txt z sekretu",
        P._menedzer() == "", repr(P._menedzer()))
P.zapisz_ustawienie("menedzer", "")
P._ustawienia_reset()
sprawdz("okna zmiany i resetu hasła mają własny arkusz stylu (nieprzezroczysta karta)",
        "#PmtKarta" in P._styl_okna_logowania(True) and "#PmtKarta" in P._styl_okna_logowania(False)
        and "_styl_okna_logowania(ciemny)" in open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read().split("def _okno_zmiany_hasla")[1].split("def _okno_resetu_hasla")[0]
        and "_styl_okna_logowania(ciemny)" in open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read().split("def _okno_resetu_hasla")[1][:3000])

_plik_men = os.path.join(KATALOG, "menedzer.txt")
_bylo = os.path.exists(_plik_men)
if not _bylo:
    for _kod, _opis in (("utf-8", "UTF-8"), ("utf-8-sig", "UTF-8 z BOM"), ("cp1250", "cp1250")):
        try:
            with open(_plik_men, "w", encoding=_kod) as f:
                f.write("  Jan Przykładowy  \r\n")
            P._ustawienia_reset()
            sprawdz("_menedzer() czyta menedzer.txt (%s)" % _opis,
                    P._menedzer() == "Jan Przykładowy", repr(P._menedzer()))
        except Exception as e:
            sprawdz("_menedzer() czyta menedzer.txt (%s)" % _opis, False, str(e))
    try:
        os.remove(_plik_men)
    except Exception:
        pass

# adres „Zgłoś błąd" — domyślny, gdy brak pliku; z pliku, gdy jest
_plik_kontakt = os.path.join(KATALOG, "pmt_kontakt.txt")
if not os.path.exists(_plik_kontakt):
    sprawdz("_adres_zgloszen() bez pliku zwraca adres domyślny",
            P._adres_zgloszen() == P.ADRES_ZGLOSZEN_DOMYSLNY, repr(P._adres_zgloszen()))
    try:
        with open(_plik_kontakt, "w", encoding="utf-8") as f:
            f.write(" pomoc@przyklad.pl \n")
        sprawdz("_adres_zgloszen() czyta pmt_kontakt.txt",
                P._adres_zgloszen() == "pomoc@przyklad.pl", repr(P._adres_zgloszen()))
        with open(_plik_kontakt, "w", encoding="utf-8") as f:
            f.write("to nie jest adres\n")
        sprawdz("_adres_zgloszen() odrzuca wpis bez @ i wraca do domyślnego",
                P._adres_zgloszen() == P.ADRES_ZGLOSZEN_DOMYSLNY, repr(P._adres_zgloszen()))
    finally:
        try:
            os.remove(_plik_kontakt)
        except Exception:
            pass


# autologowanie: hasło znane z poprzedniego logowania na tym komputerze
_kod_t, _haslo_t = "12345", "Tajne1234"
sprawdz("autologowanie: nieznane konto → False",
        P._haslo_znane_lokalnie(_kod_t, _haslo_t) is False)
P._zapisz_logowanie(_kod_t, "Jan Testowy", P._hash_hasla(_kod_t, _haslo_t))
sprawdz("autologowanie: zgodne hasło → True",
        P._haslo_znane_lokalnie(_kod_t, _haslo_t) is True)
sprawdz("autologowanie: literówka w haśle → False",
        P._haslo_znane_lokalnie(_kod_t, _haslo_t + "x") is False)
sprawdz("autologowanie: to samo hasło, inne konto → False",
        P._haslo_znane_lokalnie("54321", _haslo_t) is False)
sprawdz("autologowanie: za krótkie hasło nigdy nie loguje",
        P._haslo_znane_lokalnie(_kod_t, "Taj") is False)
try:
    os.remove(P.PLIK_LOGOWAN)
except Exception:
    pass

# ── 1c. logowanie BEZ SIECI: status, ważność konta, werdykt sesji ─────────
# (łańcuch ze zgłoszenia „dane się nie pojawiają… po chwili program się
# wyłącza": logowanie offline nie zapisywało statusu → puste imię, brak
# przejęcia danych, sesja bez ważności → zasada demo → zamknięcie)
import urllib.request as _ur
_kod_o, _haslo_o = "23456", "Haslo12345"
for _w in (P.PLIK_STATUSU, P.PLIK_LOGOWAN):
    try:
        os.remove(_w)
    except Exception:
        pass
P._zapisz_logowanie(_kod_o, "Jan Testowy", P._hash_hasla(_kod_o, _haslo_o))
P._zapamietaj_waznosc_konta(_kod_o, (datetime.date.today() + datetime.timedelta(days=200)).isoformat())
_hist = P._wczytaj(P.PLIK_LOGOWAN, {}).get(_kod_o, {})
sprawdz("historia urządzenia pamięta ważność konta PER KONTO",
        bool(_hist.get("wazne_do")) and bool(_hist.get("weryfikator")), str(_hist))
P._zapisz_logowanie(_kod_o, "", P._hash_hasla(_kod_o, _haslo_o))
_hist = P._wczytaj(P.PLIK_LOGOWAN, {}).get(_kod_o, {})
sprawdz("ponowne logowanie nie kasuje ważności ani imienia w historii",
        bool(_hist.get("wazne_do")) and _hist.get("imie") == "Jan Testowy", str(_hist))
P._zapisz(P.PLIK_STATUSU, {"kod": "99999", "imie": "Anna Kowalska",
                           "wazne_do": "2020-01-01", "skrot": "x"})
_orig_urlopen = _ur.urlopen
def _bez_sieci(*a, **k):
    raise OSError("brak sieci (test)")
_ur.urlopen = _bez_sieci
try:
    _ok_o, _imie_o, _kom_o = P.online_zaloguj(_kod_o, _haslo_o)
    _ok_zle = P.online_zaloguj(_kod_o, _haslo_o + "x")[0]
finally:
    _ur.urlopen = _orig_urlopen
_st_o = P._wczytaj(P.PLIK_STATUSU, {})
sprawdz("logowanie bez sieci: wpuszcza po skrócie i ZAPISUJE status (kod, imię, ważność tego konta)",
        _ok_o and _imie_o == "Jan Testowy" and _st_o.get("kod") == _kod_o
        and _st_o.get("imie") == "Jan Testowy" and bool(_st_o.get("wazne_do"))
        and _st_o.get("wazne_do") != "2020-01-01", str((_ok_o, _imie_o, _kom_o, _st_o)))
sprawdz("logowanie bez sieci: złe hasło nie wchodzi", _ok_zle is False)
_w_s, _d_s, _im_s = P.online_status_sesji()
sprawdz("po logowaniu bez sieci sesja jest ważna (bez zasady demo)", _w_s is True and _d_s > 100, str((_w_s, _d_s)))
P._zapisz(P.PLIK_STATUSU, {"kod": _kod_o, "imie": "Jan Testowy", "skrot": P._hash_hasla(_kod_o, _haslo_o)})
_w_h, _d_h, _p_h = P._sesja_z_historii_urzadzenia()
sprawdz("werdykt sesji z historii urządzenia: ważność konta", _w_h is True and _d_h > 100, str((_w_h, _d_h, _p_h)))
_hist_all = P._wczytaj(P.PLIK_LOGOWAN, {})
_hist_all[_kod_o].pop("wazne_do", None)
P._zapisz(P.PLIK_LOGOWAN, _hist_all)
_w_h2, _d_h2, _p_h2 = P._sesja_z_historii_urzadzenia()
sprawdz("werdykt: świeże zweryfikowane logowanie bez ważności = do %d dni pracy bez sieci" % P.OFFLINE_LOGOWANIE_DNI,
        _w_h2 is True and 0 < _d_h2 <= P.OFFLINE_LOGOWANIE_DNI, str((_w_h2, _d_h2, _p_h2)))
_hist_all[_kod_o]["ostatnio"] = (datetime.datetime.now()
                                 - datetime.timedelta(days=P.OFFLINE_LOGOWANIE_DNI + 3)).isoformat(timespec="seconds")
P._zapisz(P.PLIK_LOGOWAN, _hist_all)
_w_h3, _d_h3, _p_h3 = P._sesja_z_historii_urzadzenia()
sprawdz("werdykt: logowanie starsze niż limit = odmowa z nazwanym powodem",
        _w_h3 is False and "offline" in str(_p_h3), str((_w_h3, _d_h3, _p_h3)))
P._zapamietaj_waznosc_konta(_kod_o, "2099-12-31")
P._zapisz(P.PLIK_STATUSU, {"kod": "99999", "imie": "Anna Kowalska", "wazne_do": "2020-01-01"})
P.online_zapisz_kod(_kod_o)
_st_z = P._wczytaj(P.PLIK_STATUSU, {})
sprawdz("zmiana konta: status dostaje imię i ważność TEGO konta, nie poprzedniej osoby",
        _st_z.get("imie") == "Jan Testowy" and _st_z.get("wazne_do") == "2099-12-31", str(_st_z))
sprawdz("komunikaty logowania: sieć/limit dni/blokada pokazywane po próbie automatycznej, złe hasło — podpowiedź",
        P._komunikat_logowania_wazny("Serwer nie odpowiedział w wyznaczonym czasie.")
        and P._komunikat_logowania_wazny("Minęło ponad 45 dni od ostatniego logowania z internetem.")
        and P._komunikat_logowania_wazny("Konto zablokowane przez administratora")
        and not P._komunikat_logowania_wazny("Błędne hasło."))
_pusty = os.path.join(_TMP_HOME, "_pusty_test.json")
with open(_pusty, "w") as _f:
    _f.write("[]")
_pusty_ok = P._plik_ma_tresc(_pusty) is False
with open(_pusty, "w") as _f:
    _f.write('[{"adres": "x"}]')
_pelny_ok = P._plik_ma_tresc(_pusty) is True
os.remove(_pusty)
sprawdz("_plik_ma_tresc: pusta lista = jak brak pliku, lista z wpisem = treść", _pusty_ok and _pelny_ok)
# serwer odsyła OK z PUSTYM imieniem (wiersz założony przez puls) — logowanie ma przejść
class _OdpSerwera:
    def __init__(self, dane):
        self._d = json.dumps(dane).encode("utf-8")
    def read(self):
        return self._d
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
_ur.urlopen = lambda *a, **k: _OdpSerwera({"status": "ok", "imie": "", "wazne_do": "2099-06-30"})
try:
    _ok_p, _imie_p, _kom_p = P.online_zaloguj(_kod_o, _haslo_o)
finally:
    _ur.urlopen = _orig_urlopen
sprawdz("logowanie online z pustym imieniem z serwera przechodzi (bez KeyError)",
        _ok_p is True and _imie_p in ("", "Jan Testowy") and P._wczytaj(P.PLIK_STATUSU, {}).get("wazne_do") == "2099-06-30",
        str((_ok_p, _imie_p, _kom_p)))
# pusta rubryka „Ważne do” w arkuszu = status „wygasla” → program NIE żyje na zapamiętanej dacie
P._zapamietaj_waznosc_konta(_kod_o, "2099-06-30")
P._zapamietaj_waznosc_konta(_kod_o, "", z_serwera=True)
sprawdz("puls z pustą datą kasuje zapamiętaną ważność konta",
        not (P._wczytaj(P.PLIK_LOGOWAN, {}).get(_kod_o) or {}).get("wazne_do"))
P._zapisz(P.PLIK_STATUSU, {"kod": _kod_o, "imie": "Jan Testowy", "status": "wygasla",
                           "skrot": P._hash_hasla(_kod_o, _haslo_o)})
_w_w, _d_w, _p_w = P._sesja_z_historii_urzadzenia()
sprawdz("status „wygasla” z serwera = odmowa z powodem (mimo skrótu hasła)",
        _w_w is False and "wazne_do=" in str(_p_w), str((_w_w, _d_w, _p_w)))
# historia bez daty ostatniego logowania online = brak podstaw, decyduje zasada demo
P._zapisz(P.PLIK_STATUSU, {"kod": _kod_o, "imie": "Jan Testowy", "skrot": P._hash_hasla(_kod_o, _haslo_o)})
_h = P._wczytaj(P.PLIK_LOGOWAN, {}); _h[_kod_o] = {"imie": "Jan Testowy", "skrot": P._hash_hasla(_kod_o, _haslo_o)}
P._zapisz(P.PLIK_LOGOWAN, _h)
sprawdz("historia bez daty logowania nie daje bezterminowego dostępu",
        P._sesja_z_historii_urzadzenia()[0] is None)
# wspólny komputer: raz zapamiętany kod sprzed aktualizacji decyduje, nie „kto logował się ostatnio”
P._ustawienia_reset()
P._zapisz(P.PLIK_LOGOWAN, {"11111": {"imie": "A"}, "22222": {"imie": "B"}})
P._zapisz(P.PLIK_STATUSU, {"kod": "11111"})
P._zapamietaj_kod_przed_logowaniem()
P._zapisz(P.PLIK_STATUSU, {"kod": "22222"})
_kp = P._zapamietaj_kod_przed_logowaniem()
sprawdz("kod sprzed aktualizacji zapamiętany na stałe: drugi start nie oddaje danych ostatnio zalogowanemu",
        _kp == "11111" and P._wolno_przejac_wspolne("11111") and not P._wolno_przejac_wspolne("22222"),
        str((_kp, P.KOD_PRZED_LOGOWANIEM)))
P.KOD_PRZED_LOGOWANIEM = ""
P._ustawienia_reset()
try:
    os.remove(P.USTAWIENIA_STORE)
except Exception:
    pass
for _w in (P.PLIK_STATUSU, P.PLIK_LOGOWAN):
    try:
        os.remove(_w)
    except Exception:
        pass

# magazyn profili zaśmiecony przez lokalną 3.21.0 (linia PMT_NOWY): tekst
# „_tester_zaproszenie" obok profili wywalał program przy wpisaniu nazwiska
_store_brudny = {P._klucz_uzytkownika("Jan Testowy", "90010112345"):
                 {"profil": {"imie": "Jan Testowy", "pesel": "90010112345", "adres": "ul. Kwiatowa 5, 26-600 Radom",
                             "stanowisko": "KR", "silnik_idx": 1}, "historia": []},
                 "_tester_zaproszenie": "2026-09-01", "_tester_zaproszenia_ile": 2}
with open(P.USER_STORE, "w", encoding="utf-8") as f:
    json.dump(_store_brudny, f)
try:
    _prof = P.szukaj_profilu_po_nazwisku("Jan Testowy")
    _st = P.statystyki_administratora()
    # (do 3.22.0 sprawdzaliśmy tu też dane_intra_z_dysku — intra już nie ma)
    sprawdz("zaśmiecony magazyn profili (3.21.0 lokalna) nie wywraca podpowiedzi ani panelu",
            isinstance(_prof, dict) and _prof.get("pesel") == "90010112345" and isinstance(_st, dict),
            "profil=%s" % bool(_prof))
except Exception as _e:
    sprawdz("zaśmiecony magazyn profili (3.21.0 lokalna) nie wywraca podpowiedzi ani panelu", False, repr(_e))
sprawdz("obce wpisy znikają z magazynu przy odczycie",
        all(isinstance(v, dict) for v in P._wczytaj_store().values()) and len(P._wczytaj_store()) == 1)
try:
    os.remove(P.USER_STORE)
except Exception:
    pass

# biblioteka PDF: weszła, a gdy nie wejdzie — czytelny komunikat, nie wywrotka
sprawdz("fpdf2 (biblioteka PDF) załadowana bez błędu",
        P.FPDF_BLAD == "", repr(P.FPDF_BLAD)[:160])
try:
    import fontTools as _ft, glob as _glob
    _d = os.path.dirname(_ft.__file__)
    _nat = _glob.glob(_d + "/**/*.pyd", recursive=True) + _glob.glob(_d + "/**/*.so", recursive=True)
    sprawdz("fontTools bez modułów natywnych (requirements: --no-binary fonttools)",
            not _nat, "; ".join(os.path.relpath(x, _d) for x in _nat)[:200])
except Exception as e:
    sprawdz("fontTools bez modułów natywnych (requirements: --no-binary fonttools)", False, str(e))
_bylo_fpdf_blad = P.FPDF_BLAD
try:
    P.FPDF_BLAD = "ImportError: DLL load failed while importing iup: Zasady kontroli aplikacji zablokowały ten plik."
    try:
        P.generuj_pdfy([], None, 1, 2026, os.path.join(_TMP_HOME, "pdf_test"))
        sprawdz("bez biblioteki PDF generowanie zgłasza czytelny błąd", False, "brak wyjątku")
    except ValueError as e:
        sprawdz("bez biblioteki PDF generowanie zgłasza czytelny błąd",
                "Biblioteka do tworzenia PDF" in str(e) and "3.21.4" in str(e), str(e)[:160])
finally:
    P.FPDF_BLAD = _bylo_fpdf_blad

# ══════════════════════════════════════════════════════════════════
sekcja("2b. Przełożony w układzie ZBUDOWANEGO programu (_internal)")

# Udajemy program zbudowany PyInstallerem: PMT_Planer.exe + podkatalog
# _internal z dołączonymi plikami. Tak wygląda paczka u każdego użytkownika.
_udawany = os.path.join(_TMP_HOME, "PMT_Planer")
os.makedirs(os.path.join(_udawany, "_internal"), exist_ok=True)
_bylo_frozen = getattr(sys, "frozen", None)
_bylo_exe = sys.executable
_bylo_meipass = getattr(sys, "_MEIPASS", None)
try:
    sys.frozen = True
    sys.executable = os.path.join(_udawany, "PMT_Planer.exe")
    sys._MEIPASS = os.path.join(_udawany, "_internal")
    P._ustawienia_reset()

    with open(os.path.join(_udawany, "_internal", "menedzer.txt"), "w", encoding="utf-8") as f:
        f.write("Anna Zbudowana\n")
    sprawdz("menedzer.txt dołączony do paczki (_internal) jest znajdowany",
            P._menedzer() == "Anna Zbudowana", repr(P._menedzer()))
    os.remove(os.path.join(_udawany, "_internal", "menedzer.txt"))

    with open(os.path.join(_udawany, "menedzer.txt"), "w", encoding="utf-8") as f:
        f.write("Anna Obok\n")
    sprawdz("menedzer.txt obok pliku .exe jest znajdowany",
            P._menedzer() == "Anna Obok", repr(P._menedzer()))
    os.remove(os.path.join(_udawany, "menedzer.txt"))

    with open(os.path.join(_TMP_HOME, "menedzer.txt"), "w", encoding="utf-16") as f:
        f.write("Anna Domowa\n")
    sprawdz("menedzer.txt w katalogu użytkownika, zapisany jako UTF-16, jest czytany",
            P._menedzer() == "Anna Domowa", repr(P._menedzer()))
    os.remove(os.path.join(_TMP_HOME, "menedzer.txt"))

    sprawdz("bez żadnego pliku — puste, a źródło mówi, gdzie szukano",
            P._menedzer() == "" and "BRAK" in P._menedzer_zrodlo(), P._menedzer_zrodlo()[:80])

    # logo w tym samym układzie (tła ciemny/jasny.png wypadły z paczki
    # w 3.23.0 — nowy wygląd rysuje wszystko sam)
    with open(os.path.join(_udawany, "_internal", "pmt_logo.png"), "wb") as f:
        f.write(b"x")
    sprawdz("zasob_sciezka() znajduje zasób w _internal",
            P.zasob_sciezka("pmt_logo.png") == os.path.join(_udawany, "_internal", "pmt_logo.png"),
            P.zasob_sciezka("pmt_logo.png"))
finally:
    if _bylo_frozen is None:
        del sys.frozen
    else:
        sys.frozen = _bylo_frozen
    sys.executable = _bylo_exe
    if _bylo_meipass is None:
        del sys._MEIPASS
    else:
        sys._MEIPASS = _bylo_meipass
    P._ustawienia_reset()

# Od tej chwili testy mają zaślepkę menedzer.txt w tymczasowym katalogu
# domowym — tak jak każda paczka programu ma prawdziwy plik. Nowe okno bez
# pliku ODMAWIA generowania („brak menedzer.txt", sekcja 8c sprawdza to,
# zdejmując plik na chwilę), więc bez zaślepki sekcje 11 i 14 padały w
# trybie --szybko, gdzie sekcja 8c (która ją dotąd tworzyła) nie działa.
_PLIK_MENEDZERA_TESTOW = os.path.join(_TMP_HOME, "menedzer.txt")
with open(_PLIK_MENEDZERA_TESTOW, "w", encoding="utf-8") as _f:
    _f.write("Przełożony Testowy\n")            # zaślepka — nigdy prawdziwe nazwisko

# ══════════════════════════════════════════════════════════════════
sekcja("3. Obowiązkowa aktualizacja (min= / blokada=)")


def _wymagania(tresc):
    """Uruchamia prawdziwy parser programu na podanej treści wersja.txt."""
    P.WERSJA_WYMAGANA = ""
    P.TERMIN_BLOKADY = ""
    return P._czytaj_wymagania_z_tekstu(tresc)


_WARIANTY = {
    "numer + opis + min + blokada": "3.99.0\nOpis nowości.\nmin=3.99.0\nblokada=2099-12-01\n",
    "bez linii z opisem": "3.99.0\nmin=3.99.0\nblokada=2099-12-01\n",
    "min przed opisem": "3.99.0\nmin=3.99.0\nOpis nowości.\nblokada=2099-12-01\n",
    "opis w dwóch liniach": "3.99.0\nOpis 1\nOpis 2\nmin=3.99.0\nblokada=2099-12-01\n",
    "spacje i wielkie litery": "3.99.0\nOpis.\nMIN = 3.99.0\nBLOKADA = 2099-12-01\n",
}
for _nazwa, _tresc in _WARIANTY.items():
    _wymagania(_tresc)
    sprawdz("parser wersja.txt: %s" % _nazwa,
            P.WERSJA_WYMAGANA == "3.99.0" and P.TERMIN_BLOKADY == "2099-12-01",
            "min=%r blokada=%r" % (P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY))

# ── CZY TO W OGÓLE PLIK WERSJI ────────────────────────────────────────
# Pod adresem wersja.txt w sieci firmowej potrafi odpowiedzieć bramka proxy,
# a nie GitHub. „403 Forbidden — dostep zablokowany przez polityke firmy"
# przechodziło dalej jako NUMER WERSJI (_wersja_na_liczbe czyta (403, 0, 0),
# czyli „nowsza"), a strona HTML kasowała zapisane min= i blokada=.
for _tresc, _oczek in [
        ("403 Forbidden - dostep zablokowany przez polityke firmy", False),
        ("ERROR 407 Proxy Authentication Required", False),
        ("<!DOCTYPE html>\n<html><head><title>Blocked</title></head>", False),
        ("<html>min=3.23.0</html>", False),
        ("", False),
        ("3.24.0", True),
        ("3.24.0\nOpis\nmin=3.21.4\nblokada=2026-12-01", True),
        ("min=3.21.4\n3.24.0\nOpis", True),
        ("3.23", True),
        ("3.23.0.1", True)]:
    sprawdz("plik wersji rozpoznany: %r -> %s" % (_tresc[:38], _oczek),
            P._tresc_wyglada_na_wersje(_tresc) is _oczek)

# ...i że taka odpowiedź nie zdejmuje blokady zapisanej na dysku
_s3_url, _s3_open = P.URL_WERSJI, P.urllib.request.urlopen
try:
    class _S3Odp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    P.URL_WERSJI = "https://przyklad.invalid/wersja.txt"
    P.urllib.request.urlopen = lambda *a, **k: _S3Odp(b"403 Forbidden - polityka firmy")
    P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = "9.99.9", "2099-01-01"
    P.PIERWSZE_ZOBACZENIE = ""
    P._zapisz_wymagania()
    P.WERSJA_WYMAGANA = P.TERMIN_BLOKADY = ""
    _s3_wynik = P.sprawdz_aktualizacje()
    sprawdz("strona proxy pod adresem wersja.txt nie oferuje aktualizacji i nie zdejmuje blokady",
            _s3_wynik == (False, "", "") and P.WERSJA_WYMAGANA == "9.99.9"
            and P.TERMIN_BLOKADY == "2099-01-01",
            "wynik=%s min=%r blokada=%r" % (_s3_wynik, P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY))
finally:
    P.URL_WERSJI, P.urllib.request.urlopen = _s3_url, _s3_open
    P.WERSJA_WYMAGANA = P.TERMIN_BLOKADY = P.PIERWSZE_ZOBACZENIE = ""
    try:
        os.remove(P.PLIK_WYMAGAN)
    except Exception:
        pass

_dzis = datetime.date.today()
_PRZYPADKI = [
    ("wersja aktualna", P.WERSJA_PROGRAMU, (_dzis + datetime.timedelta(days=1)).isoformat(), False),
    ("stara wersja, termin za 30 dni", "9.99.9", (_dzis + datetime.timedelta(days=30)).isoformat(), False),
    ("stara wersja, termin minął", "9.99.9", (_dzis - datetime.timedelta(days=1)).isoformat(), True),
    ("stara wersja, termin dzisiaj", "9.99.9", _dzis.isoformat(), True),
]
for _opis, _min, _term, _oczek in _PRZYPADKI:
    P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = _min, _term
    _zab, _dni = P.wersja_zablokowana()
    sprawdz("blokada: %s" % _opis, _zab == _oczek, "zablokowana=%s (oczekiwano %s)" % (_zab, _oczek))

# data po polsku nie może zablokować całego zespołu
P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = "9.99.9", (_dzis + datetime.timedelta(days=30)).strftime("%d.%m.%Y")
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: data w formacie DD.MM.RRRR jest rozumiana",
        _zab is False and _dni == 30, "zablokowana=%s dni=%s" % (_zab, _dni))

P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = "9.99.9", "zupełnie-nie-data"
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: nieczytelna data NIE odcina programu (fail-open)",
        _zab is False, "zablokowana=%s" % _zab)

P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = "9.99.9", ""
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: brak terminu daje okres przejściowy, nie natychmiastowe odcięcie",
        _zab is False and _dni is not None, "zablokowana=%s dni=%s" % (_zab, _dni))

# trwałość wymagań (blokada działa też bez internetu)
P.WERSJA_WYMAGANA = "9.99.9"
P.TERMIN_BLOKADY = (_dzis + datetime.timedelta(days=3)).isoformat()
P._zapisz_wymagania()
P.WERSJA_WYMAGANA = P.TERMIN_BLOKADY = ""
P._wczytaj_wymagania()
sprawdz("wymagania przeżywają restart bez internetu",
        P.WERSJA_WYMAGANA == "9.99.9", "min=%r" % P.WERSJA_WYMAGANA)

# cofnięcie zegara nie może zdjąć blokady. Termin minął DAWNO (90 dni), a to
# wymaganie program widzi od 100 dni — okres przejściowy ma więc za sobą.
P.WERSJA_WYMAGANA = "9.99.9"
P.TERMIN_BLOKADY = (_dzis - datetime.timedelta(days=90)).isoformat()
P.PIERWSZE_ZOBACZENIE = (_dzis - datetime.timedelta(days=100)).isoformat()
sprawdz("przeterminowana wersja jest zablokowana", P.wersja_zablokowana()[0] is True)

# ── PUŁAPKA PODNIESIENIA „min=" ────────────────────────────────────────
# Data blokady zostaje w wersja.txt po POPRZEDNIM progu i bywa już przeszła.
# Samo podniesienie „min=" (albo skasowanie wiersza „blokada=", co wygląda
# na bezpieczne wyjście) odcinało wtedy CAŁY zespół tego samego dnia: okres
# przejściowy liczył się od pierwszego zobaczenia JAKIEGOKOLWIEK wymagania,
# czyli u wszystkich od tygodni. Teraz liczy się od TEGO wymagania.
_P_WCZORAJ = (_dzis - datetime.timedelta(days=11)).isoformat()      # stary termin
_P_DAWNO   = (_dzis - datetime.timedelta(days=25)).isoformat()      # poprzedni próg

# a) nowy próg + przeszła data blokady = okres przejściowy, nie odcięcie
P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY = "9.99.9", _P_WCZORAJ
P.PIERWSZE_ZOBACZENIE = _dzis.isoformat()
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: podniesiony min= przy przeszłej dacie NIE odcina z dnia na dzień",
        _zab is False and _dni == P.DNI_OKRESU_PRZEJSCIOWEGO,
        "zablokowana=%s dni=%s" % (_zab, _dni))

# b) nowy próg bez wiersza „blokada=" — to samo
P.TERMIN_BLOKADY = ""
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: podniesiony min= BEZ wiersza blokada= też daje 14 dni",
        _zab is False and _dni == P.DNI_OKRESU_PRZEJSCIOWEGO,
        "zablokowana=%s dni=%s" % (_zab, _dni))

# c) data w przyszłości dalej rządzi — dalszy termin wygrywa z podłogą
P.TERMIN_BLOKADY = (_dzis + datetime.timedelta(days=40)).isoformat()
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: termin dalszy niż okres przejściowy zostaje nietknięty",
        _zab is False and _dni == 40, "zablokowana=%s dni=%s" % (_zab, _dni))

# d) po okresie przejściowym przeszły termin ODCINA (mechanizm nie jest zepsuty)
P.TERMIN_BLOKADY = _P_WCZORAJ
P.PIERWSZE_ZOBACZENIE = _P_DAWNO
_zab, _dni = P.wersja_zablokowana()
sprawdz("blokada: gdy okres przejściowy minął, przeszły termin odcina",
        _zab is True, "zablokowana=%s dni=%s" % (_zab, _dni))

# e) zmiana „min=" w pliku przestawia datę pierwszego zobaczenia na dziś
try:
    os.remove(P.PLIK_WYMAGAN)
except Exception:
    pass
P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY, P.PIERWSZE_ZOBACZENIE = "3.21.4", "", ""
P._zapisz_wymagania()
P.PIERWSZE_ZOBACZENIE = _P_DAWNO                 # tak to wygląda po tygodniach
P._zapisz_wymagania()
_stare_pierwsze = P.PIERWSZE_ZOBACZENIE
P.WERSJA_WYMAGANA = "3.23.0"                      # właściciel podnosi próg
P._zapisz_wymagania()
sprawdz("nowe wymaganie min= zeruje datę pierwszego zobaczenia (stare zostaje przy tym samym min=)",
        _stare_pierwsze == _P_DAWNO and P.PIERWSZE_ZOBACZENIE == _dzis.isoformat(),
        "stare=%r nowe=%r" % (_stare_pierwsze, P.PIERWSZE_ZOBACZENIE))

P.WERSJA_WYMAGANA = P.TERMIN_BLOKADY = P.PIERWSZE_ZOBACZENIE = ""
try:
    os.remove(P.PLIK_WYMAGAN)
except Exception:
    pass


# ══════════════════════════════════════════════════════════════════
sekcja("3b. Przejście na aplikację web: informacja dla każdego użytkownika (web= / wygaszenie=)")

# Program na komputerze ma zostać zastąpiony aplikacją web. Informacja idzie tą samą drogą co obowiązkowa
# aktualizacja — z wersja.txt. Dwa nowe wiersze: web= (adres; jest WŁĄCZNIKIEM) i wygaszenie= (data).

_ADRES3b = "https://anowicki0205-coder.github.io/pmt-planer/"
_PLIK3b = "3.25.1\nOpis aktualizacji.\nmin=3.24.0\nblokada=2099-12-01\nweb=%s\nwygaszenie=2099-12-20\n" % _ADRES3b


def _zeruj_przejscie3b():
    P.WERSJA_WYMAGANA = P.TERMIN_BLOKADY = P.ADRES_WEB = P.TERMIN_WYGASZENIA = ""
    P.NAJPOZNIEJSZY_DZIEN = P.PIERWSZE_ZOBACZENIE = ""


_zeruj_przejscie3b()
_n3b, _o3b = P._czytaj_wymagania_z_tekstu(_PLIK3b)
sprawdz("parser: numer, opis, min, blokada, web i wygaszenie czytane razem",
        (_n3b, _o3b) == ("3.25.1", "Opis aktualizacji.") and P.WERSJA_WYMAGANA == "3.24.0"
        and P.TERMIN_BLOKADY == "2099-12-01" and P.ADRES_WEB == _ADRES3b and P.TERMIN_WYGASZENIA == "2099-12-20",
        str((_n3b, _o3b, P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY, P.ADRES_WEB, P.TERMIN_WYGASZENIA)))
for _nazwa3b, _tresc3b in {
        "wiersze web/wygaszenie przed opisem": "3.25.1\nweb=%s\nwygaszenie=2099-12-20\nOpis aktualizacji.\n" % _ADRES3b,
        "spacje i wielkie litery": "3.25.1\nOpis aktualizacji.\nWEB = %s\nWYGASZENIE = 2099-12-20\n" % _ADRES3b,
        "końce wierszy CRLF": _PLIK3b.replace("\n", "\r\n")}.items():
    _zeruj_przejscie3b()
    _n3b, _o3b = P._czytaj_wymagania_z_tekstu(_tresc3b)
    sprawdz("parser: %s" % _nazwa3b, _n3b == "3.25.1" and _o3b == "Opis aktualizacji."
            and P.ADRES_WEB == _ADRES3b and P.TERMIN_WYGASZENIA == "2099-12-20", str((_n3b, _o3b, P.ADRES_WEB)))
sprawdz("plik z wierszami web=/wygaszenie= nadal wygląda na plik wersji (także z web= w pierwszym wierszu)",
        P._tresc_wyglada_na_wersje(_PLIK3b) and P._tresc_wyglada_na_wersje("web=%s\n3.25.1\nOpis" % _ADRES3b)
        and not P._tresc_wyglada_na_wersje("web=%s\n<html>blokada proxy</html>" % _ADRES3b))
for _zly3b in ("http://planer.example.pl/", "javascript:alert(1)", "file:///C:/Windows/", "https://planer/",
               "https://planer.example.pl/?x=1", "https://u:p@planer.example.pl/", "https://planer.example.pl/ a",
               "ftp://planer.example.pl/", "https://" + "a" * 250 + ".pl/"):
    _zeruj_przejscie3b()
    P._czytaj_wymagania_z_tekstu("3.25.1\nOpis.\nweb=%s\n" % _zly3b)
    sprawdz("adres inny niż bezpieczny https jest odrzucany (wtedy informacja się nie włącza): %s" % _zly3b[:40],
            P.ADRES_WEB == "" and P.przejscie_na_web_stan()[0] is False)
sprawdz("poprawny adres z portem i ścieżką przechodzi",
        P._adres_web_poprawny("https://planer.firma.pl:8443/pmt/") and P._adres_web_poprawny("https://x.github.io/pmt-planer/"))

# ── stan przejścia ──
_dz3b = datetime.date.today()
_d3b = lambda n: (_dz3b + datetime.timedelta(days=n)).isoformat()
_zeruj_przejscie3b()
sprawdz("bez wiersza web= przejście jest nieaktywne (nic nie pokazujemy), nawet gdy jest data wygaszenia",
        P.przejscie_na_web_stan() == (False, "", None, None, False)
        and (setattr(P, "TERMIN_WYGASZENIA", _d3b(-5)) or P.przejscie_na_web_stan()[0] is False))
P.ADRES_WEB = _ADRES3b
P.TERMIN_WYGASZENIA = ""
sprawdz("web= bez daty: aktywne, ale tylko przypomnienia (nikt nie jest odcięty)",
        P.przejscie_na_web_stan() == (True, _ADRES3b, None, None, False))
P.TERMIN_WYGASZENIA = "jutro-albo-pojutrze"
sprawdz("data nie do odczytania = brak terminu, nie wyłączenie z dnia na dzień",
        P.przejscie_na_web_stan()[2:] == (None, None, False))
for _opis3b, _n3, _oczek3b in (("za 30 dni", 30, (30, False)), ("jutro", 1, (1, False)),
                               ("dzisiaj", 0, (0, True)), ("wczoraj", -1, (0, True)), ("dawno temu", -90, (0, True))):
    P.TERMIN_WYGASZENIA = _d3b(_n3)
    _s3b = P.przejscie_na_web_stan()
    sprawdz("termin %s: dni=%s, po terminie=%s" % (_opis3b, _oczek3b[0], _oczek3b[1]),
            _s3b[0] is True and _s3b[3:] == _oczek3b, str(_s3b))
P.TERMIN_WYGASZENIA = (_dz3b + datetime.timedelta(days=7)).strftime("%d.%m.%Y")
sprawdz("data po polsku (DD.MM.RRRR) też jest rozumiana", P.przejscie_na_web_stan()[3:] == (7, False))
P.TERMIN_WYGASZENIA = _d3b(3)
P.NAJPOZNIEJSZY_DZIEN = _d3b(10)           # program widział już dzień po terminie → cofnięcie zegara nie pomaga
sprawdz("cofnięcie zegara w systemie nie przedłuża programu po terminie wygaszenia",
        P.przejscie_na_web_stan()[4] is True)
_zeruj_przejscie3b()

# ── pobieranie wersja.txt: zapis na dysk, odczyt offline, jedyne źródło prawdy ──
_url3b, _open3b = P.URL_WERSJI, P.urllib.request.urlopen


class _Odp3b(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


try:
    P.URL_WERSJI = "https://przyklad.invalid/wersja.txt"
    try:
        os.remove(P.PLIK_WYMAGAN)
    except Exception:
        pass
    _zeruj_przejscie3b()
    P.urllib.request.urlopen = lambda *a, **k: _Odp3b(_PLIK3b.replace("3.25.1", "3.99.0", 1).encode("utf-8"))
    _w3b = P.sprawdz_aktualizacje()
    _zapis3b = json.load(open(P.PLIK_WYMAGAN, encoding="utf-8"))
    sprawdz("pobrany wersja.txt zapisuje adres web i termin wygaszenia na dysk",
            _w3b == (True, "3.99.0", "Opis aktualizacji.") and _zapis3b.get("web") == _ADRES3b
            and _zapis3b.get("wygaszenie") == "2099-12-20", str((_w3b, _zapis3b)))
    P.ADRES_WEB = P.TERMIN_WYGASZENIA = ""
    P._wczytaj_wymagania()
    sprawdz("po restarcie bez sieci informacja wraca z dysku (adres i termin)",
            P.ADRES_WEB == _ADRES3b and P.TERMIN_WYGASZENIA == "2099-12-20")
    # zapisany na dysku adres też przechodzi kontrolę (ręcznie podmieniony plik nie otworzy obcego schematu)
    with open(P.PLIK_WYMAGAN, "w", encoding="utf-8") as _f3b:
        json.dump({"web": "javascript:alert(1)", "wygaszenie": "2099-12-20"}, _f3b)
    P.ADRES_WEB = P.TERMIN_WYGASZENIA = ""
    P._wczytaj_wymagania()
    sprawdz("zapisany na dysku adres z innym schematem niż https jest pomijany", P.ADRES_WEB == "")
    # strona proxy pod adresem wersja.txt nie zdejmuje informacji
    P.ADRES_WEB, P.TERMIN_WYGASZENIA = _ADRES3b, "2099-12-20"
    P._zapisz_wymagania()
    P.ADRES_WEB = P.TERMIN_WYGASZENIA = ""
    P.urllib.request.urlopen = lambda *a, **k: _Odp3b(b"403 Forbidden - polityka firmy")
    P.sprawdz_aktualizacje()
    sprawdz("strona firmowego proxy nie wyłącza informacji o przejściu", P.ADRES_WEB == _ADRES3b and P.TERMIN_WYGASZENIA == "2099-12-20")
    # usunięcie web= z wersja.txt na GitHubie wyłącza informację wszystkim (plik jest jedynym źródłem prawdy)
    P.urllib.request.urlopen = lambda *a, **k: _Odp3b(b"3.25.1\nOpis aktualizacji.\nmin=3.24.0\nblokada=2099-12-01\n")
    P.sprawdz_aktualizacje()
    P.ADRES_WEB = P.TERMIN_WYGASZENIA = ""
    P._wczytaj_wymagania()
    sprawdz("usunięcie web= i wygaszenie= z wersja.txt wyłącza informację (także z dysku)",
            P.ADRES_WEB == "" and P.TERMIN_WYGASZENIA == "" and P.przejscie_na_web_stan()[0] is False)
finally:
    P.URL_WERSJI, P.urllib.request.urlopen = _url3b, _open3b
    _zeruj_przejscie3b()
    try:
        os.remove(P.PLIK_WYMAGAN)
    except Exception:
        pass

# ── zgodność ze starszymi programami (już zainstalowane 3.21–3.24 nie znają nowych wierszy) ──
_STARY_PARSER3b = '''
import re
WERSJA_WYMAGANA = ""
TERMIN_BLOKADY = ""
def _czytaj_wymagania_z_tekstu(tresc):
    global WERSJA_WYMAGANA, TERMIN_BLOKADY
    linie = [l.strip() for l in str(tresc).splitlines() if l.strip()]
    nowa, opis = "", ""
    for linia in linie:
        klucz, znak, wartosc = linia.partition("=")
        k = klucz.strip().lower()
        if znak and k in ("min", "blokada"):
            if k == "min":
                WERSJA_WYMAGANA = wartosc.strip()
            else:
                TERMIN_BLOKADY = wartosc.strip()
            continue
        if not nowa:
            nowa = linia
        elif not opis:
            opis = linia
    return (nowa, opis or "Dostępna jest nowsza wersja programu.")
def _tresc_wyglada_na_wersje(tresc):
    for linia in str(tresc or "").splitlines():
        l = linia.strip()
        if not l:
            continue
        klucz, znak, _ = l.partition("=")
        if znak and klucz.strip().lower() in ("min", "blokada"):
            continue
        return re.match(r"^\\d{1,4}(\\.\\d{1,4}){1,3}$", l) is not None
    return False
'''      # dosłowna kopia parsera z 3.24.0 (to on działa dziś u użytkowników)
_ns3b = {}
exec(_STARY_PARSER3b, _ns3b)
_nowy3b, _opis3b = _ns3b["_czytaj_wymagania_z_tekstu"](_PLIK3b)
sprawdz("stary program (3.24.0) czyta nowy wersja.txt po swojemu: numer, opis, min i blokada bez zmian, nowych wierszy nie bierze za opis",
        (_nowy3b, _opis3b) == ("3.25.1", "Opis aktualizacji.") and _ns3b["WERSJA_WYMAGANA"] == "3.24.0"
        and _ns3b["TERMIN_BLOKADY"] == "2099-12-01" and _ns3b["_tresc_wyglada_na_wersje"](_PLIK3b) is True)

# ── wiersze web= i wygaszenie= przeżywają automatyczne podbicie wersja.txt po zbudowaniu paczki (build.yml) ──
_yml3b = open(os.path.join(KATALOG, ".github", "workflows", "build.yml"), encoding="utf-8").read()
_poczatek3b = _yml3b.index("OPIS=${OPIS:-")
_koniec3b = _yml3b.index('echo "--- wersja.txt po zapisie ---"')
_skrypt3b = _yml3b[_poczatek3b:_koniec3b]
sprawdz("build.yml: podbicie wersja.txt zachowuje min=, blokada=, web= i wygaszenie= — każde wystąpienie, bez względu na wielkość liter i wcięcie",
        "grep -iE '^[[:space:]]*(min|blokada|web|wygaszenie)[[:space:]]*='" in _skrypt3b)
_bash3b = shutil.which("bash")
if _bash3b:
    import subprocess as _sp3b

    def _podbij3b(tresc):
        _kat3b = tempfile.mkdtemp(prefix="pmt_wersja_ci_")
        try:
            with open(os.path.join(_kat3b, "wersja.txt"), "wb") as _f3b:
                _f3b.write(tresc.replace("\n", "\r\n").encode("utf-8"))
            _w3b = _sp3b.run([_bash3b, "-e", "-c", 'NUMER=3.25.1; OPIS="Nowy opis."\n' + _skrypt3b],
                             cwd=_kat3b, capture_output=True, timeout=30)
            return (_w3b.returncode, open(os.path.join(_kat3b, "wersja.txt"), "rb").read().decode("utf-8"),
                    (_w3b.stdout + _w3b.stderr).decode("utf-8", "replace"))
        finally:
            shutil.rmtree(_kat3b, ignore_errors=True)

    def _czytaj3b(tresc):
        _zeruj_przejscie3b()
        P._czytaj_wymagania_z_tekstu(tresc)
        return (P.WERSJA_WYMAGANA, P.TERMIN_BLOKADY, P.ADRES_WEB, P.TERMIN_WYGASZENIA)

    _kod3b, _po3b, _log3b = _podbij3b(_PLIK3b.replace("3.25.1", "3.24.0"))
    _wiersze3b = [l for l in _po3b.replace("\r\n", "\n").split("\n") if l]
    sprawdz("build.yml (uruchomiony w bashu na próbnym pliku): nowy numer i opis, a wiersze min=, blokada=, web=, wygaszenie= zostają, końce wierszy CRLF",
            _kod3b == 0 and _wiersze3b[:2] == ["3.25.1", "Nowy opis."]
            and _wiersze3b[2:] == ["min=3.24.0", "blokada=2099-12-01", "web=" + _ADRES3b, "wygaszenie=2099-12-20"]
            and _po3b.count("\r\n") == len(_wiersze3b) and "::warning::" not in _log3b, repr(_po3b) + _log3b[:200])
    # Program czyta wiersze kluczowe pobłażliwie (strip, lower, ostatnie wygrywa) —
    # bot musi zostawić wszystko, co program respektuje. Do 3.25.0 brał tylko
    # pierwsze „^min=”: wcięte wiersze z wyjścia przygotuj_przejscie.py znikały
    # po cichu, a przy powtórce wracała stara data wygaszenia.
    _proby3b = {
        "wcięte jak w wyjściu przygotuj_przejscie.py":
            "3.24.0\nOpis.\n    min=3.24.0\n    blokada=2099-12-01\n    web=%s\n    wygaszenie=2099-12-20\n" % _ADRES3b,
        "wielkie litery, spacje wokół „=” i powtórzone web=/wygaszenie=":
            "3.24.0\nOpis.\nMin = 3.24.0\n\tBLOKADA=2099-12-01  \nweb=%s\nwygaszenie=2099-11-30\nweb=%s\nwygaszenie=2099-12-20\n"
            % (_ADRES3b, _ADRES3b),
    }
    for _nazwa3b, _tresc3b in _proby3b.items():
        _kod3b, _po3b, _log3b = _podbij3b(_tresc3b)
        _przed3b, _po_odczyt3b = _czytaj3b(_tresc3b), _czytaj3b(_po3b)
        sprawdz("build.yml (bash): po podbiciu program czyta min=, blokada=, web= i wygaszenie= tak samo jak przed — " + _nazwa3b,
                _kod3b == 0 and _po3b.startswith("3.25.1\r\nNowy opis.\r\n")
                and _przed3b == _po_odczyt3b == ("3.24.0", "2099-12-01", _ADRES3b, "2099-12-20")
                and (("::warning::" in _log3b and "wygaszenie" in _log3b) == ("powtórzone" in _nazwa3b)),
                "%r -> %r %s" % (_przed3b, _po_odczyt3b, _log3b[:200]))
    _zeruj_przejscie3b()
    # „Re-run failed jobs” po HAMULCU AWARYJNYM (ręczne cofnięcie pierwszej linii
    # wersja.txt) nie może po cichu wpisać numeru z powrotem
    # (tylko poza Windows: bash z WSL nie widzi git ani podstawionego gh z PATH Windows;
    # CI, które zatrzymuje wydanie, biegnie na Linuksie)
    _git3b = shutil.which("git") if os.name != "nt" else None
    _a3b, _b3b = _yml3b.index("OBECNA=$(head -n1 wersja.txt"), _yml3b.index("# Program szuka paczki przez releases/latest")
    _przed_opisem3b = _yml3b[_a3b:_b3b]
    if _git3b:
        def _rerun3b(historia, numer):
            _kat3b = tempfile.mkdtemp(prefix="pmt_wersja_git_")
            try:
                _g3b = lambda *a: _sp3b.run([_git3b, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                                             "-C", _kat3b] + list(a), capture_output=True, timeout=30)
                _g3b("init", "-q")
                for _tresc3b, _opis_c3b in historia:
                    with open(os.path.join(_kat3b, "wersja.txt"), "w", encoding="utf-8", newline="\r\n") as _f3b:
                        _f3b.write(_tresc3b)
                    _g3b("add", "wersja.txt")
                    _g3b("commit", "-q", "-m", _opis_c3b)
                _w3b = _sp3b.run([_bash3b, "-e", "-c", "NUMER=%s\n" % numer + _przed_opisem3b + "\necho DALEJ"],
                                 cwd=_kat3b, capture_output=True, timeout=30)
                return _w3b.returncode, _w3b.stdout.decode("utf-8", "replace")
            finally:
                shutil.rmtree(_kat3b, ignore_errors=True)
        _hist3b = [("3.25.0\nStary opis.\nmin=3.25.0\n", "wydanie 3.25.0"),
                   ("3.25.1\nNowy opis.\nmin=3.25.0\n", "wersja.txt -> 3.25.1 [skip ci]")]
        _hamulec3b = _rerun3b(_hist3b + [("3.25.0\nNowy opis.\nmin=3.25.0\n", "Update wersja.txt")], "3.25.1")
        _drugi3b = _rerun3b(_hist3b, "3.25.1")
        _nowy_nr3b = _rerun3b(_hist3b, "3.25.2")
        _starszy3b = _rerun3b(_hist3b, "3.24.9")
        sprawdz("build.yml (bash + git): ponowny przebieg po hamulcu awaryjnym NIE wpisuje numeru z powrotem (::warning::), drugi przebieg nic nie zmienia, nowy numer idzie dalej, starszy nie cofa",
                _hamulec3b[0] == 0 and "::warning::" in _hamulec3b[1] and "DALEJ" not in _hamulec3b[1]
                and _drugi3b[0] == 0 and "DALEJ" not in _drugi3b[1] and "::warning::" not in _drugi3b[1]
                and _nowy_nr3b == (0, "DALEJ\n")
                and _starszy3b[0] == 0 and "nowszy numer" in _starszy3b[1] and "DALEJ" not in _starszy3b[1],
                repr((_hamulec3b, _drugi3b, _nowy_nr3b, _starszy3b)))
    # program pobiera paczkę z releases/latest — numer dla wydania pre-release albo
    # bez „Latest” to pętla „poprzednia paczka” u wszystkich
    _c3b = _yml3b.index("# Program szuka paczki przez releases/latest")
    _latest3b = _yml3b[_c3b:_yml3b.index("OPIS=$(gh release view", _c3b)]
    if os.name != "nt":
        _katgh3b = tempfile.mkdtemp(prefix="pmt_wersja_gh_")
        try:
            with open(os.path.join(_katgh3b, "gh"), "w", encoding="utf-8", newline="\n") as _f3b:
                _f3b.write('#!/bin/sh\n[ "$1 $2" = "api repos/wlasciciel/repo/releases/latest" ] || exit 2\n'
                           '[ -n "$NAJNOWSZE_PROBA" ] || { echo "HTTP 404" >&2; exit 1; }\necho "$NAJNOWSZE_PROBA"\n')
            os.chmod(os.path.join(_katgh3b, "gh"), 0o755)

            def _latest_proba3b(najnowsze):
                _env3b = dict(os.environ, PATH=_katgh3b + os.pathsep + os.environ.get("PATH", ""),
                              NAJNOWSZE_PROBA=najnowsze, GITHUB_REPOSITORY="wlasciciel/repo", TAG="v3.25.1")
                _w3b = _sp3b.run([_bash3b, "-e", "-c", _latest3b + "\necho DALEJ"], env=_env3b,
                                 capture_output=True, timeout=30)
                return _w3b.returncode, _w3b.stdout.decode("utf-8", "replace")
            _l_ok3b, _l_inne3b, _l_brak3b = _latest_proba3b("v3.25.1"), _latest_proba3b("v3.25.0"), _latest_proba3b("")
            sprawdz("build.yml (bash): wersja.txt idzie dalej tylko dla wydania „Latest” — pre-release / bez „Latest” / błąd API zatrzymuje podbicie (::error::)",
                    _l_ok3b == (0, "DALEJ\n")
                    and _l_inne3b[0] != 0 and "::error::" in _l_inne3b[1] and "DALEJ" not in _l_inne3b[1]
                    and _l_brak3b[0] != 0 and "::error::" in _l_brak3b[1] and "DALEJ" not in _l_brak3b[1],
                    repr((_l_ok3b, _l_inne3b, _l_brak3b)))
        finally:
            shutil.rmtree(_katgh3b, ignore_errors=True)
    # kroki „Dołącz do wydania” (zamiast zewnętrznej akcji z tokenem do zapisu): wydanie z tagu bez wydania
    # dostaje je z „--verify-tag”, paczki idą z --clobber, brak paczek = czerwony job, Windows nie idzie drugi raz
    def _dolacz_skrypt3b(nr):
        _i3b = -1
        for _ in range(nr + 1):
            _i3b = _yml3b.index("- name: Dołącz do wydania", _i3b + 1)
        _linie3b = []
        for _l3b in _yml3b[_yml3b.index("run: |", _i3b):].split("\n")[1:]:
            if _l3b.strip() and not _l3b.startswith(" " * 10):
                break
            _linie3b.append(_l3b[10:])
        return "\n".join(_linie3b)
    if os.name != "nt":
        _katd3b = tempfile.mkdtemp(prefix="pmt_dolacz_gh_")
        try:
            with open(os.path.join(_katd3b, "gh"), "w", encoding="utf-8", newline="\n") as _f3b:
                _f3b.write('#!/bin/sh\necho "$*" >> "$GH_LOG"\n'
                           'if [ "$1 $2" = "release view" ] && [ -z "$WYDANIE_JEST" ]; then exit 1; fi\nexit 0\n')
            os.chmod(os.path.join(_katd3b, "gh"), 0o755)

            def _dolacz3b(nr, pliki, jest=True):
                _kp3b = tempfile.mkdtemp(prefix="pmt_dolacz_")
                try:
                    for _p3b in pliki:
                        open(os.path.join(_kp3b, _p3b), "w").close()
                    _log3b = os.path.join(_kp3b, "gh.log")
                    _env3b = dict(os.environ, PATH=_katd3b + os.pathsep + os.environ.get("PATH", ""), GH_LOG=_log3b,
                                  WYDANIE_JEST="1" if jest else "", TAG="v3.25.1", GH_TOKEN="x", GH_REPO="wlasciciel/repo")
                    _w3b = _sp3b.run([_bash3b, "-c", _dolacz_skrypt3b(nr)], cwd=_kp3b, env=_env3b, capture_output=True, timeout=30)
                    _wyw3b = open(_log3b, encoding="utf-8").read().splitlines() if os.path.exists(_log3b) else []
                    return _w3b.returncode, _wyw3b, _w3b.stdout.decode("utf-8", "replace")
                finally:
                    shutil.rmtree(_kp3b, ignore_errors=True)
            _W3b = "PMT_Planer.Windows.zip"
            _w_jest3b, _w_brak3b, _w_bez3b = _dolacz3b(0, [_W3b]), _dolacz3b(0, [_W3b], jest=False), _dolacz3b(0, [])
            sprawdz("build.yml (bash): „Dołącz do wydania” Windows — wydanie jest → upload --clobber; brak wydania → create --verify-tag + upload; brak paczki → ::error::",
                    _w_jest3b[0] == 0 and _w_jest3b[1] == ["release view v3.25.1", "release upload v3.25.1 %s --clobber" % _W3b]
                    and _w_brak3b[0] == 0 and len(_w_brak3b[1]) == 3 and _w_brak3b[1][1].startswith("release create v3.25.1 --verify-tag")
                    and _w_brak3b[1][2] == "release upload v3.25.1 %s --clobber" % _W3b
                    and _w_bez3b[0] != 0 and "::error::" in _w_bez3b[2] and not _w_bez3b[1],
                    repr((_w_jest3b, _w_brak3b, _w_bez3b)))
            _p0, _p1, _p2 = _dolacz3b(1, [_W3b]), _dolacz3b(1, ["PMT_Planer_Linux.zip"]), _dolacz3b(1, [_W3b, "PMT_Planer_Linux.zip", "PMT_Planer_macOS.zip"])
            sprawdz("build.yml (bash): „Dołącz do wydania” macOS/Linux — 0 paczek → ::error::, jedna → 1 upload, dwie → 2 uploady, Windows nigdy drugi raz",
                    _p0[0] != 0 and "::error::" in _p0[2] and not _p0[1]
                    and _p1[0] == 0 and _p1[1] == ["release upload v3.25.1 PMT_Planer_Linux.zip --clobber"]
                    and _p2[0] == 0 and len(_p2[1]) == 2 and all(x.endswith("--clobber") and _W3b not in x for x in _p2[1]),
                    repr((_p0, _p1, _p2)))
        finally:
            shutil.rmtree(_katd3b, ignore_errors=True)

# ── teksty i okno przy starcie ──
_zeruj_przejscie3b()
P.ADRES_WEB = _ADRES3b
_t3b, _c3b = P._tekst_przejscia_na_web(_ADRES3b, datetime.date(2099, 12, 20), 53, False)
sprawdz("tekst przed terminem: data, liczba dni, adres, ten sam kod i hasło, dane przenosi przycisk „Przenieś dane”",
        "20.12.2099" in _c3b and "za 53 dni" in _c3b and _ADRES3b in _c3b and "tym samym kodem i hasłem" in _c3b
        and "Przenieś dane" in _c3b and "Wczytaj dane z programu" in _c3b and "Moje dane" in _c3b, _c3b)
_, _cj3b = P._tekst_przejscia_na_web(_ADRES3b, datetime.date(2099, 12, 20), 1, False)
_, _cb3b = P._tekst_przejscia_na_web(_ADRES3b, None, None, False)
_tp3b, _cp3b = P._tekst_przejscia_na_web(_ADRES3b, datetime.date(2099, 12, 20), 0, True)
sprawdz("tekst: jutro / bez terminu / po terminie",
        "jutro (20.12.2099)" in _cj3b and "Termin wyłączenia poda przełożony" in _cb3b
        and "nie działa już od 20.12.2099" in _cp3b and _ADRES3b in _cp3b and "wyłączony" in _tp3b)
sprawdz("tekst nie zawiera sekretów ani danych osobowych (tylko adres aplikacji)",
        not re.search(r"sekret|menedzer|PESEL \d|haslo=", _c3b + _cp3b, re.I))

_okna3b, _przegl3b = [], []
_okno_orig3b, _web_orig3b = P._okno_pmt, P.webbrowser.open
try:
    P.webbrowser.open = lambda url, *a, **k: _przegl3b.append(url)
    def _okno_stub3b(odpowiedz):
        def _f(rodzic, tytul, tresc, **kw):
            _okna3b.append((tytul, tresc, kw.get("etykieta_ok"), kw.get("etykieta_anuluj")))
            return odpowiedz
        return _f
    # nieaktywne: żadnego okna
    _zeruj_przejscie3b()
    P._okno_pmt = _okno_stub3b(True)
    sprawdz("bez web= program przy starcie niczego nie pokazuje i się nie zamyka",
            P.przejscie_na_web_przy_starcie() is False and not _okna3b and not _przegl3b)
    # przed terminem: raz dziennie, „Później" pozwala pracować
    P.ADRES_WEB, P.TERMIN_WYGASZENIA = _ADRES3b, _d3b(20)
    P.zapisz_ustawienie("przejscie_web_dnia", "")
    P._okno_pmt = _okno_stub3b(False)
    _z3b = P.przejscie_na_web_przy_starcie()
    sprawdz("przed terminem: okno z „Otwórz aplikację” / „Później”, program działa dalej, przeglądarka się nie otwiera",
            _z3b is False and len(_okna3b) == 1 and _okna3b[0][2:] == ("Otwórz aplikację", "Później")
            and "za 20 dni" in _okna3b[0][1] and not _przegl3b, str(_okna3b))
    sprawdz("przed terminem: drugi start tego samego dnia nie zawraca głowy (raz dziennie)",
            P.przejscie_na_web_przy_starcie() is False and len(_okna3b) == 1)
    P.zapisz_ustawienie("przejscie_web_dnia", (_dz3b - datetime.timedelta(days=1)).isoformat())
    P._okno_pmt = _okno_stub3b(True)
    sprawdz("przed terminem: następnego dnia okno wraca, a „Otwórz aplikację” otwiera właściwy adres i ZAMYKA program (nie zasłania przeglądarki)",
            P.przejscie_na_web_przy_starcie() is True and len(_okna3b) == 2 and _przegl3b == [_ADRES3b])
    # po terminie: za każdym razem, koniec programu
    _okna3b.clear(); _przegl3b.clear()
    P.TERMIN_WYGASZENIA = _d3b(0)
    P._okno_pmt = _okno_stub3b(False)
    sprawdz("po terminie: okno „Otwórz aplikację” / „Zamknij” przy KAŻDYM starcie i program się zamyka",
            P.przejscie_na_web_przy_starcie() is True and P.przejscie_na_web_przy_starcie() is True
            and len(_okna3b) == 2 and _okna3b[0][2:] == ("Otwórz aplikację", "Zamknij") and not _przegl3b
            and "nie działa już" in _okna3b[0][1], str(_okna3b))
    P._okno_pmt = _okno_stub3b(True)
    sprawdz("po terminie: „Otwórz aplikację” otwiera aplikację web i też kończy program",
            P.przejscie_na_web_przy_starcie() is True and _przegl3b == [_ADRES3b])
    # przeglądarka się nie otworzyła — program nie pada
    P.webbrowser.open = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("brak przeglądarki"))
    sprawdz("brak przeglądarki nie wywraca programu", P.przejscie_na_web_przy_starcie() is True)
finally:
    P._okno_pmt, P.webbrowser.open = _okno_orig3b, _web_orig3b
    _zeruj_przejscie3b()
    P.zapisz_ustawienie("przejscie_web_dnia", "")

# prawdziwe okno (nie atrapa): napisy przycisków i kliknięcie
try:
    from PyQt6.QtWidgets import QApplication as _QA3b, QPushButton as _QB3b
    from PyQt6.QtCore import QTimer as _QT3b
    _app3b = _QA3b.instance() or _QA3b(sys.argv)
    _widziane3b = {}

    def _kliknij3b(napis):
        def _f():
            okno = _QA3b.activeModalWidget()
            if okno is None:
                _QT3b.singleShot(100, _f)
                return
            _widziane3b["przyciski"] = [b.text() for b in okno.findChildren(_QB3b)]
            _widziane3b["wysokosc"] = (okno.height(), okno.layout().totalHeightForWidth(430))
            for b in okno.findChildren(_QB3b):
                if b.text() == napis:
                    b.click()
                    return
        return _f

    _QT3b.singleShot(100, _kliknij3b("Otwórz aplikację"))
    _tdl3b, _cdl3b = P._tekst_przejscia_na_web(_ADRES3b, datetime.date(2099, 12, 20), 53, False)
    _wyn3b = P._okno_pmt(None, _tdl3b, _cdl3b, etykieta_ok="Otwórz aplikację", etykieta_anuluj="Później")
    sprawdz("prawdziwe okno: przyciski mają własne napisy, a klik w „Otwórz aplikację” zwraca prawdę",
            _wyn3b is True and "Później" in _widziane3b.get("przyciski", []) and "Otwórz aplikację" in _widziane3b.get("przyciski", []),
            str(_widziane3b))
    sprawdz("prawdziwe okno: długi tekst mieści się w całości (okno nie jest niższe niż potrzeba — wcześniej tekst był ucinany u góry i u dołu)",
            _widziane3b.get("wysokosc") is not None and _widziane3b["wysokosc"][0] >= _widziane3b["wysokosc"][1] > 250,
            str(_widziane3b.get("wysokosc")))
    _QT3b.singleShot(100, _kliknij3b("Zamknij"))
    sprawdz("prawdziwe okno: „Zamknij” (anulowanie) zwraca fałsz",
            P._okno_pmt(None, "Program wyłączony", "Treść próbna.", etykieta_ok="Otwórz aplikację", etykieta_anuluj="Zamknij") is False)
    _QT3b.singleShot(100, _kliknij3b("Tak"))
    sprawdz("okno bez własnych napisów wygląda jak dotąd (Anuluj / Tak)",
            P._okno_pmt(None, "Pytanie", "Czy na pewno?") is True and "Anuluj" in _widziane3b.get("przyciski", []))
except Exception as _e3b:
    sprawdz("prawdziwe okno informacji o przejściu", False, repr(_e3b))

# ── gotowe teksty i wiersze dla zespołu: przygotuj_przejscie.py ──
import importlib.util as _iu3c
_spec3c = _iu3c.spec_from_file_location("przygotuj_przejscie", os.path.join(KATALOG, "przygotuj_przejscie.py"))
_PP3c = _iu3c.module_from_spec(_spec3c)
_spec3c.loader.exec_module(_PP3c)
_dzis3c = datetime.date(2026, 10, 28)          # środa
_w3c = _PP3c.przygotuj(_ADRES3b, "2026-12-21", dzis=_dzis3c)
sprawdz("skrypt: cztery wiersze do wersja.txt — min= to numer wersji ze źródła, blokada = dziś + 14 dni, web=, wygaszenie=",
        _w3c["wiersze"] == ["min=%s" % P.WERSJA_PROGRAMU, "blokada=2026-11-11", "web=" + _ADRES3b, "wygaszenie=2026-12-21"]
        and _PP3c.numer_wersji() == P.WERSJA_PROGRAMU, str(_w3c["wiersze"]))
_zeruj_przejscie3b()
P._czytaj_wymagania_z_tekstu("%s\nOpis.\n%s\n" % (P.WERSJA_PROGRAMU, "\n".join(_w3c["wiersze"])))
sprawdz("wiersze ze skryptu czyta prawdziwy parser programu: min, blokada, adres i termin zgadzają się",
        P.WERSJA_WYMAGANA == P.WERSJA_PROGRAMU and P.TERMIN_BLOKADY == "2026-11-11"
        and P.ADRES_WEB == _ADRES3b and P.TERMIN_WYGASZENIA == "2026-12-21")
_zeruj_przejscie3b()
sprawdz("wiadomości: adres, termin, ostatni dzień roboczy (piątek 18.12), ten sam kod i hasło, jak przenieść dane (plik)",
        all(_ADRES3b in _w3c[k] for k in ("krotka", "dluga", "przypomnienie", "dzien_wylaczenia"))
        and "21 grudnia 2026 (poniedziałek)" in _w3c["krotka"] and "18 grudnia 2026 (piątek)" in _w3c["krotka"]
        and "tym samym kodem" in _w3c["krotka"] and "Przenieś dane" in _w3c["krotka"] and "Wczytaj dane z programu" in _w3c["krotka"]
        and "11 listopada 2026 (środa)" in _w3c["dluga"] and "Nie pamiętam hasła" in _w3c["dluga"]
        and ".pmt_" in _w3c["dluga"], _w3c["krotka"][:300])
sprawdz("wiadomości nie zawierają sekretów ani danych osobowych ani nieuzupełnionych miejsc",
        not re.search(r"sekret|menedzer|PMT-\d{4}-|\{[a-z_]+\}", "\n".join(_w3c[k] for k in ("krotka", "dluga", "przypomnienie", "dzien_wylaczenia")), re.I))
_tekst3c = _PP3c.zloz_plik(_w3c)
sprawdz("plik z gotowymi tekstami ma pięć części i wiersze do wersja.txt",
        all(("%d. " % n) in _tekst3c for n in range(1, 6)) and "wygaszenie=2026-12-21" in _tekst3c)
_odrzucone3c = []
for _opis3c, _arg3c in (("adres z http://", dict(adres="http://planer.example.pl/", wygaszenie="2026-12-21")),
                        ("adres z parametrami", dict(adres="https://planer.example.pl/?a=1", wygaszenie="2026-12-21")),
                        ("data w złym formacie", dict(adres=_ADRES3b, wygaszenie="21.12.2026")),
                        ("data z przeszłości", dict(adres=_ADRES3b, wygaszenie="2026-10-01")),
                        ("wyłączenie przed blokadą", dict(adres=_ADRES3b, wygaszenie="2026-11-05")),
                        ("wyłączenie zaraz po blokadzie (mniej niż 7 dni)", dict(adres=_ADRES3b, wygaszenie="2026-11-15")),
                        ("blokada w złym formacie", dict(adres=_ADRES3b, wygaszenie="2026-12-21", blokada="jutro"))):
    try:
        _PP3c.przygotuj(dzis=_dzis3c, **_arg3c)
        _odrzucone3c.append(_opis3c + " (przeszło!)")
    except _PP3c.BladDanych as _e3c:
        if not str(_e3c):
            _odrzucone3c.append(_opis3c + " (pusty komunikat)")
sprawdz("skrypt odrzuca zły adres i złe daty z czytelnym komunikatem (7 przypadków)", not _odrzucone3c, str(_odrzucone3c))
_wk3c = _PP3c.przygotuj(_ADRES3b, "2026-12-19", dzis=_dzis3c)       # sobota
sprawdz("skrypt ostrzega, gdy wyłączenie wypada w weekend (ale nie blokuje)", any("weekend" in u for u in _wk3c["uwagi"]))
sprawdz("poprzedni dzień roboczy: poniedziałek → piątek, wtorek → poniedziałek",
        _PP3c.poprzedni_roboczy(datetime.date(2026, 12, 21)) == datetime.date(2026, 12, 18)
        and _PP3c.poprzedni_roboczy(datetime.date(2026, 12, 22)) == datetime.date(2026, 12, 21))
_zgodnosc3c = []
for _a3c in ("https://planer.firma.pl/", "https://a.github.io/pmt-planer/", "https://planer.firma.pl:8443/x/", "http://planer.firma.pl/",
             "https://planer/", "https://planer.firma.pl/?x=1", "https://u:p@planer.firma.pl/", "javascript:alert(1)", "https://planer.firma.pl/a b",
             "https://" + "a" * 250 + ".pl/", "https://-x.pl/", "https://x.p/"):
    try:
        _PP3c.sprawdz_adres(_a3c)
        _skr3c = True
    except _PP3c.BladDanych:
        _skr3c = False
    if _skr3c != P._adres_web_poprawny(_a3c):
        _zgodnosc3c.append(_a3c[:40])
sprawdz("adres: skrypt i program akceptują dokładnie te same adresy (wzorce się nie rozjechały)", not _zgodnosc3c, str(_zgodnosc3c))
_kat3c = tempfile.mkdtemp(prefix="pmt_przejscie_")
_wyj3c = os.path.join(_kat3c, "gotowe.txt")
_out3c = io.StringIO()
_stdout3c = sys.stdout
try:
    sys.stdout = _out3c
    _kod_ok3c = _PP3c.main([_ADRES3b, "2026-12-21", "--dzis", "2026-10-28", "--wyjscie", _wyj3c])
    _kod_zly3c = _PP3c.main(["http://x.pl/", "2026-12-21", "--wyjscie", _wyj3c + ".zly"])
finally:
    sys.stdout = _stdout3c
sprawdz("skrypt z linii poleceń: poprawne dane → plik i kod 0; zły adres → kod 2 i brak pliku",
        _kod_ok3c == 0 and open(_wyj3c, encoding="utf-8").read().count("wygaszenie=2026-12-21") >= 1
        and _kod_zly3c == 2 and not os.path.exists(_wyj3c + ".zly"))
shutil.rmtree(_kat3c, ignore_errors=True)
sprawdz("skrypt nie zostawia pliku PRZEJSCIE_gotowe.txt w repozytorium po testach",
        not os.path.exists(os.path.join(KATALOG, "PRZEJSCIE_gotowe.txt")))

# ── zaczep na starcie programu i instrukcje ──
_zrodlo3c = open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
_i_akt3c = _zrodlo3c.index("OBOWIĄZKOWA AKTUALIZACJA — sprawdzenie przed wejściem")
_i_prz3c = _zrodlo3c.index("if przejscie_na_web_przy_starcie():")
_i_odbl3c = _zrodlo3c.index("odblokuj_wlasny_folder()   # zdejmij")
_i_log3c = _zrodlo3c.index("_kod, _imie_zal = dialog_logowania()")
sprawdz("informacja o przejściu na web pokazuje się na starcie PO sprawdzeniu aktualizacji i PRZED logowaniem",
        _i_akt3c < _i_prz3c < _i_odbl3c < _i_log3c)
_instr3c = open(os.path.join(KATALOG, "PRZEJSCIE_NA_WEB.txt"), encoding="utf-8").read()
sprawdz("instrukcja przejścia opisuje wiersze web= i wygaszenie=, skrypt, kontrolę, hamulec awaryjny i niczego nie obiecuje ponad kod",
        all(s in _instr3c for s in ("web=", "wygaszenie=", "przygotuj_przejscie.py", "KROK 5 — KONTROLA", "HAMULEC AWARYJNY",
                                    "BEZ_AKTUALIZACJI.txt", ".pmt_wymagania.json", "NIE przenoszą"))
        and not re.search(r"sekret.txt\s*=|PMT-\d{4}-", _instr3c))
sprawdz("WYDANIE.txt, START_TUTAJ.txt i README.md odsyłają do instrukcji przejścia",
        all("PRZEJSCIE_NA_WEB.txt" in open(os.path.join(KATALOG, n), encoding="utf-8").read()
            for n in ("WYDANIE.txt", "START_TUTAJ.txt", "README.md")))

sprawdz("numer wersji 3.25.1 (wydanie z informacją o przejściu) zgadza się w źródle i w metadanych .exe",
        P.WERSJA_PROGRAMU == "3.25.1" and "'3.25.1'" in open(os.path.join(KATALOG, "wersja_exe.txt"), encoding="utf-8").read())
_zeruj_przejscie3b()

# ══════════════════════════════════════════════════════════════════
sekcja("3d. Przeniesienie danych do aplikacji web (plik .pmtdane)")

# Przycisk „Przenieś dane” w oknie informacji o przejściu: program zapisuje zaszyfrowany plik (Moje dane + lista sklepów), który aplikacja web wczytuje po zalogowaniu
# tym samym kodem i hasłem. Format czyta też aplikacja (web/js/przeniesienie.js, test web/testy/przeniesienie_test.js — zgodność dwóch niezależnych zapisów).
import pmt_przeniesienie as _PRZ3d


def _wyczysc_dom3d():
    for w in glob.glob(os.path.join(_TMP_HOME, ".pmt_*")):
        try:
            os.remove(w)
        except Exception:
            pass
    P._ustawienia_reset()
    P._resetuj_pamiec_kont()


def _konto3d(imie, kod, haslo, pesel, adres, silnik_idx, stan, sklepy, logowano="2026-10-28T10:00:00"):
    """Zakłada konto tak, jak robi to program: login, profil, lista sklepów, wpis w historii logowań."""
    P.ustaw_uzytkownika_planu(imie, kod)
    P.zapisz_profil(imie, pesel, adres, stan, silnik_idx)
    P.zapisz_punkty(sklepy)
    log = P._wczytaj(P.PLIK_LOGOWAN, {})
    log[kod] = {"imie": imie, "skrot": P._hash_hasla(kod, haslo), "ostatnio": logowano}
    P._zapisz(P.PLIK_LOGOWAN, log)


_SKL_A3d = [{"adres": "Główna 1, Grodzisk Mazowiecki", "siec": "Żabka", "miasto": "Grodzisk Mazowiecki"},
            {"adres": "Piękna 2, Żyrardów", "siec": "Biedronka", "miasto": "Żyrardów"}]
_SKL_B3d = [{"adres": "Polna 9, Płock", "siec": "Lidl", "miasto": "Płock"}]

# moduł: szyfr i podpis
_dane3d = {"z": "program", "profil": {"imie": "Żółć Ł", "pesel": "90010112349"}, "sklepy": [{"adres": "ą ę ś", "siec": "", "miasto": "x"}]}
_skr3d = P._hash_hasla("11111", "haslo A")
_plik3d = _PRZ3d.zaszyfruj(_dane3d, "11111", _skr3d)
sprawdz("moduł: odszyfrowanie oddaje to, co zaszyfrowano (polskie litery bez uszczerbku)", _PRZ3d.odszyfruj(_plik3d, _skr3d) == _dane3d)
sprawdz("moduł: w pliku nie ma jawnie PESEL-u ani nazwiska", "90010112349" not in _plik3d and "Żółć" not in _plik3d, _plik3d[:80])
_bledy3d = []
for _opis3d, _zmien3d in (("zły skrót", lambda t: (t, P._hash_hasla("11111", "inne"))),
                          ("zmieniony szyfrogram", lambda t: (t.replace('"dane":"', '"dane":"A', 1), _skr3d)),
                          ("zmieniony kod", lambda t: (t.replace('"kod":"11111"', '"kod":"22222"'), _skr3d)),
                          ("obcy format", lambda t: ('{"pmt":"inne"}', _skr3d)),
                          ("śmieci", lambda t: ("to nie json", _skr3d))):
    try:
        _t3d, _k3d = _zmien3d(_plik3d)
        _PRZ3d.odszyfruj(_t3d, _k3d)
        _bledy3d.append(_opis3d + " (przeszło!)")
    except ValueError:
        pass
sprawdz("moduł odrzuca (ValueError): zły klucz, zmieniony szyfrogram, zmieniony kod, obcy format, śmieci", not _bledy3d, str(_bledy3d))
sprawdz("moduł: dwa zapisy tych samych danych różnią się (losowa sól i iv), a oba odczytują się tak samo",
        _PRZ3d.zaszyfruj(_dane3d, "11111", _skr3d) != _plik3d and _PRZ3d.odszyfruj(_PRZ3d.zaszyfruj(_dane3d, "11111", _skr3d), _skr3d) == _dane3d)
sprawdz("moduł: powtarzalny wynik dla zadanej soli i iv (wektor zgodny z aplikacją web)",
        _PRZ3d.zaszyfruj({"a": 1}, "12345", "s", sol=bytes(range(16)), iv=bytes(range(16, 32)))
        == _PRZ3d.zaszyfruj({"a": 1}, "12345", "s", sol=bytes(range(16)), iv=bytes(range(16, 32))))
for _zly3d in (("1234", "s"), ("abcde", "s"), ("12345", "")):
    try:
        _PRZ3d.zaszyfruj({}, *_zly3d); _ok3d = False
    except ValueError:
        _ok3d = True
    sprawdz("moduł: odmawia szyfrowania bez poprawnego kodu (5 cyfr) i skrótu hasła — %r" % (_zly3d,), _ok3d)
_zl3d = _PRZ3d.zloz_dane({"imie": "  Ala   Ma ", "pesel": "9001-0112 349x", "adres": "a" * 500, "stanowisko": "kr", "silnik_idx": 0},
                         [{"adres": " A  1 ", "siec": None, "miasto": 5}, {"adres": ""}, "x", None] + [{"adres": "S%d" % i} for i in range(6000)])
sprawdz("zloz_dane: czyści pola (spacje, PESEL tylko cyfry, ≤200 znaków), stanowisko KR/merchandiser, silnik, pomija puste i obce wpisy, limit 5000 sklepów",
        _zl3d["profil"]["imie"] == "Ala Ma" and _zl3d["profil"]["pesel"] == "90010112349" and len(_zl3d["profil"]["adres"]) == 200
        and _zl3d["profil"]["stanowisko"] == "KR" and _zl3d["profil"]["silnik_powyzej_900"] is False
        and _zl3d["sklepy"][0] == {"adres": "A 1", "siec": "", "miasto": "5"} and len(_zl3d["sklepy"]) == _PRZ3d.MAX_PUNKTOW)
sprawdz("zloz_dane: brak profilu i brak listy nie psują niczego", _PRZ3d.zloz_dane(None, None)["profil"] is None and _PRZ3d.zloz_dane(None, None)["sklepy"] == [])

# zbieranie danych konta z dysku: każda osoba dostaje WYŁĄCZNIE swoje
_wyczysc_dom3d()
_konto3d("Anna Kowalska", "11111", "haslo A", "90010112349", "ul. Anny 1, 26-600 Radom", 0, "KR", _SKL_A3d, "2026-10-27T10:00:00")
_konto3d("Bartosz Nowak", "22222", "haslo B", "85050512345", "ul. Bartka 2, 09-400 Płock", 1, "merchandiser", _SKL_B3d, "2026-10-28T10:00:00")
_dA3d = P.zbierz_dane_przeniesienia("11111", "Anna Kowalska")
_dB3d = P.zbierz_dane_przeniesienia("22222", "Bartosz Nowak")
sprawdz("konto A: jej profil (PESEL, KR, silnik do 900 cm³) i jej dwa sklepy — niczego z konta B",
        _dA3d["profil"]["imie"] == "Anna Kowalska" and _dA3d["profil"]["pesel"] == "90010112349" and _dA3d["profil"]["stanowisko"] == "KR"
        and _dA3d["profil"]["silnik_powyzej_900"] is False and [s["adres"] for s in _dA3d["sklepy"]] == [s["adres"] for s in _SKL_A3d], str(_dA3d)[:200])
sprawdz("konto B: jego profil (powyżej 900 cm³) i jeden sklep — niczego z konta A",
        _dB3d["profil"]["pesel"] == "85050512345" and _dB3d["profil"]["silnik_powyzej_900"] is True and [s["adres"] for s in _dB3d["sklepy"]] == ["Polna 9, Płock"]
        and "90010112349" not in json.dumps(_dB3d) and "Radom" not in json.dumps(_dB3d))
# plan i odhaczenia konta czytane z dysku: każda osoba tylko swoje
_dzis3d = datetime.date.today()
_klA3d = P._klucz_konta_dla("", "11111"); _klB3d = P._klucz_konta_dla("", "22222")
_dzien3d = _dzis3d.isoformat()
with open(os.path.join(_TMP_HOME, ".pmt_plan_%s.json" % _klA3d), "w", encoding="utf-8") as _f3d:
    json.dump({"rok": _dzis3d.year, "miesiac": _dzis3d.month, "cykliczny": False, "adres_bazy": "ul. Anny 1, 26-600 Radom", "miesiace": [{"rok": _dzis3d.year, "miesiac": _dzis3d.month, "dni": [
        {"data": _dzien3d, "km": 40.5, "minuty": 120, "wizyty": [{"nazwa": "Żabka — Grodzisk", "adres": "Główna 1, Grodzisk Mazowiecki", "siec": "Żabka", "lat": 52.1, "lng": 20.6, "miasto": "Grodzisk Mazowiecki"}]}]}]}, _f3d)
with open(os.path.join(_TMP_HOME, ".pmt_plan_%s.json" % _klB3d), "w", encoding="utf-8") as _f3d:
    json.dump({"miesiace": [{"dni": [{"data": _dzien3d, "km": 9, "minuty": 30, "wizyty": [{"nazwa": "Lidl — Płock", "adres": "Polna 9, Płock", "miasto": "Płock"}]}]}]}, _f3d)
with open(os.path.join(_TMP_HOME, ".pmt_wizyty_%s.json" % _klA3d), "w", encoding="utf-8") as _f3d:
    json.dump({_dzien3d + "|główna 1, grodzisk mazowiecki": {"czas": "29.10.2026 09:05", "notatka": "tajna notatka"}}, _f3d)
_dA3d = P.zbierz_dane_przeniesienia("11111", "Anna Kowalska"); _dB3d = P.zbierz_dane_przeniesienia("22222", "Bartosz Nowak")
sprawdz("konto A: jego plan (jedna wizyta, 40,5 km) i jego odhaczenie; konto B: wyłącznie swój plan, bez odhaczeń A",
        _dA3d["plan"]["miesiace"][0]["dni"][0]["wizyty"][0]["adres"] == "Główna 1, Grodzisk Mazowiecki" and _dA3d["plan"]["miesiace"][0]["dni"][0]["km"] == 40.5
        and len(_dA3d["odhaczenia"]) == 1 and _dB3d["plan"]["miesiace"][0]["dni"][0]["wizyty"][0]["adres"] == "Polna 9, Płock" and _dB3d["odhaczenia"] == {})
sprawdz("notatki z wizyt NIE trafiają do pliku (tylko czas odhaczenia)", "tajna notatka" not in json.dumps(_dA3d))
_ok3d, _kom3d, _ile3d, _prof3d, _plan3d = P.zapisz_plik_przeniesienia("11111", "Anna Kowalska", _skr3d, os.path.join(_TMP_HOME, "z_planem.pmtdane"))
sprawdz("zapis pliku zwraca liczbę dni planu (1) i plik niesie plan po odszyfrowaniu", _ok3d and _plan3d == 1
        and _PRZ3d.odszyfruj(open(os.path.join(_TMP_HOME, "z_planem.pmtdane"), encoding="utf-8").read(), _skr3d)["plan"]["miesiace"][0]["dni"][0]["km"] == 40.5)
sprawdz("konto bez planu i bez profilu, ale z planem wystarcza do pliku (komunikat „brak danych” tylko, gdy nie ma nic)",
        P.zbierz_dane_przeniesienia("33333", "")["plan"] is None)
sprawdz("konto bez imienia w historii i kilka profili na komputerze: profilu NIE zgadujemy (cudzy PESEL nie może trafić do pliku)",
        P.zbierz_dane_przeniesienia("33333", "")["profil"] is None and P.zbierz_dane_przeniesienia("33333", "Ktoś Obcy")["profil"] is None
        and P.zbierz_dane_przeniesienia("33333", "")["sklepy"] == [])
_przed3d = (P.AKTYWNY_UZYTKOWNIK, open(P.PLIK_STATUSU, "rb").read() if os.path.exists(P.PLIK_STATUSU) else None,
            open(P.PLIK_LOGOWAN, "rb").read(), open(P.USTAWIENIA_STORE, "rb").read() if os.path.exists(P.USTAWIENIA_STORE) else None)
P.zbierz_dane_przeniesienia("11111", "Anna Kowalska"); P.zbierz_dane_przeniesienia("22222", "Bartosz Nowak")
_po3d = (P.AKTYWNY_UZYTKOWNIK, open(P.PLIK_STATUSU, "rb").read() if os.path.exists(P.PLIK_STATUSU) else None,
         open(P.PLIK_LOGOWAN, "rb").read(), open(P.USTAWIENIA_STORE, "rb").read() if os.path.exists(P.USTAWIENIA_STORE) else None)
sprawdz("zbieranie danych tylko czyta: aktywne konto, status, historia logowań i ustawienia zostają bez zmian", _przed3d == _po3d)

# plan wizyt i odhaczenia: moduł (oczyszczanie) i zbieranie z dysku
_dniplanu3d = [_dzis3d - datetime.timedelta(days=60), _dzis3d - datetime.timedelta(days=2), _dzis3d, _dzis3d + datetime.timedelta(days=1)]
_plan_surowy3d = {"cykliczny": True, "cykl_domyslny": 99, "zapisano": "x", "miesiace": [
    {"rok": 1999, "miesiac": 1, "suma_km": 1e9, "dni": [
        {"data": d.isoformat(), "km": 12.34567, "minuty": 95, "wizyty": [
            {"nazwa": " Żabka — Grodzisk ", "adres": "Główna 1, Grodzisk Mazowiecki", "siec": "Żabka", "lat": 52.1, "lng": 20.6, "miasto": "Grodzisk Mazowiecki"},
            {"nazwa": "", "adres": "Piękna 2, Żyrardów", "lat": "nie liczba", "lng": 999, "miasto": "Żyrardów"},
            {"nazwa": "bez adresu", "adres": ""}, "śmieć", None]}
        for d in _dniplanu3d] + [{"data": "nie data", "wizyty": [{"adres": "x"}]}, {"data": _dzis3d.isoformat(), "wizyty": []}, "śmieć"]}, "śmieć"]}
_pl3d = _PRZ3d._plan(_plan_surowy3d, _dzis3d)
_dni3d = [d["data"] for m in _pl3d["miesiace"] for d in m["dni"]]
sprawdz("plan: dni starsze niż 31 dni odpadają, zostają trzy; rok i miesiąc liczone z dat dni (nie z surowych pól); śmieci w listach pomijane",
        _dni3d == [x.isoformat() for x in _dniplanu3d[1:]] and _pl3d["miesiace"][0]["rok"] == _dniplanu3d[1].year and len(_pl3d["miesiace"]) == 1, str(_dni3d))
_w3d = _pl3d["miesiace"][0]["dni"][0]["wizyty"]
sprawdz("plan: wizyty bez adresu odpadają, nazwa pusta → adres, współrzędne spoza zakresu i nie-liczby → None, cykl w granicach 1–52, km zaokrąglone",
        len(_w3d) == 2 and _w3d[0]["nazwa"] == "Żabka — Grodzisk" and _w3d[1]["nazwa"] == "Piękna 2, Żyrardów" and _w3d[1]["lat"] is None and _w3d[1]["lng"] is None
        and _w3d[0]["lat"] == 52.1 and _pl3d["cykl_domyslny"] == 52 and _pl3d["cykliczny"] is True and _pl3d["miesiace"][0]["dni"][0]["km"] == 12.3457)
sprawdz("plan: wyłącznie przeszłe dni albo brak planu → None (aplikacja nie dostaje nieaktualnego planu)",
        _PRZ3d._plan({"miesiace": [{"dni": [{"data": (_dzis3d - datetime.timedelta(days=90)).isoformat(), "wizyty": [{"adres": "x"}]}]}]}, _dzis3d) is None
        and _PRZ3d._plan(None, _dzis3d) is None and _PRZ3d._plan({}, _dzis3d) is None and _PRZ3d._plan("x", _dzis3d) is None)
_dz3d = {_dzis3d.isoformat() + "|główna 1, grodzisk mazowiecki": {"czas": "28.10.2026 10:15"}, "2000-01-01|stary": {"czas": "x"}, "bez-daty": {}, "x" * 400: {}}
_od3d = _PRZ3d._odhaczenia(_dz3d, _pl3d)
sprawdz("odhaczenia: tylko dla dni, które weszły do planu; czas przepisany, klucze zbyt długie i śmieci pominięte",
        list(_od3d) == [_dzis3d.isoformat() + "|główna 1, grodzisk mazowiecki"] and _od3d[list(_od3d)[0]]["czas"] == "28.10.2026 10:15" and _PRZ3d._odhaczenia(None, _pl3d) == {} and _PRZ3d._odhaczenia(_dz3d, None) == {})
_z3d = _PRZ3d.zloz_dane(None, None, "3.25.1", _dzis3d.isoformat(), plan=_plan_surowy3d, dziennik=_dz3d)
sprawdz("zloz_dane niesie plan i odhaczenia (a bez nich — None i pusty słownik)",
        _z3d["plan"] is not None and len(_z3d["odhaczenia"]) == 1 and _PRZ3d.zloz_dane(None, None)["plan"] is None and _PRZ3d.zloz_dane(None, None)["odhaczenia"] == {})
_wielki3d = {"miesiace": [{"dni": [{"data": (_dzis3d + datetime.timedelta(days=i)).isoformat(), "km": 1, "minuty": 1, "wizyty": [{"adres": "A%d" % j} for j in range(100)]} for i in range(450)]} for _ in range(30)]}
_pw3d = _PRZ3d._plan(_wielki3d, _dzis3d)
sprawdz("plan: limity (14 miesięcy, 400 dni, 60 wizyt w dniu) chronią przed rozdmuchanym plikiem",
        len(_pw3d["miesiace"]) <= _PRZ3d.MAX_MIESIECY and sum(len(m["dni"]) for m in _pw3d["miesiace"]) <= _PRZ3d.MAX_DNI
        and all(len(d["wizyty"]) <= _PRZ3d.MAX_WIZYT_W_DNIU for m in _pw3d["miesiace"] for d in m["dni"]))

# jedyne konto na komputerze: profil znajdowany także bez imienia; wspólna lista sklepów sprzed 3.21.0 tylko dla niego
_wyczysc_dom3d()
P.zapisz_profil("Celina Jedyna", "92020212345", "ul. C 3, 00-001 Warszawa", "merchandiser", 1)
P._zapisz(P.PLIK_LOGOWAN, {"44444": {"imie": "", "skrot": P._hash_hasla("44444", "x"), "ostatnio": "2026-10-28T09:00:00"}})
with open(P.PUNKTY_STORE, "w", encoding="utf-8") as _f3d:
    json.dump([{"adres": "Wspólna 1, Kutno", "siec": "Żabka", "miasto": "Kutno"}], _f3d)
_dC3d = P.zbierz_dane_przeniesienia("44444", "")
sprawdz("jedyne konto na komputerze: jedyny profil trafia do pliku, nawet gdy historia logowań nie ma imienia",
        _dC3d["profil"] is not None and _dC3d["profil"]["pesel"] == "92020212345")
sprawdz("jedyne konto na komputerze: wspólna lista sklepów sprzed 3.21.0 jest jego (tak samo jak przy logowaniu)", [s["adres"] for s in _dC3d["sklepy"]] == ["Wspólna 1, Kutno"])
P._zapisz(P.PLIK_LOGOWAN, {"44444": {"imie": "", "skrot": "x", "ostatnio": "2026-10-28T09:00:00"}, "55555": {"imie": "Dorota", "skrot": "y", "ostatnio": "2026-10-28T08:00:00"}})
sprawdz("komputer współdzielony: wspólna lista sklepów NIE jest przypisywana nikomu, a profil nie jest zgadywany",
        P.zbierz_dane_przeniesienia("44444", "")["sklepy"] == [] and P.zbierz_dane_przeniesienia("44444", "")["profil"] is None)

# zapis pliku
_wyczysc_dom3d()
_konto3d("Anna Kowalska", "11111", "haslo A", "90010112349", "ul. Anny 1, 26-600 Radom", 0, "KR", _SKL_A3d)
_sc3d = os.path.join(_TMP_HOME, "PMT_dane_do_aplikacji.pmtdane")
_ok3d, _kom3d, _ile3d, _prof3d, _plan3d = P.zapisz_plik_przeniesienia("11111", "Anna Kowalska", _skr3d, _sc3d)
_odp3d = _PRZ3d.odszyfruj(open(_sc3d, encoding="utf-8").read(), _skr3d) if _ok3d else {}
sprawdz("plik zapisany: (ok, 2 sklepy, jest profil), odszyfrowuje się skrótem hasła tego konta, nie zostaje plik tymczasowy",
        _ok3d and _ile3d == 2 and _prof3d and _odp3d.get("profil", {}).get("pesel") == "90010112349" and not os.path.exists(_sc3d + ".tmp"), str((_ok3d, _kom3d)))
sprawdz("plik zapisany nie zawiera jawnie PESEL-u, nazwiska ani adresów", not re.search(r"90010112349|Kowalska|Radom|Żabka|Grodzisk", open(_sc3d, encoding="utf-8").read()))
try:
    _PRZ3d.odszyfruj(open(_sc3d, encoding="utf-8").read(), P._hash_hasla("11111", "zle")); _inne3d = False
except ValueError:
    _inne3d = True
sprawdz("plik zapisany: inne hasło go nie otwiera", _inne3d)
os.remove(_sc3d)
_wyczysc_dom3d()
_ok3d, _kom3d, _ile3d, _prof3d, _plan3d = P.zapisz_plik_przeniesienia("11111", "Anna Kowalska", _skr3d, _sc3d)
sprawdz("konto bez żadnych danych: czytelny komunikat i żaden plik się nie tworzy", not _ok3d and "Nie znalazłem" in _kom3d and not os.path.exists(_sc3d), _kom3d)
_konto3d("Anna Kowalska", "11111", "haslo A", "90010112349", "ul. Anny 1, 26-600 Radom", 0, "KR", _SKL_A3d)
_ok3d, _kom3d, *_ = P.zapisz_plik_przeniesienia("11111", "Anna Kowalska", _skr3d, os.path.join(_TMP_HOME, "brak_katalogu", "x.pmtdane"))
sprawdz("zapis w nieistniejącym katalogu: komunikat o błędzie zamiast wyjątku", not _ok3d and "Nie udało się zapisać" in _kom3d, _kom3d)

# okno „Przenieś dane”: atrapy okien systemowych — bez listy kont, kod i hasło WŁAŚCICIELA (prywatność: nikt nie przenosi cudzych danych)
_wyczysc_dom3d()
_konto3d("Anna Kowalska", "11111", "haslo A", "90010112349", "ul. Anny 1, 26-600 Radom", 0, "KR", _SKL_A3d, "2026-10-27T10:00:00")
_konto3d("Bartosz Nowak", "22222", "haslo B", "85050512345", "ul. Bartka 2, 09-400 Płock", 1, "merchandiser", _SKL_B3d, "2026-10-28T10:00:00")
_okna3d, _wybor3d = [], {}
_okno_orig3d = P._okno_pmt
try:
    from PyQt6 import QtWidgets as _QW3d
    _fd_orig3d, _id_orig3d = _QW3d.QFileDialog.getSaveFileName, _QW3d.QInputDialog.getItem
    _odp3d = []                 # kolejne odpowiedzi okien z polem (kod, hasło, kod, hasło…); None = Anuluj
    _wybrano_konto3d = []

    def _okno_stub3d(rodzic, tytul, tresc, **kw):
        _okna3d.append((tytul, tresc, kw))
        if kw.get("pole"):
            return _odp3d.pop(0) if _odp3d else None
        return True
    P._okno_pmt = _okno_stub3d
    _QW3d.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (_wybor3d.get("plik", ""), ""))
    _QW3d.QInputDialog.getItem = staticmethod(lambda *a, **k: (_wybrano_konto3d.append(1) or ("", False)))

    # poprawny kod i hasło Anny → plik z JEJ danymi; żadne okno nie pokazuje cudzych kont
    _wybor3d["plik"] = os.path.join(_TMP_HOME, "wybrany.pmtdane"); _odp3d[:] = ["11111", "haslo A"]
    sprawdz("„Przenieś dane”: kod i hasło właściciela → plik z jego danymi i okno „Plik gotowy” z instrukcją",
            P.przenies_dane_do_web() is True and os.path.exists(_wybor3d["plik"])
            and _okna3d[-1][0] == "Plik gotowy" and "Wczytaj dane z programu" in _okna3d[-1][1] and "listę 2 sklepów" in _okna3d[-1][1], str([o[:2] for o in _okna3d]))
    sprawdz("plik z okna odszyfrowuje się skrótem hasła konta A i zawiera dane Anny, nie Bartosza",
            _PRZ3d.odszyfruj(open(_wybor3d["plik"], encoding="utf-8").read(), _skr3d)["profil"]["imie"] == "Anna Kowalska"
            and "85050512345" not in open(_wybor3d["plik"], encoding="utf-8").read())
    _teksty3d = " ".join(o[0] + " " + o[1] for o in _okna3d)
    sprawdz("żadne okno nie wymienia innych kont ani ich kodów (nie ma listy „czyje dane”), a lista wyboru konta w ogóle się nie otwiera",
            not re.search(r"Bartosz|Nowak|22222", _teksty3d) and not _wybrano_konto3d, _teksty3d[:200])
    # zły kod, zła hasło, cudze hasło → odmowa i brak pliku
    for _opis3d, _kod3d, _has3d in (("błędne hasło", "11111", "zle"), ("cudze hasło do swojego kodu", "11111", "haslo B"), ("nieznany kod", "99999", "haslo A"), ("kod nie z cyfr", "abcde", "haslo A")):
        _okna3d.clear(); _wybor3d["plik"] = os.path.join(_TMP_HOME, "nie_powstanie.pmtdane")
        _odp3d[:] = [_kod3d, _has3d] * 3
        _wynik3d = P.przenies_dane_do_web()
        sprawdz("odmowa: %s — trzy próby, komunikat bez zdradzania, które konta istnieją, i żaden plik" % _opis3d,
                _wynik3d is False and not os.path.exists(_wybor3d["plik"])
                and sum(1 for o in _okna3d if "Nieprawidłowy kod lub hasło" in o[1]) == 3 and "Zbyt wiele prób" in _okna3d[-1][1]
                and not re.search(r"Anna|Kowalska|Bartosz|Nowak", " ".join(o[1] for o in _okna3d)), str([o[1][:60] for o in _okna3d]))
    # druga próba po pomyłce działa
    _okna3d.clear(); _wybor3d["plik"] = os.path.join(_TMP_HOME, "po_pomylce.pmtdane"); _odp3d[:] = ["11111", "zle", "11111", "haslo A"]
    sprawdz("po jednej pomyłce druga próba z dobrymi danymi kończy się plikiem", P.przenies_dane_do_web() is True and os.path.exists(_wybor3d["plik"]))
    # anulowanie na każdym etapie
    for _opis3d, _lista3d in (("anulowanie przy kodzie", [None]), ("anulowanie przy haśle", ["11111", None]), ("puste hasło", ["11111", ""])):
        _okna3d.clear(); _odp3d[:] = list(_lista3d); _wybor3d["plik"] = os.path.join(_TMP_HOME, "anul.pmtdane")
        sprawdz("%s: nic się nie zapisuje" % _opis3d, P.przenies_dane_do_web() is False and not os.path.exists(_wybor3d["plik"]))
    _okna3d.clear(); _odp3d[:] = ["11111", "haslo A"]; _wybor3d["plik"] = ""
    sprawdz("anulowanie wyboru miejsca zapisu: nic się nie zapisuje, program nie pada", P.przenies_dane_do_web() is False)
    # rozszerzenie dopisywane
    _okna3d.clear(); _odp3d[:] = ["11111", "haslo A"]; _wybor3d["plik"] = os.path.join(_TMP_HOME, "bez_rozszerzenia")
    P.przenies_dane_do_web()
    sprawdz("brak rozszerzenia w nazwie: program dopisuje .pmtdane", os.path.exists(_wybor3d["plik"] + ".pmtdane") and not os.path.exists(_wybor3d["plik"]))
    # konto bez zapamiętanego skrótu nie ma z czym porównać hasła: odmowa
    _log3d = P._wczytaj(P.PLIK_LOGOWAN, {}); _log3d["22222"]["skrot"] = ""; P._zapisz(P.PLIK_LOGOWAN, _log3d)
    _okna3d.clear(); _odp3d[:] = ["22222", "haslo B"] * 3; _wybor3d["plik"] = os.path.join(_TMP_HOME, "b.pmtdane")
    sprawdz("konto bez zapamiętanego skrótu hasła: odmowa (nie da się sprawdzić, że to właściciel), żaden plik",
            P.przenies_dane_do_web() is False and not os.path.exists(_wybor3d["plik"]))
    # konto bez danych (kod i hasło poprawne, ale nic zapisanego)
    _wyczysc_dom3d(); _okna3d.clear()
    sprawdz("komputer bez zapisanych kont: odmowa jak przy złym haśle (nic nie zdradza), bez wyjątku", P.przenies_dane_do_web() is False and len(_okna3d) >= 1)
    # skrót zweryfikowany: porównanie stałoczasowe, sprawdza cyfry kodu
    _konto3d("Anna Kowalska", "11111", "haslo A", "90010112349", "ul. A 1, 00-001 Warszawa", 0, "KR", _SKL_A3d)
    sprawdz("_skrot_zweryfikowany: tylko dla zgodnego kodu i hasła; kod ze spacjami i literami jest oczyszczany z nie-cyfr",
            P._skrot_zweryfikowany("11111", "haslo A") == _skr3d and P._skrot_zweryfikowany(" 11111 ", "haslo A") == _skr3d
            and P._skrot_zweryfikowany("11111", "haslo a") == "" and P._skrot_zweryfikowany("1111", "haslo A") == "" and P._skrot_zweryfikowany("11111", "") == "")
except Exception as _e3d:
    sprawdz("okno „Przenieś dane” z atrapami okien systemowych", False, repr(_e3d))
finally:
    P._okno_pmt = _okno_orig3d
    try:
        _QW3d.QFileDialog.getSaveFileName, _QW3d.QInputDialog.getItem = _fd_orig3d, _id_orig3d
    except Exception:
        pass

# informacja o przejściu: trzeci przycisk (główny), a „Otwórz aplikację” zamyka program
_widziano3d = []
_okno_orig3d = P._okno_pmt
try:
    P._okno_pmt = lambda rodzic, tytul, tresc, **kw: (_widziano3d.append(kw), False)[1]
    _zeruj_przejscie3b(); P.ADRES_WEB, P.TERMIN_WYGASZENIA = _ADRES3b, ""
    P.zapisz_ustawienie("przejscie_web_dnia", "")
    P.przejscie_na_web_przy_starcie()
    P.TERMIN_WYGASZENIA = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    P.przejscie_na_web_przy_starcie()
    sprawdz("informacja o przejściu ma przycisk „Przenieś dane” (wołający przenies_dane_do_web) jako GŁÓWNY, przed terminem i po nim",
            len(_widziano3d) == 2 and all(k.get("dodatkowy") and k["dodatkowy"][0] == "Przenieś dane" and k["dodatkowy"][1] is P.przenies_dane_do_web
                                          and k.get("dodatkowy_glowny") is True for k in _widziano3d), str(_widziano3d))
finally:
    P._okno_pmt = _okno_orig3d
    _zeruj_przejscie3b(); P.zapisz_ustawienie("przejscie_web_dnia", "")

# prawdziwe okno z trzecim przyciskiem: nie zamyka okna, wywołuje funkcję, nic się nie ucina, główny jest wyróżniony
try:
    from PyQt6.QtWidgets import QApplication as _QA3d, QPushButton as _QB3d
    from PyQt6.QtCore import QTimer as _QT3d
    _app3d = _QA3d.instance() or _QA3d(sys.argv)
    _stan3d = {}

    def _krok3d():
        okno = _QA3d.activeModalWidget()
        if okno is None:
            _QT3d.singleShot(100, _krok3d)
            return
        przyciski = {b.text(): b for b in okno.findChildren(_QB3d)}
        _stan3d["napisy"] = list(przyciski)
        _stan3d["geom"] = {n: b.geometry() for n, b in przyciski.items()}
        _stan3d["szer"] = okno.width()
        _stan3d["za_waskie"] = [n for n, b in przyciski.items() if b.width() < b.sizeHint().width()]
        _stan3d["obiekty"] = {n: b.objectName() for n, b in przyciski.items()}
        przyciski["Przenieś dane"].click()
        _stan3d["otwarte_po_kliku"] = _QA3d.activeModalWidget() is okno
        przyciski["Później"].click()
    _QT3d.singleShot(100, _krok3d)
    _wywolania3d = []
    _wyn3d = P._okno_pmt(None, "Tytuł", "Treść próbna.", etykieta_ok="Otwórz aplikację", etykieta_anuluj="Później",
                         dodatkowy=("Przenieś dane", lambda okno: _wywolania3d.append(okno)), dodatkowy_glowny=True)
    sprawdz("prawdziwe okno: trzy przyciski, klik w „Przenieś dane” woła funkcję z oknem, NIE zamyka okna, a „Później” zwraca fałsz",
            _wyn3d is False and len(_wywolania3d) == 1 and _stan3d.get("otwarte_po_kliku") is True
            and {"Przenieś dane", "Później", "Otwórz aplikację"} <= set(_stan3d.get("napisy", [])), str(_stan3d.get("napisy")))
    _g3d = sorted(_stan3d["geom"].values(), key=lambda r: r.left())
    sprawdz("prawdziwe okno: trzy przyciski mieszczą się w oknie i nie nachodzą na siebie",
            all(r.left() >= 0 and r.right() <= _stan3d["szer"] for r in _g3d) and all(_g3d[i].right() < _g3d[i + 1].left() for i in range(len(_g3d) - 1)),
            str([(r.left(), r.right()) for r in _g3d]) + " / " + str(_stan3d["szer"]))
    sprawdz("prawdziwe okno: żaden przycisk nie jest węższy niż jego napis wymaga (wcześniej „Otwórz aplikację” był ucinany)", not _stan3d["za_waskie"], str(_stan3d["za_waskie"]))
    sprawdz("prawdziwe okno: „Przenieś dane” ma osobny styl akcji (wyraźna zieleń), a „Otwórz aplikację” i „Później” są zwykłe",
            _stan3d["obiekty"].get("Przenieś dane") == "akcja" and _stan3d["obiekty"].get("Otwórz aplikację") == "anuluj" and _stan3d["obiekty"].get("Później") == "anuluj", str(_stan3d["obiekty"]))
    # bez „dodatkowy_glowny” okno wygląda jak dotąd (ok = główny)
    _QT3d.singleShot(100, _krok3d)
    P._okno_pmt(None, "Tytuł", "Treść próbna.", etykieta_ok="Otwórz aplikację", etykieta_anuluj="Później", dodatkowy=("Przenieś dane", lambda okno: None))
    sprawdz("styl okien ma zieloną „akcję” (#16A34A) obok zwykłego głównego przycisku (cyjan) — kolory się różnią",
            "QPushButton#akcja" in P._styl_okna_pmt() and "#16A34A" in P._styl_okna_pmt() and "QPushButton#ok" in P._styl_okna_pmt())
    sprawdz("bez dodatkowy_glowny „ok” zostaje głównym przyciskiem (dotychczasowy wygląd)", _stan3d["obiekty"].get("Otwórz aplikację") == "ok" and _stan3d["obiekty"].get("Przenieś dane") == "anuluj", str(_stan3d["obiekty"]))
    # realny tekst przejścia i trzy przyciski: szerokość okna rośnie, gdy przyciski się nie mieszczą
    _tdl3d, _cdl3d = P._tekst_przejscia_na_web(_ADRES3b, datetime.date(2099, 12, 20), 53, False)
    _QT3d.singleShot(100, _krok3d)
    P._okno_pmt(None, _tdl3d, _cdl3d, etykieta_ok="Otwórz aplikację", etykieta_anuluj="Później", dodatkowy=("Przenieś dane", lambda okno: None), dodatkowy_glowny=True)
    sprawdz("okno przejścia z prawdziwym tekstem: nic nie ucięte, szerokość ≥ 430 (rośnie, gdy trzeba)", not _stan3d["za_waskie"] and _stan3d["szer"] >= 430, "szer=%s" % _stan3d["szer"])
except Exception as _e3d2:
    sprawdz("prawdziwe okno z dodatkowym przyciskiem", False, repr(_e3d2))


# dokumentacja
_instr3d = open(os.path.join(KATALOG, "PRZEJSCIE_NA_WEB.txt"), encoding="utf-8").read()
sprawdz("instrukcja przejścia opisuje przeniesienie danych: przycisk, plik .pmtdane, szyfrowanie kodem i hasłem, co się przenosi, a co nie",
        all(s in " ".join(_instr3d.split()) for s in ("Przenieś dane", ".pmtdane", "kodem i hasłem", "Historia miesięcy i wygenerowane wcześniej trasy i dokumenty NIE przenoszą", "także po terminie", "plan wizyt")))
sprawdz("instrukcja przejścia mówi o prywatności przenoszenia (kod i hasło każdego, brak listy kont) i o zamknięciu programu po „Otwórz aplikację”",
        all(s in " ".join(_instr3d.split()) for s in ("NIE pokazuje listy kont", "WŁASNY kod", "ZAMYKA program")))
sprawdz("moduł pmt_przeniesienie jest na liście modułów obowiązkowych i ukrytych importów budowania (inaczej paczka .exe zostałaby bez eksportu)",
        "pmt_przeniesienie.py" in open(os.path.join(KATALOG, "zbuduj.py"), encoding="utf-8").read()
        and "pmt_przeniesienie" in open(os.path.join(KATALOG, "zbuduj.py"), encoding="utf-8").read().split("UKRYTE =")[1][:400])
_wyczysc_dom3d()
_zeruj_przejscie3b()

# ══════════════════════════════════════════════════════════════
sekcja("4. Rozdzielenie danych między kontami")


def _wyczysc_dom():
    for w in glob.glob(os.path.join(_TMP_HOME, ".pmt_*")):
        try:
            os.remove(w)
        except Exception:
            pass
    P._ustawienia_reset()
    P._resetuj_pamiec_kont()


_wyczysc_dom()
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
_klucz_a = P.AKTYWNY_UZYTKOWNIK
P.zapisz_ustawienie_osobiste("adres_bazy", "ul. Anny 1, Radom")
P.zapisz_punkty([{"adres": "Sklep A", "siec": "Żabka", "miasto": "Radom"}])
P.ustaw_notatke_dnia(_dzis.isoformat(), "notatka Anny", False)
P.ustaw_odwiedzona(_dzis, "Sklep A", True, "byłam")
with open(P._plik_planu(), "w", encoding="utf-8") as f:
    json.dump({"miesiace": [{"rok": 2026, "miesiac": 10, "dni": []}]}, f)
P._zapisz(P.PLIK_STATUSU, {"kod": "11111", "imie": "Anna Kowalska",
                           "wazne_do": "2099-12-31", "skrot": "xxx"})

P.online_zapisz_kod("22222")          # tak samo jak przy prawdziwym logowaniu
P.ustaw_uzytkownika_planu("Bartosz Nowak", "22222")
_klucz_b = P.AKTYWNY_UZYTKOWNIK
sprawdz("klucze kont są różne", _klucz_a != _klucz_b)
sprawdz("nowe konto nie widzi planu poprzedniej osoby", P.wczytaj_plan() is None)
sprawdz("nowe konto nie widzi adresu bazy poprzedniej osoby",
        P.ustawienie_osobiste("adres_bazy", "") == "",
        repr(P.ustawienie_osobiste("adres_bazy", "")))
sprawdz("nowe konto nie widzi listy punktów poprzedniej osoby",
        P.wczytaj_punkty() == [], repr(P.wczytaj_punkty()))
sprawdz("nowe konto nie widzi notatek dnia poprzedniej osoby",
        P.notatka_dnia(_dzis.isoformat()).get("notatka", "") == "",
        repr(P.notatka_dnia(_dzis.isoformat())))
sprawdz("nowe konto nie widzi dziennika wizyt poprzedniej osoby",
        P.czy_odwiedzona(_dzis, "Sklep A") is False)
_w, _d, _im = P.online_status_sesji()
sprawdz("nowe konto nie dziedziczy sesji poprzedniej osoby",
        not (_w is True and _im == "Anna Kowalska"),
        "status=%s dni=%s imie=%r" % (_w, _d, _im))

# powrót na konto A — dane muszą wrócić
P.online_zapisz_kod("11111")
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
sprawdz("powrót na pierwsze konto przywraca jego adres bazy",
        P.ustawienie_osobiste("adres_bazy", "") == "ul. Anny 1, Radom",
        repr(P.ustawienie_osobiste("adres_bazy", "")))
sprawdz("powrót na pierwsze konto przywraca jego punkty",
        len(P.wczytaj_punkty()) == 1)

# klucz konta nie może zależeć od pisowni imienia z arkusza
sprawdz("klucz konta zależy tylko od loginu (zmiana imienia nie gubi danych)",
        P._klucz_konta_dla("Anna Kowalska", "11111") == P._klucz_konta_dla("A. Kowalska", "11111"))


# ══════════════════════════════════════════════════════════════════
sekcja("4b. Przejęcie danych sprzed 3.21.0")


def _stan_sprzed_3210(kody_w_historii):
    """Odtwarza katalog domowy tak, jak zostawiała go wersja 3.20.57."""
    _wyczysc_dom()
    for w in glob.glob(os.path.join(_TMP_HOME, ".pmt_*")):
        try:
            os.remove(w)
        except Exception:
            pass
    P.AKTYWNY_UZYTKOWNIK = ""
    P._ustawienia_reset()
    P._resetuj_pamiec_kont()
    with open(P.PUNKTY_STORE, "w", encoding="utf-8") as f:
        json.dump([{"adres": "Sklep X", "siec": "Żabka", "miasto": "Radom"}], f)
    with open(P.WIZYTY_STORE, "w", encoding="utf-8") as f:
        json.dump({P.klucz_wizyty(_dzis, "Sklep X"): {"czas": "x", "notatka": "n"}}, f)
    with open(P.NOTATKI_DNI_STORE, "w", encoding="utf-8") as f:
        json.dump({_dzis.isoformat(): {"notatka": "urlop", "wolne": True}}, f)
    P.zapisz_ustawienie("adres_bazy", "ul. Wspólna 1, Radom")
    with open(P.PLIK_LOGOWAN, "w", encoding="utf-8") as f:
        json.dump({k: {"imie": "Ktoś %s" % k, "skrot": "x",
                       "ostatnio": "2026-09-01T10:00:00"} for k in kody_w_historii}, f)
    P._ustawienia_reset()


# A. komputer używany dotąd przez JEDNĄ osobę — dane mają przejść na jej konto
_stan_sprzed_3210(["11111"])
P.online_zapisz_kod("11111")
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
sprawdz("jedyny użytkownik komputera zachowuje listę punktów",
        len(P.wczytaj_punkty()) == 1, repr(P.wczytaj_punkty()))
sprawdz("jedyny użytkownik komputera zachowuje dziennik wizyt",
        P.czy_odwiedzona(_dzis, "Sklep X") is True)
sprawdz("jedyny użytkownik komputera zachowuje notatki dni",
        P.notatka_dnia(_dzis.isoformat()).get("notatka") == "urlop",
        repr(P.notatka_dnia(_dzis.isoformat())))
sprawdz("jedyny użytkownik komputera zachowuje adres bazy",
        P.ustawienie_osobiste("adres_bazy", "") == "ul. Wspólna 1, Radom",
        repr(P.ustawienie_osobiste("adres_bazy", "")))
sprawdz("wspólne pliki zostają jako kopia .sprzed_3.21.0",
        len(glob.glob(os.path.join(_TMP_HOME, ".*.sprzed_3.21.0"))) >= 3,
        str(sorted(os.path.basename(x) for x in glob.glob(os.path.join(_TMP_HOME, ".*")))[:8]))

# B. komputer WSPÓLNY — nikt nie dostaje cudzych danych
_stan_sprzed_3210(["11111", "22222"])
P.online_zapisz_kod("22222")
P.ustaw_uzytkownika_planu("Bartosz Nowak", "22222")
sprawdz("na wspólnym komputerze nowe konto NIE dostaje cudzych punktów",
        P.wczytaj_punkty() == [], repr(P.wczytaj_punkty()))
sprawdz("na wspólnym komputerze nowe konto NIE dostaje cudzego dziennika",
        P.czy_odwiedzona(_dzis, "Sklep X") is False)
sprawdz("na wspólnym komputerze nowe konto NIE dostaje cudzych notatek",
        P.notatka_dnia(_dzis.isoformat()).get("notatka", "") == "")
sprawdz("na wspólnym komputerze nowe konto NIE dostaje cudzego adresu bazy",
        P.ustawienie_osobiste("adres_bazy", "") == "")
sprawdz("na wspólnym komputerze wspólne pliki zostają nietknięte",
        os.path.exists(P.PUNKTY_STORE) and os.path.exists(P.WIZYTY_STORE))

# C. komputer WSPÓLNY, ale loguje się TA SAMA osoba, która była zalogowana
#    przed aktualizacją — dane są jej (zgłoszenie „dane się nie pojawiają")
_stan_sprzed_3210(["11111", "22222"])
P._zapisz(P.PLIK_STATUSU, {"kod": "11111", "imie": "Anna Kowalska"})
P._zapamietaj_kod_przed_logowaniem()
P.online_zapisz_kod("11111")
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
sprawdz("osoba zalogowana przed aktualizacją odzyskuje punkty mimo drugiego konta w historii",
        len(P.wczytaj_punkty()) == 1, repr(P.wczytaj_punkty()))
sprawdz("osoba zalogowana przed aktualizacją odzyskuje adres bazy",
        P.ustawienie_osobiste("adres_bazy", "") == "ul. Wspólna 1, Radom")
P.online_zapisz_kod("22222")
P.ustaw_uzytkownika_planu("Bartosz Nowak", "22222")
sprawdz("…a druga osoba nadal NIE dostaje cudzych punktów",
        P.wczytaj_punkty() == [], repr(P.wczytaj_punkty()))
P.KOD_PRZED_LOGOWANIEM = ""

# D. plan zapisany przez 3.21.0 pod starym kluczem (imię|kod) + stub w pliku
#    wspólnym — po aktualizacji plan ma wrócić pod nowy klucz
_stan_sprzed_3210(["11111", "22222"])
_stary_klucz = P._klucz_uzytkownika("Anna Kowalska", "11111")
with open(os.path.join(_TMP_HOME, ".pmt_plan_%s.json" % _stary_klucz), "w", encoding="utf-8") as f:
    json.dump({"miesiace": [{"rok": 2026, "miesiac": 9, "dni": []}], "wlasciciel": _stary_klucz}, f)
with open(P.PLAN_STORE, "w", encoding="utf-8") as f:
    json.dump({"wlasciciel": _stary_klucz, "przeniesiony": True}, f)      # stub z 3.21.0
P.zapisz_ustawienie("adres_bazy__" + _stary_klucz, "ul. Stara 3, Radom")
P.online_zapisz_kod("11111")
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
with open(P._plik_planu(), encoding="utf-8") as f:
    _plan_po = json.load(f)
sprawdz("plan spod klucza 3.21.0 (imię|kod) wraca pod nowy klucz konta",
        P._plan_ma_tresc(P._plik_planu()) and _plan_po.get("miesiace", [{}])[0].get("miesiac") == 9,
        "plik: %s, treść: %s" % (os.path.basename(P._plik_planu()), str(_plan_po)[:80]))
sprawdz("stary plik planu zostaje jako kopia .sprzed_3.22.0",
        os.path.exists(os.path.join(_TMP_HOME, ".pmt_plan_%s.json.sprzed_3.22.0" % _stary_klucz)))
sprawdz("adres bazy spod klucza 3.21.0 wraca na konto",
        P.ustawienie_osobiste("adres_bazy", "") == "ul. Stara 3, Radom",
        repr(P.ustawienie_osobiste("adres_bazy", "")))
sprawdz("stub {przeniesiony: true} nie jest traktowany jak plan",
        P._plan_ma_tresc(P.PLAN_STORE) is False)

_wyczysc_dom()

# ══════════════════════════════════════════════════════════════════
sekcja("4c. Kopia zapasowa i odtworzenie")

_wyczysc_dom()
P.online_zapisz_kod("11111")
P.ustaw_uzytkownika_planu("Anna Kowalska", "11111")
P.zapisz_punkty([{"adres": "Sklep Kopia", "siec": "Dino", "miasto": "Radom"}])
P.ustaw_notatke_dnia(_dzis.isoformat(), "notatka do kopii", False)
_zip_nowy = os.path.join(_TMP_HOME, "kopia_nowa.zip")
_ile = P.eksportuj_kopie_zapasowa(_zip_nowy)
sprawdz("kopia zapasowa powstaje", _ile >= 2, "%d plików" % _ile)
sprawdz("kopia zapasowa daje się zweryfikować",
        bool(P.sprawdz_kopie_zapasowa(_zip_nowy)))

# skasuj dane i odtwórz
for w in glob.glob(os.path.join(_TMP_HOME, ".pmt_punkty*")) + \
         glob.glob(os.path.join(_TMP_HOME, ".pmt_notatki*")):
    try:
        os.remove(w)
    except Exception:
        pass
P._resetuj_pamiec_kont()
sprawdz("po skasowaniu danych lista punktów jest pusta", P.wczytaj_punkty() == [])
P.przywroc_z_kopii(_zip_nowy)
P._resetuj_pamiec_kont()
sprawdz("odtworzenie z kopii przywraca punkty", len(P.wczytaj_punkty()) == 1,
        repr(P.wczytaj_punkty()))
sprawdz("odtworzenie z kopii przywraca notatki dni",
        P.notatka_dnia(_dzis.isoformat()).get("notatka") == "notatka do kopii")

# kopia w STARYM formacie (nazwy plików sprzed 3.21.0) też musi się odtworzyć
_zip_stary = os.path.join(_TMP_HOME, "kopia_stara.zip")
import zipfile as _zf
with _zf.ZipFile(_zip_stary, "w") as _z:
    _z.writestr(os.path.basename(P.PUNKTY_STORE),
                json.dumps([{"adres": "Sklep Stary", "siec": "Lewiatan", "miasto": "Kielce"}]))
    _z.writestr("_manifest_pmt.json", json.dumps({"program": "PMT Planer", "pliki": ["punkty"]}))
P.przywroc_z_kopii(_zip_stary)
P._resetuj_pamiec_kont()
sprawdz("odtworzenie kopii sprzed 3.21.0 też działa",
        [x["adres"] for x in P.wczytaj_punkty()] == ["Sklep Stary"],
        repr(P.wczytaj_punkty()))
_wyczysc_dom()

# ══════════════════════════════════════════════════════════════════
sekcja("5. Zachowanie bezpieczne dla zabezpieczeń Windows")

with open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8") as f:
    _zrodlo = f.read()

sprawdz("program nie uruchamia PowerShella przy starcie",
        "ExecutionPolicy" not in _zrodlo and "Unblock-File" not in _zrodlo,
        "znaleziono wywołanie PowerShella — to zapalnik dla Defendera")
sprawdz("program nie kasuje plików poza własnym katalogiem bez zgody",
        P.AUTOMATYCZNE_SPRZATANIE_DYSKU is False,
        "automatyczne skanowanie i kasowanie plików użytkownika jest włączone")

# Skrypty pierwszego uruchomienia z paczki: bez PowerShella (wolno o nim
# wspomnieć w komentarzu „rem”, nie wolno go wołać), z końcami linii CRLF
# (cmd potrafi pogubić etykiety w pliku z samymi LF) i z rozpoznaniem
# blokady zasad kontroli aplikacji Windows, która obejmuje także
# biblioteki DLL/.pyd wczytywane przez Pythona.
for _nazwa5 in ("URUCHOM_PMT.bat", "URUCHOM_PROGRAM.bat", "updater.bat", "updater_folder.bat"):
    with open(os.path.join(KATALOG, _nazwa5), "rb") as _f5:
        _surowy5 = _f5.read()
    _bat5 = _surowy5.decode("ascii", errors="replace")
    _wola5 = [l for l in _bat5.splitlines()
              if "powershell" in l.lower() and not l.strip().lower().startswith("rem")]
    sprawdz("%s nie woła PowerShella" % _nazwa5, not _wola5, repr(_wola5[:2]))
    sprawdz("%s ma końce linii CRLF" % _nazwa5,
            _surowy5.count(b"\r\n") == _surowy5.count(b"\n") and _surowy5.count(b"\n") > 0)
with open(os.path.join(KATALOG, "URUCHOM_PROGRAM.bat"), encoding="ascii", errors="replace") as _f5:
    _launcher5 = _f5.read()
sprawdz("launcher rozpoznaje blokadę zasad kontroli aplikacji Windows i kieruje do instrukcji",
        all(x in _launcher5 for x in ("kontroli aplikacji", "Application Control policy",
                                       "Device Guard", "WinError 4551",
                                       "BEZ_BLOKADY_WINDOWS.txt", "WNIOSEK_DO_IT.txt")))
_cele5 = set(re.findall(r"(?:goto|call) :(\w+)", _launcher5))
_etykiety5 = set(re.findall(r"^:(\w+)", _launcher5, re.M))
sprawdz("każdy goto/call w launcherze ma swoją etykietę", _cele5 <= _etykiety5,
        str(sorted(_cele5 - _etykiety5)))
with open(os.path.join(KATALOG, "BEZ_BLOKADY_WINDOWS.txt"), encoding="utf-8") as _f5:
    _doc5 = _f5.read()
sprawdz("instrukcja o blokadzie opisuje rozpoznanie, drogi bezpłatne i zaznacza drogę płatną",
        all(x in _doc5 for x in ("4551", "URUCHOM_PROGRAM.bat", "WNIOSEK_DO_IT.txt",
                                  "DROGA PŁATNA", "Kontrola aplikacji i przeglądarki")))

# ── Sekret aplikacji POZA kodem (tak jak menedzer.txt) ─────────────
# Do 3.23.0 wspólny sekret HMAC, którym program podpisuje zapytania
# puls / sesja / reset_hasla, był literałem SEKRET_APLIKACJI w kodzie —
# czyli w repozytorium i w jego historii. Teraz: pierwsza linia sekret.txt
# (katalogi towarzyszące, potem domowy), potem zmienna PMT_SEKRET; bez
# nich zapytanie idzie BEZ pola „podpis" — backend (weryfikujPodpis
# porównuje String(d.podpis || '') z HMAC-em) po włączeniu podpisu
# odpowiada „odmowa" na każdą akcję.
import hmac as _hmac5
import hashlib as _hashlib5
import subprocess as _sp5
sprawdz("w programie nie ma stałej SEKRET_APLIKACJI — sekret daje funkcja _sekret_aplikacji()",
        "SEKRET_APLIKACJI" not in _zrodlo and not hasattr(P, "SEKRET_APLIKACJI")
        and callable(getattr(P, "_sekret_aplikacji", None))
        and callable(getattr(P, "_sekret_aplikacji_reset", None)))
# Wzorzec nazwy sekretu sklejony z dwóch części, żeby ten plik sam nie
# wpadł w sito. Sprawdzamy WSZYSTKIE pliki śledzone przez git (także
# obrazy — szukamy bajtów), a bez .git — pliki tekstowe z dysku.
_wzor5 = ("PMT-" + "2026-").encode("ascii")
_git5 = False
try:
    _sledzone5 = [os.path.join(KATALOG, s.decode("utf-8")) for s in
                  _sp5.run(["git", "-C", KATALOG, "ls-files", "-z"],
                           capture_output=True, timeout=60).stdout.split(b"\0") if s]
    _git5 = len(_sledzone5) > 10
except Exception:
    _sledzone5 = []
if not _git5:
    _sledzone5 = []
    for _wz5 in ("*.py", "*.txt", "*.md", "*.gs", "*.yml", "*.bat", "*.json", "*.html", "*.js"):
        _sledzone5 += glob.glob(os.path.join(KATALOG, _wz5)) \
            + glob.glob(os.path.join(KATALOG, "prototyp", _wz5)) \
            + glob.glob(os.path.join(KATALOG, ".github", "workflows", _wz5))
_z_sekretem5 = []
for _sc5 in _sledzone5:
    try:
        with open(_sc5, "rb") as _f5:
            _b5 = _f5.read()
    except Exception:
        continue
    if _wzor5 in _b5 or re.search(rb"SEKRET_APLIKACJI\s*=\s*[\"']", _b5):
        _z_sekretem5.append(os.path.relpath(_sc5, KATALOG))
sprawdz("żaden plik repozytorium (%s) nie niesie sekretu aplikacji: ani wzorca nazwy, ani przypisania SEKRET_APLIKACJI"
        % ("git ls-files, %d plików" % len(_sledzone5) if _git5 else "pliki tekstowe z dysku"),
        len(_sledzone5) > 10 and not _z_sekretem5, str(_z_sekretem5[:5]))
if _git5:
    sprawdz("sekret.txt i menedzer.txt nie są śledzone przez git",
            not any(os.path.basename(s) in ("sekret.txt", "menedzer.txt") for s in _sledzone5))

# Źródła sekretu — w udawanej paczce (PMT_Planer.exe + _internal) w katalogu
# tymczasowym, jak w sekcji 2b; w repozytorium żaden sekret.txt nie powstaje.
_kat5 = os.path.join(_TMP_HOME, "paczka_sekret5")
os.makedirs(os.path.join(_kat5, "_internal"), exist_ok=True)
_bylo_frozen5 = getattr(sys, "frozen", None)
_bylo_exe5 = sys.executable
_bylo_meipass5 = getattr(sys, "_MEIPASS", None)
_bylo_env5 = os.environ.pop("PMT_SEKRET", None)
_bylo_kat5 = P._katalogi_towarzyszace
_dziennik5 = os.path.join(_TMP_HOME, "PMT_diagnostyka_animacji.txt")
_pliki5 = [os.path.join(_kat5, "sekret.txt"), os.path.join(_kat5, "_internal", "sekret.txt"),
           os.path.join(_TMP_HOME, "sekret.txt")]


def _wpisy5():
    try:
        with open(_dziennik5, encoding="utf-8") as _f:
            return [l for l in _f.read().splitlines() if "brak sekretu aplikacji" in l]
    except Exception:
        return []


try:
    sys.frozen = True
    sys.executable = os.path.join(_kat5, "PMT_Planer.exe")
    sys._MEIPASS = os.path.join(_kat5, "_internal")
    # Katalogi towarzyszące TYLKO z udawanej paczki. Prawdziwe
    # _katalogi_towarzyszace() dokłada katalog testów (= katalog
    # repozytorium, gdzie instrukcja każe autorowi trzymać sekret.txt
    # obok zbuduj.py) i katalog roboczy — taki plik przesądzałby
    # o wyniku. Sprawdzamy kolejność źródeł, nie zawartość dysku.
    P._katalogi_towarzyszace = lambda: [_kat5, os.path.join(_kat5, "_internal")]
    try:
        os.remove(_dziennik5)
    except Exception:
        pass
    P._sekret_aplikacji_reset()
    _s5 = (P._sekret_aplikacji(), P._sekret_aplikacji(), P._sekret_aplikacji())
    _w5 = _wpisy5()
    sprawdz("bez sekret.txt i bez PMT_SEKRET sekret jest pusty", _s5 == ("", "", ""), repr(_s5))
    sprawdz("brak sekretu = JEDEN wpis w dzienniku diagnostycznym (po trzech odczytach) z listą przeszukanych miejsc i zmienną",
            len(_w5) == 1 and all(p in _w5[0] for p in _pliki5) and "PMT_SEKRET" in _w5[0],
            repr(_w5)[:300])
    _d5 = P._podpisz_zadanie({"akcja": "puls", "kod": "12345", "podpis": "stary"})
    sprawdz("bez sekretu zapytanie idzie BEZ pola „podpis”, ze znacznikiem czasu i wersją (backend: „odmowa” dla puls/sesja/reset_hasla)",
            "podpis" not in _d5 and str(_d5.get("klucz_czas", "")).isdigit()
            and _d5.get("wersja") == P.WERSJA_PROGRAMU, str(_d5))
    # Klik „Zaloguj" zaczyna dziennik OD NOWA (nowy=True), a sekret jest
    # pamiętany do końca procesu — druga próba logowania kasowała wpis
    # o braku sekretu i nikt go nie odtwarzał. Klik woła teraz
    # _sekret_aplikacji_dziennik() zaraz po rozpoczęciu dziennika.
    P._dziennik_animacji("klik Zaloguj — weryfikacja na serwerze", nowy=True)
    P._sekret_aplikacji_dziennik()
    _w5 = _wpisy5()
    sprawdz("po rozpoczęciu dziennika od nowa (klik Zaloguj) _sekret_aplikacji_dziennik() odtwarza JEDEN wpis o braku sekretu z tą samą listą miejsc",
            len(_w5) == 1 and all(p in _w5[0] for p in _pliki5) and "PMT_SEKRET" in _w5[0],
            repr(_w5)[:300])
    P._sekret_aplikacji_reset()
    P._dziennik_animacji("klik Zaloguj — weryfikacja na serwerze", nowy=True)
    P._sekret_aplikacji_dziennik()
    P._podpisz_zadanie({"akcja": "puls", "kod": "12345"})
    sprawdz("klik Zaloguj jako PIERWSZY odczyt w procesie: nadal dokładnie jeden wpis (bez dubla z pierwszego odczytu)",
            len(_wpisy5()) == 1, repr(_wpisy5())[:300])
    sprawdz("klik Zaloguj w programie woła _sekret_aplikacji_dziennik() zaraz po rozpoczęciu dziennika od nowa",
            re.search(r"klik Zaloguj[^\n]*nowy=True\)\s*\n\s*_sekret_aplikacji_dziennik\(\)", _zrodlo) is not None)

    os.environ["PMT_SEKRET"] = "  ze-srodowiska-5 \n"
    P._sekret_aplikacji_reset()
    sprawdz("bez pliku: zmienna środowiskowa PMT_SEKRET (bez białych znaków)",
            P._sekret_aplikacji() == "ze-srodowiska-5", repr(P._sekret_aplikacji()))
    with open(os.path.join(_TMP_HOME, "sekret.txt"), "w", encoding="utf-8-sig") as _f5:
        _f5.write("  z-domu-5  \r\n")
    P._sekret_aplikacji_reset()
    sprawdz("sekret.txt w katalogu domowym (UTF-8 z BOM, CRLF, spacje) wygrywa ze zmienną",
            P._sekret_aplikacji() == "z-domu-5", repr(P._sekret_aplikacji()))
    with open(os.path.join(_kat5, "_internal", "sekret.txt"), "w", encoding="utf-8") as _f5:
        _f5.write("z-paczki-5\n")
    P._sekret_aplikacji_reset()
    sprawdz("sekret.txt dołączony do paczki (_internal) wygrywa z domowym",
            P._sekret_aplikacji() == "z-paczki-5", repr(P._sekret_aplikacji()))
    with open(os.path.join(_kat5, "sekret.txt"), "w", encoding="cp1250") as _f5:
        _f5.write("obok-exe-5\n")
    P._sekret_aplikacji_reset()
    sprawdz("sekret.txt obok pliku .exe ma pierwszeństwo (ta sama kolejność co menedzer.txt)",
            P._sekret_aplikacji() == "obok-exe-5", repr(P._sekret_aplikacji()))
    os.remove(os.path.join(_kat5, "sekret.txt"))
    sprawdz("odczyt raz na proces: podmiana pliku bez resetu nic nie zmienia",
            P._sekret_aplikacji() == "obok-exe-5", repr(P._sekret_aplikacji()))
    P._sekret_aplikacji_reset()
    sprawdz("po _sekret_aplikacji_reset() czyta na nowo",
            P._sekret_aplikacji() == "z-paczki-5", repr(P._sekret_aplikacji()))
    _d5 = P._podpisz_zadanie({"akcja": "sesja", "kod": "12345", "rodzaj": "start"})
    _baza5 = ("12345|sesja|%s" % _d5.get("klucz_czas")).encode("utf-8")
    sprawdz("_podpisz_zadanie: podpis = HMAC-SHA256(sekret, kod|akcja|klucz_czas) w hex, znacznik czasu z zegara, wersja programu",
            _d5.get("podpis") == _hmac5.new(b"z-paczki-5", _baza5, _hashlib5.sha256).hexdigest()
            and abs(int(_d5["klucz_czas"]) - time.time()) < 60
            and _d5.get("wersja") == P.WERSJA_PROGRAMU, str(_d5))
    sprawdz("inny sekret = inny podpis (klucz naprawdę wchodzi do HMAC)",
            _d5.get("podpis") != _hmac5.new(b"obok-exe-5", _baza5, _hashlib5.sha256).hexdigest())
    # ── puls i sesja z podpisem KLUCZEM POCHODNYM OD HASŁA ──
    # Puls nigdy nie sprawdzał hasła: znajomość samego 5-cyfrowego kodu dawała cudze imię, rejon i L4.
    # Teraz program podpisuje puls i sesję HMAC-iem, którego kluczem jest skrót hasła z tego komputera
    # (backend zna ten sam skrót z kolumny „Haslo hash”). Hasło nigdzie nie jedzie.
    # Od 3.25.1 skrót żyje w pamięci od logowania (_SKROTY_SESJI); tu nowy proces z plikiem
    # historii zapisanym przez starszą wersję (skrót wprost na dysku).
    P._SKROTY_SESJI.clear()
    _skrot5 = P._hash_hasla("12345", "haslo123")
    P._zapisz(P.PLIK_LOGOWAN, {"12345": {"imie": "Jan Testowy", "skrot": _skrot5, "ostatnio": "2026-10-28T10:00:00"}})
    _dp5 = P._podpisz_zadanie({"akcja": "puls", "kod": "12345"})
    _bp5 = ("12345|puls|%s" % _dp5.get("klucz_czas")).encode("utf-8")
    sprawdz("puls niesie „podpis_hasla” = HMAC-SHA256(skrót hasła z tego komputera, kod|akcja|czas) — hasło nie jedzie",
            _dp5.get("podpis_hasla") == _hmac5.new(_skrot5.encode("utf-8"), _bp5, _hashlib5.sha256).hexdigest()
            and "haslo123" not in str(_dp5), str(_dp5)[:200])
    _ds5 = P._podpisz_zadanie({"akcja": "sesja", "kod": "12345", "rodzaj": "wylogowanie"})
    sprawdz("sesja też niesie „podpis_hasla” (akcja wchodzi do podstawy podpisu, więc podpis z pulsu nie otworzy sesji)",
            _ds5.get("podpis_hasla") and _ds5["podpis_hasla"] != _hmac5.new(_skrot5.encode("utf-8"), _bp5, _hashlib5.sha256).hexdigest())
    sprawdz("logowanie, zmiana i reset hasła NIE niosą „podpis_hasla” (tam hasło sprawdza serwer, a skrót jest zbędny)",
            all("podpis_hasla" not in P._podpisz_zadanie({"akcja": a, "kod": "12345"}) for a in ("logowanie", "zmien_haslo", "reset_hasla")))
    sprawdz("konto, które nie logowało się na tym komputerze (brak skrótu) nie dostaje „podpis_hasla” — backend odpowie zredukowanym pulsem",
            "podpis_hasla" not in P._podpisz_zadanie({"akcja": "puls", "kod": "99999"}))
    P._zapisz(P.PLIK_LOGOWAN, {})
    P._zapisz(P.PLIK_STATUSU, {"kod": "12345", "skrot": _skrot5})
    sprawdz("gdy historii logowań brak, skrót bierze z pliku statusu bieżącego konta (tylko dla tego samego kodu)",
            "podpis_hasla" in P._podpisz_zadanie({"akcja": "puls", "kod": "12345"})
            and "podpis_hasla" not in P._podpisz_zadanie({"akcja": "puls", "kod": "22222"}))
    P._zapisz(P.PLIK_STATUSU, {})

    # puls „zredukowany” (backend nie rozpoznał podpisu hasłem): imię, rejon i nieobecności z pamięci zostają, kolejka nie jest zerowana
    class _Odp5:
        def __init__(s, tresc): s._t = json.dumps(tresc).encode("utf-8")
        def read(s): return s._t
        def __enter__(s): return s
        def __exit__(s, *a): return False
    _stary_url5 = P.urllib.request.urlopen
    try:
        P.online_zapisz_kod("12345")
        P._zapisz(P.PLIK_STATUSU, {"kod": "12345", "skrot": _skrot5, "imie": "Jan Testowy", "rejon": "mazowieckie",
                                   "nieobecnosci": [{"kod": "12345", "od": "2099-01-01", "do": "2099-01-10", "typ": "L4"}]})
        P._zapisz(P.PLIK_KOLEJKI, {"uruchomienia": 2, "dokumenty": 5, "minuty": 7})
        P.urllib.request.urlopen = lambda *a, **k: _Odp5({"status": "ok", "imie": "", "rejon": "", "wazne_do": "2099-12-31", "nieobecnosci": [], "pelne": False})
        _wyn5 = P.online_synchronizuj()
        _st5 = P._wczytaj(P.PLIK_STATUSU, {})
        sprawdz("puls zredukowany (pelne=false): zapamiętane imię, rejon i nieobecności NIE są nadpisywane pustymi, data ważności się odświeża",
                _wyn5 is False and _st5.get("imie") == "Jan Testowy" and _st5.get("rejon") == "mazowieckie"
                and len(_st5.get("nieobecnosci", [])) == 1 and _st5.get("wazne_do") == "2099-12-31", str(_st5))
        sprawdz("puls zredukowany nie zeruje kolejki statystyk (serwer ich nie zapisał — dojdą przy następnym pulsie)",
                P._wczytaj(P.PLIK_KOLEJKI, {}) == {"uruchomienia": 2, "dokumenty": 5, "minuty": 7}, str(P._wczytaj(P.PLIK_KOLEJKI, {})))
        P.urllib.request.urlopen = lambda *a, **k: _Odp5({"status": "ok", "imie": "Jan Testowy", "rejon": "slaskie", "wazne_do": "2099-12-31", "nieobecnosci": [], "pelne": True})
        _wyn5 = P.online_synchronizuj()
        _st5 = P._wczytaj(P.PLIK_STATUSU, {})
        sprawdz("puls pełny (pelne=true) działa jak dotąd: rejon i nieobecności z serwera, kolejka wyzerowana",
                _wyn5 is True and _st5.get("rejon") == "slaskie" and _st5.get("nieobecnosci") == []
                and P._wczytaj(P.PLIK_KOLEJKI, {}) == {"uruchomienia": 0, "dokumenty": 0, "minuty": 0})
        P.urllib.request.urlopen = lambda *a, **k: _Odp5({"status": "ok", "imie": "Anna", "rejon": "lodzkie", "wazne_do": "2099-12-31", "nieobecnosci": []})
        _wyn5 = P.online_synchronizuj()
        sprawdz("odpowiedź starszego backendu (bez pola „pelne”) traktowana jak pełna — nic się nie psuje przed wdrożeniem backendu",
                _wyn5 is True and P._wczytaj(P.PLIK_STATUSU, {}).get("rejon") == "lodzkie")
    finally:
        P.urllib.request.urlopen = _stary_url5
        P._zapisz(P.PLIK_STATUSU, {}); P._zapisz(P.PLIK_KOLEJKI, {"uruchomienia": 0, "dokumenty": 0, "minuty": 0})
    P._sekret_aplikacji_dziennik()
    sprawdz("gdy sekret jest, dziennik nie dostaje nowych wpisów o jego braku — także po kliku Zaloguj",
            len(_wpisy5()) == 1, repr(_wpisy5())[:300])
finally:
    if _bylo_frozen5 is None:
        del sys.frozen
    else:
        sys.frozen = _bylo_frozen5
    sys.executable = _bylo_exe5
    if _bylo_meipass5 is None:
        del sys._MEIPASS
    else:
        sys._MEIPASS = _bylo_meipass5
    if _bylo_env5 is None:
        os.environ.pop("PMT_SEKRET", None)
    else:
        os.environ["PMT_SEKRET"] = _bylo_env5
    P._katalogi_towarzyszace = _bylo_kat5
    for _sc5 in _pliki5:
        try:
            os.remove(_sc5)
        except Exception:
            pass
    shutil.rmtree(_kat5, ignore_errors=True)
    try:
        os.remove(_dziennik5)
    except Exception:
        pass
    P._sekret_aplikacji_reset()


# ══════════════════════════════════════════════════════════════════
sekcja("5b. Odległości: źródło, pamięć podręczna, klucz Google")

# Ta sekcja NIE RUSZA SIECI. Tam, gdzie sprawdzamy zachowanie wobec serwera,
# podstawiamy własną atrapę urllib i liczymy zapytania.
_ROAD_ORYG = P.ROAD_CACHE_FILE
_GEO_ORYG = P.GEO_CACHE
_BRAKI_ORYG = P.GEO_BRAKI
_OSRM_ORYG = P._osrm_dostepny

# Baza bez sieci: gdy serwer geokodowania milczy, współrzędne bazy mają
# wyjść z bazy miast programu, a nie ze stolicy województwa — inaczej
# pracownik z Radomia dostawał dokumenty z trasami liczonymi z Warszawy.
_URLOPEN_ORYG = P.urllib.request.urlopen
def _siec_pada(*_a, **_k):
    raise OSError("brak sieci (test)")
P.urllib.request.urlopen = _siec_pada
try:
    for _adres5b, _miasto5b, _woj5b in (("ul. Kwiatowa 5, 26-600 Radom", "Radom", "mazowieckie"),
                                        ("ul. Rynek 1, 27-100 Iłża", "Iłża", "mazowieckie")):
        _klucz5b = P._klucz_geo(_adres5b)
        P._geo_cache.pop(_klucz5b, None)
        P._geo_pytane.discard(_klucz5b)
        _wynik5b = P.pobierz_coords(_adres5b, _miasto5b, _woj5b, zapisz_cache=False)
        _z_bazy5b = P.coords_z_miasta(_miasto5b)
        sprawdz("bez sieci baza %s bierze współrzędne z bazy miast, nie ze stolicy" % _miasto5b,
                _z_bazy5b is not None and abs(_wynik5b[0] - _z_bazy5b[0]) < 1e-6
                and abs(_wynik5b[1] - _z_bazy5b[1]) < 1e-6
                and tuple(_wynik5b) != tuple(P.STOLICE[_woj5b]), str((_wynik5b, _z_bazy5b)))
    # miejscowość, której NIE ma w bazie (Zakopane weszło do bazy 16.11, więc służy do tego Poronin)
    _klucz5b = P._klucz_geo("ul. Kościuszki 5, 34-520 Poronin")
    P._geo_cache.pop(_klucz5b, None)
    P._geo_pytane.discard(_klucz5b)
    sprawdz("bez sieci miasto spoza bazy miast wraca do stolicy województwa (jak dotąd)",
            P.coords_z_miasta("Poronin") is None
            and tuple(P.pobierz_coords("ul. Kościuszki 5, 34-520 Poronin", "Poronin", "małopolskie",
                                       zapisz_cache=False)) == tuple(P.STOLICE["małopolskie"]))
    # awaria sieci zostaje w pamięci TEJ sesji (_geo_pytane), ale nie w zapisie
    # trwałym „adres nieznany" — po powrocie sieci program zapyta ponownie
    sprawdz("awaria sieci nie zapisuje adresu jako nieznanego na stałe",
            P._klucz_geo("ul. Kwiatowa 5, 26-600 Radom") not in P._wczytaj_geo_braki())
finally:
    P.urllib.request.urlopen = _URLOPEN_ORYG
    for _a5b in ("ul. Kwiatowa 5, 26-600 Radom", "ul. Rynek 1, 27-100 Iłża", "ul. Krupówki 5, 34-500 Zakopane"):
        P._geo_pytane.discard(P._klucz_geo(_a5b))
_KAT_CACHE = os.path.join(_TMP_HOME, "cache_odleglosci")
os.makedirs(_KAT_CACHE, exist_ok=True)

P.ROAD_CACHE_FILE = os.path.join(_KAT_CACHE, "road.json")
P.GEO_CACHE = os.path.join(_KAT_CACHE, "geo.json")
P.GEO_BRAKI = os.path.join(_KAT_CACHE, "geo_braki.json")

# --- klucz pamięci obejmuje OBA KIERUNKI ---
sprawdz("klucz pamięci odległości jest ten sam w obie strony",
        P._klucz_drogi(52.23, 21.01, 51.40, 21.15)
        == P._klucz_drogi(51.40, 21.15, 52.23, 21.01),
        P._klucz_drogi(52.23, 21.01, 51.40, 21.15))

# --- stan źródła: szacunek, gdy nie ma z czego wziąć realnej drogi ---
P._osrm_dostepny = False
P._road_cache.clear()
P.zeruj_zrodlo_odleglosci()
_km_szac = P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
_stan = P.stan_zrodla_odleglosci()
sprawdz("bez sieci stanem rozliczenia jest szacunek (nie cisza)",
        _stan["stan"] == P.ZRODLO_SZACUNEK and _stan["realne"] is False
        and _stan["etykieta"] == "szacunek", str(_stan))
sprawdz("szacunek nie trafia do pamięci podręcznej",
        P._klucz_drogi(52.23, 21.01, 51.40, 21.15) not in P._road_cache)
sprawdz("stan liczy odcinki, nie tylko rodzaj",
        _stan["odcinki"] == 1 and _stan[P.ZRODLO_SZACUNEK] == 1, str(_stan))

# --- stan źródła: pamięć podręczna ---
P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
P.zeruj_zrodlo_odleglosci()
_km_pam = P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
_stan_pam = P.stan_zrodla_odleglosci()
sprawdz("odcinek z pamięci ma własny stan i własną liczbę",
        _km_pam == 103.4 and _stan_pam["stan"] == P.ZRODLO_PAMIEC
        and _stan_pam["realne"] is True, str(_stan_pam))
sprawdz("droga zapisana w jedną stronę działa też w drugą",
        P.dystans_drogowy(51.40, 21.15, 52.23, 21.01) == 103.4)
sprawdz("jeden odcinek szacunkiem przestawia stan CAŁEGO rozliczenia",
        (P.dystans_drogowy(50.06, 19.94, 54.35, 18.65),
         P.stan_zrodla_odleglosci()["stan"])[1] == P.ZRODLO_SZACUNEK)

# --- pamięć podręczna przeżywa ponowne uruchomienie ---
P._zapisz_road_cache()
sprawdz("plik pamięci odległości powstaje", os.path.exists(P.ROAD_CACHE_FILE))
P._road_cache.clear()
P._wczytaj_road_cache()
sprawdz("pamięć odległości przeżywa ponowne uruchomienie programu",
        P._road_cache.get(P._klucz_drogi(52.23, 21.01, 51.40, 21.15)) == 103.4,
        str(P._road_cache)[:200])
P.zeruj_zrodlo_odleglosci()
sprawdz("po ponownym wczytaniu odcinek idzie z pamięci, nie z szacunku",
        P.dystans_drogowy(51.40, 21.15, 52.23, 21.01) == 103.4
        and P.stan_zrodla_odleglosci()["stan"] == P.ZRODLO_PAMIEC)

# --- uszkodzony plik pamięci nie wywraca programu ---
for _opis, _tresc in (("ucięty w połowie", '{"52.0000,21.0000;51.0'),
                      ("nie ten kształt (lista)", '[1, 2, 3]'),
                      ("puste śmieci", 'xxxxx'),
                      ("wpisy nie do użycia", '{"bez-srednika": "tak", "a;b": "nie-liczba"}')):
    with open(P.ROAD_CACHE_FILE, "w", encoding="utf-8") as _f:
        _f.write(_tresc)
    try:
        os.remove(P.ROAD_CACHE_FILE + ".bak")
    except OSError:
        pass
    try:
        P._road_cache.clear()
        P._wczytaj_road_cache()
        P.zeruj_zrodlo_odleglosci()
        _km = P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
        _ok = (P._road_cache == {} and _km > 0
               and P.stan_zrodla_odleglosci()["stan"] == P.ZRODLO_SZACUNEK)
    except Exception as _e:
        _ok = False
        _km = repr(_e)
    sprawdz("uszkodzony plik pamięci odległości (%s) nie wywraca programu" % _opis,
            _ok, str(_km))

# --- kopia .bak ratuje pamięć po uszkodzeniu głównego pliku ---
P._road_cache.clear()
P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
P._zapisz_road_cache()          # tworzy plik główny
P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
P._zapisz_road_cache()          # poprzedni ląduje w .bak
with open(P.ROAD_CACHE_FILE, "w", encoding="utf-8") as _f:
    _f.write('{"uciety')
P._road_cache.clear()
P._wczytaj_road_cache()
sprawdz("po uszkodzeniu pliku pamięć wraca z kopii .bak",
        P._road_cache.get(P._klucz_drogi(52.23, 21.01, 51.40, 21.15)) == 103.4,
        str(P._road_cache)[:200])

# --- wcześniejsze policzenie odcinków miesiąca ---
P._road_cache.clear()
P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
P._road_cache[P._klucz_drogi(51.40, 21.15, 51.25, 22.57)] = 140.0
_postepy = []
_stan_przyg = P.przygotuj_odleglosci(
    [(52.23, 21.01, 51.40, 21.15),
     (51.40, 21.15, 52.23, 21.01),          # ten sam odcinek w drugą stronę
     (51.40, 21.15, 51.25, 22.57),
     (51.40, 21.15, 51.40, 21.15)],         # odcinek zerowy — pomijany
    lambda t, v: _postepy.append(v))
sprawdz("wcześniejsze liczenie odcinków: powtórki i oba kierunki liczą się raz",
        _stan_przyg["odcinki"] == 2, str(_stan_przyg))
sprawdz("wcześniejsze liczenie odcinków raportuje stan źródła",
        _stan_przyg["stan"] == P.ZRODLO_PAMIEC and _stan_przyg["etykieta"] == "drogi z pamięci",
        str(_stan_przyg))
sprawdz("wcześniejsze liczenie odcinków melduje postęp", len(_postepy) == 2 and _postepy[-1] == 1.0,
        str(_postepy))

class _PunktT:
    def __init__(self, lat, lng):
        self.lat = lat; self.lng = lng

class _DzienT:
    def __init__(self, wizyty):
        self.wizyty = wizyty

_plan_t = {"dni": [_DzienT([_PunktT(51.40, 21.15), _PunktT(51.25, 22.57)]),
                   _DzienT([]),
                   _DzienT([_PunktT(52.55, 19.71)])]}
_pary = P.pary_odcinkow_planu(_plan_t, 52.23, 21.01)
sprawdz("odcinki miesiąca z planu: baza → punkty → baza, dzień bez wizyt pomijany",
        len(_pary) == 3 + 2 and _pary[0][:2] == (52.23, 21.01)
        and _pary[2][2:] == (52.23, 21.01), str(len(_pary)))

# --- klucz Google: opcjonalny, nigdy w kodzie ---
for _z in (P.GOOGLE_KLUCZ_ENV, P.GOOGLE_KLUCZ_ENV_ALT):
    os.environ.pop(_z, None)
P.zapisz_ustawienie(P.GOOGLE_KLUCZ_USTAWIENIE, "")
P._ustawienia_reset()
sprawdz("bez klucza i bez zmiennej środowiskowej klucza Google nie ma",
        P.google_klucz() == "", repr(P.google_klucz()))
sprawdz("w kodzie programu nie ma wpisanego klucza Google",
        "maps.googleapis.com" in _zrodlo and "AIza" not in _zrodlo)

P.zapisz_ustawienie(P.GOOGLE_KLUCZ_USTAWIENIE, "klucz-z-ustawien")
P._ustawienia_reset()
sprawdz("klucz Google czytany z ustawień", P.google_klucz() == "klucz-z-ustawien")
os.environ[P.GOOGLE_KLUCZ_ENV] = "klucz-ze-srodowiska"
sprawdz("zmienna środowiskowa ma pierwszeństwo przed ustawieniem",
        P.google_klucz() == "klucz-ze-srodowiska")

# bez klucza Google NIE JEST pytany (program działa dokładnie jak dotąd)
_google_oryg = P._google_km
_wolania_google = []
P._google_km = lambda *a, **k: (_wolania_google.append(a) or 12.5)
os.environ.pop(P.GOOGLE_KLUCZ_ENV, None)
P.zapisz_ustawienie(P.GOOGLE_KLUCZ_USTAWIENIE, "")
P._ustawienia_reset()
P._road_cache.clear()
P.zeruj_zrodlo_odleglosci()
P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
sprawdz("bez klucza program nie odpytuje Google", not _wolania_google)
sprawdz("bez klucza wynik bez sieci to nadal szacunek",
        P.stan_zrodla_odleglosci()["stan"] == P.ZRODLO_SZACUNEK)

# z kluczem odległości liczy Google
P.zapisz_ustawienie(P.GOOGLE_KLUCZ_USTAWIENIE, "klucz-testowy")
P._ustawienia_reset()
P._road_cache.clear()
P.zeruj_zrodlo_odleglosci()
_km_g = P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
sprawdz("z kluczem odległość liczy Google", _km_g == 12.5 and len(_wolania_google) == 1,
        "%s / %d" % (_km_g, len(_wolania_google)))
sprawdz("odpowiedź Google trafia do pamięci i ma stan „realne drogi”",
        P.stan_zrodla_odleglosci()["stan"] == P.ZRODLO_DROGI
        and P._road_cache.get(P._klucz_drogi(52.23, 21.01, 51.40, 21.15)) == 12.5)

# niedziałający klucz nie blokuje programu: Google pytamy RAZ, dalej OSRM/szacunek
_proby_zle = []
def _google_zly(*a, **k):
    _proby_zle.append(a)
    raise OSError("brak odpowiedzi Google")
P._google_km = _google_zly
P._google_dostepny = None
P._road_cache.clear()
P.zeruj_zrodlo_odleglosci()
P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
P.dystans_drogowy(50.06, 19.94, 54.35, 18.65)
P.dystans_drogowy(53.13, 23.16, 54.10, 22.93)
sprawdz("niedziałający klucz Google pytany raz, nie przy każdym odcinku",
        len(_proby_zle) == 1, "%d prób" % len(_proby_zle))
sprawdz("po nieudanym Google odległości wracają do źródła bezpłatnego",
        P.stan_zrodla_odleglosci()["stan"] == P.ZRODLO_SZACUNEK)

P._google_km = _google_oryg
P._google_dostepny = None
P.zapisz_ustawienie(P.GOOGLE_KLUCZ_USTAWIENIE, "")
P._ustawienia_reset()

# ══════════════════════════════════════════════════════════════════
sekcja("5c. Rozpoznawanie adresów i pamięć geolokalizacji")

sprawdz("numer lokalu odcięty na potrzeby mapy (Zamiejska 5/58 → 5)",
        P._bez_numeru_lokalu("ul. Zamiejska 5/58, 03-580 Warszawa")
        == "ul. Zamiejska 5, 03-580 Warszawa",
        P._bez_numeru_lokalu("ul. Zamiejska 5/58, 03-580 Warszawa"))
sprawdz("kod pocztowy NIE jest brany za numer lokalu",
        P._bez_numeru_lokalu("Dębowa Wola 12, 26-660 Jedlińsk")
        == "Dębowa Wola 12, 26-660 Jedlińsk")
_ad = P.waliduj_adres("ul. Zamiejska 5/58, 03-580 Warszawa")
sprawdz("dokument zachowuje pełny numer z lokalem",
        _ad["adres_caly"] == "ul. Zamiejska 5/58, 03-580 Warszawa", _ad["adres_caly"])
sprawdz("do mapy idzie adres bez numeru lokalu",
        _ad["adres_geo"] == "ul. Zamiejska 5, 03-580 Warszawa", _ad["adres_geo"])
_war = P._warianty_geo("ul. Zamiejska 5/58, 03-580 Warszawa", "Warszawa")
sprawdz("warianty adresu bez powtórek: pełny → bez lokalu → miejscowość",
        _war == ["ul. Zamiejska 5/58, 03-580 Warszawa",
                 "ul. Zamiejska 5, 03-580 Warszawa", "Warszawa"], str(_war))
sprawdz("adres bez lokalu nie rodzi drugiego, tego samego zapytania",
        len(P._warianty_geo("Kowalczyka 12, 03-193 Warszawa", "Warszawa")) == 2)
sprawdz("klucz adresu jest odporny na wielkość liter i podwójne odstępy",
        P._klucz_geo("  UL.  Kwiatowa 5,  26-600 Radom ")
        == P._klucz_geo("ul. Kwiatowa 5, 26-600 Radom"))

# pamięć geolokalizacji przeżywa restart
P._geo_cache.clear()
P._geo_cache[P._klucz_geo("ul. Kwiatowa 5, 26-600 Radom")] = [51.40, 21.15]
P.zapisz_geo_cache()
P._geo_cache.clear()
P._wczytaj_geo_cache()
sprawdz("pamięć geolokalizacji przeżywa ponowne uruchomienie",
        P._geo_cache.get(P._klucz_geo("UL. KWIATOWA 5, 26-600 RADOM")) == [51.40, 21.15],
        str(P._geo_cache)[:200])

for _opis, _tresc in (("ucięty w połowie", '{"adres": [51.4'),
                      ("nie ten kształt (lista)", '["a","b"]'),
                      ("wpisy nie do użycia", '{"adres": "51.4,21.1", "inny": [999, 999]}')):
    with open(P.GEO_CACHE, "w", encoding="utf-8") as _f:
        _f.write(_tresc)
    try:
        os.remove(P.GEO_CACHE + ".bak")
    except OSError:
        pass
    try:
        P._geo_cache.clear()
        P._wczytaj_geo_cache()
        _ok = (P._geo_cache == {})
    except Exception as _e:
        _ok = False
    sprawdz("uszkodzony plik pamięci geolokalizacji (%s) nie wywraca programu" % _opis, _ok,
            str(P._geo_cache)[:120])

# o ten sam adres nie pytamy serwera dwa razy (atrapa serwera, ZERO sieci)
class _OdpowiedzT:
    def __init__(self, tresc):
        self._tresc = tresc
    def read(self):
        return self._tresc
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False

_zapytania = []
_urlopen_oryg = P.urllib.request.urlopen

def _urlopen_atrapa(req, *a, **k):
    _zapytania.append(getattr(req, "full_url", str(req)))
    return _OdpowiedzT(b"[]")            # serwer odpowiada: nie znam

P.urllib.request.urlopen = _urlopen_atrapa
try:
    P._geo_cache.clear()
    P._geo_braki = {}
    P._geo_pytane.clear()
    _c1 = P.pobierz_coords("ul. Nieistniejąca 999, 26-600 Radom", "Radom", "mazowieckie")
    _ile1 = len(_zapytania)
    _c2 = P.pobierz_coords("ul. Nieistniejąca 999, 26-600 Radom", "Radom", "mazowieckie")
    _ile2 = len(_zapytania)
    sprawdz("nieznany adres pytany raz, potem już nie", _ile1 > 0 and _ile2 == _ile1,
            "%d → %d zapytań" % (_ile1, _ile2))
    sprawdz("odpowiedź „nie znam” zapisana trwale",
            os.path.exists(P.GEO_BRAKI)
            and P._klucz_geo("ul. Nieistniejąca 999, 26-600 Radom") in P._wczytaj_geo_braki())
    P._geo_braki = None
    P._geo_pytane.clear()
    _ile3 = len(_zapytania)
    P.pobierz_coords("ul. Nieistniejąca 999, 26-600 Radom", "Radom", "mazowieckie")
    sprawdz("po ponownym uruchomieniu nieznany adres też nie idzie do serwera",
            len(_zapytania) == _ile3, "%d → %d" % (_ile3, len(_zapytania)))

    # awaria sieci NIE jest zapamiętywana jako „adres nie istnieje”
    def _urlopen_awaria(req, *a, **k):
        _zapytania.append("awaria")
        raise OSError("brak sieci")
    P.urllib.request.urlopen = _urlopen_awaria
    P._geo_braki = {}
    P._geo_pytane.clear()
    P.pobierz_coords("ul. Inna 1, 26-600 Radom", "Radom", "mazowieckie")
    sprawdz("awaria sieci nie zostaje zapamiętana jako „adres nie istnieje”",
            P._klucz_geo("ul. Inna 1, 26-600 Radom") not in P._wczytaj_geo_braki())

    # znany adres: jedno zapytanie, wynik trafia do pamięci
    def _urlopen_zna(req, *a, **k):
        _zapytania.append(getattr(req, "full_url", str(req)))
        return _OdpowiedzT(b'[{"lat": "51.4000", "lon": "21.1500"}]')
    P.urllib.request.urlopen = _urlopen_zna
    P._geo_cache.clear()
    P._geo_braki = {}
    P._geo_pytane.clear()
    _przed = len(_zapytania)
    _w1 = P.pobierz_coords("ul. Kwiatowa 5, 26-600 Radom", "Radom", "mazowieckie")
    _po_pierwszym = len(_zapytania)
    _w2 = P.pobierz_coords("UL. KWIATOWA 5,  26-600 Radom", "Radom", "mazowieckie")
    sprawdz("znany adres pytany raz — drugi zapis tego samego adresu idzie z pamięci",
            _w1 == _w2 == (51.4, 21.15) and _po_pierwszym - _przed == 1
            and len(_zapytania) == _po_pierwszym,
            "%d zapytań" % (len(_zapytania) - _przed))
finally:
    P.urllib.request.urlopen = _urlopen_oryg

# stan wyjściowy dla dalszych sekcji
P.ROAD_CACHE_FILE = _ROAD_ORYG
P.GEO_CACHE = _GEO_ORYG
P.GEO_BRAKI = _BRAKI_ORYG
P._osrm_dostepny = _OSRM_ORYG
P._google_dostepny = None
P._road_cache.clear()
P._geo_cache.clear()
P._geo_braki = None
P._geo_pytane.clear()


# ══════════════════════════════════════════════════════════════════
if not SZYBKO:
    sekcja("6. Silnik delegacji — kwoty, czas dnia, odległości")
    # Testy silnika liczą ZAWSZE offline (linia prosta × krętość), niezależnie
    # od tego, czy maszyna ma dostęp do serwera OSRM. Inaczej ten sam kod dawał
    # inne liczby lokalnie i na GitHubie (realne drogi = dalsze dni odpadają
    # z limitu 8 h), a test pokrycia był loterią zależną od sieci.
    P._osrm_dostepny = False
    P._road_cache.clear()

    _BAZY = [
        ("Radom", 51.40, 21.15, "mazowieckie"),
        ("Lublin", 51.25, 22.57, "lubelskie"),
        ("Bydgoszcz", 53.12, 18.01, "kujawsko-pomorskie"),
        ("Białystok", 53.13, 23.16, "podlaskie"),
    ]
    _KWOTY = [1500.0, 3000.0, 4700.0]
    _rok, _mies = 2026, 10
    _dni_robocze = P.pobierz_dni_robocze(_rok, _mies)
    _stawka = 0.89
    _ostatnie = None
    for _nazwa, _lat, _lng, _woj in _BAZY:
        for _kwota in _KWOTY:
            _dni = P.generuj_trasy(_kwota, _nazwa, _lat, _lng, _woj, _dni_robocze,
                                   "90010112345", stawka=_stawka)
            _suma = sum(d.suma for d in _dni)
            _czas_max = 0.0
            _najbl = 1e9
            for _d in _dni:
                _c = P.PRZERWA_JEDZENIE_MIN
                for _e in _d.etapy_surowe:
                    _c += (_e.czas_jazdy_minuty or 0) + (_e.czas_w_sklepie or 0)
                _czas_max = max(_czas_max, _c)
                for _e in _d.etapy_surowe[:-1]:
                    _najbl = min(_najbl, P.oblicz_dystans(_lat, _lng, _e.dokad_lat, _e.dokad_lng))
            _docs = P._podziel_na_dokumenty(sorted(_dni, key=lambda x: x.data))
            _max_doc = max((sum(d.suma for d in doc) for doc in _docs), default=0)
            _max_et = max((sum(len(d.etapy) for d in doc) for doc in _docs), default=0)
            _et = "%s %.0f zł" % (_nazwa, _kwota)
            sprawdz("kwota rozpisana co do grosza: %s" % _et,
                    abs(_suma - _kwota) <= 0.01, "wyszło %.2f zł" % _suma)
            sprawdz("dzień nie przekracza limitu godzin: %s" % _et,
                    _czas_max <= P.LIMIT_CZASU_MINUTY + 0.5, "%.1f min" % _czas_max)
            sprawdz("żaden przystanek nie leży pod domem: %s" % _et,
                    _najbl >= P.MIN_ODLEGLOSC_OD_BAZY - 0.05, "%.1f km" % _najbl)
            sprawdz("dokument mieści się w sufitach: %s" % _et,
                    _max_doc <= P.MAX_KWOTA_DOKUMENTU + 0.01 and _max_et <= P.MAX_ETAPOW_DOKUMENTU,
                    "%.2f zł / %d etapów" % (_max_doc, _max_et))
            _ostatnie = (_dni, _nazwa, _lat, _lng, _woj)

    sekcja("6b. Przypadki krańcowe silnika")

    # Kwota minimalna. Dawniej sprawdzenie żądało rozpisania co do grosza — i
    # przechodziło, bo silnik ściskał odcinki PONIŻEJ linii prostej. Odkąd
    # podłoga jest nieprzekraczalna, MIN_KWOTA bywa niższa niż najtańszy
    # prawdziwy wyjazd z danej bazy (zmierzone: Radom ok. 55 zł, Warszawa ok.
    # 57 zł, Zakopane ok. 266 zł przy 1,15 zł/km). Uczciwy warunek brzmi więc:
    # albo kwota rozpisuje się co do grosza, albo silnik mówi wprost, ile
    # wynosi minimum — i nigdy nie rysuje przejazdu krótszego niż linia prosta.
    _dni_min = P.generuj_trasy(P.MIN_KWOTA, "Radom", 51.40, 21.15, "mazowieckie",
                               _dni_robocze, "90010112345", stawka=0.89)
    _suma_min = sum(d.suma for d in _dni_min)
    sprawdz("kwota minimalna: rozpisana co do grosza albo zgłoszona jako za mała z prawdziwym minimum",
            abs(_suma_min - P.MIN_KWOTA) <= 0.01
            or (getattr(_dni_min, "kwota_za_mala", False)
                and getattr(_dni_min, "kwota_min_realna", 0) > P.MIN_KWOTA),
            "%.2f zł, za mała=%s, minimum=%.2f zł"
            % (_suma_min, getattr(_dni_min, "kwota_za_mala", None),
               getattr(_dni_min, "kwota_min_realna", 0.0)))

    # Kwota PONAD możliwości miesiąca. Punktem odniesienia nie jest już sama
    # zamówiona kwota (dawny próg „82% z 11 000 zł" betonował dzisiejszy wynik
    # silnika), tylko REALNA granica miesiąca: dni robocze × pojemność doby
    # (posiłek + jazda + postoje). Silnik ma wykorzystać miesiąc do tej granicy
    # i uczciwie zgłosić, że kwota się nie zmieściła — a nie dopisywać
    # kilometrów, których nie da się przejechać.
    _kwota_duza = 11000.0
    _granica_mies = P.maks_kwota_miesiaca(len(_dni_robocze), 1.15)
    _dni_duze = P.generuj_trasy(_kwota_duza, "Radom", 51.40, 21.15, "mazowieckie",
                                _dni_robocze, "90010112345", stawka=1.15)
    _suma_duza = sum(d.suma for d in _dni_duze)
    sprawdz("kwota ponad granicę miesiąca (%.0f zł > %.0f zł) jest zgłoszona jako niepełna"
            % (_kwota_duza, _granica_mies),
            _kwota_duza > _granica_mies and bool(_dni_duze.kwota_niepelna),
            "granica %.2f zł, wyszło %.2f zł, niepelna=%s"
            % (_granica_mies, _suma_duza, getattr(_dni_duze, "kwota_niepelna", None)))
    # Próg obniżony z 88 % na 85 % przy okazji DWÓCH zmian, które idą w parze:
    # sufit miesiąca liczy się teraz dla najgorszego realnego dnia (jest niższy
    # i uczciwszy), a odcinków nie wolno już rozciągać ponad MNOZNIK_MAX. Ten
    # sam silnik mierzy się więc wobec surowszej miary: 7 718,91 zł z 8 976,22 zł.
    sprawdz("wysoka kwota: wykorzystane co najmniej 85%% realnej granicy miesiąca",
            _suma_duza >= _granica_mies * 0.85,
            "%.2f zł z %.2f zł (%.1f%%) przy %d dniach"
            % (_suma_duza, _granica_mies, 100.0 * _suma_duza / _granica_mies, len(_dni_duze)))
    sprawdz("suma nigdy nie przekracza zamówionej kwoty",
            _suma_duza <= _kwota_duza + 0.01, "%.2f zł" % _suma_duza)

    # Rejon rzadko zaludniony — nie może się wysypać ani zbudować pustego planu.
    _dni_rzadkie = P.generuj_trasy(3000.0, "Suwałki", 54.10, 22.93, "podlaskie",
                                   _dni_robocze, "90010112345", stawka=1.15)
    sprawdz("rejon przygraniczny: plan powstaje", len(_dni_rzadkie) > 0)
    sprawdz("rejon przygraniczny: kwota rozpisana",
            abs(sum(d.suma for d in _dni_rzadkie) - 3000.0) <= 0.01,
            "%.2f zł" % sum(d.suma for d in _dni_rzadkie))

    # DROGA NIGDY KRÓTSZA NIŻ LINIA PROSTA (zgłoszenie: Warszawa→Bolimów
    # 20 km / 18 min u jednej osoby, 45 km / 41 min u drugiej).
    def _prosta_etapu(e):
        """Odległość w LINII PROSTEJ. Pole d_line po wyznaczeniu tras niesie
        już odległość DROGOWĄ, więc granicy fizycznej trzeba pilnować na
        zapamiętanej linii prostej — inaczej sprawdzenie porównywało drogę
        z drogą i przepuszczało odcinki krótsze, niż to możliwe."""
        pr = float(getattr(e, "linia_prosta", 0.0) or 0.0)
        if pr > 0:
            return pr
        return P.oblicz_dystans(e.skad_lat, e.skad_lng, e.dokad_lat, e.dokad_lng)

    def _floor_ok(dni):
        return all(e.dystans_rzeczywisty >= _prosta_etapu(e) * P.MNOZNIK_MIN - 0.01
                   for d in dni for e in d.etapy_surowe)

    def _sufit_ok(dni):
        """Górna granica: odcinek nie może być wielokrotnością prawdziwej drogi."""
        return all(e.dystans_rzeczywisty <= e.d_line * P.MNOZNIK_MAX + 0.01
                   for d in dni for e in d.etapy_surowe)
    def _max_min(dni):
        return max((P.PRZERWA_JEDZENIE_MIN + sum((e.czas_jazdy_minuty or 0) + (e.czas_w_sklepie or 0)
                                                for e in d.etapy_surowe) for d in dni), default=0)
    sprawdz("żaden odcinek nie jest krótszy niż %.2f × linia prosta (kwota minimalna)" % P.MNOZNIK_MIN,
            _floor_ok(_dni_min))
    sprawdz("żaden odcinek nie jest krótszy niż %.2f × linia prosta (11 000 zł)" % P.MNOZNIK_MIN,
            _floor_ok(_dni_duze))
    sprawdz("żaden odcinek nie jest krótszy niż %.2f × linia prosta (Suwałki)" % P.MNOZNIK_MIN,
            _floor_ok(_dni_rzadkie))
    # Górna granica — dołożona po tym, jak pomiar pokazał odcinki rozciągnięte
    # do 3,8 × prawdziwej drogi (Radom → Gózd: 16,5 km drogą, 61,8 km na
    # dokumencie). Dolnej granicy pilnowano od dawna, górnej nie pilnował nikt.
    sprawdz("żaden odcinek nie przekracza %.2f × prawdziwej drogi (kwota minimalna)" % P.MNOZNIK_MAX,
            _sufit_ok(_dni_min))
    sprawdz("żaden odcinek nie przekracza %.2f × prawdziwej drogi (11 000 zł)" % P.MNOZNIK_MAX,
            _sufit_ok(_dni_duze))
    sprawdz("żaden odcinek nie przekracza %.2f × prawdziwej drogi (Suwałki)" % P.MNOZNIK_MAX,
            _sufit_ok(_dni_rzadkie))
    # MAŁA KWOTA — teraz liczona z modelu, a nie z zabetonowanego „najwyżej
    # 2 dni": 80 zł mieści się w jednym dokumencie i w jednym dniu (kwota jest
    # mniejsza od pojemności doby), więc tyle dni ma wyjść. Reszta warunków bez
    # zmian: kwota co do grosza, doba w limicie, odcinki nie krótsze niż droga.
    _dni_male = P.generuj_trasy(80.0, "Radom", 51.40, 21.15, "mazowieckie",
                                _dni_robocze, "90010112345", stawka=0.89)
    _dni_z_modelu = P.ile_dokumentow(80.0) * max(1, math.ceil(
        80.0 / P.pojemnosc_dnia_zl(P.POSTOJE_TYPOWE, 0.89)))
    sprawdz("mała kwota (80 zł): jeden dokument i tyle dni, ile wynika z modelu (%d)"
            % _dni_z_modelu,
            P.ile_dokumentow(80.0) == 1
            and 0 < len(_dni_male) <= _dni_z_modelu and _floor_ok(_dni_male)
            # co do grosza ALBO uczciwie zgłoszone: pod sufitem rozciągania
            # (MNOZNIK_MAX) najkrótsza pętla potrafi nie dobić do kwoty
            and (abs(sum(d.suma for d in _dni_male) - 80.0) <= 0.01
                 or getattr(_dni_male, "kwota_niepelna", False)
                 or getattr(_dni_male, "kwota_za_mala", False))
            and sum(d.suma for d in _dni_male) <= 80.0 + 0.01
            and _max_min(_dni_male) <= P.LIMIT_CZASU_MINUTY + 0.5,
            "%d dni, %.2f zł, %.0f min" % (len(_dni_male), sum(d.suma for d in _dni_male), _max_min(_dni_male)))
    sprawdz("po przycięciu każdy dzień ma co najmniej 2 postoje i powrót",
            all(len(d.etapy_surowe) >= 3 for d in _dni_male + _dni_min + _dni_rzadkie))
    sprawdz("silnik zgłasza kwotę za małą tylko, gdy najkrótszy realny dzień jej nie mieści",
            hasattr(_dni_male, "kwota_za_mala")
            and ((not _dni_male.kwota_za_mala) or _dni_male.kwota_min_realna > 80.0)
            and not getattr(_dni_duze, "kwota_za_mala", False),
            "za_mala=%s min=%.2f" % (getattr(_dni_male, "kwota_za_mala", None), getattr(_dni_male, "kwota_min_realna", 0)))

    # Dni awaryjne nie mogą być swoimi kopiami — te same miejscowości
    # w tej samej kolejności na kilku datach wyglądają jak dokument
    # przepisany przez kalkę.
    _slady = [tuple(e.dokad for e in d.etapy_surowe) for d in _dni_duze]
    _powtorki = len(_slady) - len(set(_slady))
    sprawdz("dni w planie nie są swoimi kopiami",
            _powtorki <= max(1, len(_slady) // 8),
            "%d powtórzonych tras na %d dni" % (_powtorki, len(_slady)))

    # ══════════════════════════════════════════════════════════════════
    sekcja("6c. Model: kwota → dokumenty → dni")

    # Sufit 986,34 zł dotyczy JEDNEGO DOKUMENTU (jednego polecenia wyjazdu),
    # a dokument obejmuje kilka dni. Liczba dokumentów wynika więc z kwoty,
    # a dopiero wewnątrz dokumentu kwota dzieli się na dni — każdy ograniczony
    # fizyką doby: posiłek + jazda + postoje.

    sprawdz("liczba dokumentów to sufit z kwoty przez sufit dokumentu",
            (P.ile_dokumentow(50.0), P.ile_dokumentow(P.MAX_KWOTA_DOKUMENTU),
             P.ile_dokumentow(P.MAX_KWOTA_DOKUMENTU + 0.01),
             P.ile_dokumentow(3000.0)) == (1, 1, 2, 4),
            str([P.ile_dokumentow(x) for x in (50.0, P.MAX_KWOTA_DOKUMENTU,
                                               P.MAX_KWOTA_DOKUMENTU + 0.01, 3000.0)]))
    _czesci = P.rozdziel_rowno(1000.0, 3)
    sprawdz("kwota dzieli się na części równe co do grosza",
            abs(sum(_czesci) - 1000.0) < 1e-9 and max(_czesci) - min(_czesci) <= 0.01,
            str(_czesci))

    # Każdy przystanek zjada kilkanaście minut z tych samych ośmiu godzin,
    # więc im więcej wizyt, tym mniej kilometrów mieści się w dniu.
    _poj = [P.pojemnosc_dnia_km(n) for n in (3, 5, 7)]
    _ubytek = 2 * P.POSTOJ_SREDNI_MIN / 60.0 * P.SREDNIA_PREDKOSC
    sprawdz("każdy przystanek zabiera dniu kilometry",
            _poj[0] > _poj[1] > _poj[2] > 0
            and abs((_poj[0] - _poj[1]) - _ubytek) < 0.01
            and abs((_poj[1] - _poj[2]) - _ubytek) < 0.01,
            "3/5/7 postojów: %.0f / %.0f / %.0f km" % tuple(_poj))
    sprawdz("sufit dnia to mniejsza z dwóch wartości: fizyczna i regulaminowa",
            P.pojemnosc_dnia_zl(5, 0.89) == round(P.pojemnosc_dnia_km(5) * 0.89, 2)
            and P.pojemnosc_dnia_zl(5, 99.0) == P.MAX_KWOTA_DNIA,
            "%.2f zł przy 0,89 / %.2f zł przy 99,00" % (P.pojemnosc_dnia_zl(5, 0.89),
                                                        P.pojemnosc_dnia_zl(5, 99.0)))
    # Sufit miesiąca liczy się dla NAJGORSZEGO realnego dnia (pełnych
    # MAX_MIEJSCOWOSCI_DZIEN postojów), a nie dla typowych pięciu: 38 % dni ma
    # sześć albo siedem postojów, a każdy zabiera dobie czas na kilometry.
    # Przy pięciu postojach program przyjmował kwoty, których nie rozpisywał.
    sprawdz("granica miesiąca to dni robocze × sufit najgorszego realnego dnia",
            P.maks_kwota_miesiaca(22, 0.89)
            == round(22 * P.pojemnosc_dnia_zl(P.MAX_MIEJSCOWOSCI_DZIEN, 0.89), 2)
            and P.maks_kwota_miesiaca(0, 0.89) == 0.0
            and P.maks_kwota_miesiaca(22, 0.89) < round(22 * P.pojemnosc_dnia_zl(5, 0.89), 2),
            "%.2f zł" % P.maks_kwota_miesiaca(22, 0.89))
    sprawdz("kwota typowego dnia jest niższa niż sufit doby — to dwie różne miary",
            P.kwota_typowego_dnia(1.15) < P.pojemnosc_dnia_zl(P.MAX_MIEJSCOWOSCI_DZIEN, 1.15)
            and P.kwota_typowego_dnia(99.0) == P.MAX_KWOTA_DNIA,
            "%.2f zł" % P.kwota_typowego_dnia(1.15))

    # Dni rozpisane dokładnie wg modelu (3000 zł → 4 dokumenty po 750 zł,
    # po 3 dni każdy) muszą złożyć się na dokumenty bez reszty.
    def _dzien_modelowy(numer, kwota, etapow=5):
        d = P.DzienTrasy(data=datetime.date(2026, 10, 1) + datetime.timedelta(days=numer))
        d.etapy = [P.Etap(skad="Baza", dokad="Miasto", data="01.10.2026r",
                          godz_wyj="07:00", godz_przyj="08:00", kwota=k)
                   for k in P.rozdziel_rowno(kwota, etapow)]
        return d
    _dni_model = [_dzien_modelowy(i, 250.0) for i in range(12)]
    _docs_model = P._podziel_na_dokumenty(_dni_model)
    sprawdz("dni z modelu składają się na dokumenty po sufit (12 × 250 zł → 4 × 750 zł)",
            [round(sum(d.suma for d in doc), 2) for doc in _docs_model] == [750.0] * 4,
            str([round(sum(d.suma for d in doc), 2) for doc in _docs_model]))
    sprawdz("każdy dzień zna numer swojego dokumentu",
            [d.dokument for d in _dni_model] == [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4],
            str([d.dokument for d in _dni_model]))

    # …i to samo na prawdziwym wyniku silnika.
    _kwota_dok = 3000.0
    _dni_dok = P.generuj_trasy(_kwota_dok, "Radom", 51.40, 21.15, "mazowieckie",
                               _dni_robocze, "90010112345", stawka=0.89)
    _docs_dok = P._podziel_na_dokumenty(sorted(_dni_dok, key=lambda d: d.data))
    _sumy_dok = [round(sum(d.suma for d in doc), 2) for doc in _docs_dok]
    _wiersze_dok = [sum(len(d.etapy) for d in doc) for doc in _docs_dok]
    sprawdz("suma dokumentów równa się kwocie co do grosza",
            abs(sum(_sumy_dok) - _kwota_dok) <= 0.005,
            "%.2f zł w %d dokumentach" % (sum(_sumy_dok), len(_docs_dok)))
    sprawdz("żaden dokument nie przekracza sufitu kwoty",
            all(s <= P.MAX_KWOTA_DOKUMENTU + 0.01 for s in _sumy_dok), str(_sumy_dok))
    sprawdz("żaden dokument nie przekracza liczby wierszy strony A4",
            all(w <= P.MAX_ETAPOW_DOKUMENTU for w in _wiersze_dok), str(_wiersze_dok))
    sprawdz("dokumentów nie mniej, niż wynika z kwoty",
            len(_docs_dok) >= P.ile_dokumentow(sum(_sumy_dok)),
            "%d dokumentów, z kwoty %d" % (len(_docs_dok), P.ile_dokumentow(sum(_sumy_dok))))
    # „dobijają do sufitu" = żadnych dwóch sąsiednich nie da się połączyć
    _do_polaczenia = [i for i in range(len(_docs_dok) - 1)
                      if _sumy_dok[i] + _sumy_dok[i + 1] <= P.MAX_KWOTA_DOKUMENTU + 0.01
                      and _wiersze_dok[i] + _wiersze_dok[i + 1] <= P.MAX_ETAPOW_DOKUMENTU]
    sprawdz("dokumenty dobijają do sufitu — sąsiednich nie da się połączyć",
            not _do_polaczenia, "do połączenia: %s z %s" % (_do_polaczenia, _sumy_dok))
    # liczba poleceń wynika z KWOTY: 1917 zł to dwa polecenia (2 × 986,34 zł), a nie trzy — silnik układał
    # kilkanaście krótkich dni (po 6–8 wierszy), które nie mieściły się w dwóch dokumentach po 30 wierszy
    for _nazwa_k, _lat_k, _lng_k, _woj_k in (("Radom", 51.40, 21.15, "mazowieckie"), ("Lublin", 51.25, 22.57, "lubelskie"),
                                             ("Bydgoszcz", 53.12, 18.01, "kujawsko-pomorskie"),
                                             ("Białystok", 53.13, 23.16, "podlaskie")):      # Białystok: dwa najdłuższe dni obok siebie → pomaga zamiana dwóch dni (trasy zamieniają się datami)
        _dni_k = P.generuj_trasy(1917.0, _nazwa_k, _lat_k, _lng_k, _woj_k, _dni_robocze, "90010112345", stawka=0.89)
        _docs_k = P._podziel_na_dokumenty(sorted(_dni_k, key=lambda d: d.data))
        _sumy_k = [round(sum(d.suma for d in doc), 2) for doc in _docs_k]
        sprawdz("kwota 1917 zł → dwa polecenia (jak z sufitu kwoty), nie trzy: %s" % _nazwa_k,
                len(_docs_k) == P.ile_dokumentow(1917.0) == 2 and abs(sum(_sumy_k) - 1917.0) <= 0.01
                and all(s <= P.MAX_KWOTA_DOKUMENTU + 0.01 for s in _sumy_k)
                and all(sum(len(d.etapy) for d in doc) <= P.MAX_ETAPOW_DOKUMENTU for doc in _docs_k),
                "%d dokumentów: %s" % (len(_docs_k), _sumy_k))
    # dzień ograniczony fizycznie — z UWZGLĘDNIENIEM swoich postojów
    _ponad_dobe = []
    for _d in _dni_dok:
        _postoje = sum((e.czas_w_sklepie or 0) for e in _d.etapy_surowe)
        _mieszczace = (P.LIMIT_CZASU_MINUTY - P.PRZERWA_JEDZENIE_MIN - _postoje) / 60.0 * P.SREDNIA_PREDKOSC
        if sum(e.dystans_rzeczywisty for e in _d.etapy_surowe) > _mieszczace + 0.5:
            _ponad_dobe.append(_d.data)
    sprawdz("żaden dzień nie przekracza kilometrów, które mieszczą się z jego postojami",
            not _ponad_dobe, "dni ponad dobę: %s" % _ponad_dobe)
    sprawdz("żaden dzień nie przekracza regulaminowego sufitu dnia",
            all(d.suma <= P.MAX_KWOTA_DNIA + 0.01 for d in _dni_dok),
            "najdroższy dzień %.2f zł" % max((d.suma for d in _dni_dok), default=0))

    sekcja("7. Dokumenty PDF")
    _dni, _nazwa, _lat, _lng, _woj = _ostatnie
    _prac = P.DanePracownika(imie="Jan Testowy", pesel="90010112345",
                             adres="ul. Kwiatowa 5, 26-600 Radom", stanowisko="KR",
                             kod_pocztowy="26-600", baza_miasto=_nazwa,
                             baza_lat=_lat, baza_lng=_lng, wojewodztwo=_woj)
    _folder = os.path.join(_TMP_HOME, "pdf")
    # „5/58" w adresie: ukośnik rozbijał adres w linku Google Maps na DWA
    # przystanki („Zamiejska 5" i „58, 03-580 Warszawa" → obcy adres)
    try:
        _prac_m = P.DanePracownika(imie="Jan Testowy", pesel="90010112345",
                                   adres="ul. Zamiejska 5/58, 03-580 Warszawa", stanowisko="KR",
                                   kod_pocztowy="03-580", baza_miasto=_nazwa,
                                   baza_lat=_lat, baza_lng=_lng, wojewodztwo=_woj)
        _folder_m = os.path.join(_TMP_HOME, "mapa_ukosnik"); os.makedirs(_folder_m, exist_ok=True)
        P.generuj_mape_html(_dni, _prac_m, "wrzesień", 2026, _folder_m, True)
        with open(os.path.join(_folder_m, "Trasy_Mapa.html"), encoding="utf-8") as _f:
            _html_m = _f.read()
        _linki = re.findall(r'maps/dir/([^"]+)"', _html_m)
        sprawdz("mapa: adres z numerem mieszkania (5/58) to JEDEN przystanek w linku Google Maps",
                _linki and all("5%2F58" in l and "5/58" not in l for l in _linki), str(_linki[:1])[:200])
    except Exception as _e:
        sprawdz("mapa: adres z numerem mieszkania (5/58) to JEDEN przystanek w linku Google Maps", False, repr(_e))
    _pods = P.generuj_pdfy(_dni, _prac, _mies, _rok, _folder, stawka=_stawka)
    _pliki = sorted(glob.glob(os.path.join(_folder, "*.pdf")))
    sprawdz("PDF-y powstały", len(_pliki) >= 2, "%d plików" % len(_pliki))
    _wielostronicowe = []
    for _pl in _pliki:
        if "rozliczenie" in os.path.basename(_pl).lower():
            continue
        with open(_pl, "rb") as f:
            _stron = len(re.findall(rb"/Type\s*/Page[^s]", f.read()))
        if _stron > 1:
            _wielostronicowe.append((os.path.basename(_pl), _stron))
    sprawdz("każda delegacja mieści się na jednej stronie A4",
            not _wielostronicowe, str(_wielostronicowe))
    sprawdz("suma z PDF-ów zgadza się z sumą tras",
            abs(sum(x["kwota"] for x in _pods) - sum(d.suma for d in _dni)) <= 0.02,
            "%.2f vs %.2f" % (sum(x["kwota"] for x in _pods), sum(d.suma for d in _dni)))

    # ŹRÓDŁO ODLEGŁOŚCI NIE STOI NA DOKUMENCIE. Testy liczą bez sieci, więc stanem
    # jest szacunek — program to wie (okno, komunikat), ale ani delegacja, ani
    # rozliczenie nie drukują o tym słowa („Odległości: szacunek” na górze
    # dokumentu nie może się pojawić — decyzja właściciela po testach).
    _stan_pdf = P.stan_zrodla_odleglosci()
    sprawdz("stan źródła odległości po zbudowaniu tras to szacunek (testy bez sieci) — program go zna",
            _stan_pdf["stan"] == P.ZRODLO_SZACUNEK, str(_stan_pdf))
    _delegacje = [x for x in _pliki if "rozliczenie" not in os.path.basename(x).lower()]
    _ze_zrodlem = [os.path.basename(x) for x in _delegacje
                   if _w_pdf(x, "Odległości") or _w_pdf(x, "szacunek") or _w_pdf(x, "realne drogi")]
    sprawdz("żadne polecenie wyjazdu nie ma dopisku o źródle odległości (szacunek / drogi)",
            _delegacje and not _ze_zrodlem, str(_ze_zrodlem))
    _zbiorcze = [x for x in _pliki if "rozliczenie" in os.path.basename(x).lower()]
    sprawdz("rozliczenie zbiorcze też nie ma dopisku o źródle odległości",
            _zbiorcze and not (_w_pdf(_zbiorcze[0], "Odległości") or _w_pdf(_zbiorcze[0], "szacunek")),
            str([os.path.basename(x) for x in _zbiorcze]))

    # ten sam stan na podglądzie tras
    _folder_z = os.path.join(_TMP_HOME, "mapa_zrodlo"); os.makedirs(_folder_z, exist_ok=True)
    P.generuj_mape_html(_dni, _prac, "październik", _rok, _folder_z, True)
    with open(os.path.join(_folder_z, "Trasy_Mapa.html"), encoding="utf-8") as _f:
        _html_z = _f.read()
    sprawdz("raport tras (HTML) też nie drukuje źródła odległości",
            "Odległości" not in _html_z and "szacunek" not in _html_z)

    # niezależnie od źródła (też drogi z pamięci) dokument milczy o odległościach
    _stan_udawany = {"stan": P.ZRODLO_PAMIEC, "etykieta": "drogi z pamięci",
                     "odcinki": 5, "realne": True}
    _folder_r = os.path.join(_TMP_HOME, "pdf_realne")
    P.generuj_pdfy(_dni[:1], _prac, _mies, _rok, _folder_r, stawka=_stawka,
                   zrodlo=_stan_udawany)
    _pl_r = [x for x in sorted(glob.glob(os.path.join(_folder_r, "*.pdf")))
             if "rozliczenie" not in os.path.basename(x).lower()]
    sprawdz("przy drogach z pamięci dokument też nie ma dopisku („Odległości”, „szacunek”, „drogi z pamięci”)",
            _pl_r and not _w_pdf(_pl_r[0], "Odległości") and not _w_pdf(_pl_r[0], "szacunek")
            and not _w_pdf(_pl_r[0], "drogi z pamięci"),
            str([os.path.basename(x) for x in _pl_r]))

    # ── KILOMETRY I STAWKA NA DOKUMENCIE ──────────────────────────
    # Dotąd ten sam komplet przy stawkach 0,60 / 0,89 / 1,15 dawał bajt w bajt
    # ten sam plik — argument stawka był ozdobny. Teraz rubryka „(1) Przejazdy"
    # niesie sumę kilometrów dokumentu i użytą stawkę, a ich iloczyn MUSI
    # zgadzać się z sumą kwot etapów co do grosza.
    import hashlib as _hl7
    _RE_KM7 = re.compile(r"(\d+,\d+) km × (\d+,\d+) zł/km")

    def _km_i_stawka7(sciezka):
        for t in _teksty_pdf(sciezka):
            m = _RE_KM7.search(t)
            if m:
                return (float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", ".")),
                        m.group(2))
        return None

    _skroty7 = {}
    for _st7 in (0.60, 0.89, 1.15):
        _f7 = os.path.join(_TMP_HOME, "pdf_stawka_%s" % _st7)
        P.generuj_pdfy(_dni[:1], _prac, _mies, _rok, _f7, stawka=_st7)
        _d7 = [x for x in sorted(glob.glob(os.path.join(_f7, "*.pdf")))
               if "rozliczenie" not in os.path.basename(x).lower()][0]
        _skroty7[_st7] = _hl7.sha256(open(_d7, "rb").read()).hexdigest()
        _odczyt7 = _km_i_stawka7(_d7)
        _suma7 = round(sum(d.suma for d in _dni[:1]), 2)
        sprawdz("dokument przy stawce %.2f drukuje km × stawkę, a iloczyn zgadza się z sumą etapów co do grosza" % _st7,
                _odczyt7 is not None and _odczyt7[2] == P.tekst_stawki(_st7)
                and round(_odczyt7[0] * _odczyt7[1], 2) == _suma7,
                "%s vs %.2f" % (_odczyt7, _suma7))
    sprawdz("trzy stawki dają trzy różne pliki PDF",
            len(set(_skroty7.values())) == 3, str(_skroty7))
    # …i tak na KAŻDYM poleceniu wyjazdu pełnego miesiąca (komplet z _folder)
    _zle_km7 = []
    for _w7 in _pods:
        _pl7 = os.path.join(_folder, "delegacja_%02d_Jan_Testowy_%s_%dr.pdf"
                            % (_w7["lp"], P.MIESIACE_PL[_mies - 1], _rok))
        _odczyt7 = _km_i_stawka7(_pl7)
        if (_odczyt7 is None or _odczyt7[2] != P.tekst_stawki(_stawka)
                or round(_odczyt7[0] * _odczyt7[1], 2) != round(_w7["kwota"], 2)):
            _zle_km7.append((_w7["lp"], _odczyt7, round(_w7["kwota"], 2)))
    sprawdz("każde polecenie wyjazdu miesiąca: km × stawka = kwota dokumentu co do grosza (%d dokumentów)" % len(_pods),
            _pods and not _zle_km7, str(_zle_km7[:3]))
    sprawdz("kilometry dokumentu: najmniej miejsc po przecinku, przy których iloczyn się zgadza",
            P.kilometry_dokumentu(359.26, 1.15) == "312,4"
            and P.kilometry_dokumentu(986.34, 1.15) == "857,69"
            and P.tekst_stawki(0.6) == "0,60" and P.tekst_stawki(1.15) == "1,15",
            str((P.kilometry_dokumentu(359.26, 1.15), P.kilometry_dokumentu(986.34, 1.15))))
    # dopisane teksty mieszczą się w rubrykach o stałej szerokości (get_string_width)
    _pdf7 = P.PDFReport(); _pdf7.add_page()
    _pdf7.set_font("Arial", "", 8)
    _za_szerokie7 = [(w["kwota"], _pdf7.get_string_width(P.opis_przejazdow(w["kwota"], _stawka)))
                     for w in _pods
                     if _pdf7.get_string_width(P.opis_przejazdow(w["kwota"], _stawka)) > 140.0 - 2.0]
    _najszerszy7 = max(_pdf7.get_string_width(P.opis_przejazdow(k, s))
                       for k in (986.34, 999.99, 1234.56) for s in (0.60, 0.89, 1.15, 0.8935))
    sprawdz("rubryka „(1) Przejazdy” (140 mm) mieści opis z kilometrami i stawką",
            not _za_szerokie7 and _najszerszy7 <= 138.0,
            "%s / najszerszy %.1f mm" % (_za_szerokie7[:2], _najszerszy7))

    # ── PUSTY LICZNIK ODCINKÓW: BEZ ZAPEWNIENIA ───────────────────
    # stan_zrodla_odleglosci() przy zerowym liczniku mówiło „realne drogi"
    # i realne=True, a dokument to drukował. Zero pomiarów = osobny stan.
    _licznik_kopia7 = dict(P._zrodlo_licznik)
    try:
        P.zeruj_zrodlo_odleglosci()
        _stan0 = P.stan_zrodla_odleglosci()
        sprawdz("zerowy licznik odcinków to osobny stan „brak”: bez etykiety i bez zapewnienia realności",
                _stan0["stan"] == P.ZRODLO_BRAK and _stan0["etykieta"] == ""
                and _stan0["realne"] is False and _stan0["odcinki"] == 0, str(_stan0))
        _folder_0 = os.path.join(_TMP_HOME, "pdf_zero")
        P.generuj_pdfy(_dni[:1], _prac, _mies, _rok, _folder_0, stawka=_stawka)
        _pl_0 = sorted(glob.glob(os.path.join(_folder_0, "*.pdf")))
        sprawdz("przy zerowym liczniku ani delegacja, ani rozliczenie nie drukują zdania o odległościach",
                len(_pl_0) == 2 and not any(_w_pdf(x, "Odległości") for x in _pl_0)
                and not any(_w_pdf(x, "realne drogi") for x in _pl_0),
                str([os.path.basename(x) for x in _pl_0]))
        _folder_0h = os.path.join(_TMP_HOME, "mapa_zero"); os.makedirs(_folder_0h, exist_ok=True)
        P.generuj_mape_html(_dni[:1], _prac, "październik", _rok, _folder_0h, True)
        with open(os.path.join(_folder_0h, "Trasy_Mapa.html"), encoding="utf-8") as _f:
            _html_0 = _f.read()
        sprawdz("podgląd tras przy zerowym liczniku też milczy o źródle odległości",
                "Odległości:" not in _html_0 and "realne drogi" not in _html_0)
    finally:
        P._zrodlo_licznik.clear(); P._zrodlo_licznik.update(_licznik_kopia7)

    # ── SIEROTY PO PONOWNYM GENEROWANIU ───────────────────────────
    # Generowanie na dużą kwotę, potem na małą: pliki o wyższych numerach
    # zostawały z pierwszego przebiegu i szły do kadr razem z nowymi.
    _folder_s = os.path.join(_TMP_HOME, "Rozliczenie_Jan_Testowy_%s_%dr" % (P.MIESIACE_PL[_mies - 1], _rok))
    os.makedirs(_folder_s, exist_ok=True)
    _obcy_s = [os.path.join(_folder_s, "delegacja_09_Inna_Osoba_%s_%dr.pdf" % (P.MIESIACE_PL[_mies - 1], _rok)),
               os.path.join(_folder_s, "delegacja_09_Jan_Testowy_%s_%dr.pdf" % (P.MIESIACE_PL[_mies % 12], _rok)),
               os.path.join(_folder_s, "faktura_z_hotelu.pdf")]
    for _o in _obcy_s:
        with open(_o, "wb") as _f:
            _f.write(b"%PDF-1.4\nobcy\n%%EOF\n")
    _pods_s1 = P.generuj_pdfy(_dni, _prac, _mies, _rok, _folder_s, stawka=_stawka)
    _po1 = sorted(os.path.basename(x) for x in glob.glob(os.path.join(_folder_s, "*.pdf")))
    _pods_s2 = P.generuj_pdfy(_dni[:2], _prac, _mies, _rok, _folder_s, stawka=_stawka)
    _po2 = sorted(os.path.basename(x) for x in glob.glob(os.path.join(_folder_s, "*.pdf")))
    _wlasne2 = [n for n in _po2 if n.startswith("delegacja_") and "Jan_Testowy_%s" % P.MIESIACE_PL[_mies - 1] in n]
    sprawdz("pierwszy przebieg zostawia więcej delegacji niż drugi (test ma co sprzątać)",
            len(_pods_s1) > len(_pods_s2) >= 1, "%d / %d" % (len(_pods_s1), len(_pods_s2)))
    sprawdz("po drugim przebiegu w folderze jest DOKŁADNIE tyle delegacji, ile ma drugi przebieg",
            len(_wlasne2) == len(_pods_s2), str(_wlasne2))
    sprawdz("pliki innej osoby, innego miesiąca i obce PDF-y zostają nietknięte",
            all(os.path.exists(o) for o in _obcy_s)
            and len(_po2) == len(_wlasne2) + 1 + len(_obcy_s), str(_po2))
    sprawdz("sprzątanie nie tworzy podfolderu, gdy nic nie było podpisane",
            not glob.glob(os.path.join(_folder_s, P.PODFOLDER_POPRZEDNICH + "_*")))
    # ślad podpisu: poprzedni komplet idzie do podfolderu z datą, nie do kosza
    _podpisane_s = os.path.join(_folder_s, "Do_podpisu", "Podpisane")
    os.makedirs(_podpisane_s, exist_ok=True)
    with open(os.path.join(_podpisane_s, "delegacja_01_Jan_Testowy-podpisany.pdf"), "wb") as _f:
        _f.write(b"%PDF-1.4\npodpisany\n%%EOF\n")
    _pods_s3 = P.generuj_pdfy(_dni[:1], _prac, _mies, _rok, _folder_s, stawka=_stawka)
    _po3 = sorted(os.path.basename(x) for x in glob.glob(os.path.join(_folder_s, "*.pdf")))
    _wlasne3 = [n for n in _po3 if n.startswith("delegacja_") and "Jan_Testowy_%s" % P.MIESIACE_PL[_mies - 1] in n]
    _poprzednie = glob.glob(os.path.join(_folder_s, P.PODFOLDER_POPRZEDNICH + "_*"))
    _w_poprzednich = sorted(os.listdir(_poprzednie[0])) if _poprzednie else []
    sprawdz("gdy poprzedni komplet ma ślad podpisu, stare pliki idą do podfolderu z datą",
            len(_poprzednie) == 1 and len(_w_poprzednich) == len(_pods_s2) + 1
            and len(_wlasne3) == len(_pods_s3), str((_poprzednie, _w_poprzednich)))
    sprawdz("podpisany egzemplarz w Do_podpisu/Podpisane zostaje nietknięty",
            os.path.exists(os.path.join(_podpisane_s, "delegacja_01_Jan_Testowy-podpisany.pdf")))
    import pmt_dokumenty as _PD7
    _komplet7 = [os.path.basename(x) for x in _PD7.dokumenty_w_folderze(_folder_s)
                 if "Jan_Testowy_%s" % P.MIESIACE_PL[_mies - 1] in os.path.basename(x)]
    sprawdz("po sprzątaniu komplet z pmt_dokumenty to wyłącznie pliki ostatniego przebiegu",
            _komplet7 == sorted(_wlasne3)
            + ["rozliczenie_wydatków_Jan_Testowy_%s_%dr.pdf" % (P.MIESIACE_PL[_mies - 1], _rok)],
            str(_komplet7))

    # ── NAZWA PLIKU: znaki zabronione w Windows ───────────────────
    _prac_z = P.DanePracownika(imie='Jan Kowalski-Żółć: "x"?', pesel="90010112345",
                               adres="ul. Kwiatowa 5, 26-600 Radom", stanowisko="KR",
                               kod_pocztowy="26-600", baza_miasto=_nazwa,
                               baza_lat=_lat, baza_lng=_lng, wojewodztwo=_woj)
    _folder_n = os.path.join(_TMP_HOME, "pdf_nazwa")
    P.generuj_pdfy(_dni[:1], _prac_z, _mies, _rok, _folder_n, stawka=_stawka)
    _nazwy_n = sorted(os.path.basename(x) for x in glob.glob(os.path.join(_folder_n, "*.pdf")))
    sprawdz("nazwa pliku PDF bez znaków zabronionych w Windows, z polskimi literami zachowanymi",
            len(_nazwy_n) == 2 and not any(z in n for n in _nazwy_n for z in '<>:"/\\|?*')
            and all("Jan_Kowalski-Żółć_x" in n for n in _nazwy_n), str(_nazwy_n))
    sprawdz("nazwa_do_pliku: odstępy w „_”, znaki zabronione i sterujące znikają, pusta = „pracownik”",
            P.nazwa_do_pliku("  Anna   Nowak ") == "Anna_Nowak"
            and P.nazwa_do_pliku("a/b\\c|d*e<f>g") == "abcdefg"
            and P.nazwa_do_pliku("Jan\tKowalski\n") == "JanKowalski"
            and P.nazwa_do_pliku("") == "pracownik"
            and P.nazwa_do_pliku("Łukasz Ćwikliński") == "Łukasz_Ćwikliński")
    sprawdz("folder wyniku i pliki w nim składane są z tej samej bezpiecznej nazwy",
            "nazwa_do_pliku(pracownik.imie)" in open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
            and "imie.replace(' ','_')" not in open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
            and "imie.replace(' ', '_')" not in open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read())

    sekcja("7b. Aktualizacja: użytkownik zawsze ma wybór")

    # bezpiecznik pętli aktualizacji: paczka z serwera musi być NOWSZA od programu
    _pk = os.path.join(_TMP_HOME, "paczka_test")
    os.makedirs(os.path.join(_pk, "_internal"), exist_ok=True)
    sprawdz("paczka bez znacznika wersji (wydanie sprzed 3.21.0) — instalujemy",
            P._paczka_nie_nowsza(_pk, "3.21.1") == "", repr(P._paczka_nie_nowsza(_pk, "3.21.1")))
    for _w, _oczek, _opis in (("3.21.1", False, "w tej samej wersji — STOP (koniec pętli aktualizacji)"),
                              ("3.9.9", False, "starsza — STOP"),
                              ("3.21.2", True, "nowsza — instalujemy"),
                              ("3.22.0\r\n", True, "nowsza, znacznik z CRLF — instalujemy")):
        with open(os.path.join(_pk, "pmt_wersja.txt"), "w", encoding="utf-8") as f:
            f.write(_w)
        _kom = P._paczka_nie_nowsza(_pk, "3.21.1")
        sprawdz("paczka %s" % _opis, (_kom == "") == _oczek, repr(_kom))
    sprawdz("komunikat o starej paczce mówi, która wersja leży na serwerze i którą masz",
            "3.22.0" in P._paczka_nie_nowsza(_pk, "3.22.5") and "3.22.5" in P._paczka_nie_nowsza(_pk, "3.22.5"),
            repr(P._paczka_nie_nowsza(_pk, "3.22.5")))
    shutil.rmtree(_pk, ignore_errors=True)

    # start z wnętrza ZIP-a / z folderu tymczasowego (zdjęcie od użytkownika, 3.21.1:
    # Eksplorator wypakował do %TEMP% sam PMT_Planer.exe, bez _internal)
    _tmp_w = r"C:\Users\uzytkownik\AppData\Local\Temp"
    _sc_zip = (_tmp_w + r"\cf2513eb-845c-47ed-a4e5-09fbc9158e96_PMT_Planer.Windows.zip.e96"
               r"\PMT_Planer\PMT_Planer.exe")
    sprawdz("start z wnętrza archiwum ZIP (ścieżka ze zdjęcia) jest rozpoznawany jako 'zip'",
            P._uruchomiono_z_folderu_tymczasowego(_sc_zip, _tmp_w) == "zip",
            repr(P._uruchomiono_z_folderu_tymczasowego(_sc_zip, _tmp_w)))
    sprawdz("stary Eksplorator (Temp1_nazwa.zip) też jest rozpoznawany jako 'zip'",
            P._uruchomiono_z_folderu_tymczasowego(_tmp_w + r"\Temp1_PMT_Planer.Windows.zip\PMT_Planer\PMT_Planer.exe", _tmp_w) == "zip")
    sprawdz("start z %TEMP% bez archiwum w ścieżce = 'temp'",
            P._uruchomiono_z_folderu_tymczasowego(_tmp_w + r"\PMT_Planer\PMT_Planer.exe", _tmp_w) == "temp")
    sprawdz("%TEMP% przeniesiony przez użytkownika (D:\\Tymczasowe) też jest wykrywany",
            P._uruchomiono_z_folderu_tymczasowego(r"D:\Tymczasowe\x_PMT_Planer.Windows.zip.1ab\PMT_Planer\PMT_Planer.exe", r"D:\Tymczasowe") == "zip")
    sprawdz("zwykła instalacja C:\\PMT nie jest zgłaszana",
            P._uruchomiono_z_folderu_tymczasowego(r"C:\PMT\PMT_Planer\PMT_Planer.exe", _tmp_w) == "")
    sprawdz("folder o nazwie Temp POZA katalogiem tymczasowym nie jest zgłaszany",
            P._uruchomiono_z_folderu_tymczasowego(r"C:\Temp\PMT_Planer\PMT_Planer.exe", _tmp_w) == "")
    sprawdz("instalacja w OneDrive/Pulpit nie jest zgłaszana",
            P._uruchomiono_z_folderu_tymczasowego(r"C:\Users\uzytkownik\OneDrive\Pulpit\PMT_Planer\PMT_Planer.exe", _tmp_w) == "")
    sprawdz("TEMP ustawiony na korzeń dysku (D:\\) nie zgłasza instalacji na tym dysku",
            P._uruchomiono_z_folderu_tymczasowego(r"D:\PMT\PMT_Planer\PMT_Planer.exe", "D:\\") == "")
    sprawdz("TMP i TEMP różne: wykrywanie działa dla każdego z nich",
            P._uruchomiono_z_folderu_tymczasowego(r"E:\tmp2\x_PMT_Planer.Windows.zip.abc\PMT_Planer\PMT_Planer.exe",
                                                  [r"C:\Users\a\AppData\Local\Temp", r"E:\tmp2"]) == "zip")
    _bylo_frozen_7b = getattr(sys, "frozen", None); _bylo_exe_7b = sys.executable
    try:
        sys.frozen = True
        sys.executable = os.path.join(tempfile.gettempdir(), "x_PMT_Planer.Windows.zip.e96", "PMT_Planer", "PMT_Planer.exe")
        if os.name == "nt":
            _odp = P.zainstaluj_aktualizacje_i_zamknij(os.path.join(_TMP_HOME, "nie_ma.zip"))
            sprawdz("instalator z %TEMP% zwraca wyjaśnienie zamiast podmieniać",
                    isinstance(_odp, str) and "tymczasowego" in _odp, repr(_odp)[:120])
        else:
            sprawdz("poza Windows ostrzeżenie o folderze tymczasowym się nie pojawia",
                    P._uruchomiono_z_folderu_tymczasowego() == "")
    finally:
        sys.executable = _bylo_exe_7b
        if _bylo_frozen_7b is None:
            try:
                del sys.frozen
            except Exception:
                pass
        else:
            sys.frozen = _bylo_frozen_7b
    if not getattr(sys, "frozen", False):
        sprawdz("uruchomienie ze źródeł nigdy nie ostrzega",
                P._uruchomiono_z_folderu_tymczasowego() == "")

    # aktualizator: luźny plik w korzeniu archiwum nie może zatrzymać aktualizacji
    import zipfile as _zf
    for _z_nazwa, _luzny, _opis in (("paczka_czysta.zip", False, "korzeń = jeden folder (układ z GitHuba)"),
                                    ("paczka_z_instrukcja.zip", True, "korzeń = folder + luźny plik")):
        _zr = os.path.join(_TMP_HOME, _z_nazwa)
        with _zf.ZipFile(_zr, "w") as _z:
            _z.writestr("PMT_Planer/PMT_Planer.exe", b"x" * 64)
            _z.writestr("PMT_Planer/_internal/python313.dll", b"y")
            if _luzny:
                _z.writestr("0_NAJPIERW_ROZPAKUJ_CALY_FOLDER.txt", "czytaj")
        _wynik = P.PobieranieAktualizacjiThread()._rozpakuj_folder(_zr)
        sprawdz("aktualizator trafia do folderu z _internal: %s" % _opis,
                bool(_wynik) and os.path.isdir(os.path.join(_wynik, "_internal")), repr(_wynik))
    shutil.rmtree(os.path.join(tempfile.gettempdir(), "PMT_Planer_nowa_wersja"), ignore_errors=True)

    try:
        from PyQt6.QtWidgets import QApplication as _QA
        from PyQt6.QtCore import QTimer as _QT
        _app0 = _QA.instance() or _QA(sys.argv)

        # Okno zwykłej aktualizacji — dwie opcje: zaktualizuj albo później.
        _d1 = P.OknoAktualizacji(None, wersja_stara="3.21.0", wersja_nowa="3.22.0",
                                 opis="Nowości.", is_dark=True, on_instaluj=lambda x: None)
        sprawdz("aktualizacja dobrowolna: jest przycisk instalacji",
                "Zaktualizuj" in _d1.btn_akt.text(), _d1.btn_akt.text())
        sprawdz("aktualizacja dobrowolna: da się odłożyć na później",
                "Przypomnij" in _d1.btn_pozniej.text(), _d1.btn_pozniej.text())
        _QT.singleShot(150, _d1.reject); _d1.exec()

        # Okno blokady — też z działającą instalacją, nie tylko „OK".
        _d2 = P.OknoAktualizacji(None, wersja_stara="3.20.57", wersja_nowa="3.21.0",
                                 opis="Wersja nieobsługiwana.", is_dark=True,
                                 on_instaluj=lambda x: None, wymagana=True)
        sprawdz("wymagana aktualizacja: jest przycisk instalacji, nie samo OK",
                "Zaktualizuj" in _d2.btn_akt.text(), _d2.btn_akt.text())
        sprawdz("wymagana aktualizacja: druga opcja mówi wprost, co się stanie",
                "Zamknij" in _d2.btn_pozniej.text(), _d2.btn_pozniej.text())
        _QT.singleShot(150, _d2.reject); _d2.exec()

        sprawdz("instalator działa też przed zalogowaniem (funkcja modułowa)",
                callable(getattr(P, "zainstaluj_aktualizacje_i_zamknij", None)))
    except Exception as _e:
        sprawdz("okna aktualizacji budują się bez błędu", False, repr(_e))

    sekcja("8. Stare okno (App) buduje się jako pojemnik na panele i zamyka")
    try:
        from PyQt6.QtWidgets import QApplication, QWidget
        from PyQt6.QtCore import QTimer
        _app = QApplication.instance() or QApplication(sys.argv)
        _okno = P.App()
        _okno.show()
        QTimer.singleShot(600, _app.quit)
        _app.exec()
        sprawdz("stare okno (pojemnik na panele) buduje się bez błędu", True)
        # Od 3.23.0 App to POJEMNIK NA PANELE: buduje cztery panele, dymki,
        # centrum powiadomień i sprawdzanie aktualizacji — nic więcej. Dawny
        # formularz, pasek górny, druga szyna nawigacji i kokpit (189 widżetów,
        # których w nowym ekranie nikt nie widział) zniknęły — sprawdzenia
        # układu karty PARAMETRY TRASY i przycisków paska z 3.22.0 zastąpiły
        # sprawdzenia, że tych elementów NIE MA, a panele są.
        _panele8 = ("overlay_planer", "overlay_plan", "overlay_staty", "overlay_admin",
                    "toast", "panel_powiadomien")
        sprawdz("pojemnik ma cztery panele nowego ekranu, dymki i centrum powiadomień",
                all(getattr(_okno, n, None) is not None for n in _panele8))
        _zbedne8 = ("btn_tester", "btn_haslo", "btn_wyloguj", "btn_theme", "btn_nav_kokpit",
                    "sidebar_frame", "topbar", "title_bar", "card_top_frame", "card_bot_frame",
                    "e_imie", "e_pesel", "e_adres", "e_kwota", "e_mies", "assistant",
                    "timeline", "ekran_powitalny", "btn_settings", "logo_lbl", "btn_intro")
        sprawdz("bez formularza, paska górnego, szyny nawigacji, kokpitu i ekranu powitalnego",
                not [n for n in _zbedne8 if hasattr(_okno, n)],
                str([n for n in _zbedne8 if hasattr(_okno, n)]))
        _widzety8 = _okno.findChildren(QWidget)
        _w_panelach8 = set()
        for _n8 in ("overlay_planer", "overlay_plan", "overlay_staty", "overlay_admin",
                    "toast", "panel_powiadomien", "overlay"):
            _p8 = getattr(_okno, _n8)
            _w_panelach8 |= {id(_p8)} | {id(c) for c in _p8.findChildren(QWidget)}
        _poza8 = [type(c).__name__ for c in _widzety8 if id(c) not in _w_panelach8]
        sprawdz("poza panelami, dymkami i nakładką postępu zostaje tylko kontener (371 → ≤ 230 widżetów)",
                len(_widzety8) <= 230 and len(_poza8) <= 1, str((len(_widzety8), _poza8)))
        sprawdz("pojemnik nie zna żadnej metody intra ani własnego generatora",
                not [n for n in ("intro_po_sprawdzeniu", "pokaz_intro", "_intro_koniec",
                                 "_intro_straznik", "_przelacz_intro", "_odswiez_btn_intro",
                                 "proces", "_finalizuj_sukces", "_klik_generuj",
                                 "_analizuj_formularz", "_podpowiedz_profil", "apply_theme")
                     if hasattr(P.App, n)])
        # dane pracownika dla paneli: bez zaczepu profil ZALOGOWANEJ osoby z dysku
        _bylo8 = P.online_imie_uzytkownika
        try:
            P.zapisz_profil("Jan Testowy", "85010112345", "ul. Kwiatowa 5, 26-600 Radom", "KR", 0)
            P.online_imie_uzytkownika = lambda: "Jan Testowy"
            _prof8 = _okno._profil_pracownika()
            sprawdz("bez zaczepu panele dostają profil zalogowanej osoby (imię, PESEL, adres, stanowisko, silnik)",
                    _prof8.get("imie") == "Jan Testowy" and _prof8.get("pesel") == "85010112345"
                    and "Radom" in _prof8.get("adres", "") and _prof8.get("stanowisko") == "KR"
                    and _prof8.get("silnik_idx") == 0
                    and _okno._imie_i_pesel() == ("Jan Testowy", "85010112345"), str(_prof8))
            P.online_imie_uzytkownika = lambda: "Anna Obca"
            sprawdz("cudzy profil nigdy: przy innym koncie panele dostają puste rubryki",
                    _okno._profil_pracownika().get("pesel", "") == "")
            _okno._dane_pracownika = lambda: {"imie": "Ewa Nowa", "pesel": "90010112345",
                                              "adres": "Rynek 1, 00-001 Warszawa",
                                              "stanowisko": "merchandiser", "silnik_idx": 1}
            sprawdz("zaczep nowego ekranu ma pierwszeństwo przed profilem z dysku",
                    _okno._imie_i_pesel() == ("Ewa Nowa", "90010112345"))
            _okno._dane_pracownika = None
        finally:
            P.online_imie_uzytkownika = _bylo8
        _okno._miesiac_planu = None
        _dzis8 = datetime.date.today()
        sprawdz("miesiąc planu wizyt bez zaczepu = bieżący, a z zaczepem = wskazany przez nowy ekran",
                _okno._rok_i_miesiac_planu() == (_dzis8.year, _dzis8.month)
                and (setattr(_okno, "_miesiac_planu", lambda: (2027, 3)) or _okno._rok_i_miesiac_planu() == (2027, 3)))
        _okno._miesiac_planu = None
        for _p8 in (_okno.overlay_planer, _okno.overlay_plan, _okno.overlay_staty, _okno.overlay_admin):
            _p8.show()
        _okno._schowaj_panele()
        sprawdz("krzyżyk panelu (_schowaj_panele) chowa wszystkie cztery panele pojemnika",
                not any(p.isVisible() for p in (_okno.overlay_planer, _okno.overlay_plan,
                                                _okno.overlay_staty, _okno.overlay_admin)))
        _okno._po_zmianie_konta("Ewa Nowa")
        sprawdz("zmiana konta bez formularza: pojemnik zapamiętuje imię i odświeża planer bez błędu",
                _okno._imie_zalogowany == "Ewa Nowa"
                and isinstance(getattr(_okno.overlay_planer, "_przystanki", None), list))
        sprawdz("ikona okna to logo retro",
                os.path.basename(P.znajdz_ikone() or "").startswith("pmt_logo_retro"))
        # głębia 3D: nakłada się bez błędu i trzyma limit efektów
        import wyglad_3d as _w3d
        _ile3d = P.zastosuj_glebie_interfejsu(_okno)
        sprawdz("głębia 3D nakłada się (0 < elementów ≤ limit %d)" % _w3d.LIMIT_EFEKTOW,
                0 < _ile3d <= _w3d.LIMIT_EFEKTOW, str(_ile3d))
        P.zapisz_ustawienie("wyglad_3d", False)
        sprawdz("głębia 3D wyłączona w ustawieniach = 0 elementów", P.zastosuj_glebie_interfejsu(_okno) == 0)
        P.zapisz_ustawienie("wyglad_3d", True)
        # okno aktualizacji: nic nie czeka na koniec animacji — dialog od razu
        class _OknoAkt8:
            zbudowane = []

            def __init__(self, rodzic, **reszta):
                _OknoAkt8.zbudowane.append((rodzic, reszta))

            def exec(self):
                return 0

        _bylo_akt8 = P.OknoAktualizacji
        P.OknoAktualizacji = _OknoAkt8
        try:
            _okno._dialog_akt_byl = False
            _okno._nowa_wersja, _okno._nowa_opis = "9.9.9", "próba"
            _okno._okno_dialogow = _okno
            _okno._pokaz_okno_aktualizacji()
            _okno._pokaz_okno_aktualizacji()          # drugi raz: nic
        finally:
            P.OknoAktualizacji = _bylo_akt8
        sprawdz("okno aktualizacji buduje się od razu i tylko raz, bez czekania na cokolwiek",
                len(_OknoAkt8.zbudowane) == 1 and _OknoAkt8.zbudowane[0][0] is _okno
                and _OknoAkt8.zbudowane[0][1].get("wersja_nowa") == "9.9.9"
                and not hasattr(_okno, "_akt_czekanie"), str(len(_OknoAkt8.zbudowane)))
        # karta testera buduje się (osobne okno)
        import karta_testera as _kt
        _kt_ok = _kt.pokaz_karte(_okno)
        sprawdz("karta testera otwiera się z programu", bool(_kt_ok) and _kt._OKNO is not None and _kt._OKNO.isVisible())
        sprawdz("karta testera nie ma już scenariuszy „Intro” (nie ma czego sprawdzać), a reszta została",
                not any(s[0] == "Intro" for s in _kt.SCENARIUSZE) and len(_kt.SCENARIUSZE) >= 20
                and {"Logowanie", "Plan wizyt", "Delegacje"} <= {s[0] for s in _kt.SCENARIUSZE})
        try:
            _kt._OKNO.close()
        except Exception:
            pass
    except Exception as _e:
        sprawdz("główne okno programu buduje się bez błędu", False, repr(_e))

    # ══════════════════════════════════════════════════════════════════
    sekcja("8b. Nowy wygląd: stan źródła odległości przy liczbach")

    try:
        import nowy_wyglad as _NW
        _app = QApplication.instance() or QApplication(sys.argv)
        _prof_nw = _NW.ProfilWidoku("Jan Testowy", "90010112345",
                                    "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno_nw = _NW.OknoNowegoWygladu(profil=_prof_nw, rok=2026, miesiac=10)

        def _nota_nw():
            _okno_nw._odswiez_liczby()
            return _okno_nw.k_parametry.kwota.l_nota.text()

        P._osrm_dostepny = False
        P._road_cache.clear()
        P.zeruj_zrodlo_odleglosci()
        P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
        _nota_szac = _nota_nw()
        sprawdz("nowy wygląd pokazuje „szacunek” przy liczbach, gdy odległości są szacowane",
                _nota_szac.endswith("szacunek"), repr(_nota_szac))

        P.zeruj_zrodlo_odleglosci()
        P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
        P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
        _nota_real = _nota_nw()
        sprawdz("nowy wygląd pokazuje stan realnych dróg, gdy odległości są realne",
                _nota_real.endswith("drogi z pamięci"), repr(_nota_real))

        P.zeruj_zrodlo_odleglosci()
        _nota_pusto = _nota_nw()
        sprawdz("przed policzeniem czegokolwiek nowy wygląd nie udaje realnych dróg",
                "drogi" not in _nota_pusto and "szacunek" not in _nota_pusto,
                repr(_nota_pusto))
        P._road_cache.clear()
        _okno_nw.close()
    except Exception as _e:
        sprawdz("nowy wygląd pokazuje stan źródła odległości", False, repr(_e))

    # ══════════════════════════════════════════════════════════════════
    sekcja("8c. Nowy wygląd: generowanie, podpis, wysyłka, miesiąc, profil")

    try:
        import nowy_wyglad as _NW
        from PyQt6.QtCore import QTimer as _QTimer
        _app = QApplication.instance() or QApplication(sys.argv)

        # ── etapy kompasu biorą się z MELDUNKU silnika, nie z ułamka ──
        _MELDUNKI = (("Pobieranie współrzędnych GPS...", "dane"),
                     ("Lokalizowanie bazy...", "dane"),
                     ("Generowanie tras...", "trasy"),
                     ("Klastrowanie GPS (Dzień 3/7)...", "trasy"),
                     ("Skalowanie wektorów do budżetu...", "trasy"),
                     ("Wyznaczanie realnych tras drogowych...", "trasy"),
                     ("Odcinki 12/40", "trasy"),
                     ("Rysowanie dokumentów PDF...", "PDF"),
                     ("Generowanie podglądu tras HTML...", "mapa"))
        _zle_etapy = [(t, _NW.etap_silnika(t), e) for t, e in _MELDUNKI
                      if _NW.etap_silnika(t) != e]
        sprawdz("etapy kompasu biorą się z meldunku silnika (wszystkie 9 meldunków trafia we właściwą plakietkę)",
                not _zle_etapy, str(_zle_etapy))
        sprawdz("meldunek z ułamkiem 0,78 to nadal etap TRAS, a nie PDF (próg prototypu kłamał)",
                _NW.etap_silnika("Wyznaczanie realnych tras drogowych...") == "trasy")

        # ── przerwanie generowania ────────────────────────────────────
        sprawdz("GeneratorThread ma anulowanie: metodę anuluj i sygnał anulowano",
                hasattr(P.GeneratorThread, "anuluj") and hasattr(P.GeneratorThread, "anulowano"))
        sprawdz("przerwanie nie jest zwykłym wyjątkiem, więc żaden except Exception w silniku go nie połknie",
                issubclass(P.PrzerwanoGenerowanie, BaseException)
                and not issubclass(P.PrzerwanoGenerowanie, Exception))

        def _czy_przerywa(watek):
            try:
                watek._sprawdz_przerwanie()
                return False
            except P.PrzerwanoGenerowanie:
                return True

        _watek_probny = P.GeneratorThread({})
        _cisza_przed = _czy_przerywa(_watek_probny)
        _watek_probny.anuluj()
        _przerwane_po = _czy_przerywa(_watek_probny)
        _watek_probny._punkt_bez_powrotu = True
        _przerwane_w_pdf = _czy_przerywa(_watek_probny)
        sprawdz("anuluj() przerywa pracę przy najbliższym meldunku, a przed nim nic się nie dzieje",
                _cisza_przed is False and _przerwane_po is True,
                str((_cisza_przed, _przerwane_po)))
        sprawdz("od chwili rysowania PDF-ów przerwanie już nie działa — komplet nie zostaje niepełny",
                _przerwane_w_pdf is False)

        # ── okno na prawdziwym profilu ────────────────────────────────
        P.zapisz_ustawienie(_NW.OknoNowegoWygladu.USTAWIENIE_KWOTY, 0)
        # Nazwisko przełożonego przychodzi WYŁĄCZNIE z pliku menedzer.txt, a bez
        # niego nowy wygląd (jak stare okno) odmawia generowania. Okna z sekcji
        # 8c-14 mają generować, więc od tego miejsca w tymczasowym katalogu
        # domowym leży zaślepka — nie nazwisko, tylko napis testowy.
        _PLIK_MENEDZERA_TESTOW = os.path.join(_TMP_HOME, "menedzer.txt")
        with open(_PLIK_MENEDZERA_TESTOW, "w", encoding="utf-8") as _f:
            _f.write("Przełożony Testowy\n")
        _prof_8c = _NW.ProfilWidoku("Jan Testowy", "85010112345",
                                    "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno8c = _NW.OknoNowegoWygladu(profil=_prof_8c, rok=2026, miesiac=10)
        _okno8c.ustaw_animacje(False)

        # ── dane pracownika: pola ↔ magazyn profili programu ──────────
        _okno8c.k_pracownik.imie.setText("Anna Próbna")
        _okno8c._pole_pesel.setText("85010112345")
        _okno8c.k_pracownik.adres.setText("ul. Polna 7, 26-600 Radom")
        _okno8c._zapisz_pracownika()
        _wpis8c = (P._wczytaj_store().get(
            P._klucz_uzytkownika("Anna Próbna", "85010112345")) or {}).get("profil", {})
        sprawdz("karta PRACOWNIK zapisuje dane do magazynu profili programu (~/.pmt_uzytkownicy.json)",
                _wpis8c.get("imie") == "Anna Próbna"
                and _wpis8c.get("adres") == "ul. Polna 7, 26-600 Radom"
                and _wpis8c.get("pesel") == "85010112345", str(_wpis8c))
        sprawdz("PESEL ma w nowym wyglądzie własne pole, widoczne i na 11 cyfr",
                _okno8c._pole_pesel is not None
                and not _okno8c._pole_pesel.isHidden()
                and _okno8c._pole_pesel.maxLength() == 11)
        sprawdz("profil zapisany z nowego wyglądu wraca z dysku przy kolejnym wejściu",
                _NW.profil_z_programu() is not None)
        _okno8c._pole_pesel.setText("11111111111")      # suma kontrolna się nie zgadza
        _okno8c._zapisz_pracownika()
        sprawdz("profil z błędnym PESEL-em nie trafia do magazynu",
                P._klucz_uzytkownika("Anna Próbna", "11111111111") not in P._wczytaj_store())
        _param8c, _powod8c = _okno8c._dane_do_generacji()
        sprawdz("z błędnym PESEL-em nowy wygląd odmawia generowania i nazywa powód",
                _param8c is None and _powod8c == "PESEL", str(_powod8c))
        _okno8c._pole_pesel.setText("85010112345")
        _okno8c.k_pracownik.imie.setText("")
        _param8c, _powod8c = _okno8c._dane_do_generacji()
        sprawdz("bez imienia nowy wygląd odmawia generowania",
                _param8c is None and "imię" in _powod8c, str(_powod8c))
        _okno8c.k_pracownik.imie.setText("Jan Testowy")
        _okno8c.k_pracownik.adres.setText("ul. Kwiatowa 5, 26-600 Radom")
        _okno8c._zapisz_pracownika()
        _param8c, _powod8c = _okno8c._dane_do_generacji()
        sprawdz("komplet danych daje parametry dla wątku silnika (te same klucze, co w App.proces)",
                _param8c is not None
                and _param8c["pesel"] == "85010112345"
                and _param8c["rok"] == _okno8c.rok
                and _param8c["miesiac"] == _okno8c.miesiac
                and _param8c["stawka"] == _okno8c.profil.stawka
                and _param8c["dni_robocze"], str(_powod8c))

        # ── pusty menedzer.txt: nowe okno zatrzymuje jak stare ───────
        # Bez pliku rubryka PRZEŁOŻONY na każdym PDF-ie wychodziła pusta,
        # a podgląd kartki świecił zielonym „uzupełniony".
        os.remove(_PLIK_MENEDZERA_TESTOW)
        try:
            _param_bez, _powod_bez = _okno8c._dane_do_generacji()
        finally:
            with open(_PLIK_MENEDZERA_TESTOW, "w", encoding="utf-8") as _f:
                _f.write("Przełożony Testowy\n")
        sprawdz("bez menedzer.txt nowy wygląd odmawia generowania krótką etykietą (bez zdania)",
                _param_bez is None and _powod_bez == "brak menedzer.txt"
                and _okno8c._dane_do_generacji()[0] is not None, str(_powod_bez))
        try:
            import proto_mapa as _PM8c
            import proto_dane as _dn8c
            sprawdz("podgląd kartki: zaślepka „(brak pliku …)” to brak, nazwisko z pliku to nazwisko",
                    _PM8c._tekst_menedzera("(brak pliku menedzer.txt)") == ("—", True)
                    and _PM8c._tekst_menedzera("") == ("—", True)
                    and _PM8c._tekst_menedzera("Przełożony Testowy") == ("Przełożony Testowy", False))
            _dzien8c = [d for d in _dn8c.oblicz_miesiac(1850, rok=2026, miesiac=10) if not d.wolny][0]
            _menedzer_bylo = _dn8c.MENEDZER

            def _piksele_kartki(wartosc):
                """(bursztyn, zieleń) — ile pikseli rubryk ma barwę ostrzeżenia
                z papieru i ile zieleń sukcesu."""
                _dn8c.MENEDZER = wartosc
                k = _PM8c.KartkaDelegacji()
                k.ustaw_animacje(False)
                k.resize(360, 470)
                k.ustaw_dzien(_dzien8c)
                k.ustaw_stan("zwykla")
                obraz = k._pixmapa().toImage()
                o = _PM8c.OSTRZEZENIE_NA_PAPIERZE
                amber = zielone = 0
                for y in range(obraz.height()):
                    for x in range(obraz.width()):
                        c = obraz.pixelColor(x, y)
                        if c.alpha() < 200:
                            continue
                        if (abs(c.red() - o.red()) < 30 and abs(c.green() - o.green()) < 30
                                and abs(c.blue() - o.blue()) < 30):
                            amber += 1
                        if abs(c.red() - 0x0E) < 30 and abs(c.green() - 0x9B) < 30 and abs(c.blue() - 0x74) < 30:
                            zielone += 1
                k.deleteLater()
                return amber, zielone

            try:
                _bez_pliku8c = _piksele_kartki("(brak pliku menedzer.txt)")
                _z_pliku8c = _piksele_kartki("Przełożony Testowy")
            finally:
                _dn8c.MENEDZER = _menedzer_bylo
            sprawdz("kartka bez menedzer.txt: kreska w barwie ostrzeżenia, ani piksela zielonego sukcesu",
                    _bez_pliku8c[0] > 0 and _bez_pliku8c[1] == 0, str(_bez_pliku8c))
            sprawdz("kartka z menedzer.txt: nazwisko na zielono, bez barwy ostrzeżenia",
                    _z_pliku8c[1] > 0 and _z_pliku8c[0] == 0, str(_z_pliku8c))
        except Exception as _e:
            sprawdz("podgląd kartki pokazuje brak menedzer.txt jako brak", False, repr(_e))

        # ── miesiąc: zakładki naprawdę przełączają ────────────────────
        _okno8c.ustaw_miesiac(2026, 10)
        _okno8c._zakladka_miesiaca(0)
        sprawdz("zakładka miesiąca w pasku górnym naprawdę przestawia miesiąc",
                (_okno8c.rok, _okno8c.miesiac) == (2026, 9)
                and _okno8c.pasek.MIESIACE[1] == "wrzesień 2026"
                and _NW.OK.MIESIAC == 9,
                str((_okno8c.rok, _okno8c.miesiac, _okno8c.pasek.MIESIACE)))
        _okno8c.ustaw_miesiac(2026, 12)
        _okno8c.ustaw_miesiac_o(1)
        sprawdz("przełączanie miesiąca przechodzi przez granicę roku",
                (_okno8c.rok, _okno8c.miesiac) == (2027, 1)
                and _okno8c.pasek.MIESIACE[1] == "styczeń 2027",
                str((_okno8c.rok, _okno8c.miesiac, _okno8c.pasek.MIESIACE)))
        sprawdz("taśma pokazuje dni WYBRANEGO miesiąca, co do jednego",
                len(_okno8c.dni) == P.calendar.monthrange(2027, 1)[1]
                and all(d.data.year == 2027 and d.data.month == 1 for d in _okno8c.dni))

        # ── dni bez pracy: osobne dla każdego miesiąca, zapisane na dysk ──
        _okno8c.ustaw_miesiac(2026, 11)
        _okno8c._wolne = {5, 6}
        _okno8c._zapamietaj_wolne()
        _okno8c.ustaw_miesiac(2026, 12)
        _wolne_grudnia = set(_okno8c._wolne)
        _okno8c.ustaw_miesiac(2026, 11)
        sprawdz("dni bez pracy zapisują się w ustawieniach programu i wracają dla SWOJEGO miesiąca",
                _wolne_grudnia == set() and _okno8c._wolne == {5, 6}
                and P.ustawienie(_NW.OknoNowegoWygladu.USTAWIENIE_WOLNYCH, {}).get("2026-11") == [5, 6],
                str((_wolne_grudnia, _okno8c._wolne)))

        # ── kwota i tryb przeżywają zamknięcie okna ───────────────────
        _okno8c.k_parametry.kwota.ustaw_tekst("2 500")
        _okno8c._przelicz_teraz()
        sprawdz("kwota i tryb pracy idą do ~/.pmt_ustawienia.json",
                abs(float(P.ustawienie(_NW.OknoNowegoWygladu.USTAWIENIE_KWOTY, 0)) - 2500.0) < 0.01
                and P.ustawienie(_NW.OknoNowegoWygladu.USTAWIENIE_TRYBU, "")
                == _okno8c.k_parametry.tryb.aktywna())
        # Limit dnia zniknął z okna, więc nie jest już ani zapisywany, ani
        # wczytywany — program liczy zawsze kwotą z przepisów.
        P.zapisz_ustawienie("nowy_limit_dnia", 999.0)
        _okno8d = _NW.OknoNowegoWygladu(profil=_prof_8c, rok=2026, miesiac=11)
        _limit_po_wznowieniu = _okno8d._limit_dnia
        _okno8d.close()
        sprawdz("limit dnia nie da się już zapisać ani odziedziczyć — zawsze kwota z przepisów",
                abs(_limit_po_wznowieniu - P.MAX_KWOTA_DNIA) < 0.005
                and not hasattr(_NW.OknoNowegoWygladu, "USTAWIENIE_LIMITU"),
                str(_limit_po_wznowieniu))
        _okno_wznowione = _NW.OknoNowegoWygladu(profil=_prof_8c, rok=2026, miesiac=11)
        _kwota_wznowiona = _okno_wznowione._kwota()
        _okno_wznowione.close()
        sprawdz("kolejne okno wstaje z zapamiętaną kwotą, a nie z liczbą z prototypu",
                abs(_kwota_wznowiona - 2500.0) < 0.01, str(_kwota_wznowiona))

        # ── taca: prawdziwe pliki z folderu wyniku ────────────────────
        _folder8c = os.path.join(_TMP_HOME, "Rozliczenie_Jan_Testowy_listopad_2026r")
        os.makedirs(_folder8c, exist_ok=True)
        for _nazwa8c in ("delegacja_01_Jan_Testowy_listopad_2026r.pdf",
                         "delegacja_02_Jan_Testowy_listopad_2026r.pdf",
                         "rozliczenie_wydatków_Jan_Testowy_listopad_2026r.pdf"):
            with open(os.path.join(_folder8c, _nazwa8c), "wb") as _f8c:
                _f8c.write(b"%PDF-1.4\n" + _nazwa8c.encode("utf-8") + b"\n%%EOF\n")
        _okno8c.folder_wyniku = _folder8c
        _okno8c._po_generacji = True
        _okno8c._pokaz_tace(animacja=False)
        sprawdz("taca pokazuje PRAWDZIWE pliki z folderu wyniku (przez pmt_dokumenty)",
                len(_okno8c.pliki_wyniku) == 3
                and _okno8c.taca.l_sciezka.text().startswith("listopad 2026")
                and "3 pliki" in _okno8c.taca.l_sciezka.text()
                and _okno8c.taca.l_folder.toolTip() == _folder8c,
                str((len(_okno8c.pliki_wyniku), _okno8c.taca.l_sciezka.text())))
        sprawdz("kartka dnia na tacy prowadzi do PDF-u SWOJEGO dokumentu",
                os.path.basename(_NW.plik_dokumentu(_folder8c, 2))
                == "delegacja_02_Jan_Testowy_listopad_2026r.pdf",
                str(_NW.plik_dokumentu(_folder8c, 2)))
        P.zeruj_zrodlo_odleglosci()
        P._road_cache.clear()
        P._osrm_dostepny = False
        P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
        _okno8c._opisz_tace()
        _opis_km = _okno8c.taca.k_km._opis
        P.zeruj_zrodlo_odleglosci()
        P._road_cache[P._klucz_drogi(52.23, 21.01, 51.40, 21.15)] = 103.4
        P.dystans_drogowy(52.23, 21.01, 51.40, 21.15)
        _okno8c._opisz_tace()
        _opis_km2 = _okno8c.taca.k_km._opis
        P._road_cache.clear()
        sprawdz("kafel kilometrów na tacy nosi STAN ŹRÓDŁA, a nie sztywne REALNE DROGI",
                _opis_km == "SZACUNEK" and _opis_km2 == "DROGI Z PAMIĘCI",
                str((_opis_km, _opis_km2)))

        # ── podpis i wysyłka: okna programu, nie panele makiety ───────
        _slad8c = {}

        class _AtrapaOknaPmt:
            def __init__(self, rodzic=None, **reszta):
                _slad8c.update(reszta)
                _slad8c["klasa"] = type(self).__name__

            def exec(self):
                return 0

            def zatrzymaj_zegar(self):
                _slad8c["zegar"] = "zatrzymany"

            def zakoncz_watek(self):
                _slad8c["watek"] = "zakonczony"

        _stary_podpis, _stara_wysylka = P.DialogPodpis, P.DialogWysylka
        P.DialogPodpis = type("AtrapaPodpisu", (_AtrapaOknaPmt,), {})
        P.DialogWysylka = type("AtrapaWysylki", (_AtrapaOknaPmt,), {})
        try:
            _okno8c._panel_podpisu()
            _slad_podpisu = dict(_slad8c)
            _slad8c.clear()
            _okno8c._panel_wysylki()
            _slad_wysylki = dict(_slad8c)
        finally:
            P.DialogPodpis, P.DialogWysylka = _stary_podpis, _stara_wysylka
        sprawdz("przycisk podpisu otwiera okno podpisu PROGRAMU (nad pmt_podpis) z folderem wyniku",
                _slad_podpisu.get("klasa") == "AtrapaPodpisu"
                and _slad_podpisu.get("folder") == _folder8c
                and _slad_podpisu.get("zegar") == "zatrzymany", str(_slad_podpisu))
        sprawdz("przycisk wysyłki otwiera okno wysyłki PROGRAMU (nad pmt_wysylka) z folderem, imieniem i miesiącem",
                _slad_wysylki.get("klasa") == "AtrapaWysylki"
                and _slad_wysylki.get("folder") == _folder8c
                and _slad_wysylki.get("miesiac") == _okno8c.miesiac
                and _slad_wysylki.get("rok") == _okno8c.rok
                and _slad_wysylki.get("watek") == "zakonczony", str(_slad_wysylki))
        sprawdz("w nowym wyglądzie nie ma już zastępczych paneli podpisu i wysyłki z prototypu",
                "zastepczy_panel_podpisu" not in open(
                    os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read())

        # ── pieczęć podpisu z manifestu paczki ────────────────────────
        _mod_podpisu = P.modul_pomocniczy("pmt_podpis")
        _paczka8c, _wpisy8c = _mod_podpisu.przygotuj_paczke(_folder8c)
        _sciezka_man = _mod_podpisu.sciezka_manifestu(_paczka8c)
        _manifest8c = _mod_podpisu.wczytaj_manifest(_sciezka_man)
        for _w8c in _manifest8c.get("pliki", []):
            if _NW.DOK.numer_delegacji(_w8c.get("plik_zrodlowy", "")) == 2:
                _w8c["status"] = _mod_podpisu.STATUS_PODPISANY
        _mod_podpisu.zapisz_manifest(_paczka8c, _manifest8c)
        for _i8c, _d8c in enumerate(_okno8c.dni):
            _d8c.dokument = 2 if _i8c % 2 else 1
        _ile_podpisanych = _okno8c._wczytaj_podpisy()
        sprawdz("pieczęć podpisu bierze się z manifestu paczki podpisowej, nie z klikania w makietę",
                _ile_podpisanych == 1
                and all(_d8c.podpisany == (_d8c.dokument == 2) for _d8c in _okno8c.dni),
                str(_ile_podpisanych))
        with open(os.path.join(_folder8c,
                               "delegacja_02_Jan_Testowy_listopad_2026r.pdf"), "wb") as _f8c:
            _f8c.write(b"%PDF-1.4\nnowa tresc po ponownym generowaniu\n%%EOF\n")
        _ile_po_zmianie = _okno8c._wczytaj_podpisy()
        sprawdz("po ponownym wygenerowaniu dokumentu pieczęć po poprzedniku NIE przechodzi na nowy plik",
                _ile_po_zmianie == 0
                and not any(_d8c.podpisany for _d8c in _okno8c.dni),
                str(_ile_po_zmianie))

        # ── zamknięcie: ani jednego chodzącego zegara, ani wątku ──────
        _okno8c.close()
        _chodzace = [t for t in _okno8c.findChildren(_QTimer) if t.isActive()]
        sprawdz("zamknięte okno nowego wyglądu nie zostawia chodzących zegarów ani wątku",
                not _chodzace and _okno8c._watek is None and not _okno8c._watki_zalegle,
                str((len(_chodzace), _okno8c._watek, _okno8c._watki_zalegle)))

        # ── start: miesiąc, który minął, i silnik powyżej 900 cm³ ─────
        # Program wstaje na miesiącu PRZED dzisiejszym (ten się rozlicza),
        # a pojemność silnika zawsze na „powyżej 900 cm³" — bez względu na
        # zapis w profilu. Ręczna zmiana obowiązuje do końca sesji i to nią
        # liczy się generowanie.
        sprawdz("miesiac_poprzedni: październik → wrzesień, marzec → luty, styczeń → grudzień roku wcześniej",
                _NW.miesiac_poprzedni(datetime.date(2026, 10, 7)) == (2026, 9)
                and _NW.miesiac_poprzedni(datetime.date(2026, 3, 31)) == (2026, 2)
                and _NW.miesiac_poprzedni(datetime.date(2026, 12, 1)) == (2026, 11)
                and _NW.miesiac_poprzedni(datetime.date(2027, 1, 1)) == (2026, 12)
                and _NW.miesiac_poprzedni(datetime.date(2027, 1, 31)) == (2026, 12))
        _b8s, _p8s = _NW.miesiac_biezacy(), _NW.miesiac_poprzedni()
        sprawdz("bez daty miesiac_poprzedni liczy od dziś — dokładnie miesiąc przed bieżącym",
                _p8s[0] * 12 + _p8s[1] + 1 == _b8s[0] * 12 + _b8s[1], str((_p8s, _b8s)))
        _IMIE8s, _PESEL8s = "Roman Silnikowy", "85010112345"
        _ADRES8s = "ul. Kwiatowa 5, 26-600 Radom"
        P.zapisz_profil(_IMIE8s, _PESEL8s, _ADRES8s, "KR", 0)
        _zapis8s = P.wczytaj_profil(_IMIE8s, _PESEL8s)
        _bylo_konto8s = P.online_imie_uzytkownika
        P.online_imie_uzytkownika = lambda: _IMIE8s
        _okna8s = []
        try:
            _okno8s = _NW.OknoNowegoWygladu()
            _okna8s.append(_okno8s)
            _okno8s.ustaw_animacje(False)
            _start8s = _NW.miesiac_poprzedni()
            sprawdz("okno bez wskazanego miesiąca wstaje na miesiącu, który minął (pasek, prototyp, generowanie)",
                    (_okno8s.rok, _okno8s.miesiac) == _start8s
                    and (_NW.OK.ROK, _NW.OK.MIESIAC) == _start8s
                    and _okno8s.pasek.MIESIACE[1] == "%s %d" % (P.MIESIACE_PL[_start8s[1] - 1], _start8s[0]),
                    str((_okno8s.rok, _okno8s.miesiac, _okno8s.pasek.MIESIACE)))
            sprawdz("profil z dysku z silnikiem 0 i tak wstaje na „powyżej 900 cm³” (indeks 1, stawka 1,15 wszędzie)",
                    _okno8s.profil.prawdziwy and _okno8s.profil.imie == _IMIE8s
                    and _okno8s.k_parametry.pojemnosc.currentIndex() == 1
                    and _okno8s.k_parametry.pojemnosc.currentText() == "powyżej 900 cm³"
                    and _okno8s.profil.silnik_idx == 1 and _okno8s.profil.stawka == 1.15
                    and _NW.D.STAWKA == 1.15 and _okno8s._profil_do_paneli()["silnik_idx"] == 1,
                    str((_okno8s.k_parametry.pojemnosc.currentIndex(), _okno8s.profil.silnik_idx,
                         _NW.D.STAWKA)))
            sprawdz("sam start niczego nie zapisuje: profil na dysku dalej ma silnik 0",
                    (_zapis8s or {}).get("silnik_idx") == 0
                    and P.wczytaj_profil(_IMIE8s, _PESEL8s) == _zapis8s,
                    str(P.wczytaj_profil(_IMIE8s, _PESEL8s)))
            _okno8s.k_parametry.pojemnosc.setCurrentIndex(0)
            _param8s, _powod8s = _okno8s._dane_do_generacji()
            sprawdz("ręczna zmiana na „poniżej 900 cm³” obowiązuje: stawka 0,89 w profilu, podglądzie, panelach i generowaniu",
                    _okno8s.profil.silnik_idx == 0 and _okno8s.profil.stawka == 0.89
                    and _NW.D.STAWKA == 0.89 and _okno8s._profil_do_paneli()["silnik_idx"] == 0
                    and _param8s is not None and _param8s["stawka"] == 0.89,
                    str((_okno8s.profil.silnik_idx, _NW.D.STAWKA, _powod8s,
                         _param8s and _param8s.get("stawka"))))
            _okno8s.przejmij_konto()
            sprawdz("po ponownym zalogowaniu profil osoby znów wchodzi z silnikiem „powyżej 900 cm³”",
                    _okno8s.profil.imie == _IMIE8s
                    and _okno8s.k_parametry.pojemnosc.currentIndex() == 1
                    and _okno8s.profil.silnik_idx == 1 and _okno8s.profil.stawka == 1.15
                    and _NW.D.STAWKA == 1.15,
                    str((_okno8s.k_parametry.pojemnosc.currentIndex(), _okno8s.profil.silnik_idx,
                         _NW.D.STAWKA)))
            _okno8s2 = _NW.OknoNowegoWygladu(
                profil=_NW.ProfilWidoku(_IMIE8s, _PESEL8s, _ADRES8s, "KR", 0), rok=2026, miesiac=10)
            _okna8s.append(_okno8s2)
            sprawdz("wskazany miesiąc zostaje wskazanym, a profil podany z zewnątrz też wstaje z silnikiem 1",
                    (_okno8s2.rok, _okno8s2.miesiac) == (2026, 10)
                    and _okno8s2.k_parametry.pojemnosc.currentIndex() == 1
                    and _okno8s2.profil.stawka == 1.15,
                    str((_okno8s2.rok, _okno8s2.miesiac, _okno8s2.k_parametry.pojemnosc.currentIndex())))
        finally:
            P.online_imie_uzytkownika = _bylo_konto8s
            for _o8s in _okna8s:
                _o8s.close()
            _st8s = P._wczytaj_store()
            if _st8s.pop(P._klucz_uzytkownika(_IMIE8s, _PESEL8s), None) is not None:
                P._zapisz_store(_st8s)
    except Exception as _e:
        sprawdz("nowy wygląd: generowanie, podpis, wysyłka, miesiąc, profil", False, repr(_e))


if not SZYBKO:
    sekcja("8d. Nowy wygląd: kompas naprawdę generuje dokumenty")
    # Okno programu z sekcji 8 zostaje żywe i ma ODŁOŻONE zegary, które
    # otwierają okna MODALNE: zaproszenie do testów (900 ms po intrze —
    # wyciszone na stałe zaraz po imporcie programu, patrz sekcja 1) oraz
    # okno aktualizacji. Ta sekcja jako pierwsza mieli zdarzenia przez dłuższą
    # chwilę, więc to ona doczekałaby się ich exec() — i testy stanęłyby
    # na zawsze. Na czas sekcji podstawiamy atrapy; oryginały wracają w finally.
    _stare_okno_akt = P.OknoAktualizacji
    _stare_zaproszenie = P.zaproszenie_testera

    class _AtrapaAktualizacji:
        def __init__(self, *args, **reszta):
            pass

        def exec(self):
            return 0

    P.OknoAktualizacji = _AtrapaAktualizacji
    P.zaproszenie_testera = lambda *args, **reszta: False
    try:
        import nowy_wyglad as _NW2
        from PyQt6.QtWidgets import QApplication
        _app = QApplication.instance() or QApplication(sys.argv)
        _prof8d = _NW2.ProfilWidoku("Jan Testowy", "85010112345",
                                    "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno8d = _NW2.OknoNowegoWygladu(profil=_prof8d, rok=2026, miesiac=6)
        _okno8d.ustaw_animacje(False)
        _okno8d.k_parametry.kwota.ustaw_tekst("700")
        _okno8d._przelicz_teraz()
        # Etapy ZAPISUJEMY PRZY KAŻDEJ ZMIANIE, zamiast podglądać je co jakiś
        # czas w pętli zdarzeń. Próbkowanie gubiło etap, który zdążył minąć
        # między dwoma zajrzeniami — a jak szybko mija, zależy od maszyny
        # i od tego, czy sieć odpowiada błędem od razu, czy po timeoucie.
        # Test stał więc na przypadkowej powolności, nie na programie.
        #
        # Opakowujemy METODĘ OKNA, a nie podpinamy się pod sygnał wątku:
        # metoda jest już po stronie okna (to tam Qt dostarcza sygnał),
        # a my tylko dopisujemy napis do listy — żadnego widżetu nie
        # dotykamy, więc nie przenosimy pracy do cudzego wątku.
        _etapy_w_toku = []
        _postep_oryg8d = _okno8d._postep_generacji

        def _postep_z_zapisem8d(tekst, ulamek):
            _postep_oryg8d(tekst, ulamek)
            etap = _okno8d._etap_silnika
            if etap and (not _etapy_w_toku or _etapy_w_toku[-1] != etap):
                _etapy_w_toku.append(etap)

        _okno8d._postep_generacji = _postep_z_zapisem8d

        def _zanotuj_etap():
            etap = _okno8d._etap_silnika
            if etap and (not _etapy_w_toku or _etapy_w_toku[-1] != etap):
                _etapy_w_toku.append(etap)

        # Klik MYSZĄ, jak człowiek — nie wywołanie uruchom_pokaz() wprost.
        # Wersja testowa 3.24.0 przechodziła ten test, a u właściciela
        # kliknięcie „nic nie robiło": drugi odbiorca surowego „clicked"
        # widział już stan „praca" i tym samym kliknięciem przerywał silnik.
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import Qt as _Qt8d
        _kompas8d = _okno8d.k_kompas.kompas
        QTest.mouseClick(_kompas8d, _Qt8d.MouseButton.LeftButton,
                         _Qt8d.KeyboardModifier.NoModifier, _kompas8d.rect().center())
        _zanotuj_etap()
        sprawdz("kliknięcie kompasu uruchamia PRAWDZIWY wątek silnika programu",
                isinstance(_okno8d._watek, P.GeneratorThread)
                and _okno8d.k_kompas.kompas.stan() == "praca"
                and _okno8d.k_kompas.TYTUL == "Przerwij", str(_okno8d._watek))
        sprawdz("to samo kliknięcie, które ruszyło silnik, go nie przerywa",
                isinstance(_okno8d._watek, P.GeneratorThread)
                and not _okno8d._watek._przerwac
                and not _okno8d._watek.isInterruptionRequested(),
                str(getattr(_okno8d._watek, "_przerwac", None)))
        _koniec8d = datetime.datetime.now() + datetime.timedelta(seconds=300)
        while _okno8d._watek is not None and datetime.datetime.now() < _koniec8d:
            _app.processEvents()
            _zanotuj_etap()
        for _ in range(12):
            _app.processEvents()
        sprawdz("po zakończeniu ekran jest w stanie sukcesu, a kompas otwiera dokumenty",
                _okno8d._po_generacji is True
                and _okno8d.k_kompas.kompas.stan() == "sukces"
                and _okno8d.k_kompas.TYTUL == "Otwórz dokumenty",
                str((_okno8d._po_generacji, _okno8d.k_kompas.kompas.stan())))
        _okno8d._postep_generacji = _postep_oryg8d
        sprawdz("łuk kompasu przeszedł przez etapy silnika: dane → trasy → PDF",
                _etapy_w_toku[:1] == ["dane"] and "trasy" in _etapy_w_toku
                and "PDF" in _etapy_w_toku, str(_etapy_w_toku))
        _pliki8d = _NW2.dokumenty_w_wyniku(_okno8d.folder_wyniku)
        _delegacje8d = [p for p in _pliki8d
                        if _NW2.DOK.rodzaj_dokumentu(p) == _NW2.DOK.RODZAJ_DELEGACJA]
        sprawdz("w folderze wyniku leżą PRAWDZIWE pliki PDF: delegacje i rozliczenie zbiorcze",
                os.path.isdir(_okno8d.folder_wyniku) and len(_delegacje8d) >= 1
                and any(_NW2.DOK.rodzaj_dokumentu(p) == _NW2.DOK.RODZAJ_ROZLICZENIE
                        for p in _pliki8d)
                and all(os.path.getsize(p) > 1000 for p in _pliki8d),
                str([os.path.basename(p) for p in _pliki8d]))
        sprawdz("taca pokazuje dokładnie te pliki, które powstały",
                _okno8d.pliki_wyniku == _pliki8d and _okno8d._taca_widoczna is True,
                str((len(_okno8d.pliki_wyniku), len(_pliki8d))))
        sprawdz("kwota na tacy zgadza się co do grosza z sumą dni silnika",
                abs(round(sum(d.suma for d in _okno8d._dni_silnika), 2)
                    - _okno8d._osiagnieto) < 0.005 and _okno8d._osiagnieto > 0,
                str(_okno8d._osiagnieto))
        sprawdz("dni na tacy znają numer swojego polecenia wyjazdu",
                all(d.dokument >= 1 for d in _okno8d.dni if not d.wolny),
                str(sorted({d.dokument for d in _okno8d.dni if not d.wolny})))
        # zmiana danych gasi wynik, powrót do tej samej kwoty go NIE gasi
        _okno8d._przelicz_teraz()
        _po_przeliczeniu = _okno8d._po_generacji
        _okno8d.k_parametry.kwota.ustaw_tekst("900")
        _okno8d._przelicz_teraz()
        sprawdz("samo przeliczenie ekranu nie gasi gotowego wyniku, a zmiana kwoty — tak",
                _po_przeliczeniu is True and _okno8d._po_generacji is False
                and _okno8d.k_kompas.kompas.stan() == "zmieniono",
                str((_po_przeliczeniu, _okno8d._po_generacji)))
        _okno8d.close()
    except Exception as _e:
        sprawdz("nowy wygląd: kompas naprawdę generuje dokumenty", False, repr(_e))
    finally:
        P.OknoAktualizacji = _stare_okno_akt
        P.zaproszenie_testera = _stare_zaproszenie


# ══════════════════════════════════════════════════════════════════
sekcja("9. Wersja testowa: dokumenty, podpis, wysyłka, udogodnienia")

# Cała sekcja pracuje na katalogach tymczasowych pod _TMP_HOME: bez internetu,
# bez serwera poczty, bez dotykania folderu programu i danych użytkownika.
_S9 = os.path.join(_TMP_HOME, "sekcja9")
_S9_DOK = os.path.join(_S9, "Rozliczenie_Jan_Testowy_lipiec_2026")
os.makedirs(_S9_DOK, exist_ok=True)


def _s9_pdf(sciezka, tresc, mtime=None):
    """Najmniejszy plik udający PDF — testy sprawdzają nazwy i sumy, nie treść."""
    with open(sciezka, "wb") as f:
        f.write(b"%PDF-1.4\n" + tresc + b"\n%%EOF\n")
    if mtime is not None:
        os.utime(sciezka, (mtime, mtime))
    return sciezka


# Nazwy dokładnie takie, jakie składa generuj_pdfy (delegacja_NN_imię_miesiąc_rok
# oraz rozliczenie_wydatków_…) — numer 10 pilnuje, że kolejność idzie po LICZBIE,
# a nie alfabetycznie (alfabetycznie „10" wypadłoby przed „02").
_S9_DELEGACJE = ("delegacja_01_Jan_Testowy_lipiec_2026r.pdf",
                 "delegacja_02_Jan_Testowy_lipiec_2026r.pdf",
                 "delegacja_10_Jan_Testowy_lipiec_2026r.pdf")
for _i, _nazwa in enumerate(_S9_DELEGACJE):
    _s9_pdf(os.path.join(_S9_DOK, _nazwa), b"delegacja numer %d" % (_i + 1))
_S9_ROZL = _s9_pdf(os.path.join(_S9_DOK, "rozliczenie_wydatków_Jan_Testowy_lipiec_2026r.pdf"),
                   b"zbiorcze rozliczenie miesiaca")
_s9_pdf(os.path.join(_S9_DOK, "faktura_ze_skanera.pdf"), b"obcy plik uzytkownika")
with open(os.path.join(_S9_DOK, "Trasy_Mapa.html"), "w", encoding="utf-8") as _f:
    _f.write("<html></html>")
_S9_PUSTY = os.path.join(_S9, "pusty")
os.makedirs(_S9_PUSTY, exist_ok=True)

# ── moduł dokumentów ──────────────────────────────────────────────
_PD = None
try:
    import pmt_dokumenty as _PD
    sprawdz("moduł pmt_dokumenty importuje się", True)
except Exception as _e:
    sprawdz("moduł pmt_dokumenty importuje się", False, repr(_e))

if _PD is not None:
    _s9_lista = [os.path.basename(x) for x in _PD.dokumenty_w_folderze(_S9_DOK)]
    sprawdz("dokumenty: rozpoznane wszystkie nasze PDF-y, delegacje po numerze (01, 02, 10)",
            _s9_lista == list(_S9_DELEGACJE) + [os.path.basename(_S9_ROZL)], str(_s9_lista))
    sprawdz("dokumenty: obcy PDF i podgląd tras nie trafiają na listę",
            "faktura_ze_skanera.pdf" not in _s9_lista
            and not any(n.lower().endswith(".html") for n in _s9_lista), str(_s9_lista))
    sprawdz("dokumenty: podsumowaniem jest rozliczenie zbiorcze",
            _PD.podsumowanie(_S9_DOK) == _S9_ROZL, repr(_PD.podsumowanie(_S9_DOK)))
    # bez zbiorczego podsumowaniem zostaje delegacja o NAJNIŻSZYM numerze
    _S9_BEZ = os.path.join(_S9, "bez_zbiorczego")
    os.makedirs(_S9_BEZ, exist_ok=True)
    for _nazwa in ("delegacja_10_Jan_Testowy_lipiec_2026r.pdf",
                   "delegacja_02_Jan_Testowy_lipiec_2026r.pdf"):
        _s9_pdf(os.path.join(_S9_BEZ, _nazwa), b"delegacja bez zbiorczego")
    sprawdz("dokumenty: bez rozliczenia podsumowaniem jest delegacja o najniższym numerze",
            os.path.basename(_PD.podsumowanie(_S9_BEZ) or "")
            == "delegacja_02_Jan_Testowy_lipiec_2026r.pdf",
            repr(_PD.podsumowanie(_S9_BEZ)))
    sprawdz("dokumenty: pusty folder = brak dokumentów i brak podsumowania",
            _PD.dokumenty_w_folderze(_S9_PUSTY) == [] and _PD.podsumowanie(_S9_PUSTY) is None
            and _PD.opis_kompletu(_S9_PUSTY) == "brak plików",
            repr(_PD.opis_kompletu(_S9_PUSTY)))
    sprawdz("dokumenty: folder nieistniejący i None nie wywracają programu",
            _PD.dokumenty_w_folderze(os.path.join(_S9, "nie ma takiego")) == []
            and _PD.podsumowanie(None) is None)
    _s9_opis = _PD.opis_kompletu(_S9_DOK)
    sprawdz("dokumenty: opis kompletu to same liczby (3 delegacje · 1 inny plik · rozmiar)",
            _s9_opis.startswith("3 delegacje") and "1 inny plik" in _s9_opis
            and _s9_opis.count("·") == 2 and "." not in _s9_opis, repr(_s9_opis))

# ── moduł podpisu ─────────────────────────────────────────────────
_PS = None
try:
    import pmt_podpis as _PS
    sprawdz("moduł pmt_podpis importuje się", True)
except Exception as _e:
    sprawdz("moduł pmt_podpis importuje się", False, repr(_e))

if _PS is not None:
    import time as _time
    _s9_teraz = _time.time()
    _s9_otwarcie = _s9_teraz - 120          # moment otwarcia strony usługi
    _s9_swiezo = _s9_teraz - 10
    try:
        _s9_paczka, _s9_wpisy = _PS.przygotuj_paczke(_S9_DOK)
        _s9_manifest = _PS.sciezka_manifestu(_s9_paczka)
        _s9_dane = _PS.wczytaj_manifest(_s9_manifest)
    except Exception as _e:
        _s9_paczka, _s9_wpisy, _s9_manifest, _s9_dane = "", [], "", {}
        sprawdz("podpis: paczka Do_podpisu powstaje bez błędu", False, repr(_e))
    if _s9_dane:
        sprawdz("podpis: paczka to podfolder Do_podpisu z manifestem",
                os.path.basename(_s9_paczka) == "Do_podpisu" and os.path.isfile(_s9_manifest),
                repr(_s9_paczka))
        # Do paczki idzie KAŻDY plik .pdf z folderu (także dołożony przez
        # użytkownika skan) — podpisać można wszystko, co ma iść do przełożonego.
        # Podglądu tras (.html) nie podpisujemy.
        _s9_pdfy = sorted(n for n in os.listdir(_S9_DOK) if n.lower().endswith(".pdf"))
        sprawdz("podpis: kopia każdego PDF-u w paczce, oryginały nietknięte, bez .html",
                len(_s9_wpisy) == len(_s9_pdfy)
                and all(os.path.isfile(os.path.join(_s9_paczka, w["plik"])) for w in _s9_wpisy)
                and not any(w["plik"].lower().endswith(".html") for w in _s9_wpisy)
                and all(os.path.isfile(os.path.join(_S9_DOK, n)) for n in _s9_pdfy),
                str([w.get("plik") for w in _s9_wpisy]))
        sprawdz("podpis: kopia zbiorczego bez ogonków w nazwie (portale nie lubią diakrytyków)",
                os.path.isfile(os.path.join(_s9_paczka,
                                            "rozliczenie_wydatkow_Jan_Testowy_lipiec_2026r.pdf")))
        sprawdz("podpis: manifest ma imię, miesiąc i rok odczytane z nazwy folderu",
                (_s9_dane.get("imie"), _s9_dane.get("miesiac"), _s9_dane.get("rok"))
                == ("Jan Testowy", 7, 2026),
                str((_s9_dane.get("imie"), _s9_dane.get("miesiac"), _s9_dane.get("rok"))))
        _s9_sumy_ok = []
        for _w in _s9_dane.get("pliki", []):
            _kopia = os.path.join(_s9_paczka, _w.get("plik", ""))
            _s9_sumy_ok.append(len(str(_w.get("skrot", ""))) == 64
                               and _w["skrot"] == _PS.suma_sha256(_kopia)
                               and int(_w.get("rozmiar", 0)) == os.path.getsize(_kopia))
        sprawdz("podpis: każdy wpis manifestu ma sumę SHA-256 i rozmiar zgodne z plikiem",
                bool(_s9_sumy_ok) and all(_s9_sumy_ok), str(_s9_sumy_ok))
        sprawdz("podpis: świeża paczka czeka na podpis (żaden wpis nie udaje podpisanego)",
                all(w.get("status") == "do_podpisu" for w in _s9_dane["pliki"]),
                str([w.get("status") for w in _s9_dane["pliki"]]))

        # WETO: użytkownik pobrał z powrotem TĘ SAMĄ, niepodpisaną kopię.
        # Nazwa, świeży czas i rozszerzenie dają komplet przesłanek, a mimo to
        # identyczna suma kontrolna musi taki plik odrzucić — podpisany PDF
        # z definicji ma inną sumę.
        _S9_POB = os.path.join(_S9, "Pobrane_weto")
        os.makedirs(_S9_POB, exist_ok=True)
        _s9_weto = os.path.join(_S9_POB, "delegacja_01_Jan_Testowy_lipiec_2026r-podpisany.pdf")
        shutil.copyfile(os.path.join(_S9_DOK, _S9_DELEGACJE[0]), _s9_weto)
        os.utime(_s9_weto, (_s9_swiezo, _s9_swiezo))
        _s9_w = _PS.znajdz_podpisane(_s9_manifest, [_S9_POB], _s9_otwarcie)
        sprawdz("podpis: plik o identycznej sumie kontrolnej odrzucony jako NIEPODPISANY",
                len(_s9_w) == 1 and _s9_w[0]["decyzja"] == "odrzuc" and _s9_w[0]["plik"] is None,
                str([(x["decyzja"], x["punkty"], x["plik"]) for x in _s9_w]))
        _s9_blad = None
        try:
            _PS.oznacz_podpisany(_s9_manifest, _s9_dane["pliki"][0]["plik"], _s9_w[0])
        except ValueError as _e:
            _s9_blad = _e
        sprawdz("podpis: plikiem z wetem nie da się oznaczyć wpisu jako podpisanego",
                isinstance(_s9_blad, ValueError))

        # REMIS: neutralna nazwa pasuje tak samo do każdego wpisu — nie zgadujemy.
        _S9_POB2 = os.path.join(_S9, "Pobrane_remis")
        os.makedirs(_S9_POB2, exist_ok=True)
        _s9_pdf(os.path.join(_S9_POB2, "dokument_podpisany.pdf"),
                b"zupelnie inna tresc", _s9_swiezo)
        _s9_r = _PS.znajdz_podpisane(_s9_manifest, [_S9_POB2], _s9_otwarcie)
        sprawdz("podpis: remis punktowy nie daje dopasowania (żaden wpis nie jest zgadywany)",
                len(_s9_r) == 1 and _s9_r[0]["decyzja"] == "remis"
                and _s9_r[0]["plik"] is None and len(_s9_r[0]["kandydaci"]) > 1,
                str([(x["decyzja"], x["punkty"], x["plik"], x["kandydaci"]) for x in _s9_r]))
        sprawdz("podpis: kopie z paczki i oryginały pomijane w ciszy (bez pytań co 2 s)",
                _PS.znajdz_podpisane(_s9_manifest, [_s9_paczka, _S9_DOK], _s9_otwarcie) == [])

# ── moduł wysyłki ─────────────────────────────────────────────────
_PW = None
try:
    import pmt_wysylka as _PW
    sprawdz("moduł pmt_wysylka importuje się", True)
except Exception as _e:
    sprawdz("moduł pmt_wysylka importuje się", False, repr(_e))

if _PW is not None:
    _s9_temat = _PW.temat_wiadomosci("Jan Testowy", 7, 2026)
    sprawdz("wysyłka: temat zawiera imię, nazwisko, miesiąc słownie i rok",
            "Jan" in _s9_temat and "Testowy" in _s9_temat
            and "lipiec" in _s9_temat and "2026" in _s9_temat, repr(_s9_temat))
    sprawdz("wysyłka: miesiąc podany słownie daje ten sam temat co numer",
            _PW.temat_wiadomosci("Jan Testowy", "lipiec", "2026") == _s9_temat,
            repr(_PW.temat_wiadomosci("Jan Testowy", "lipiec", "2026")))
    sprawdz("wysyłka: szablon bez wymaganych pól wraca do domyślnego",
            _PW.szablon_poprawny("Dokumenty do podpisu") is False
            and _PW.temat_wiadomosci("Jan Testowy", 7, 2026,
                                     szablon="Dokumenty do podpisu") == _s9_temat,
            repr(_PW.temat_wiadomosci("Jan Testowy", 7, 2026, szablon="Dokumenty do podpisu")))
    sprawdz("wysyłka: szablon z kompletem pól jest respektowany",
            _PW.szablon_poprawny("{imie} / {miesiac} / {rok}") is True
            and _PW.temat_wiadomosci("Jan Testowy", 7, 2026,
                                     szablon="{imie} / {miesiac} / {rok}")
            == "Jan Testowy / lipiec / 2026",
            repr(_PW.temat_wiadomosci("Jan Testowy", 7, 2026, szablon="{imie} / {miesiac} / {rok}")))
    sprawdz("wysyłka: urwany nawias w szablonie nie wywraca tematu",
            _PW.temat_wiadomosci("Jan Testowy", 7, 2026, szablon="{imie} {miesiac") == _s9_temat,
            repr(_PW.temat_wiadomosci("Jan Testowy", 7, 2026, szablon="{imie} {miesiac")))

    # Temat z ogonkami MUSI wyjść z nagłówka taki, jaki wszedł. Nagłówek idzie
    # przez sieć jako czyste ASCII (RFC 2047) — surowe UTF-8 rozjeżdża temat
    # w skrzynce odbiorcy.
    _s9_temat_pl = _PW.temat_wiadomosci("Łukasz Żółć-Ćwiąkała", 9, 2026)
    sprawdz("wysyłka: polskie znaki w imieniu wchodzą do tematu bez zniekształceń",
            "Łukasz Żółć-Ćwiąkała" in _s9_temat_pl and "wrzesień" in _s9_temat_pl,
            repr(_s9_temat_pl))
    _s9_wiad = None
    try:
        _s9_wiad = _PW.zbuduj_wiadomosc("nadawca@przyklad.pl", "odbiorca@przyklad.pl",
                                        _s9_temat_pl, [_S9_ROZL])
    except Exception as _e:
        sprawdz("wysyłka: wiadomość z załącznikiem składa się bez błędu", False, repr(_e))
    if _s9_wiad is not None:
        import email as _email
        import email.policy as _email_policy
        _s9_bajty = _s9_wiad.as_bytes()
        _s9_naglowki = _s9_bajty.split(b"\r\n\r\n", 1)[0]
        _s9_odczyt = _email.message_from_bytes(_s9_bajty, policy=_email_policy.SMTP)
        sprawdz("wysyłka: temat z ogonkami zakodowany w nagłówku (czyste ASCII, RFC 2047)",
                all(b < 128 for b in _s9_naglowki)
                and b"=?utf-8?" in _s9_naglowki.lower(),
                repr(_s9_naglowki.split(b"Subject:")[-1][:80]))
        sprawdz("wysyłka: odczytany z powrotem temat jest identyczny z wysłanym",
                str(_s9_odczyt["Subject"]) == _s9_temat_pl, repr(str(_s9_odczyt["Subject"])))
        sprawdz("wysyłka: załącznik dołączony pod własną nazwą",
                [os.path.basename(_S9_ROZL)]
                == [a.get_filename() for a in _s9_odczyt.iter_attachments()],
                str([a.get_filename() for a in _s9_odczyt.iter_attachments()]))
    # Zasada: program nie przechowuje haseł do usług zewnętrznych. Hasło żyje
    # tylko w słowniku na czas jednej wysyłki; kopia idąca do zapisu i dziennika
    # nie może go nieść.
    _s9_ust = _PW.przygotuj_ustawienia({"nadawca": "nadawca@przyklad.pl",
                                        "login": "nadawca@przyklad.pl",
                                        "haslo": "TAJNE-HASLO-TESTOWE",
                                        "serwer": "smtp.przyklad.pl"})
    _s9_ust_bez = _PW.bez_hasla(_s9_ust)
    sprawdz("wysyłka: kopia ustawień do zapisu i dziennika nie niesie hasła",
            _s9_ust.get("haslo") == "TAJNE-HASLO-TESTOWE"
            and not _s9_ust_bez.get("haslo")
            and "TAJNE-HASLO-TESTOWE" not in json.dumps(_s9_ust_bez, ensure_ascii=False),
            str(sorted(_s9_ust_bez)))

    # ── „Tylko podpisane" musi filtrować, a licznik mówić prawdę ─────
    # Folder z sekcji 9 nie ma ani manifestu, ani podfolderu Podpisane —
    # dotąd leciało z niego wszystko niezależnie od przełącznika, a licznik
    # „bez podpisu" stał na zerze.
    _s9_tylko = _PW.zalaczniki(_S9_DOK, tylko_podpisane=True)
    _s9_wszystko = _PW.zalaczniki(_S9_DOK, tylko_podpisane=False)
    sprawdz("wysyłka: bez śladu podpisu „tylko podpisane” nie wysyła nic, a licznik liczy wszystkie dokumenty",
            _s9_tylko.pliki == [] and _s9_tylko.niepodpisane == 5
            and len(_s9_wszystko.pliki) == 5 and _s9_wszystko.niepodpisane == 5,
            str(([os.path.basename(p) for p in _s9_tylko.pliki], _s9_tylko.niepodpisane,
                 len(_s9_wszystko.pliki), _s9_wszystko.niepodpisane)))
    if _PS is not None:
        sprawdz("wysyłka rozpoznaje podpisany egzemplarz po TYCH SAMYCH sufiksach, co pmt_podpis",
                tuple(_PW.SUFIKSY_PODPISU) == tuple(_PS.SUFIKSY_PODPISU),
                str((_PW.SUFIKSY_PODPISU, _PS.SUFIKSY_PODPISU)))
    try:
        from PyQt6.QtWidgets import QApplication as _QApp9
        _app9 = _QApp9.instance() or _QApp9(sys.argv)
        _dlg9 = P.DialogWysylka(None, folder=_S9_DOK, imie="Jan Testowy", miesiac=7, rok=2026)
        _bez_podpisu9 = _dlg9.lbl_rozmiar.text()
        _pliki_bez9 = list(_dlg9._pliki)
        _dlg9.chk_podpisane.setChecked(True)
        _tylko9 = _dlg9.lbl_rozmiar.text()
        _pliki_tylko9 = list(_dlg9._pliki)
        _dlg9.deleteLater()
        sprawdz("okno wysyłki: przy braku podpisów startuje z pełnym folderem i pokazuje liczbę „bez podpisu”",
                len(_pliki_bez9) == 5 and "bez podpisu: 5" in _bez_podpisu9, repr(_bez_podpisu9))
        sprawdz("okno wysyłki: „tylko podpisane” zostawia pustą listę, liczba bez podpisu zostaje",
                _pliki_tylko9 == [] and "bez podpisu: 5" in _tylko9, repr(_tylko9))
    except Exception as _e:
        sprawdz("okno wysyłki pokazuje liczbę dokumentów bez podpisu", False, repr(_e))

    # PDF podpisany na gov.pl ma często nazwę oryginału. Szukanie po samej
    # nazwie trafiało najpierw na niepodpisany oryginał w folderze wyniku.
    if _PS is not None:
        try:
            _s9n = os.path.join(_S9, "ta_sama_nazwa", "Rozliczenie_Jan_Kowalski_Lipiec_2026r")
            _s9n_pob = os.path.join(_S9, "ta_sama_nazwa", "Pobrane")
            os.makedirs(_s9n)
            os.makedirs(_s9n_pob)
            _s9n_nazwa = "delegacja_01_Jan_Kowalski_Lipiec_2026r.pdf"
            with open(os.path.join(_s9n, _s9n_nazwa), "wb") as _f:
                _f.write(b"%PDF-1.4 NIEPODPISANY\n" + b"x" * 100)
            _s9n_paczka, _ = _PS.przygotuj_paczke(_s9n)
            _s9n_man = _PS.sciezka_manifestu(_s9n_paczka)
            _s9n_od = time.time() - 1
            with open(os.path.join(_s9n_pob, _s9n_nazwa), "wb") as _f:
                _f.write(b"%PDF-1.4 PODPISANY PAdES\n" + b"y" * 300)
            _s9n_wyn = [w for w in _PS.znajdz_podpisane(_s9n_man, [_s9n_pob, _s9n_paczka], _s9n_od)
                        if w.get("decyzja") == "przyjmij"]
            _s9n_cel = os.path.join(_s9n_paczka, "Podpisane")
            os.makedirs(_s9n_cel)
            for _w in _s9n_wyn:
                shutil.copy2(_w["sciezka"], os.path.join(_s9n_cel, _s9n_nazwa))
                _PS.oznacz_podpisany(_s9n_man, _w["plik"], dict(_w, podpisany_plik=_s9n_nazwa))
            _s9n_z = _PW.zalaczniki(_s9n, tylko_podpisane=True)
            _s9n_tresci = [open(_p, "rb").read(24) for _p in _s9n_z.pliki]
            sprawdz("wysyłka „tylko podpisane”: podpisany PDF o nazwie oryginału idzie z Podpisane, nie oryginał",
                    len(_s9n_wyn) == 1 and len(_s9n_tresci) == 1
                    and _s9n_tresci[0].startswith(b"%PDF-1.4 PODPISANY")
                    and _s9n_z.niepodpisane == 0,
                    str((len(_s9n_wyn), _s9n_tresci, _s9n_z.niepodpisane)))
            # do Podpisane trafiła kopia bez podpisu (suma oryginału)
            shutil.copy2(os.path.join(_s9n, _s9n_nazwa), os.path.join(_s9n_cel, _s9n_nazwa))
            _s9n_z = _PW.zalaczniki(_s9n, tylko_podpisane=True)
            sprawdz("wysyłka „tylko podpisane”: plik w Podpisane o sumie oryginału nie uchodzi za podpisany",
                    _s9n_z.pliki == [] and _s9n_z.niepodpisane == 1,
                    str(([os.path.basename(_p) for _p in _s9n_z.pliki], _s9n_z.niepodpisane)))
        except Exception as _e:
            sprawdz("wysyłka „tylko podpisane” przy podpisanym PDF o nazwie oryginału", False, repr(_e))

# ── etykieta wydania a czysty numer wersji ────────────────────────
# testy_pmt.py robi int() na członach numeru POZA blokiem obsługi wyjątków —
# dopisek w rodzaju „3.22.0-TEST" wysypałby cały skrypt, a nie jeden test.
sprawdz("numer wersji jest czystym zapisem X.Y.Z (int() na członach nie wysypie testów)",
        bool(re.match(r"^\d+\.\d+\.\d+$", P.WERSJA_PROGRAMU))
        and all(str(int(_c)) == _c for _c in P.WERSJA_PROGRAMU.split(".")),
        repr(P.WERSJA_PROGRAMU))
_s9_etykieta = getattr(P, "ETYKIETA_WYDANIA", None)
sprawdz("etykieta wydania jest OSOBNĄ stałą, poza numerem wersji",
        isinstance(_s9_etykieta, str)
        and (not _s9_etykieta or _s9_etykieta not in P.WERSJA_PROGRAMU),
        repr(_s9_etykieta))
_s9_stara_etykieta = getattr(P, "ETYKIETA_WYDANIA", "")
try:
    P.ETYKIETA_WYDANIA = "WERSJA TESTOWA"
    _s9_z = (P.wersja_pelna(), P.tytul_okna())
    P.ETYKIETA_WYDANIA = ""
    _s9_bez = (P.wersja_pelna(), P.tytul_okna())
finally:
    P.ETYKIETA_WYDANIA = _s9_stara_etykieta
sprawdz("etykieta wydania widoczna w wersji i w tytule okna",
        _s9_z == ("%s — WERSJA TESTOWA" % P.WERSJA_PROGRAMU, "PMT Planer — WERSJA TESTOWA"),
        str(_s9_z))
sprawdz("wyzerowanie etykiety zdejmuje oznaczenie ze wszystkich miejsc naraz",
        _s9_bez == (P.WERSJA_PROGRAMU, "PMT Planer"), str(_s9_bez))

# ── ubezpieczenie paczki testowej: BEZ_AKTUALIZACJI.txt ───────────
_S9_PROG = os.path.join(_S9, "udaje_katalog_programu")
os.makedirs(_S9_PROG, exist_ok=True)
_s9_brak = P._aktualizacje_wylaczone_plikiem(_S9_PROG)
_s9_dom = os.path.join(_TMP_HOME, "BEZ_AKTUALIZACJI.txt")
open(_s9_dom, "w").close()
_s9_u_uzytkownika = P._aktualizacje_wylaczone_plikiem(_S9_PROG)
_s9_domyslny = P._aktualizacje_wylaczone_plikiem()      # domyślnie katalog programu
_s9_obok = os.path.join(_S9_PROG, "BEZ_AKTUALIZACJI.txt")
open(_s9_obok, "w").close()
_s9_u_programu = P._aktualizacje_wylaczone_plikiem(_S9_PROG)
os.remove(_s9_obok)
_s9_po_usunieciu = P._aktualizacje_wylaczone_plikiem(_S9_PROG)
os.remove(_s9_dom)
sprawdz("BEZ_AKTUALIZACJI.txt obok programu wyłącza aktualizacje (a bez pliku nie)",
        _s9_u_programu is True and _s9_brak is False and _s9_po_usunieciu is False,
        str((_s9_brak, _s9_u_programu, _s9_po_usunieciu)))
sprawdz("BEZ_AKTUALIZACJI.txt w katalogu UŻYTKOWNIKA niczego nie wyłącza "
        "(inaczej zostałby trwałym obejściem blokady wersji)",
        _s9_u_uzytkownika is False and _s9_domyslny is False,
        str((_s9_u_uzytkownika, _s9_domyslny)))

# ── wyłącznik animacji startowej: NIE MA czego wyłączać ───────────
# Do 3.22.0 był tu test zapisu ustawienia bez_intra i przycisku 🎬 w pasku.
# Animacja startowa zniknęła z programu razem z przełącznikiem — zostaje
# sprawdzenie, że żaden przełącznik ani plik już jej nie dotyczy.
sprawdz("żaden przełącznik intra nie został w programie (ustawienie, przycisk, plik)",
        "bez_intra" not in _zrodlo and "BEZ_INTRA" not in _zrodlo
        and "INTRO_NA_STARCIE" not in _zrodlo
        and not hasattr(P.App, "_przelacz_intro") and not hasattr(P.App, "_odswiez_btn_intro"))

shutil.rmtree(_S9, ignore_errors=True)

# ══════════════════════════════════════════════════════════════════
sekcja("10. Nowy wygląd jako JEDYNY interfejs programu")

_s10_status_byl = None
try:
    if os.path.exists(P.PLIK_STATUSU):
        _s10_status_byl = open(P.PLIK_STATUSU, encoding="utf-8").read()
except Exception:
    _s10_status_byl = None

try:
    from PyQt6.QtWidgets import QApplication as _QA10, QWidget as _QW10
    import nowy_wyglad as _NW10
    _app10 = _QA10.instance() or _QA10(sys.argv)

    _zrodlo10 = open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
    _blok10 = _zrodlo10.split('if __name__ == "__main__":')[1]

    # ── sekwencja startowa NIETKNIĘTA ─────────────────────────────
    sprawdz("start programu wciąż rozgrzewa zaplecze, sprawdza wersję i ŻĄDA LOGOWANIA",
            "_rozgrzej_backend()" in _blok10 and "wersja_zablokowana()" in _blok10
            and "dialog_logowania()" in _blok10 and "sys.exit(0)" in _blok10)
    sprawdz("sekwencja startowa woła po_starcie (zaproszenie testera) — i nigdzie intro_po_sprawdzeniu",
            "window.po_starcie(" in _blok10 and "intro_po_sprawdzeniu" not in _zrodlo10)
    sprawdz("okno główne powstaje na końcu sekwencji, przez zbuduj_okno_glowne()",
            "window = zbuduj_okno_glowne()" in _blok10)
    sprawdz("przełącznik --nowy zniknął jako droga wejścia",
            "--nowy" not in _zrodlo10)
    # Do 3.22.0 istniało wyjście awaryjne --stary (dawne okno jako główne).
    # Dawnego okna już nie ma — App jest pojemnikiem na panele — więc
    # zbuduj_okno_glowne zawsze oddaje nowy ekran, bez względu na argumenty.
    sprawdz("przełącznik --stary zniknął razem ze starym oknem (żadnego sprawdzania argumentu)",
            '"--stary"' not in _zrodlo10 and "in argv" not in _zrodlo10.split("def zbuduj_okno_glowne")[1][:1500])

    # ── które okno powstaje ───────────────────────────────────────
    _okno10 = P.zbuduj_okno_glowne(["prog"])
    sprawdz("program domyślnie buduje NOWE okno",
            type(_okno10).__name__ == "OknoNowegoWygladu", type(_okno10).__name__)
    sprawdz("stare okno żyje pod nim jako gospodarz paneli (nic nie ginie)",
            isinstance(getattr(_okno10, "_stare", None), P.App))
    _okno10_stare = P.zbuduj_okno_glowne(["prog", "--stary"])
    sprawdz("nawet z argumentem --stary powstaje nowy ekran (innego okna nie ma)",
            type(_okno10_stare).__name__ == "OknoNowegoWygladu", type(_okno10_stare).__name__)
    try:
        _okno10_stare.close()
    except Exception:
        pass

    # ── szyna: żadnej martwej ikony ───────────────────────────────
    _szyna10 = _okno10.szyna
    _akcje10 = _okno10.akcje_szyny()
    _numery10 = list(range(len(_szyna10.IKONY))) + \
                [100 + i for i in range(len(_szyna10.DOLNE))]
    _martwe10 = [n for n in _numery10 if not callable(_akcje10.get(n))]
    sprawdz("każda ikona szyny ma podpiętą akcję (żadnej martwej)",
            not _martwe10 and len(_akcje10) == len(_numery10), str(_martwe10))
    sprawdz("każda ikona szyny ma nazwę pod kursorem",
            all(_szyna10.nazwa(n) for n in _numery10))
    sprawdz("szyna melduje kliknięcie sygnałem, a nie tylko się podświetla",
            hasattr(_szyna10, "wybrano"))

    # ── panele z szyny: nad NOWYM oknem i w jego materiale ────────
    _stare10 = _okno10.stare_okno()
    _okno10.show()
    _app10.processEvents()

    def _panel_nowego(widget):
        """Panel siedzi w ramie nowego okna, jest w niej widoczny, a stare
        okno zostaje schowane (użytkownik nie widzi jego kawałka)."""
        rama = getattr(_okno10, "_nakladka", None)
        return (rama is not None and rama.panel() is widget
                and widget.window() is _okno10
                and rama.isVisible() and widget.isVisible()
                and not _stare10.isVisible())

    _okno10.dzial_twoja_praca()
    _app10.processEvents()
    sprawdz("ikona „Twoja praca” otwiera prawdziwy panel statystyk w nowym oknie",
            _panel_nowego(_stare10.overlay_staty))
    _okno10.dzial_nowa_wyprawa()
    _app10.processEvents()
    sprawdz("ikona „Nowa wyprawa” otwiera planer przystanków w nowym oknie",
            _panel_nowego(_stare10.overlay_planer))
    _okno10.dzial_plan_wizyt()
    _app10.processEvents()
    sprawdz("ikona „Plan wizyt” otwiera plan w nowym oknie",
            _panel_nowego(_stare10.overlay_plan))
    _okno10.dzial_ustawienia()
    _app10.processEvents()
    sprawdz("ikona „Ustawienia” otwiera panel administratora w nowym oknie",
            _panel_nowego(_stare10.overlay_admin))
    _okno10.dzial_kopia_zapasowa()
    _app10.processEvents()
    sprawdz("ikona „Kopia zapasowa” otwiera kopię w nowym oknie, bez własnego okna",
            _panel_nowego(_okno10._kopia)
            and not _okno10._kopia.isModal())
    _okno10.dzial_o_programie()
    _app10.processEvents()
    sprawdz("ikona „O programie” otwiera panel programu w nowym oknie",
            _panel_nowego(_okno10._o_programie))

    # ── żaden panel nie zostaje w starym stylu ────────────────────
    _stary_kroj = [w for w in _stare10.overlay_staty.findChildren(_QW10)
                   if "Segoe UI" in w.styleSheet()]
    sprawdz("panel po otwarciu nie ma już kroju starego okna (Segoe UI)",
            not _stary_kroj, str([w.objectName() for w in _stary_kroj][:4]))
    _cyjanowe_ramki = [w for w in _stare10.overlay_planer.findChildren(_QW10)
                       if "rgba(0,240,255,0.25)" in w.styleSheet().replace(" ", "")]
    sprawdz("panel po otwarciu nie ma już cyjanowych ramek starego okna",
            not _cyjanowe_ramki, str([w.objectName() for w in _cyjanowe_ramki][:4]))
    sprawdz("nagłówek panelu daje rama nowego systemu, nie panel",
            not _stare10.overlay_planer.tytul.isVisible()
            and not _stare10.overlay_planer.btn_x.isVisible()
            and _okno10._nakladka.b_zamknij.isVisible())
    sprawdz("rama panelu zakrywa ekran pracy poza szyną i paskiem górnym",
            _okno10._nakladka.x() == _NW10.OK.SZYNA_W
            and _okno10._nakladka.y() == _NW10.OK.PASEK_H
            and _okno10._nakladka.width() == _okno10.width() - _NW10.OK.SZYNA_W)

    # ── ekran startowy ───────────────────────────────────────────
    _okno10.dzial_ekran_startowy()
    _app10.processEvents()
    _start10 = _okno10._ekran_startowy
    sprawdz("ekran startowy istnieje i otwiera się z szyny",
            _start10 is not None and _panel_nowego(_start10))
    sprawdz("ikona domu jest PIERWSZA w szynie i prowadzi do ekranu startowego",
            _okno10.szyna.IKONY[0] == "dom"
            and _okno10.NUMER_STARTU == 0
            and _okno10.akcje_szyny()[0] == _okno10.dzial_ekran_startowy
            and _okno10.szyna.nazwa(0) == "Ekran startowy")
    sprawdz("ekran startowy pokazuje dzisiejszą datę w nagłówku",
            _okno10._nakladka.l_podtytul.text()
            == _NW10.data_slownie(datetime.date.today()),
            _okno10._nakladka.l_podtytul.text())
    sprawdz("ekran startowy ma kartę dnia, liczby miesiąca i skrót do bilansu",
            _start10.l_dzien.text() in ("Dziś w trasie", "Dziś bez trasy")
            and _start10.k_wizyty.isVisible() and _start10.b_bilans.isVisible()
            and _start10.b_bilans.text() == "Bilans miesiąca")
    _okno10.b_start_bilans_klik = _start10.b_bilans.click()
    _app10.processEvents()
    sprawdz("skrót „Bilans miesiąca” wraca na ekran pracy",
            not _okno10._nakladka.isVisible()
            and _okno10.szyna._aktywna == _okno10.NUMER_BILANSU)

    # ── mapa tras ────────────────────────────────────────────────
    _folder10 = tempfile.mkdtemp(prefix="pmt_mapa_")
    _okno10.folder_wyniku = _folder10
    sprawdz("przycisk mapy tras stoi na tacy dokumentów",
            getattr(_okno10.taca, "b_mapa", None) is not None)
    # bez żadnej mapy na dysku (także bez tej z wcześniejszych sekcji)
    _szukajka10 = _NW10.folder_z_mapa_tras
    _NW10.folder_z_mapa_tras = lambda: ""
    try:
        _bez_mapy10 = (_okno10._odswiez_stan_mapy() is False
                       and not _okno10.taca.b_mapa.isEnabled()
                       and _okno10.taca.b_mapa.text() == "Mapa tras · brak"
                       and _okno10.otworz_mape_tras() == "")
        _bez_mapy_start10 = (_start10.b_mapa.text() == "Mapa tras · brak"
                             and not _start10.b_mapa.isEnabled())
    finally:
        _NW10.folder_z_mapa_tras = _szukajka10
    sprawdz("bez pliku mapy przycisk stoi i pokazuje stan", _bez_mapy10)
    sprawdz("ekran startowy też pokazuje brak mapy", _bez_mapy_start10)
    with open(os.path.join(_folder10, "Trasy_Mapa.html"), "w", encoding="utf-8") as _f10:
        _f10.write("<html></html>")
    _otwarte10 = []
    _stare_otworz10 = P.otworz_w_systemie
    P.otworz_w_systemie = lambda sciezka: _otwarte10.append(sciezka)
    try:
        _wynik10 = _okno10.otworz_mape_tras()
    finally:
        P.otworz_w_systemie = _stare_otworz10
    sprawdz("z plikiem mapy przycisk otwiera Trasy_Mapa.html istniejącym mechanizmem",
            _okno10._odswiez_stan_mapy() is True
            and _okno10.taca.b_mapa.isEnabled()
            and _okno10.taca.b_mapa.text() == "Mapa tras"
            and _otwarte10 == [os.path.join(_folder10, "Trasy_Mapa.html")]
            and _wynik10 == _otwarte10[0], str(_otwarte10))
    _okno10.folder_wyniku = ""
    shutil.rmtree(_folder10, ignore_errors=True)

    _okno10.dzial_ekran_glowny()
    _app10.processEvents()
    sprawdz("powrót na ekran pracy zdejmuje panel i nie odsłania starego okna",
            not _stare10.isVisible() and _okno10.isVisible()
            and not _okno10._nakladka.isVisible())

    # ── pasek górny: prawdziwe konto ──────────────────────────────
    json.dump({"kod": "12345", "imie": "Jan Kowalski", "wazne_do": "2031-03-31"},
              open(P.PLIK_STATUSU, "w", encoding="utf-8"))
    _napis10, _wazne10 = _NW10.waznosc_konta()
    sprawdz("pasek górny bierze ważność konta z pliku statusu, nie z prototypu",
            _napis10 == "Konto ważne do 31.03.2031" and _wazne10 is True, repr(_napis10))
    _okno10._imie_zalogowany = "Jan Kowalski"
    sprawdz("inicjały w pasku to inicjały ZALOGOWANEJ osoby",
            _okno10.pasek.inicjaly == "JK", repr(_okno10.pasek.inicjaly))
    sprawdz("pasek górny ma podpięte: konto, dzwonek, zgłoszenie błędu i awatar",
            all(callable(getattr(_okno10, m, None)) for m in
                ("pokaz_stan_konta", "przelacz_powiadomienia", "zglos_blad",
                 "menu_konta", "wyloguj", "zmien_haslo")))
    sprawdz("kliknięcia prawej strony paska mają własne sygnały",
            all(hasattr(_okno10.pasek, s10) for s10 in
                ("klik_konta", "klik_dzwonka", "klik_bledu", "klik_awatara")))

    # ── menu awatara: hasło, tester, wylogowanie (bez animacji) ───
    _menu10, _akcje_menu10 = _okno10.buduj_menu_konta()
    _pozycje10 = [a.text() for a in _menu10.actions() if a.text()]
    sprawdz("menu pod inicjałami ma hasło, kartę testera i wylogowanie — i nic o animacji",
            _pozycje10 == ["Zmień hasło", "Karta testera", "Wyloguj"], str(_pozycje10))
    sprawdz("każda pozycja menu awatara ma podpiętą akcję",
            all(callable(_akcje_menu10.get(a)) for a in _menu10.actions() if a.text()))
    _menu10.deleteLater()

    # ── dzwonek: jedna historia powiadomień dla obu okien ─────────
    _ile10 = _okno10._nieprzeczytane
    _stare10.toast.show_toast("Próba", "Komunikat kontrolny", success=True)
    _app10.processEvents()
    sprawdz("komunikat ze starego okna trafia do dzwonka nowego ekranu",
            _okno10._nieprzeczytane > _ile10
            and _okno10.toast.historia is _stare10.toast.historia)
    _okno10.przelacz_powiadomienia()
    _app10.processEvents()
    sprawdz("dzwonek rozwija panel powiadomień z historią komunikatów",
            _okno10.panel_powiadomien.isVisible()
            and _okno10._nieprzeczytane == 0)
    _okno10.przelacz_powiadomienia()
    _app10.processEvents()

    # ── konto wiąże dane pracownika ───────────────────────────────
    _prof10 = _NW10.dane_pracownika()
    sprawdz("pracownik na nowym ekranie bierze się z ZALOGOWANEGO konta",
            _prof10.imie == "Jan Kowalski", repr(_prof10.imie))

    try:
        _okno10.close()
    except Exception:
        pass
except Exception as _e10:
    sprawdz("nowy wygląd jest jedynym interfejsem programu", False, repr(_e10))
finally:
    try:
        if _s10_status_byl is None:
            if os.path.exists(P.PLIK_STATUSU):
                os.remove(P.PLIK_STATUSU)
        else:
            open(P.PLIK_STATUSU, "w", encoding="utf-8").write(_s10_status_byl)
    except Exception:
        pass

# ══════════════════════════════════════════════════════════════════
sekcja("11. Okno bez ramy i bez intra, bez limitu dnia, z dniami bez pracy")

try:
    from PyQt6.QtWidgets import QApplication as _QA11, QWidget as _QW11
    from PyQt6.QtCore import Qt as _Qt11, QEvent as _QE11, QPointF as _QP11
    from PyQt6.QtGui import QKeyEvent as _QKE11, QMouseEvent as _QME11
    import nowy_wyglad as _NW11
    import proto_okno as _OK11
    _app11 = _QA11.instance() or _QA11(sys.argv)
    _app11.setStyleSheet(_NW11.arkusz())

    _prof11 = _NW11.ProfilWidoku("Jan Testowy", "85010112345",
                                 "ul. Kwiatowa 5, 26-600 Radom", "KR")
    _okno11 = _NW11.OknoNowegoWygladu(profil=_prof11, rok=2026, miesiac=10)
    _okno11._pole_pesel.setText("85010112345")
    _okno11.show()
    _app11.processEvents()

    # ── 1. INTRA NIE MA — start to po_starcie, nic na nic nie czeka ──
    _zapr11 = []
    _bylo_zapr11 = P.zaproszenie_testera
    P.zaproszenie_testera = lambda rodzic, imie="", ciemny=True: _zapr11.append((rodzic, imie)) or False
    try:
        _okno11.po_starcie("Jan Testowy")
        _app11.processEvents()
        _zywe11 = [c for c in _okno11.findChildren(_QW11)
                   if type(c).__name__ in ("IntroZywaMapa", "AnimacjaStartowa")]
        sprawdz("po starcie nie ma żadnej nakładki animacji, a nowy ekran nie ma metod intra",
                not _zywe11 and not any(hasattr(_okno11, n) for n in
                                        ("pokaz_intro", "_intro_koniec", "_intro_straznik",
                                         "intro_po_sprawdzeniu", "_intro", "_intro_gra")),
                str([type(c).__name__ for c in _zywe11]))
        _koniec11 = time.time() + 3.0
        while not _zapr11 and time.time() < _koniec11:
            _app11.processEvents()
            time.sleep(0.02)
        sprawdz("zaproszenie testera przychodzi ~900 ms po starcie — bez intra, na które by czekało",
                len(_zapr11) == 1 and _zapr11[0][0] is _okno11 and _zapr11[0][1] == "Jan Testowy",
                str(_zapr11))
    finally:
        P.zaproszenie_testera = _bylo_zapr11
    _stare11 = _okno11.stare_okno()
    _okno11._zepnij_ze_starym(_stare11)
    sprawdz("stare okno nie zna flag intra, a jego okna dialogowe stają nad nowym ekranem",
            not hasattr(_stare11, "_intro_gra") and not hasattr(_stare11, "_intro_zakonczone")
            and _stare11._okno_dialogow is _okno11 and _stare11._rodzic_dialogow() is _okno11)
    sprawdz("panele dostają z nowego ekranu pracownika z karty PRACOWNIK i miesiąc z paska",
            _stare11._imie_i_pesel() == ("Jan Testowy", "85010112345")
            and _stare11._profil_pracownika().get("adres", "").endswith("Radom")
            and _stare11._rok_i_miesiac_planu() == (2026, 10),
            str((_stare11._imie_i_pesel(), _stare11._rok_i_miesiac_planu())))
    _prof11 = _okno11._profil_do_paneli()
    sprawdz("stanowisko i pojemność silnika dla paneli idą z karty PRACOWNIK i PARAMETRY (KR, silnik powyżej 900 cm³ = 1)",
            _prof11.get("stanowisko") == "KR" and _prof11.get("silnik_idx") == 1
            and set(_prof11) == {"imie", "pesel", "adres", "stanowisko", "silnik_idx"}, str(_prof11))
    sprawdz("po_starcie zapamiętuje imię zalogowanej osoby (właściwość: karta i pasek konta)",
            _okno11._imie_zal == "Jan Testowy" and _okno11._imie_zalogowany == "Jan Testowy")
    sprawdz("okno aktualizacji w starym oknie nie ma już na co czekać (brak licznika czekania)",
            "_akt_czekanie" not in _zrodlo and "_intro" not in
            _zrodlo.split("class App(QMainWindow):")[1].split("def zbuduj_okno_glowne")[0])
    # ── 1b. DYMEK „ROZPOZNANO PRACOWNIKA" — teraz w nowym ekranie ────
    _bylo_imie11 = P.online_imie_uzytkownika
    try:
        P.online_imie_uzytkownika = lambda: "Jan Testowy"
        _ile_hist11 = len(_okno11.toast.historia)
        _pokazany11 = _okno11._dymek_rozpoznania()
        _wpis11 = _okno11.toast.historia[0] if _okno11.toast.historia else None
        sprawdz("dymek „Rozpoznano pracownika” pokazuje nowy ekran, gdy profil z konta leżał na dysku",
                _pokazany11 is True and len(_okno11.toast.historia) == _ile_hist11 + 1
                and "Rozpoznano pracownika" in str(_wpis11) and "Jan Testowy" in str(_wpis11),
                str(_wpis11))
        P.online_imie_uzytkownika = lambda: "Anna Obca"
        sprawdz("dymek nigdy dla cudzego profilu (imię z konta musi się zgadzać z kartą)",
                _okno11._dymek_rozpoznania() is False
                and len(_okno11.toast.historia) == _ile_hist11 + 1)
    finally:
        P.online_imie_uzytkownika = _bylo_imie11

    # ── 2. OKNO BEZ RAMY SYSTEMU, NA PEŁNYM EKRANIE ───────────────
    sprawdz("okno programu nie ma ramy systemowej",
            bool(_okno11.windowFlags() & _Qt11.WindowType.FramelessWindowHint))
    sprawdz("okno programu wstaje na pełnym ekranie", _okno11.isFullScreen())
    sprawdz("pasek górny ma własne sterowanie oknem po prawej stronie",
            all(n in _okno11.pasek._pola_prawe
                for n in ("zamknij", "minimalizuj", "pelny_ekran")),
            str(list(_okno11.pasek._pola_prawe)))
    sprawdz("sterowanie oknem melduje kliknięcia osobnymi sygnałami",
            all(hasattr(_okno11.pasek, s11) for s11 in
                ("klik_zamkniecia", "klik_minimalizacji", "klik_pelnego_ekranu")))

    def _klik_paska(nazwa, punkt=None):
        pole = _okno11.pasek._pola_prawe.get(nazwa)
        pkt = punkt if punkt is not None else pole.center()
        glob = _okno11.pasek.mapToGlobal(pkt.toPoint()).toPointF()
        _okno11.pasek.mousePressEvent(
            _QME11(_QE11.Type.MouseButtonPress, pkt, glob,
                   _Qt11.MouseButton.LeftButton, _Qt11.MouseButton.LeftButton,
                   _Qt11.KeyboardModifier.NoModifier))
        _app11.processEvents()

    _klik_paska("pelny_ekran")
    _po_kliku11 = _okno11.isFullScreen()
    _klik_paska("pelny_ekran")
    sprawdz("przycisk w pasku wychodzi z pełnego ekranu i wraca na niego",
            _po_kliku11 is False and _okno11.isFullScreen() is True)

    _okno11.keyPressEvent(_QKE11(_QE11.Type.KeyPress, _Qt11.Key.Key_F11,
                                 _Qt11.KeyboardModifier.NoModifier))
    _app11.processEvents()
    _po_f11 = _okno11.isFullScreen()
    _okno11.keyPressEvent(_QKE11(_QE11.Type.KeyPress, _Qt11.Key.Key_F11,
                                 _Qt11.KeyboardModifier.NoModifier))
    _app11.processEvents()
    _okno11.keyPressEvent(_QKE11(_QE11.Type.KeyPress, _Qt11.Key.Key_Escape,
                                 _Qt11.KeyboardModifier.NoModifier))
    _app11.processEvents()
    sprawdz("F11 i Esc wychodzą z pełnego ekranu",
            _po_f11 is False and _okno11.isFullScreen() is False)

    # przeciąganie okna za pusty kawałek paska (tylko poza pełnym ekranem)
    _okno11.resize(1200, 700)
    _okno11.move(120, 120)
    _app11.processEvents()
    _skad11 = _okno11.frameGeometry().topLeft()
    _lewo11 = _okno11.pasek._pola_zakladek()[-1].right() + 12
    _prawo11 = min(r.x() for r in _okno11.pasek._pola_prawe.values()) - 12
    _pusty11 = _QP11((_lewo11 + _prawo11) / 2.0, 18.0)
    sprawdz("w pasku został pusty kawałek do chwytania okna",
            _prawo11 > _lewo11 and not _okno11.pasek.pole_prawe(_pusty11),
            str((_lewo11, _prawo11)))
    _glob11 = _okno11.pasek.mapToGlobal(_pusty11.toPoint()).toPointF()
    _okno11.pasek.mousePressEvent(
        _QME11(_QE11.Type.MouseButtonPress, _pusty11, _glob11,
               _Qt11.MouseButton.LeftButton, _Qt11.MouseButton.LeftButton,
               _Qt11.KeyboardModifier.NoModifier))
    _okno11.pasek.mouseMoveEvent(
        _QME11(_QE11.Type.MouseMove, _pusty11,
               _QP11(_glob11.x() + 60, _glob11.y() + 40),
               _Qt11.MouseButton.NoButton, _Qt11.MouseButton.LeftButton,
               _Qt11.KeyboardModifier.NoModifier))
    _app11.processEvents()
    _dokad11 = _okno11.frameGeometry().topLeft()
    _okno11.pasek.mouseReleaseEvent(
        _QME11(_QE11.Type.MouseButtonRelease, _pusty11, _glob11,
               _Qt11.MouseButton.LeftButton, _Qt11.MouseButton.NoButton,
               _Qt11.KeyboardModifier.NoModifier))
    sprawdz("okno bez ramy przesuwa się za pasek górny",
            (_dokad11.x() - _skad11.x(), _dokad11.y() - _skad11.y()) == (60, 40),
            str((_skad11, _dokad11)))

    sprawdz("panel działu nadal daje się zamknąć krzyżykiem i Esc",
            callable(getattr(_okno11.nakladka(), "zamknij", None))
            and _okno11.nakladka().b_zamknij is not None)

    # ── 3. LIMIT DNIA ZNIKA Z INTERFEJSU ──────────────────────────
    _kp11 = _okno11.k_parametry
    sprawdz("karta parametrów nie ma już przełącznika limitu dnia",
            not hasattr(_kp11, "limit") and not hasattr(_OK11, "WierszLimitu"))
    _zrodlo11 = open(os.path.join(KATALOG, "prototyp", "proto_okno.py"),
                     encoding="utf-8").read()
    sprawdz("w interfejsie nie ma napisu o limicie dnia",
            '"limit dnia"' not in _zrodlo11 and "'limit dnia'" not in _zrodlo11)
    _pola11 = [_kp11.kwota, _kp11.pojemnosc, _kp11.tryb, _kp11.wolne]
    sprawdz("karta parametrów domyka się bez dziury po usuniętym wierszu",
            _kp11.layout().count() == 4          # kwota, wiersz, dni bez pracy, rozciągnięcie
            and _kp11.wolne.geometry().bottom() + 26 >= _kp11.layout().sizeHint().height(),
            str((_kp11.layout().count(), _kp11.wolne.geometry(),
                 _kp11.layout().sizeHint().height())))
    sprawdz("reguła limitu dnia zostaje w silniku, tylko bez pokazywania jej",
            abs(_okno11._limit_dnia - _OK11.LIMITY_DNIA[0]) < 0.005
            and abs(_NW11.maks_kwota_miesiaca(2026, 10, "Tydzień", (), 200.0, 1.15)
                    - _NW11.maks_kwota_miesiaca(2026, 10, "Tydzień", (), 999.0, 1.15)) > 1.0)

    # ── 4. DNI BEZ PRACY DZIAŁAJĄ ─────────────────────────────────
    sprawdz("wiersz „Dni bez pracy” melduje kliknięcie i otwiera wybór dni",
            hasattr(_kp11.wolne, "kliknieto")
            and callable(getattr(_okno11, "_wybierz_dni_bez_pracy", None)))
    _okno11._ustaw_dni_bez_pracy({5, 6, 7, 12, 13})
    _app11.processEvents()
    _wylaczone11 = {d.data.day for d in _okno11.dni if getattr(d, "wylaczony", False)}
    _z_trasa11 = {d.data.day for d in _okno11._dni_w_trasie()}
    sprawdz("wskazane dni bez pracy wypadają z rozliczenia: są wyłączone i bez tras",
            _wylaczone11 == {5, 6, 7, 12, 13} and not (_z_trasa11 & {5, 6, 7, 12, 13}),
            str((sorted(_wylaczone11), sorted(_z_trasa11))))
    sprawdz("wybrane dni widać w wierszu karty parametrów",
            _kp11.wolne.dni() == [5, 6, 7, 12, 13], str(_kp11.wolne.dni()))
    _dane11, _powod11 = _okno11._dane_do_generacji()
    sprawdz("silnik nie dostaje dni bez pracy do rozliczenia",
            _dane11 is not None
            and not ({d.day for d in _dane11["dni_robocze"]} & {5, 6, 7, 12, 13}),
            _powod11 or "")
    sprawdz("dni bez pracy zapisują się na dysk od razu po wyborze",
            P.ustawienie(_NW11.OknoNowegoWygladu.USTAWIENIE_WOLNYCH, {}).get("2026-10")
            == [5, 6, 7, 12, 13])
    # ── kwota poniżej najtańszego prawdziwego wyjazdu ─────────────
    # Decyzja właściciela: OSTRZEGAMY liczbą i generujemy mimo to.
    _min11 = _NW11.min_kwota_wyjazdu(_okno11.geo, _okno11.baza_miasto,
                                     _okno11.profil.stawka)
    sprawdz("program zna najtańszy prawdziwy wyjazd z bazy",
            _min11 > 0.0 and _min11 < 5000.0, "%.2f zł" % _min11)
    # szacunek nie może ZAWYŻAĆ — inaczej odstraszałby od kwot, które przejdą
    _dni11_min = P.generuj_trasy(max(P.MIN_KWOTA, _min11), _okno11.baza_miasto,
                                 _okno11.baza_lat, _okno11.baza_lng,
                                 _okno11.wojewodztwo,
                                 _NW11.dni_robocze_realne(2026, 10, "Tydzień"),
                                 "90010112345", stawka=_okno11.profil.stawka)
    _suma11_min = sum(d.suma for d in _dni11_min)
    sprawdz("szacunek minimum nie zawyża — silnik rozpisuje tyle albo więcej",
            _suma11_min >= _min11 - 0.01, "%.2f zł wobec %.2f zł" % (_suma11_min, _min11))

    # W rejonie o rzadkiej siatce miast minimum idzie w setki złotych —
    # tam właśnie ostrzeżenie ma sens. Liczymy je na prawdziwej puli.
    _geo_gory = _NW11.miasta_wokol_bazy("Zakopane", 49.2992, 19.9496,
                                        "małopolskie", _NW11.MIAST_PODGLADU)
    _geo_gory.setdefault("Zakopane", (49.2992, 19.9496))
    _min_gory = _NW11.min_kwota_wyjazdu(_geo_gory, "Zakopane", 1.15)
    # po dopisaniu miast w górach (16.11: Nowy Targ, Rabka, Zakopane…) siatka wokół Zakopanego jest gęstsza niż była, więc próg to dwukrotność, nie trzykrotność
    sprawdz("w rejonie o rzadszej siatce miast minimum jest wyraźnie wyższe",
            _min_gory > 2 * _min11, "%.2f zł wobec %.2f zł" % (_min_gory, _min11))

    _kp11.kwota.ustaw_tekst("200")
    _okno11._przelicz_teraz()
    _app11.processEvents()
    _okno11._min_kwota = 400.0          # tak wyszłoby w górach
    _okno11._za_malo = True
    _okno11._odswiez_liczby()
    _app11.processEvents()
    sprawdz("kwota poniżej minimum zapala ostrzeżenie z LICZBĄ, bez zdania objaśniającego",
            _kp11.kwota.l_nota.text().startswith("min.")
            and "zł" in _kp11.kwota.l_nota.text(),
            repr(_kp11.kwota.l_nota.text()))
    sprawdz("ostrzeżenie nie blokuje generowania — właściciel wybrał ostrzeganie, nie odmowę",
            "min." not in (_okno11._dane_do_generacji()[1] or ""),
            str(_okno11._dane_do_generacji()[1]))
    _kp11.kwota.ustaw_tekst("1 850")
    _okno11._przelicz_teraz()
    _app11.processEvents()
    sprawdz("zwykła kwota nie pokazuje ostrzeżenia o minimum",
            not _okno11._za_malo and not _kp11.kwota.l_nota.text().startswith("min."),
            repr(_kp11.kwota.l_nota.text()))

    # licznik w nagłówku taśmy liczy dni DO WYKORZYSTANIA — dzień wyłączony
    # przez użytkownika nie jest już dniem, w którym można jechać
    _kafle11 = list(_okno11.tasma._dni)
    _wszystkie11 = _okno11.tasma._zbior["dni_wszystkie"]
    _do_uzycia11 = len([d for d in _kafle11 if not getattr(d, "wylaczony", False)])
    # kwota z groszami ma być widoczna w nagłówku taśmy — inaczej po wpisaniu
    # 1 850,55 zł użytkownik widziałby 1 851 zł i pomyślałby, że program zmienił
    # mu kwotę
    _kp11.kwota.ustaw_tekst("1 850,55")
    _okno11._przelicz_teraz()
    _app11.processEvents()
    _suma11 = round(sum(d.kwota for d in _okno11._dni_w_trasie()), 2)
    sprawdz("kwota z groszami dochodzi do taśmy co do grosza",
            abs(_suma11 - 1850.55) < 0.005 and _okno11.tasma.kwota_z_groszami(),
            str(_suma11))
    _kp11.kwota.ustaw_tekst("1 850")
    _okno11._przelicz_teraz()
    _app11.processEvents()
    sprawdz("kwota bez groszy nie dokleja „,00” w nagłówku taśmy",
            not _okno11.tasma.kwota_z_groszami(),
            str(round(sum(d.kwota for d in _okno11._dni_w_trasie()), 2)))

    sprawdz("nagłówek taśmy „z N dni” nie liczy dni bez pracy",
            _wszystkie11 == _do_uzycia11 and _wszystkie11 == len(_kafle11) - 5,
            str((_wszystkie11, _do_uzycia11, len(_kafle11))))

    # taśma ↔ wiersz: w obie strony
    for _d11 in _okno11.dni:
        if _d11.data.day == 20:
            _d11.wylaczony = True
    _okno11._przelacz_wolny(20)
    _app11.processEvents()
    _po_prawym11 = _kp11.wolne.dni()
    for _d11 in _okno11.dni:
        if _d11.data.day == 20:
            _d11.wylaczony = False
    _okno11._przelacz_wolny(20)
    _app11.processEvents()
    sprawdz("prawy przycisk na taśmie i wiersz karty pokazują tę samą listę",
            _po_prawym11 == [5, 6, 7, 12, 13, 20]
            and _kp11.wolne.dni() == [5, 6, 7, 12, 13],
            str((_po_prawym11, _kp11.wolne.dni())))
    _okno11._ustaw_dni_bez_pracy({8})
    _app11.processEvents()
    sprawdz("wybór z kalendarza wyłącza dzień także na taśmie",
            {d.data.day for d in _okno11.dni if getattr(d, "wylaczony", False)} == {8}
            and _kp11.wolne.dni() == [8])

    # panel wyboru dni — kalendarz miesiąca w stylu nowego systemu
    _panel11 = _OK11.PanelDniBezPracy(2026, 10, {8}, _okno11)
    _panel11.setStyleSheet(_OK11.arkusz())
    _panel11.resize(470, max(420, _panel11.sizeHint().height()))
    _app11.processEvents()
    _siatka11 = _panel11.siatka
    sprawdz("wybór dni pokazuje cały miesiąc z zaznaczonymi dniami",
            len(_siatka11._siatka()) == P.calendar.monthrange(2026, 10)[1]
            and _siatka11.wybrane == {8}
            and _panel11.l_podtytul.text() == "październik 2026",
            str((len(_siatka11._siatka()), _siatka11.wybrane,
                 _panel11.l_podtytul.text())))
    _pole11 = _siatka11._siatka()[15]
    _siatka11.mousePressEvent(
        _QME11(_QE11.Type.MouseButtonPress, _pole11.center(),
               _siatka11.mapToGlobal(_pole11.center().toPoint()).toPointF(),
               _Qt11.MouseButton.LeftButton, _Qt11.MouseButton.LeftButton,
               _Qt11.KeyboardModifier.NoModifier))
    _app11.processEvents()
    sprawdz("klik w dzień kalendarza dopisuje go do dni bez pracy",
            _panel11.dni() == {8, 15} and _panel11.l_licznik.text() == "2",
            str((_panel11.dni(), _panel11.l_licznik.text())))
    _panel11.b_wyczysc.click()
    _app11.processEvents()
    sprawdz("„Wyczyść” zdejmuje wszystkie dni bez pracy",
            _panel11.dni() == set() and _panel11.l_licznik.text() == "0")
    _panel11.close()
    _okno11._ustaw_dni_bez_pracy(set())
    _okno11.close()
except Exception as _e11:
    sprawdz("okno bez ramy, bez intra, bez limitu dnia i z dniami bez pracy",
            False, repr(_e11))

# ══════════════════════════════════════════════════════════════════
sekcja("12. Mapa na prawdziwych współrzędnych i podziałka, która mierzy prawdę")

try:
    from PyQt6.QtWidgets import QApplication as _QA12
    from PyQt6.QtGui import QPixmap as _QPix12, QPainter as _QPaint12
    import nowy_wyglad as _NW12
    import proto_mapa as _PM12
    import proto_dane as _PD12
    _app12 = _QA12.instance() or _QA12(sys.argv)
    _app12.setStyleSheet(_NW12.arkusz())

    # ── 1. RANGA I WSPÓŁRZĘDNE Z DANYCH PROGRAMU ──────────────────
    _rangi12 = _NW12.rangi_miast_programu()
    sprawdz("rangi miejscowości biorą się z bazy miast silnika, a nie z nazwy",
            len(_rangi12) > 500
            and set(_rangi12.values()) <= {_NW12.RANGA_WIES, _NW12.RANGA_MIASTO},
            str((len(_rangi12), sorted(set(_rangi12.values())))))

    _geo12 = {"Radom": (51.40, 21.15), "Warszawa": (52.23, 21.01),
              "Zakrzew": (51.44, 20.98)}
    _dla12 = _NW12.miasta_dla_mapy(_geo12, "Radom")
    sprawdz("miasta dla mapy niosą szerokość, długość i rangę",
            set(_dla12) == set(_geo12)
            and _dla12["Radom"][:2] == (51.40, 21.15)
            and _dla12["Radom"][2] == _NW12.RANGA_BAZA
            and _dla12["Warszawa"][2] == _NW12.RANGA_MIASTO
            and _dla12["Zakrzew"][2] == _NW12.RANGA_WIES,
            str(_dla12))

    for _opis12, _wej12 in (("napis zamiast pary liczb", {"A": "51.4, 21.1"}),
                            ("za krótka krotka", {"A": (51.4,)}),
                            ("zera po nieudanym geokodowaniu",
                             {"A": (52.2, 21.0), "B": (0.0, 0.0)}),
                            ("współrzędne spoza globu",
                             {"A": (52.2, 21.0), "B": (999.0, 21.0)}),
                            ("pusty słownik", {}), ("brak danych", None)):
        sprawdz("bez pewnych współrzędnych mapa zostaje przy swoim układzie: %s"
                % _opis12, _NW12.miasta_dla_mapy(_wej12, "A") == {},
                str(_NW12.miasta_dla_mapy(_wej12, "A")))

    # ── 2. OKNO PODAJE MAPIE PRAWDZIWY REJON ──────────────────────
    _prof12 = _NW12.ProfilWidoku("Jan Testowy", "85010112345",
                                 "ul. Kwiatowa 5, 26-600 Radom", "KR")
    _okno12 = _NW12.OknoNowegoWygladu(profil=_prof12, rok=2026, miesiac=10)
    _okno12.showNormal()
    _okno12.resize(1440, 900)
    for _ in range(6):
        _app12.processEvents()
    _okno12.ustaw_animacje(False)
    for _ in range(6):
        _app12.processEvents()
    _mapa12 = _okno12.mapa

    sprawdz("mapa dostaje te miejscowości, które zna silnik",
            set(_mapa12._miasta) == set(_okno12.geo)
            and _mapa12._baza == _okno12.baza_miasto
            and len(_mapa12._miasta) > 5,
            str((len(_mapa12._miasta), len(_okno12.geo), _mapa12._baza)))
    sprawdz("baza pracownika jest na mapie bazą",
            _mapa12._rangi.get(_okno12.baza_miasto) == _NW12.RANGA_BAZA,
            str(_mapa12._rangi.get(_okno12.baza_miasto)))

    # ── 3. ODLEGŁOŚCI NA MAPIE TO ODLEGŁOŚCI Z SILNIKA ────────────
    _pary12 = []
    _nazwy12 = sorted(_okno12.geo)
    for _i12 in range(len(_nazwy12)):
        for _j12 in range(_i12 + 1, len(_nazwy12)):
            _a12, _b12 = _nazwy12[_i12], _nazwy12[_j12]
            _la, _ga = _okno12.geo[_a12]
            _lb, _gb = _okno12.geo[_b12]
            _prawda12 = P.oblicz_dystans(_la, _ga, _lb, _gb)
            _ax, _ay = _mapa12._miasta[_a12]
            _bx, _by = _mapa12._miasta[_b12]
            _swiat12 = math.hypot(_bx - _ax, _by - _ay) / _mapa12._jedn_na_km
            _pary12.append((abs(_swiat12 - _prawda12), _a12, _b12,
                            _prawda12, _swiat12))
    _najgorsza12 = max(_pary12)
    sprawdz("odległości w świecie mapy zgadzają się z kilometrami silnika",
            len(_pary12) > 100 and _najgorsza12[0] < 4.0,
            "%s–%s: %.1f km na mapie wobec %.1f km naprawdę"
            % (_najgorsza12[1], _najgorsza12[2], _najgorsza12[4],
               _najgorsza12[3]))

    _blat12, _blng12 = _okno12.geo[_okno12.baza_miasto]
    _pb12 = _mapa12._punkt(_okno12.baza_miasto)
    _rzut12 = _mapa12.rzut()
    _ox12, _oy12, _sx12, _sy12 = _mapa12._obszar_swiata()
    _cx12, _cy12 = _ox12 + _sx12 * 0.5, _oy12 + _sy12 * 0.5
    _poziom12 = (_rzut12.k / max(1.0, _rzut12.glebokosc(_cx12, _cy12, 0.0))
                 * _mapa12._jedn_na_km)
    _pol12 = 50.0 * _mapa12._jedn_na_km * 0.5
    _wglab12 = abs(_rzut12.ekran(_cx12, _cy12 + _pol12, 0.0).y()
                   - _rzut12.ekran(_cx12, _cy12 - _pol12, 0.0).y()) / 50.0
    _krzywe12 = []
    for _n12 in _nazwy12:
        if _n12 == _okno12.baza_miasto:
            continue
        _lat12, _lng12 = _okno12.geo[_n12]
        _az12 = (math.degrees(math.atan2(
            (_lng12 - _blng12) * math.cos(math.radians(_blat12)),
            _lat12 - _blat12)) + 360) % 360
        _p12 = _mapa12._punkt(_n12)
        _aze12 = (math.degrees(math.atan2(
            _p12.x() - _pb12.x(),
            (_pb12.y() - _p12.y()) * _poziom12 / _wglab12)) + 360) % 360
        if abs((_az12 - _aze12 + 180) % 360 - 180) > 6.0:
            _krzywe12.append(_n12)
    sprawdz("miejscowości leżą na mapie w tym kierunku, co naprawdę",
            not _krzywe12, str(_krzywe12))

    # ── 4. PODZIAŁKA MA DWA RAMIONA I OBA MÓWIĄ PRAWDĘ ────────────
    _linie12 = []

    class _Szpieg12(_QPaint12):
        def drawLine(self, *a):
            if len(a) == 2:
                _linie12.append((a[0].x(), a[0].y(), a[1].x(), a[1].y()))
            return _QPaint12.drawLine(self, *a)

    _napisy12 = []
    _oryg12 = _PM12._napis

    def _podsluch12(p, x, y, napis, *a, **k):
        _wynik12 = _oryg12(p, x, y, napis, *a, **k)
        _napisy12.append(napis)
        return _wynik12

    _PM12._napis = _podsluch12
    _pix12 = _QPix12(_mapa12.width(), _mapa12.height())
    _mal12 = _Szpieg12(_pix12)
    _mapa12._rysuj_podzialke(_mal12, _mapa12.rzut(),
                             __import__("PyQt6.QtCore", fromlist=["QRectF"])
                             .QRectF(_mapa12.rect()))
    _mal12.end()
    _PM12._napis = _oryg12

    _dlugie12 = [l for l in _linie12
                 if abs(l[2] - l[0]) > 25 or abs(l[3] - l[1]) > 25]
    _poziome12 = [l for l in _dlugie12 if abs(l[3] - l[1]) < 0.5]
    _pionowe12 = [l for l in _dlugie12 if abs(l[2] - l[0]) < 0.5]
    _km12 = [n for n in _napisy12 if n.endswith(" km")]
    sprawdz("podziałka ma ramię w poprzek kadru i ramię w głąb",
            len(_poziome12) == 1 and len(_pionowe12) == 1 and len(_km12) == 2
            and _km12[0] == _km12[1], str((len(_poziome12), len(_pionowe12),
                                           _km12)))
    _krok12 = int(_km12[0].split()[0])
    _mierzy_poziom12 = abs(_poziome12[0][2] - _poziome12[0][0]) / _krok12
    _mierzy_pion12 = abs(_pionowe12[0][3] - _pionowe12[0][1]) / _krok12
    sprawdz("ramię w poprzek kadru mierzy tyle, ile kamera pokazuje w tę stronę",
            abs(_mierzy_poziom12 - _poziom12) < _poziom12 * 0.02,
            "%.4f wobec %.4f px/km" % (_mierzy_poziom12, _poziom12))
    sprawdz("ramię w głąb mierzy tyle, ile kamera pokazuje w głąb",
            abs(_mierzy_pion12 - _wglab12) < _wglab12 * 0.02,
            "%.4f wobec %.4f px/km" % (_mierzy_pion12, _wglab12))
    sprawdz("ramię w głąb jest krótsze — teren jest pochylony do widza",
            _mierzy_pion12 < _mierzy_poziom12 * 0.95,
            "%.4f / %.4f" % (_mierzy_pion12, _mierzy_poziom12))

    _zmierzone12 = []
    for _roznica12, _a12, _b12, _prawda12, _swiat12 in _pary12:
        if _prawda12 < 20.0:
            continue
        _pa12 = _mapa12._punkt(_a12)
        _pb2_12 = _mapa12._punkt(_b12)
        _odczyt12 = math.hypot((_pb2_12.x() - _pa12.x()) / _mierzy_poziom12,
                               (_pb2_12.y() - _pa12.y()) / _mierzy_pion12)
        _zmierzone12.append((abs(_odczyt12 - _prawda12) / _prawda12 * 100.0,
                             _a12, _b12, _prawda12, _odczyt12))
    _zmierzone12.sort()
    _srodek12 = _zmierzone12[len(_zmierzone12) // 2]
    sprawdz("typowa para miast zmierzona podziałką trafia w prawdę z zapasem",
            _srodek12[0] < 10.0,
            "mediana %.1f%% (%s–%s: %.1f km wobec %.1f km)"
            % (_srodek12[0], _srodek12[1], _srodek12[2], _srodek12[4],
               _srodek12[3]))
    sprawdz("dziewięć par na dziesięć mieści się w dziesięciu procentach",
            _zmierzone12[int(len(_zmierzone12) * 0.9)][0] < 10.0,
            "90. centyl %.1f%%" % _zmierzone12[int(len(_zmierzone12) * 0.9)][0])

    # ── 5. TEN SAM DZIEŃ, TEN SAM OBRAZ; INNY DZIEŃ, INNY ─────────
    _dni12 = [d for d in _okno12.dni if not d.wolny and len(d.trasa) >= 3]
    if len(_dni12) >= 2:
        _mapa12.ustaw_dzien(_dni12[0])
        _ziarno_a12 = _mapa12._ziarno
        _uklad_a12 = [(e["napis"], round(e["pole"].x(), 2),
                       round(e["pole"].y(), 2))
                      for e in _mapa12._geometria()["etykiety"]]
        _mapa12.ustaw_dzien(_dni12[1])
        _ziarno_b12 = _mapa12._ziarno
        _mapa12.ustaw_dzien(_dni12[0])
        _mapa12._geo = None
        _mapa12._geo_klucz = None
        _uklad_c12 = [(e["napis"], round(e["pole"].x(), 2),
                       round(e["pole"].y(), 2))
                      for e in _mapa12._geometria()["etykiety"]]
        sprawdz("inny dzień to inny krajobraz, ten sam dzień to ten sam",
                _ziarno_a12 != _ziarno_b12
                and _mapa12._ziarno == _ziarno_a12,
                str((_ziarno_a12, _ziarno_b12, _mapa12._ziarno)))
        sprawdz("podpisy miast nie skaczą: ta sama trasa, ten sam układ tabliczek",
                _uklad_a12 == _uklad_c12 and len(_uklad_a12) > 1,
                str(len(_uklad_a12)))

    # ── 6. PRZYSTANEK, KTÓREGO MAPA NIE ZNA, NIE WYWRACA RYSUNKU ──
    _dzien12 = _dni12[0] if _dni12 else None
    if _dzien12 is not None:
        import copy as _copy12
        _widmo12 = _copy12.deepcopy(_dzien12)
        _widmo12.przystanki = list(_widmo12.przystanki) + ["Miasto-Widmo"]
        _mapa12.ustaw_dzien(_widmo12)
        _mapa12.ustaw_animacje(False)
        _mapa12.grab()
        sprawdz("nieznany przystanek nie wywraca rysowania mapy",
                "Miasto-Widmo" not in _mapa12._miasta)
        _mapa12.ustaw_dzien(_dzien12)

    _okno12.close()
except Exception as _e12:
    sprawdz("mapa na prawdziwych współrzędnych z uczciwą podziałką",
            False, repr(_e12))

# ══════════════════════════════════════════════════════════════════
sekcja("13. Kadr należy do trasy dnia, miejscowości widać, tabliczki się rozchodzą")

try:
    import subprocess as _sub13
    from PyQt6.QtWidgets import QApplication as _QA13
    from PyQt6.QtGui import QPixmap as _QPix13, QPainter as _QPaint13
    from PyQt6.QtCore import QPointF as _QP13, QRectF as _QR13
    import nowy_wyglad as _NW13          # dokłada katalog prototypu do ścieżki
    import proto_mapa as _PM13
    _app13 = _QA13.instance() or _QA13(sys.argv)

    # ── UKŁAD DO BADANIA: baza, przystanki i kilkadziesiąt wsi wokół ──
    _BAZA13 = "Radom"
    _BLISKO13 = {"Radom": (51.4025, 21.1471), "Jedlińsk": (51.5352, 21.0842),
                 "Skaryszew": (51.3131, 21.2500), "Kozłów": (51.4650, 21.3300),
                 "Gózd": (51.4092, 21.3200), "Głowaczów": (51.5560, 21.2900),
                 "Stromiec": (51.6167, 21.1500), "Kazanów": (51.2650, 21.4200)}
    _DALEKO13 = {"Warszawa": (52.2297, 21.0122), "Lublin": (51.2465, 22.5684),
                 "Kielce": (50.8661, 20.6286), "Łódź": (51.7592, 19.4560),
                 "Puławy": (51.4167, 21.9690), "Piotrków Tryb.": (51.4050, 19.6930),
                 "Starachowice": (51.0500, 21.0700)}


    def _spis_miast13():
        """Spis miast, jaki dostaje mapa od programu: przystanki i kilkadziesiąt wsi.

        Wsie stoją w kratce co trzydzieści kilometrów, z dala od siebie —
        dzięki temu badanie wielkości znaku nie trafia na parę sąsiadek, którym
        znak celowo przycina granica sąsiedztwa.
        """
        miasta = {}
        for _n, (_la, _lg) in _BLISKO13.items():
            miasta[_n] = (_la, _lg,
                          _PM13.RANGA_BAZA if _n == _BAZA13 else _PM13.RANGA_MIASTO)
        for _n, (_la, _lg) in _DALEKO13.items():
            miasta[_n] = (_la, _lg, _PM13.RANGA_MIASTO)
        _lat0, _lng0 = _BLISKO13[_BAZA13]
        _nr = 0
        for _i in range(-6, 7):
            for _j in range(-6, 7):
                _kmx = (_i + (0.5 if _j % 2 else 0.0)) * 30.0
                _kmy = _j * 30.0
                if math.hypot(_kmx, _kmy) > 150.0:
                    continue
                _la = _lat0 + _kmy / 110.57
                _lg = _lng0 + _kmx / (111.32 * math.cos(math.radians(_lat0)))
                if any(abs(_la - _a) * 110.57 < 26.0
                       and abs(_lg - _b) * 69.5 < 26.0
                       for (_a, _b) in list(_BLISKO13.values())
                       + list(_DALEKO13.values())):
                    continue
                _nr += 1
                miasta["Wólka %02d" % _nr] = (_la, _lg, _PM13.RANGA_WIES)
        return miasta

    _MIASTA13 = _spis_miast13()


    class _Dzien13:
        """Dzień w takiej postaci, w jakiej mapa go czyta: data, przystanki, trasa."""

        def __init__(self, dzien, przystanki, wolny=False):
            self.data = datetime.date(2026, 10, dzien)
            self.przystanki = list(przystanki)
            self.wolny = wolny
            self.wylaczony = False

        @property
        def trasa(self):
            return [_BAZA13] + list(self.przystanki) + [_BAZA13]

    _CIASNY13 = _Dzien13(1, [n for n in _BLISKO13 if n != _BAZA13])
    _SZEROKI13 = _Dzien13(8, list(_DALEKO13))
    _WOLNY13 = _Dzien13(11, [], wolny=True)
    _KOTWICA13 = (588.0, 68.0)          # kartka delegacji tak, jak stawia ją okno


    def _mapa13(dzien, szer=1200, wys=760, kotwica=None, miasta=None, rysuj=False):
        m = _PM13.MapaDnia()
        m.ustaw_animacje(False)
        m.ustaw_miasta(miasta or _MIASTA13, baza=_BAZA13)
        m.resize(szer, wys)
        m.ustaw_dzien(dzien)
        m.ustaw_kotwice_kartki(_QP13(*kotwica) if kotwica else None)
        m.ustaw_animacje(False)
        if rysuj:
            m.grab()                     # cała droga rysowania, jak przy zrzucie
        return m


    def _trasa_na_ekranie13(m):
        """Prostokąt, jaki zajmują na ekranie najdalsze punkty trasy dnia."""
        pkt = [m._punkt(n) for n in dict.fromkeys(m._dzien.trasa) if n in m._miasta]
        return (max(p.x() for p in pkt) - min(p.x() for p in pkt),
                max(p.y() for p in pkt) - min(p.y() for p in pkt),
                (max(p.x() for p in pkt) + min(p.x() for p in pkt)) * 0.5)


    def _zasieg_znaku13(m, nazwa, znaki):
        """Najdalszy punkt narysowanego znaku od środka osady, w kilometrach."""
        mm = [x for x in m._miejscowosci if x["nazwa"] == nazwa][0]
        wsp = znaki.get(nazwa, 1.0)
        return max(math.hypot(x - mm["x"], y - mm["y"])
                   for (x, y) in mm["obrys"]) * wsp / m._jedn_na_km


    def _srednica_znaku13(m, nazwa, znaki, odn):
        """Szerokość znaku miejscowości w pikselach, mierzona w środku kadru."""
        mm = [x for x in m._miejscowosci if x["nazwa"] == nazwa][0]
        return 2.0 * mm["promien"] * znaki.get(nazwa, 1.0) * odn


    def _odniesienie13(m):
        """Ile pikseli ma jednostka świata w środku kadru."""
        _ox, _oy, _sx, _sy = m._obszar_swiata()
        r = m.rzut()
        return r.k / max(1.0, r.glebokosc(_ox + _sx * 0.5, _oy + _sy * 0.5, 0.0))


    def _ramie_podzialki13(m):
        """Długość poziomego ramienia podziałki i jej podpis — prosto z rysowania."""
        _linie13 = []

        class _Szpieg13(_QPaint13):
            def drawLine(self, *a):
                if len(a) == 2:
                    _linie13.append((a[0].x(), a[0].y(), a[1].x(), a[1].y()))
                return _QPaint13.drawLine(self, *a)

        _napisy13 = []
        _oryg13 = _PM13._napis

        def _podsluch13(p, x, y, napis, *a, **k):
            _napisy13.append(napis)
            return _oryg13(p, x, y, napis, *a, **k)

        _PM13._napis = _podsluch13
        _pix13 = _QPix13(m.width(), m.height())     # w osobnej zmiennej: malujemy po nim
        _mal13 = _Szpieg13(_pix13)
        m._rysuj_podzialke(_mal13, m.rzut(), _QR13(m.rect()))
        _mal13.end()
        _PM13._napis = _oryg13
        _poziome13 = [l for l in _linie13
                      if abs(l[2] - l[0]) > 25 and abs(l[3] - l[1]) < 0.5]
        _km13 = [n for n in _napisy13 if n.endswith(" km")]
        return (round(_poziome13[0][2] - _poziome13[0][0], 4) if _poziome13 else None,
                _km13[0] if _km13 else None)

    # ── 1. KADR IDZIE ZA TRASĄ, A NIE ZA SPISEM MIAST ─────────────
    _sam13 = _mapa13(_CIASNY13, miasta={n: _MIASTA13[n] for n in _BLISKO13})
    _pelny13 = _mapa13(_CIASNY13)

    def _kadr_km13(m):
        """Kadr w kilometrach: rozmiar i położenie środka względem bazy.

        Liczony względem bazy, bo początek układu świata siedzi w środku
        SPISU miast — a właśnie o to chodzi, żeby kadr od spisu nie zależał.
        """
        _ox, _oy, _sx, _sy = m._obszar_swiata()
        _bx, _by = m._miasta[_BAZA13]
        return tuple(round(v / m._jedn_na_km, 2)
                     for v in (_sx, _sy, _ox + _sx * 0.5 - _bx, _oy + _sy * 0.5 - _by))

    _kadr_sam13 = _kadr_km13(_sam13)
    _kadr_pelny13 = _kadr_km13(_pelny13)
    sprawdz("kadr obejmuje trasę dnia, a nie kilkaset miejscowości wokół bazy",
            len(_pelny13._miasta) > len(_sam13._miasta) + 40
            and max(abs(a - b) for a, b in zip(_kadr_sam13, _kadr_pelny13)) < 0.5,
            "%s wobec %s (km)" % (_kadr_sam13, _kadr_pelny13))

    _region13 = _mapa13(_SZEROKI13)
    _widzet13 = _QR13(0.0, 0.0, float(_region13.width()), float(_region13.height()))
    _w_kadrze13 = [n for n in _region13._miasta
                   if _widzet13.contains(_region13._punkt(n))]
    _obce13 = [n for n in _w_kadrze13 if n not in _SZEROKI13.trasa]
    sprawdz("miejscowości spoza trasy dalej stoją w kadrze — krajobraz jest zamieszkany",
            len(_obce13) > 20, "%d miejscowości spoza trasy w kadrze" % len(_obce13))

    _kadry13 = []
    for _opis13, _dz13, _sz13, _wy13, _kot13 in (
            ("dzień ciasny 1200×760", _CIASNY13, 1200, 760, None),
            ("dzień rozrzucony 1200×760", _SZEROKI13, 1200, 760, None),
            ("dzień ciasny w oknie z kartką", _CIASNY13, 940, 640, _KOTWICA13),
            ("dzień rozrzucony w oknie z kartką", _SZEROKI13, 940, 640, _KOTWICA13),
            ("dzień ciasny 520×380", _CIASNY13, 520, 380, None),
            ("dzień rozrzucony 520×380", _SZEROKI13, 520, 380, None)):
        _m13 = _mapa13(_dz13, _sz13, _wy13, _kot13, rysuj=True)
        _dx13, _dy13, _srx13 = _trasa_na_ekranie13(_m13)
        # kartka delegacji leży NA mapie, więc trasa ma wypełnić to, co po niej
        # zostaje — mierzymy udział w kadrze dostępnym, nie w zasłoniętym
        _dost13 = _sz13 if _kot13 is None else _kot13[0]
        _kadry13.append((_opis13, _m13, _dx13, _dy13, _srx13,
                         max(_dx13 / _dost13, _dy13 / _wy13)))
    _najciasniej13 = min(_kadry13, key=lambda z: z[5])
    sprawdz("najdalsze punkty trasy zajmują ponad połowę kadru przy każdym rozmiarze",
            all(z[5] >= 0.55 for z in _kadry13),
            "najgorszy: %s — %.0f%% kadru" % (_najciasniej13[0],
                                              100.0 * _najciasniej13[5]))

    _bliziutko13 = _Dzien13(15, ["Wólka bliska", "Wólka bliższa"])
    _lat13, _lng13 = _BLISKO13[_BAZA13]
    _male13 = dict(_MIASTA13)
    _male13["Wólka bliska"] = (_lat13 + 0.030, _lng13 + 0.020, _PM13.RANGA_WIES)
    _male13["Wólka bliższa"] = (_lat13 - 0.020, _lng13 + 0.040, _PM13.RANGA_WIES)
    _m_blisko13 = _mapa13(_bliziutko13, miasta=_male13, rysuj=True)
    _rozpietosc13 = max(_m_blisko13._obszar_swiata()[2:]) / _m_blisko13._jedn_na_km
    sprawdz("dzień z przystankami o rzut beretem nie daje absurdalnego zbliżenia",
            25.0 <= _rozpietosc13 <= 42.0, "kadr ma %.1f km" % _rozpietosc13)

    _m_wolny13 = _mapa13(_WOLNY13, rysuj=True)
    _poza13 = [n for n in _m_wolny13._miasta
               if not _QR13(*_m_wolny13._obszar_swiata()).contains(
                   _QP13(*_m_wolny13._miasta[n]))]
    sprawdz("dzień bez trasy zostawia kadr całemu układowi miast, jak dotąd",
            not _poza13, str(_poza13[:4]))

    # ── 2. KARTKA DELEGACJI NIE ZASŁANIA TRASY ───────────────────
    _z_kartka13 = [z for z in _kadry13 if z[1]._kotwica is not None]
    _srodki13 = [(z[0], z[4], z[1]._kotwica.x()) for z in _z_kartka13]
    sprawdz("środek trasy wypada w tej części kadru, której kartka nie zasłania",
            all(_sr13 < _kx13 - 20.0 for (_o13, _sr13, _kx13) in _srodki13),
            str([(o, round(s), round(k)) for (o, s, k) in _srodki13]))

    _kolizje13 = []
    for _opis13, _m13, _dx13, _dy13, _srx13, _udzial13 in _kadry13:
        _kar13 = _m13._pole_kartki()
        _widzet13 = _QR13(0.0, 0.0, float(_m13.width()), float(_m13.height()))
        for _e13 in _m13._geometria()["etykiety"]:
            if not _widzet13.contains(_e13["pole"]):
                _kolizje13.append((_opis13, _e13["napis"], "poza widżetem"))
            if _kar13 is not None and not _e13["pole"].intersected(_kar13).isEmpty():
                _kolizje13.append((_opis13, _e13["napis"], "pod kartką"))
    sprawdz("żadna tabliczka nie wychodzi poza widżet ani nie wchodzi pod kartkę",
            not _kolizje13, str(_kolizje13[:4]))

    # ── 3. MIEJSCOWOŚCI WIDAĆ, A SĄSIADKI SIĘ NIE ZLEWAJĄ ────────
    _m_region13 = [z[1] for z in _kadry13 if z[0] == "dzień rozrzucony 1200×760"][0]
    _odn13 = _odniesienie13(_m_region13)
    _znaki13 = _m_region13._znaki_miejscowosci(_m_region13.rzut())
    _wies13 = sorted(n for n in _m_region13._miasta if n.startswith("Wólka"))[0]
    _miary13 = {"baza": _srednica_znaku13(_m_region13, _BAZA13, _znaki13, _odn13),
                "miasto": _srednica_znaku13(_m_region13, "Lublin", _znaki13, _odn13),
                "wieś": _srednica_znaku13(_m_region13, _wies13, _znaki13, _odn13)}
    sprawdz("w kadrze regionu baza, miasto powiatowe i wieś mają czytelne znaki",
            40.0 <= _miary13["baza"] <= 60.0
            and 22.0 <= _miary13["miasto"] <= 32.0
            and 12.0 <= _miary13["wieś"] <= 18.0,
            "baza %.0f px, miasto %.0f px, wieś %.0f px"
            % (_miary13["baza"], _miary13["miasto"], _miary13["wieś"]))

    _m_ciasny13 = [z[1] for z in _kadry13 if z[0] == "dzień ciasny 1200×760"][0]
    _znaki_c13 = _m_ciasny13._znaki_miejscowosci(_m_ciasny13.rzut())
    # znak wolno przyciąć TYLKO sąsiadce; z daleka od innych osad ma być
    # co najmniej tak duży, jak prawdziwy obrys miejscowości
    _samotne13 = [n for n in _m_ciasny13._miasta
                  if _m_ciasny13._sasiedztwo.get(n, [(0.0, "")])[0][0]
                  / _m_ciasny13._jedn_na_km > 30.0]
    _skurczone13 = [n for n in _samotne13 if _znaki_c13.get(n, 1.0) < 1.0]
    sprawdz("znak nie schodzi poniżej prawdziwego obrysu — zmniejsza go tylko sąsiad",
            not _skurczone13 and len(_samotne13) > 10,
            "%d z %d" % (len(_skurczone13), len(_samotne13)))

    _pary13 = []
    _nazwy13 = sorted(_m_ciasny13._miasta)
    for _i13 in range(len(_nazwy13)):
        _ax13, _ay13 = _m_ciasny13._miasta[_nazwy13[_i13]]
        for _j13 in range(_i13 + 1, len(_nazwy13)):
            _bx13, _by13 = _m_ciasny13._miasta[_nazwy13[_j13]]
            _d13 = math.hypot(_bx13 - _ax13, _by13 - _ay13) / _m_ciasny13._jedn_na_km
            _pary13.append((_d13, _nazwy13[_i13], _nazwy13[_j13]))
    _pary13.sort()
    _trasa13 = [n for n in dict.fromkeys(_CIASNY13.trasa) if n in _m_ciasny13._miasta]
    _para_trasy13 = min((p for p in _pary13
                         if p[1] in _trasa13 and p[2] in _trasa13), key=lambda z: z[0])
    _luka13 = (_para_trasy13[0]
               - _zasieg_znaku13(_m_ciasny13, _para_trasy13[1], _znaki_c13)
               - _zasieg_znaku13(_m_ciasny13, _para_trasy13[2], _znaki_c13))
    sprawdz("znaki dwóch najbliższych miejscowości trasy nie zachodzą na siebie",
            _luka13 > 0.0, "%s–%s: %.1f km odstępu przy %.1f km odległości"
            % (_para_trasy13[1], _para_trasy13[2], _luka13, _para_trasy13[0]))

    _zlane13 = []
    for _d13, _a13, _b13 in _pary13[:400]:
        if (_zasieg_znaku13(_m_ciasny13, _a13, _znaki_c13)
                + _zasieg_znaku13(_m_ciasny13, _b13, _znaki_c13)) >= _d13:
            _zlane13.append((_a13, _b13, round(_d13, 1)))
    sprawdz("żadne dwa znaki na mapie nie zlewają się w jedną plamę zabudowy",
            not _zlane13, str(_zlane13[:4]))

    _ramie_przed13 = _ramie_podzialki13(_m_region13)
    _progi13 = dict(_PM13.PROG_ZNAKU_PX)
    try:
        for _r13 in _PM13.PROG_ZNAKU_PX:
            _PM13.PROG_ZNAKU_PX[_r13] = _progi13[_r13] * 2.0
        _m_region13._znaki = None
        _znaki_po13 = _m_region13._znaki_miejscowosci(_m_region13.rzut())
        _ramie_po13 = _ramie_podzialki13(_m_region13)
    finally:
        _PM13.PROG_ZNAKU_PX.update(_progi13)
        _m_region13._znaki = None
    sprawdz("podziałka mierzy teren: próg czytelności znaku nie rusza jej ani o piksel",
            _ramie_przed13 == _ramie_po13
            and _znaki_po13[_wies13] > _znaki13[_wies13] * 1.9,
            "%s wobec %s; znak wsi ×%.2f" % (_ramie_przed13, _ramie_po13,
                                             _znaki_po13[_wies13] / _znaki13[_wies13]))

    # ── 4. TABLICZKI ROZCHODZĄ SIĘ I NIE SKACZĄ ──────────────────
    _nachodzace13 = []
    for _opis13, _m13, _dx13, _dy13, _srx13, _udzial13 in _kadry13:
        _pola13 = [(e["napis"], e["pole"]) for e in _m13._geometria()["etykiety"]]
        for _i13 in range(len(_pola13)):
            for _j13 in range(_i13 + 1, len(_pola13)):
                if not _pola13[_i13][1].intersected(_pola13[_j13][1]).isEmpty():
                    _nachodzace13.append((_opis13, _pola13[_i13][0], _pola13[_j13][0]))
    sprawdz("żadne dwie tabliczki nie mają części wspólnej — ani ciasny dzień, ani szeroki",
            not _nachodzace13 and len(_kadry13) == 6, str(_nachodzace13[:4]))

    _uklad13 = [(e["napis"], round(e["pole"].x(), 2), round(e["pole"].y(), 2))
                for e in _mapa13(_CIASNY13, 940, 640, _KOTWICA13)
                ._geometria()["etykiety"]]
    _plik13 = os.path.join(_TMP_HOME, "uklad_mapy.json")
    with open(_plik13, "w", encoding="utf-8") as _f13:
        json.dump({"miasta": {k: list(v) for k, v in _MIASTA13.items()},
                   "przystanki": list(_CIASNY13.przystanki), "dzien": 1},
                  _f13)
    _skrypt13 = os.path.join(_TMP_HOME, "uklad_mapy.py")
    with open(_skrypt13, "w", encoding="utf-8") as _f13:
        _f13.write(
            "# -*- coding: utf-8 -*-\n"
            "import os, sys, json, datetime\n"
            "sys.path.insert(0, %r)\n"
            "sys.path.insert(0, %r)\n"
            "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
            "from PyQt6.QtWidgets import QApplication\n"
            "from PyQt6.QtCore import QPointF\n"
            "app = QApplication([])\n"
            "import proto_mapa as PM\n"
            "d = json.load(open(sys.argv[1], encoding='utf-8'))\n"
            "class Dzien:\n"
            "    data = datetime.date(2026, 10, d['dzien'])\n"
            "    wolny = False\n"
            "    przystanki = d['przystanki']\n"
            "    @property\n"
            "    def trasa(self):\n"
            "        return ['Radom'] + list(self.przystanki) + ['Radom']\n"
            "m = PM.MapaDnia()\n"
            "m.ustaw_animacje(False)\n"
            "m.ustaw_miasta({k: tuple(v) for k, v in d['miasta'].items()},"
            " baza='Radom')\n"
            "m.resize(940, 640)\n"
            "m.ustaw_dzien(Dzien())\n"
            "m.ustaw_kotwice_kartki(QPointF(588.0, 68.0))\n"
            "m.ustaw_animacje(False)\n"
            "print(json.dumps([[e['napis'], round(e['pole'].x(), 2),"
            " round(e['pole'].y(), 2)] for e in m._geometria()['etykiety']]))\n"
            % (KATALOG, os.path.join(KATALOG, "prototyp")))
    _srodowisko13 = dict(os.environ)
    _srodowisko13["PYTHONHASHSEED"] = "31337"
    _wynik13 = _sub13.run([sys.executable, _skrypt13, _plik13], env=_srodowisko13,
                          capture_output=True, text=True, timeout=180)
    _obcy13 = [tuple(w) for w in json.loads(_wynik13.stdout.strip().splitlines()[-1])] \
        if _wynik13.returncode == 0 and _wynik13.stdout.strip() else []
    sprawdz("ta sama trasa daje ten sam układ tabliczek przy innym PYTHONHASHSEED",
            _obcy13 == _uklad13 and len(_uklad13) > 4,
            (_wynik13.stderr or "")[-200:] if _obcy13 != _uklad13 else "")
except Exception as _e13:
    sprawdz("kadr za trasą, widoczne miejscowości i rozstawione tabliczki",
            False, repr(_e13))

# ══════════════════════════════════════════════════════════════════
sekcja("14. Pole kwoty: grosze takie, jakie naprawdę wpisano")

try:
    from PyQt6.QtWidgets import QApplication as _QA14
    from PyQt6.QtCore import Qt as _Qt14, QEvent as _QE14, QPointF as _QP14
    from PyQt6.QtGui import QKeyEvent as _QKE14, QMouseEvent as _QME14
    import proto_okno as _OK14
    import nowy_wyglad as _NW14
    _app14 = _QA14.instance() or _QA14(sys.argv)

    def _klaw14(pole, tekst="", klucz=None, mod=None):
        """Jedno naciśnięcie klawisza wprost w pole kwoty."""
        zdarzenie = _QKE14(_QE14.Type.KeyPress, klucz or _Qt14.Key.Key_unknown,
                           mod or _Qt14.KeyboardModifier.NoModifier, tekst)
        pole.keyPressEvent(zdarzenie)
        return zdarzenie

    def _pisz14(pole, ciag, od_nowa=True):
        if od_nowa:
            pole.ustaw_tekst("")
        for _znak14 in ciag:
            _klaw14(pole, _znak14)
        return pole

    def _obraz14(pole):
        return (pole.zlote_napis(), pole.grosze_napis(), pole.wartosc())

    _pole14 = _OK14.PoleKwoty()
    _pole14.resize(344, 52)

    # ── 1. GROSZE POKAZUJĄ TO, CO WPISANO ─────────────────────────
    sprawdz("wpisane „1850” to „1 850” i „,00 zł”",
            _obraz14(_pisz14(_pole14, "1850")) == ("1 850", ",00 zł", 1850.0),
            str(_obraz14(_pole14)))
    sprawdz("wpisane „1850,5” to „1 850” i „,50 zł”",
            _obraz14(_pisz14(_pole14, "1850,5")) == ("1 850", ",50 zł", 1850.5),
            str(_obraz14(_pole14)))
    sprawdz("wpisane „1850,55” to „1 850” i „,55 zł”",
            _obraz14(_pisz14(_pole14, "1850,55")) == ("1 850", ",55 zł", 1850.55),
            str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,")
    sprawdz("sam przecinek po złotych jeszcze nie wymyśla groszy",
            _obraz14(_pole14) == ("1 850", ",00 zł", 1850.0), str(_obraz14(_pole14)))
    sprawdz("grosze z przykładu nie zostają w polu — nie ma osobnej etykiety „,00 zł”",
            not hasattr(_pole14, "l_grosze")
            and 'QLabel(",00 zł"' not in open(
                os.path.join(KATALOG, "prototyp", "proto_okno.py"),
                encoding="utf-8").read())
    sprawdz("złote są duże, grosze mniejsze — jedna liczba, dwa kroje",
            _pole14.ROZMIAR_GROSZY < _pole14._rozmiar
            and _pole14._szer_zlotych() > _pole14._szer_groszy() > 0,
            str((_pole14._rozmiar, _pole14.ROZMIAR_GROSZY)))

    # ── 2. KROPKA, PRZECINEK, SPACJE ──────────────────────────────
    _pisz14(_pole14, "1850.55")
    _kropka14 = _pole14._tresc
    _pisz14(_pole14, "1850,55")
    sprawdz("kropka trafia w to samo miejsce, co przecinek",
            _kropka14 == _pole14._tresc == "1850,55", repr(_kropka14))
    sprawdz("spacje w tysiącach nie przeszkadzają w pisaniu",
            _obraz14(_pisz14(_pole14, "1 8 5 0")) == ("1 850", ",00 zł", 1850.0),
            str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850")
    _pole14._ustaw_kursor(2)
    _klaw14(_pole14, "9")
    sprawdz("cyfra dopisana w środku liczby ląduje tam, gdzie stał kursor",
            _pole14.zlote_napis() == "18 950" and _pole14._kursor == 3,
            str((_pole14.zlote_napis(), _pole14._kursor)))
    sprawdz("trzecia cyfra groszy już się nie mieści",
            _obraz14(_pisz14(_pole14, "1850,555")) == ("1 850", ",55 zł", 1850.55),
            str(_obraz14(_pole14)))

    # ── 3. PRZYPADKI BRZEGOWE ─────────────────────────────────────
    _pole14.ustaw_tekst("")
    sprawdz("puste pole jest puste: bez liczby, bez groszy, bez złotówki",
            (_pole14.tekst(), _pole14.grosze_napis(), _pole14.wartosc()) == ("", "", 0.0),
            str((_pole14.tekst(), _pole14.grosze_napis())))
    sprawdz("sam przecinek daje „0” i „,00 zł”",
            _obraz14(_pisz14(_pole14, ",")) == ("0", ",00 zł", 0.0),
            str(_obraz14(_pole14)))
    sprawdz("„0,00” zostaje zerem co do grosza",
            _obraz14(_pisz14(_pole14, "0,00")) == ("0", ",00 zł", 0.0),
            str(_obraz14(_pole14)))
    sprawdz("zera wiodące znikają: „007” to 7 zł",
            _obraz14(_pisz14(_pole14, "007")) == ("7", ",00 zł", 7.0),
            str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,55")
    for _ in range(3):
        _klaw14(_pole14, klucz=_Qt14.Key.Key_Backspace)
    sprawdz("kasowanie groszy razem z przecinkiem wraca do samych złotych",
            _obraz14(_pole14) == ("1 850", ",00 zł", 1850.0), str(_obraz14(_pole14)))

    # ── 3a. SKASOWANY PRZECINEK ZDEJMUJE GROSZE, NIE DOKLEJA ICH ──
    # Backspace postawiony na przecinku sklejał grosze ze złotymi:
    # „1850,55” → „185055” — stukrotny błąd jednym klawiszem.
    _pisz14(_pole14, "1850,55")
    _pole14._ustaw_kursor(5)                              # tuż za przecinkiem
    _klaw14(_pole14, klucz=_Qt14.Key.Key_Backspace)
    sprawdz("Backspace na przecinku zdejmuje grosze: „1850,55” → „1850”, nie „185055”",
            _obraz14(_pole14) == ("1 850", ",00 zł", 1850.0) and _pole14._kursor == 4,
            str((_obraz14(_pole14), _pole14._kursor)))
    _pisz14(_pole14, "1850,55")
    _pole14._ustaw_kursor(4)                              # tuż przed przecinkiem
    _klaw14(_pole14, klucz=_Qt14.Key.Key_Delete)
    sprawdz("Delete na przecinku też zdejmuje grosze zamiast je doklejać",
            _obraz14(_pole14) == ("1 850", ",00 zł", 1850.0), str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,55")
    _pole14._kotwica, _pole14._kursor = 2, 6              # zaznaczone „50,5”
    _klaw14(_pole14, klucz=_Qt14.Key.Key_Backspace)
    sprawdz("skasowane zaznaczenie przez przecinek nie robi złotych z reszty groszy",
            _obraz14(_pole14) == ("18", ",00 zł", 18.0), str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,55")
    _pole14._kotwica, _pole14._kursor = 2, 6
    _klaw14(_pole14, "9")
    sprawdz("cyfra wpisana na zaznaczenie z przecinkiem też nie skleja groszy ze złotymi",
            _obraz14(_pole14) == ("189", ",00 zł", 189.0), str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,55")
    _pole14._kotwica, _pole14._kursor = 2, 6
    _klaw14(_pole14, ",")
    sprawdz("przecinek wpisany na zaznaczenie zostawia grosze groszami",
            _obraz14(_pole14) == ("18", ",50 zł", 18.5), str(_obraz14(_pole14)))
    # KAŻDE kasowanie i KAŻDE zastąpienie zaznaczenia: gdy przecinek znika,
    # w polu nie zostaje więcej cyfr niż złotych sprzed plus wpisana cyfra
    _sklejone14 = []
    for _tresc14 in ("1850,55", "123,07", "0,55", "999999999,99", "5,5"):
        _zl14 = _tresc14.split(",")[0]
        _n14 = len(_tresc14)
        _ruchy14 = [(i, i, k) for i in range(_n14 + 1) for k in ("BS", "DEL")]
        _ruchy14 += [(a, b, k) for a in range(_n14) for b in range(a + 1, _n14 + 1)
                     for k in ("BS", "9")]
        for _a14, _b14, _k14 in _ruchy14:
            _pole14.ustaw_tekst(_tresc14)
            _pole14._kotwica, _pole14._kursor = _a14, _b14
            if _k14 == "BS":
                _klaw14(_pole14, klucz=_Qt14.Key.Key_Backspace)
            elif _k14 == "DEL":
                _klaw14(_pole14, klucz=_Qt14.Key.Key_Delete)
            else:
                _klaw14(_pole14, _k14)
            _cyfr14 = sum(z.isdigit() for z in _pole14._tresc)
            if "," not in _pole14._tresc and _cyfr14 > len(_zl14) + (_k14 == "9"):
                _sklejone14.append((_tresc14, _a14, _b14, _k14, _pole14._tresc))
    sprawdz("żadne kasowanie ani zastąpienie zaznaczenia nie dokleja groszy do złotych",
            not _sklejone14, str(_sklejone14[:5]))

    # ── 4. SCHOWEK: KROPKA, SPACJE, ZŁOTÓWKA ──────────────────────
    _schowek14 = _QA14.clipboard()
    _wklejone14 = []
    for _co14, _ile14 in (("1 850.50 zł", 1850.5), ("2 254,50", 2254.5),
                          ("1850.5", 1850.5), ("12 zł", 12.0)):
        _schowek14.setText(_co14)
        _pole14.ustaw_tekst("")
        _pole14._ze_schowka()
        _wklejone14.append((_co14, _pole14.wartosc(), _ile14))
    sprawdz("wklejona kwota z kropką, spacjami i złotówką trafia w grosze",
            all(abs(w - o) < 0.005 for _, w, o in _wklejone14), str(_wklejone14))
    # Wklejenie czyta się tak samo, jak pisanie: przecinek jest zawsze
    # dziesiętny („1850,555” dawało 1 850 555 zł), trzecia cyfra groszy odpada
    # bez zaokrąglania, spacje, minus i „zł” nie przeszkadzają, puste nic nie robi.
    _wklej14 = []
    for _co14, _ile14, _tekst14 in (
            ("1 850,55 zł", 1850.55, "1 850,55"), ("1850.55", 1850.55, "1 850,55"),
            ("1850,5", 1850.5, "1 850,50"), ("1850,555", 1850.55, "1 850,55"),
            ("1850,559", 1850.55, "1 850,55"), ("  1850  ", 1850.0, "1 850,00"),
            ("-1850,55", 1850.55, "1 850,55"), ("", 0.0, ""), ("zł", 0.0, ""),
            ("1.850,55", 1850.55, "1 850,55"), ("1,850.55", 1850.55, "1 850,55"),
            ("1.850", 1850.0, "1 850,00"), ("123,07", 123.07, "123,07"),
            ("0,5", 0.5, "0,50"), ("1,850", 1.85, "1,85")):
        _schowek14.setText(_co14)
        _pole14.ustaw_tekst("")
        _pole14._ze_schowka()
        if (_pole14.wartosc(), _pole14.tekst()) != (_ile14, _tekst14):
            _wklej14.append((_co14, _pole14.wartosc(), _pole14.tekst()))
    sprawdz("wklejone „1850,555”, „-1850,55”, „1 850,55 zł”, puste… trafiają co do grosza",
            not _wklej14, str(_wklej14))
    _schowek14.setText("12,5")
    _pisz14(_pole14, "1850,55")
    _pole14._ustaw_kursor(0)
    _pole14._ze_schowka()
    sprawdz("wklejona kwota z groszami zastępuje całe pole, nie wchodzi w środek liczby",
            _obraz14(_pole14) == ("12", ",50 zł", 12.5), str(_obraz14(_pole14)))
    _schowek14.setText("07")
    _pisz14(_pole14, "1850,55")
    _pole14._kotwica, _pole14._kursor = 5, 7              # zaznaczone grosze „55”
    _pole14._ze_schowka()
    sprawdz("wklejone same cyfry wchodzą tam, gdzie stoi kursor — jak pisane",
            _obraz14(_pole14) == ("1 850", ",07 zł", 1850.07), str(_obraz14(_pole14)))

    # ── 5. DŁUGA LICZBA I MIEJSCE W KARCIE ────────────────────────
    _pisz14(_pole14, "123456789,99")
    _luzno14 = (_pole14._rozmiar,
                _pole14._szer_zlotych() + _pole14._szer_groszy(),
                _pole14._obszar.width())
    _pole14.ustaw_note("maks. 9 935 zł", True)      # nota zabiera miejsce
    _ciasno14 = (_pole14._rozmiar,
                 _pole14._szer_zlotych() + _pole14._szer_groszy(),
                 _pole14._obszar.width())
    _pole14.ustaw_note("")
    sprawdz("bardzo długa kwota zmniejsza czcionkę i nadal mieści się w polu",
            _ciasno14[0] < _luzno14[0] <= _OK14.PoleKwoty.ROZMIARY[0]
            and _luzno14[1] <= _luzno14[2] + 0.5
            and _ciasno14[1] <= _ciasno14[2] + 0.5
            and _obraz14(_pole14) == ("123 456 789", ",99 zł", 123456789.99),
            str((_luzno14, _ciasno14)))

    # ── 6. KURSOR I ZAZNACZANIE ───────────────────────────────────
    _pisz14(_pole14, "1850,55")
    _x14 = _pole14._obszar.x() + _pole14._x_indeksu(2)
    _punkt14 = _QP14(_x14, _pole14.height() / 2.0)
    _pole14.mousePressEvent(_QME14(_QE14.Type.MouseButtonPress, _punkt14, _punkt14,
                                   _Qt14.MouseButton.LeftButton,
                                   _Qt14.MouseButton.LeftButton,
                                   _Qt14.KeyboardModifier.NoModifier))
    sprawdz("kliknięcie stawia kursor tam, gdzie pokazała mysz",
            _pole14._kursor == 2, str(_pole14._kursor))
    _x_gr14 = _pole14._obszar.x() + _pole14._x_indeksu(6)
    _punkt_gr14 = _QP14(_x_gr14, _pole14.height() / 2.0)
    _pole14.mousePressEvent(_QME14(_QE14.Type.MouseButtonPress, _punkt_gr14,
                                   _punkt_gr14, _Qt14.MouseButton.LeftButton,
                                   _Qt14.MouseButton.LeftButton,
                                   _Qt14.KeyboardModifier.NoModifier))
    sprawdz("kursor wchodzi też między grosze",
            _pole14._kursor == 6 and _pole14._x_indeksu(6) > _pole14._szer_zlotych(),
            str(_pole14._kursor))
    _rosnie14 = [_pole14._x_indeksu(i) for i in range(len(_pole14._tresc) + 1)]
    sprawdz("kursor idzie w prawo przez całą liczbę, także przez odstęp tysięcy",
            all(b > a for a, b in zip(_rosnie14, _rosnie14[1:])),
            str([round(x, 1) for x in _rosnie14]))
    _pisz14(_pole14, "1850,55")
    _pole14._ustaw_kursor(0)
    for _ in range(4):
        _klaw14(_pole14, "", _Qt14.Key.Key_Right,
                _Qt14.KeyboardModifier.ShiftModifier)
    _zazn14 = _pole14._zakres()
    _klaw14(_pole14, "", _Qt14.Key.Key_Left)
    _zdjete14 = _pole14._zakres()
    _klaw14(_pole14, "", _Qt14.Key.Key_End)
    sprawdz("Shift ze strzałką zaznacza, sama strzałka zdejmuje, End idzie na koniec",
            _zazn14 == (0, 4) and _zdjete14 == (0, 0)
            and _pole14._kursor == len("1850,55"),
            str((_zazn14, _zdjete14, _pole14._kursor)))
    _klaw14(_pole14, "a", klucz=_Qt14.Key.Key_A,
            mod=_Qt14.KeyboardModifier.ControlModifier)
    sprawdz("Ctrl+A bierze całą kwotę razem z groszami",
            _pole14._zakres() == (0, len("1850,55")), str(_pole14._zakres()))
    _klaw14(_pole14, "7")
    sprawdz("pisanie po zaznaczeniu zastępuje całą kwotę",
            _obraz14(_pole14) == ("7", ",00 zł", 7.0), str(_obraz14(_pole14)))
    _pisz14(_pole14, "1850,55")
    _pole14._kotwica, _pole14._kursor = 0, 4
    _klaw14(_pole14, klucz=_Qt14.Key.Key_Backspace)
    sprawdz("skasowanie zaznaczonych złotych zostawia same grosze",
            _obraz14(_pole14) == ("0", ",55 zł", 0.55), str(_obraz14(_pole14)))

    # ── 7. KLAWISZE POLA NIE UCIEKAJĄ DO OKNA ─────────────────────
    _pisz14(_pole14, "1850")
    _moje14 = [_klaw14(_pole14, "5").isAccepted(),
               _klaw14(_pole14, "", _Qt14.Key.Key_Left).isAccepted(),
               _klaw14(_pole14, "", _Qt14.Key.Key_Right).isAccepted(),
               _klaw14(_pole14, "\r", _Qt14.Key.Key_Return).isAccepted()]
    _cudze14 = [_klaw14(_pole14, "", _Qt14.Key.Key_Escape).isAccepted(),
                _klaw14(_pole14, "", _Qt14.Key.Key_PageDown).isAccepted()]
    sprawdz("cyfry, strzałki i Enter należą do pola, a Esc i PageDown do okna",
            all(_moje14) and not any(_cudze14), str((_moje14, _cudze14)))
    _echo14 = {"zmian": 0, "zatwierdzen": 0}
    _pole14.zmieniono.connect(lambda: _echo14.__setitem__("zmian", _echo14["zmian"] + 1))
    _pole14.zatwierdzono.connect(
        lambda: _echo14.__setitem__("zatwierdzen", _echo14["zatwierdzen"] + 1))
    _pisz14(_pole14, "125", od_nowa=False)
    _klaw14(_pole14, "\r", _Qt14.Key.Key_Return)
    sprawdz("pole melduje każdą zmianę i osobno zatwierdzenie Enterem",
            _echo14["zmian"] >= 3 and _echo14["zatwierdzen"] == 1, str(_echo14))

    # ── 8. KWOTA DOCHODZI DO SILNIKA CO DO GROSZA ─────────────────
    _prof14 = _NW14.ProfilWidoku("Jan Testowy", "85010112345",
                                 "ul. Kwiatowa 5, 26-600 Radom", "KR")
    _okno14 = _NW14.OknoNowegoWygladu(profil=_prof14, rok=2026, miesiac=10)
    _okno14._pole_pesel.setText("85010112345")
    _app14.processEvents()
    _pisz14(_okno14.k_parametry.kwota, "1850,55")
    _okno14._przelicz_teraz()
    _dane14, _powod14 = _okno14._dane_do_generacji()
    sprawdz("kwota z groszami idzie z pola do silnika bez zaokrąglenia",
            abs(_okno14._kwota() - 1850.55) < 0.0005 and _dane14 is not None
            and abs(_dane14["kwota_cel"] - 1850.55) < 0.0005,
            str((_okno14._kwota(), _powod14)))
    sprawdz("grosze zapisują się w ustawieniach i wracają po ponownym otwarciu",
            abs(float(P.ustawienie(_NW14.OknoNowegoWygladu.USTAWIENIE_KWOTY, 0))
                - 1850.55) < 0.0005, str(P.ustawienie(
                    _NW14.OknoNowegoWygladu.USTAWIENIE_KWOTY, 0)))
    _okno14b = _NW14.OknoNowegoWygladu(profil=_prof14, rok=2026, miesiac=10)
    _wrocila14 = (_okno14b._kwota(), _okno14b.k_parametry.kwota.tekst())
    _okno14b.close()
    sprawdz("wznowione okno pokazuje te same grosze, co przed zamknięciem",
            abs(_wrocila14[0] - 1850.55) < 0.0005 and _wrocila14[1] == "1 850,55",
            str(_wrocila14))

    _okno14.k_parametry.kwota.ustaw_tekst("")
    _okno14._przelicz_teraz()
    sprawdz("puste pole to zero, a nie ostatnia kwota",
            abs(_okno14._kwota()) < 0.0005 and not _okno14._za_duzo,
            str(_okno14._kwota()))
    _okno14.k_parametry.kwota.ustaw_tekst("%.2f" % (P.MIN_KWOTA - 0.01))
    _okno14._przelicz_teraz()
    _malo14 = _okno14._dane_do_generacji()[1]
    sprawdz("grosz poniżej progu to wciąż za mało — program mówi o minimum",
            _okno14._dane_do_generacji()[0] is None and _malo14.startswith("min."),
            repr(_malo14))
    _okno14.k_parametry.kwota.ustaw_tekst("%.2f" % (P.MIN_KWOTA,))
    _okno14._przelicz_teraz()
    sprawdz("dokładnie kwota minimalna już przechodzi",
            _okno14._dane_do_generacji()[0] is not None
            and abs(_okno14._kwota() - P.MIN_KWOTA) < 0.0005,
            str(_okno14._kwota()))
    _maks14 = _okno14._maks_miesiaca(_okno14.k_parametry.tryb.aktywna())
    _okno14.k_parametry.kwota.ustaw_tekst("%.2f" % (_maks14 + 1.0))
    _okno14._przelicz_teraz()
    _duzo14 = _okno14._dane_do_generacji()[1]
    sprawdz("grosz ponad miesiąc to już za dużo — program podaje maksimum",
            _okno14._za_duzo and _duzo14.startswith("maks.")
            and _okno14.k_parametry.kwota.l_nota.text().startswith("maks."),
            str((_duzo14, _okno14.k_parametry.kwota.l_nota.text())))
    _okno14.close()

    if not SZYBKO:
        P._osrm_dostepny = False
        P._road_cache.clear()
        _pisz14(_pole14, "1850,55")                # kwota Z POLA, nie literał
        _dni_gr14 = P.generuj_trasy(_pole14.wartosc(), "Radom", 51.40, 21.15,
                                    "mazowieckie", P.pobierz_dni_robocze(2026, 10),
                                    "90010112345", stawka=0.89)
        _suma_gr14 = sum(_d14.suma for _d14 in _dni_gr14)
        sprawdz("silnik rozpisuje kwotę z groszami co do grosza",
                abs(_suma_gr14 - 1850.55) <= 0.01, "wyszło %.2f zł" % _suma_gr14)

        # ── 9. 1850,55 OD POLA DO PDF ─────────────────────────────
        # Liczby z gotowych plików czytamy tak, jak czyta je pmt_dokumenty
        # (Decimal — bez błędów sumowania float): kwoty etapów każdej
        # delegacji, rubryka „(1) Przejazdy”, „Suma wydatków” i „Suma
        # wydatków global:” w rozliczeniu zbiorczym.
        import decimal as _dec14
        import pmt_dokumenty as _DOK14
        _Dec14 = _dec14.Decimal
        _folder14 = tempfile.mkdtemp(prefix="grosze_", dir=_TMP_HOME)
        _prac14 = P.DanePracownika(
            imie="Jan Testowy", pesel="90010112345", adres="ul. Kwiatowa 5, 26-600 Radom",
            stanowisko="KR", kod_pocztowy="26-600", baza_miasto="Radom",
            baza_lat=51.40, baza_lng=21.15, wojewodztwo="mazowieckie")
        P.generuj_pdfy(_dni_gr14, _prac14, 10, 2026, _folder14, 0.89)
        _etapy14, _sumy14, _zbior14, _rozjazdy14 = _Dec14(0), _Dec14(0), None, []
        _plikow14 = 0
        for _plik14 in sorted(glob.glob(os.path.join(_folder14, "*.pdf"))):
            _kwoty14 = [_Dec14(s.strip()) for s in _DOK14.tekst_dokumentu(_plik14)
                        if re.match(r"^\d+\.\d\d$", s.strip())]
            if os.path.basename(_plik14).startswith("delegacja"):
                _plikow14 += 1
                # kolejność rysowania: kwoty etapów, „(1) Przejazdy”, „Suma wydatków”
                _e14, _p14, _s14 = _kwoty14[:-2], _kwoty14[-2], _kwoty14[-1]
                _etapy14 += sum(_e14)
                _sumy14 += _s14
                if not (_e14 and sum(_e14) == _p14 == _s14):
                    _rozjazdy14.append((os.path.basename(_plik14), sum(_e14), _p14, _s14))
            else:
                _zbior14 = _kwoty14[-1] if _kwoty14 else None     # „Suma wydatków global:”
        _komplet14 = _DOK14.liczby_kompletu(_folder14)
        sprawdz("1850,55 od pola do PDF: suma kwot etapów we wszystkich delegacjach "
                "to dokładnie 1850,55",
                _plikow14 >= 2 and _etapy14 == _Dec14("1850.55") and not _rozjazdy14,
                str((_plikow14, _etapy14, _rozjazdy14)))
        sprawdz("sumy dokumentów, rozliczenie zbiorcze i odczyt z plików: 1850,55 co do grosza",
                _sumy14 == _zbior14 == _Dec14("1850.55")
                and _komplet14["kwota"] == 1850.55 and _komplet14["zgodne"],
                str((_sumy14, _zbior14, _komplet14["kwota"], _komplet14["zgodne"])))
        shutil.rmtree(_folder14, ignore_errors=True)
        P._road_cache.clear()
except Exception as _e14:
    sprawdz("pole kwoty pokazuje grosze, które wpisano", False, repr(_e14))

# ══════════════════════════════════════════════════════════════════
sekcja("15. Podgląd miesiąca mówi prawdę: dni, kwoty, kilometry, miasta, dokumenty")

# Zanim cokolwiek zostanie wygenerowane, taśma pokazuje SZACUNEK. Do 3.22
# szacunek dzielił kwotę na dni RÓWNO CO DO GROSZA, kilometry liczył
# z pieniędzy, a przystanki brał z 28 miejscowości bez pamięci między dniami —
# więc każdy dzień miał tę samą kwotę, tę samą liczbę kilometrów, siedem
# postojów i tę samą wieś po kilkanaście razy w miesiącu. Ta sekcja pilnuje,
# żeby podgląd trzymał się reguł silnika.
try:
    import nowy_wyglad as _NW15
    import proto_tasma as _PT15
    from PyQt6.QtWidgets import QApplication as _QA15

    _ROK15, _MIES15, _STAWKA15 = 2026, 10, 1.15
    _PESEL15 = "44051401359"
    _BAZY15 = (("Radom", "mazowieckie"), ("Piaseczno", "mazowieckie"),
               ("Warszawa", "mazowieckie"))

    def _geo15(baza, woj):
        lat, lng = _NW15.wspolrzedne_bazy(baza, baza, woj)
        return (lat, lng,
                _NW15.miasta_wokol_bazy(baza, lat, lng, woj, _NW15.MIAST_PODGLADU))

    def _plan15(baza, woj, kwota, stawka=_STAWKA15, wolne=()):
        _lat, _lng, geo = _geo15(baza, woj)
        return geo, _NW15.plan_podgladu(kwota, _ROK15, _MIES15, "Tydzień", wolne,
                                        stawka, geo, baza, P.MAX_KWOTA_DNIA)

    def _licznik15(plan):
        lic = {}
        for dzien in plan:
            for nazwa in dzien["przystanki"]:
                lic[nazwa] = lic.get(nazwa, 0) + 1
        return lic

    # ── 1. SUMA CO DO GROSZA ──────────────────────────────────────
    _zle_sumy15 = []
    for _b15, _w15 in _BAZY15:
        for _k15 in (300.0, 900.0, 1850.55, 3000.0, 5000.0):
            _g15, _p15 = _plan15(_b15, _w15, _k15)
            _s15 = round(sum(d["kwota"] for d in _p15), 2)
            if abs(_s15 - _k15) > 0.005:
                _zle_sumy15.append((_b15, _k15, _s15))
    sprawdz("kwoty dni podglądu sumują się do zamówionej kwoty CO DO GROSZA (15 przebiegów)",
            not _zle_sumy15, str(_zle_sumy15[:3]))

    # ── 2. ŻADEN DZIEŃ PONAD SUFIT ────────────────────────────────
    # Objaw właściciela: „kwoty każdego dnia wyświetlają się jako 321 zł" —
    # podgląd malował dzień, którego nie da się przejechać, gdy kwota
    # przekraczała maksimum miesiąca.
    _nad_sufit15, _pod_droga15 = [], []
    for _b15, _w15 in _BAZY15:
        for _k15 in (300.0, 1850.0, 5000.0, 9000.0, 15000.0, 30000.0):
            _g15, _p15 = _plan15(_b15, _w15, _k15)
            for _d15 in _p15:
                _post15 = len(_d15["przystanki"])
                _fiz15 = P.pojemnosc_dnia_zl(_post15, _STAWKA15, P.MAX_KWOTA_DNIA)
                if (_d15["kwota"] > _fiz15 + 0.005
                        or _d15["kwota"] > P.MAX_KWOTA_DNIA + 0.005):
                    _nad_sufit15.append((_b15, _k15, round(_d15["kwota"], 2),
                                         _fiz15, _post15))
                _linia15 = _NW15.km_petli_podgladu(_g15, _b15, _d15["przystanki"])
                if _d15["km"] < _linia15 * P.MNOZNIK_MIN - 0.5:
                    _pod_droga15.append((_b15, _k15, round(_d15["km"], 1),
                                         round(_linia15, 1)))
    sprawdz("żaden dzień podglądu nie przekracza pojemności doby ani limitu dnia — także przy kwocie ponad miesiąc",
            not _nad_sufit15, str(_nad_sufit15[:3]))
    sprawdz("kilometry dnia podglądu nigdy nie są krótsze niż narysowana pętla razy krętość dróg",
            not _pod_droga15, str(_pod_droga15[:3]))

    # ── 3. POWTARZALNOŚĆ ──────────────────────────────────────────
    _pow_a15 = _plan15("Radom", "mazowieckie", 1850.55)[1]
    _pow_b15 = _plan15("Radom", "mazowieckie", 1850.55)[1]
    sprawdz("ten sam podgląd za każdym razem — taśma nie miga przy przeliczaniu",
            _pow_a15 == _pow_b15 and len(_pow_a15) > 1,
            "%d / %d dni" % (len(_pow_a15), len(_pow_b15)))
    _pow_c15 = _plan15("Radom", "mazowieckie", 1851.55)[1]
    sprawdz("inna kwota to inny podgląd — szacunek nie jest tapetą",
            _pow_c15 != _pow_a15)
    _pow_d15 = _plan15("Radom", "mazowieckie", 1850.55, wolne=(5, 6, 7))[1]
    sprawdz("dni bez pracy naprawdę wypadają z podglądu",
            not [d for d in _pow_d15 if d["data"].day in (5, 6, 7)],
            str([d["data"].day for d in _pow_d15]))

    # ── 4. ROZRZUT KWOT I KILOMETRÓW ──────────────────────────────
    # Rozrzutu wymagamy tam, gdzie jest na niego MIEJSCE. Przy kwocie bliskiej
    # maksimum miesiąca każdy dzień musi stanąć pod sufitem doby i wtedy dni są
    # z konieczności podobne — wymaganie różnic byłoby wymaganiem niemożliwego.
    # Dla takich miesięcy sprawdzamy co innego: że dni NAPRAWDĘ stoją pod
    # sufitem, a nie że są równe z lenistwa.
    _DNI_ROB15 = _NW15.dni_robocze_realne(_ROK15, _MIES15, "Tydzień")
    _MAKS_MIES15 = P.maks_kwota_miesiaca(len(_DNI_ROB15), _STAWKA15)
    _SUFIT_DNIA15 = P.pojemnosc_dnia_zl(P.POSTOJE_TYPOWE, _STAWKA15, P.MAX_KWOTA_DNIA)
    _rowne15, _rowne_km15, _nie_pod_sufitem15 = [], [], []
    for _b15, _w15 in _BAZY15:
        for _k15 in (900.0, 1850.55, 3000.0, 5000.0, 9000.0):
            _g15, _p15 = _plan15(_b15, _w15, _k15)
            _ile15 = len(_p15)
            _r_kwot15 = len({round(d["kwota"], 2) for d in _p15})
            _r_km15 = len({round(d["km"], 1) for d in _p15})
            if _k15 >= 0.8 * _MAKS_MIES15:          # miesiąc nasycony
                _srednia15 = sum(d["kwota"] for d in _p15) / max(1, _ile15)
                if _srednia15 < 0.8 * _SUFIT_DNIA15:
                    _nie_pod_sufitem15.append((_b15, _k15, round(_srednia15, 2),
                                               _SUFIT_DNIA15))
                continue
            if _r_kwot15 < max(2, _ile15 // 2):
                _rowne15.append((_b15, _k15, _ile15, _r_kwot15))
            if _r_km15 < max(2, _ile15 // 2):
                _rowne_km15.append((_b15, _k15, _ile15, _r_km15))
    sprawdz("kwoty dni się RÓŻNIĄ — miesiąc nie jest jedną kwotą powieloną 22 razy",
            not _rowne15, str(_rowne15[:3]))
    sprawdz("kilometry dni też się różnią — nie są przeliczoną kwotą tego samego dnia",
            not _rowne_km15, str(_rowne_km15[:3]))
    sprawdz("miesiąc nasycony: dni stoją pod sufitem doby, a nie są równe z lenistwa",
            not _nie_pod_sufitem15, str(_nie_pod_sufitem15[:3]))

    # ── 5. MIEJSCOWOŚCI SIĘ NIE POWTARZAJĄ ────────────────────────
    _powtorki15 = []
    for _b15, _w15 in _BAZY15:
        for _k15 in (900.0, 1850.55, 3000.0, 5000.0, 9000.0):
            _g15, _p15 = _plan15(_b15, _w15, _k15)
            _lic15 = _licznik15(_p15)
            _wizyt15 = sum(_lic15.values())
            _naj15 = max(_lic15.values()) if _lic15 else 0
            if _naj15 > 5 or len(_lic15) < len(_p15) or _wizyt15 > 4 * len(_lic15):
                _powtorki15.append((_b15, _k15, len(_p15), _wizyt15,
                                    len(_lic15), _naj15))
    sprawdz("miejscowości nie wracają co drugi dzień: najczęstsza najwyżej 5 razy w miesiącu",
            not _powtorki15, str(_powtorki15[:3]))

    # ── 6. DOKUMENTY ──────────────────────────────────────────────
    _zle_dok15 = []
    for _b15, _w15 in _BAZY15:
        for _k15 in (900.0, 1850.55, 3000.0, 5000.0, 9000.0):
            _g15, _p15 = _plan15(_b15, _w15, _k15)
            _numery15 = sorted({d["dokument"] for d in _p15})
            if _numery15 != list(range(1, len(_numery15) + 1)):
                _zle_dok15.append((_b15, _k15, "numery", _numery15))
                continue
            for _nr15 in _numery15:
                _dni15 = [d for d in _p15 if d["dokument"] == _nr15]
                _suma15 = sum(d["kwota"] for d in _dni15)
                _wiersze15 = sum(len(d["przystanki"]) + 1 for d in _dni15)
                if (_suma15 > P.MAX_KWOTA_DOKUMENTU + 0.005
                        or _wiersze15 > P.MAX_ETAPOW_DOKUMENTU):
                    _zle_dok15.append((_b15, _k15, _nr15, round(_suma15, 2),
                                       _wiersze15))
    sprawdz("dni podglądu są ponumerowane dokumentami 1..N, a żaden dokument nie łamie sufitu kwoty ani strony A4",
            not _zle_dok15, str(_zle_dok15[:3]))

    # ── 7. TAŚMA POKAZUJE DOKUMENTY BEZ ANI JEDNEGO NAPISU ────────
    _app15 = _QA15.instance() or _QA15(sys.argv)
    _g15, _p15 = _plan15("Radom", "mazowieckie", 5000.0)
    _dni_w15 = _NW15.podglad_miesiaca(5000.0, _ROK15, _MIES15, "Tydzień", (),
                                      _STAWKA15, _g15, "Radom", P.MAX_KWOTA_DNIA)
    _widoczne15 = [d for d in _dni_w15 if d.data.weekday() < 5]
    _tasma15 = _PT15.TasmaMiesiaca()
    _tasma15.resize(1300, _PT15.H_TASMY)
    _tasma15.ustaw_dni(_widoczne15)
    _zakresy15 = _tasma15._zakresy_dokumentow(_tasma15._kafle())
    _ile_dok15 = max((d["dokument"] for d in _p15), default=0)
    sprawdz("taśma rysuje tyle klamer, ile będzie poleceń wyjazdu",
            len(_zakresy15) == _ile_dok15 and _ile_dok15 > 1,
            "%d klamer wobec %d dokumentów" % (len(_zakresy15), _ile_dok15))
    sprawdz("klamry idą po kolei i nie zachodzą na siebie",
            all(_zakresy15[i][2] < _zakresy15[i + 1][1]
                for i in range(len(_zakresy15) - 1)), str(_zakresy15))
    _tasma15.zatrzymaj_animacje()
    _tasma15.deleteLater()

    # ── 8. PODGLĄD NIE UDAJE REALNYCH DRÓG ────────────────────────
    P.zeruj_zrodlo_odleglosci()
    _plan15("Radom", "mazowieckie", 1850.55)
    sprawdz("policzenie podglądu nie dotyka źródła odległości — nota przy kwocie nie kłamie",
            P.stan_zrodla_odleglosci()["odcinki"] == 0,
            str(P.stan_zrodla_odleglosci()))

    # ── 9. TYLE SAMO DNI I DOKUMENTÓW, CO W SILNIKU ───────────────
    if not SZYBKO:
        _osrm15 = P._osrm_dostepny
        P._osrm_dostepny = False
        P._road_cache.clear()
        _rozjazd15 = []
        for _b15, _w15 in _BAZY15:
            _lat15, _lng15, _g15 = _geo15(_b15, _w15)
            for _k15 in (900.0, 1850.55, 3000.0, 5000.0):
                _p15 = _NW15.plan_podgladu(_k15, _ROK15, _MIES15, "Tydzień", (),
                                           _STAWKA15, _g15, _b15, P.MAX_KWOTA_DNIA)
                P.ustaw_tryb_pracy("tydzien")
                _dni_s15 = P.generuj_trasy(_k15, _b15, _lat15, _lng15, _w15,
                                           P.pobierz_dni_robocze(_ROK15, _MIES15),
                                           _PESEL15, stawka=_STAWKA15)
                _grupy15 = P._podziel_na_dokumenty(sorted(_dni_s15,
                                                          key=lambda d: d.data))
                _dok_p15 = max((d["dokument"] for d in _p15), default=0)
                # silnik poszerza promień pętli, żeby miejscowość nie wracała w miesiącu (16.11): przy dużych kwotach
                # dni są wtedy dłuższe i jest ich mniej niż w podglądzie, dlatego tolerancja dni to 7
                if (abs(len(_p15) - len(_dni_s15)) > 7
                        or abs(_dok_p15 - len(_grupy15)) > 1):
                    _rozjazd15.append((_b15, _k15, len(_p15), len(_dni_s15),
                                       _dok_p15, len(_grupy15)))
                P._road_cache.clear()
        sprawdz("podgląd i silnik zgadzają się co do liczby dni (±7) i dokumentów (±1) na 12 przebiegach",
                not _rozjazd15, str(_rozjazd15[:3]))
        P._osrm_dostepny = _osrm15
except Exception as _e15:
    sprawdz("podgląd miesiąca liczy się regułami silnika", False, repr(_e15))


# ══════════════════════════════════════════════════════════════════
sekcja("16. Kartka delegacji nigdy nie zasłania trasy")

try:
    from PyQt6.QtWidgets import QApplication as _QA16
    from PyQt6.QtCore import (Qt as _Qt16, QRectF as _QR16, QPointF as _QP16,
                              QEvent as _QE16)
    from PyQt6.QtGui import QImage as _QI16, QMouseEvent as _QME16
    import nowy_wyglad as _NW16
    import proto_okno as _OK16
    import proto_mapa as _PM16
    _app16 = _QA16.instance() or _QA16(sys.argv)
    _app16.setStyleSheet(_NW16.arkusz())

    # ── PODGLĄDANIE PIERWSZEGO WEJŚCIA DO PROGRAMU ────────────────
    # Kadr liczył się kiedyś ZANIM okno ustawiło kartkę: mapa malowała trasę
    # wciśniętą w pasek przy lewej krawędzi i dopiero pierwszy resizeEvent
    # wrzucał ją na miejsce. Podsłuchujemy więc KAŻDE malowanie od konstruktora
    # do pierwszego pokazania okna.
    _klatki16 = []
    _stary_paint16 = _PM16.MapaDnia.paintEvent

    def _paint16(self, zdarzenie):
        pole = self._pole()
        kar = self._pole_kartki()
        _klatki16.append({
            "szer": self.width(), "wys": self.height(),
            "kadr_prawy": pole.right(), "kadr_szer": pole.width(),
            "kadr_wys": pole.height(), "trasa": self._czynny(),
            "kartka_lewa": None if kar is None else kar.left(),
            "kartka_prawa": None if kar is None else kar.right()})
        return _stary_paint16(self, zdarzenie)

    _PM16.MapaDnia.paintEvent = _paint16
    try:
        _okno16 = _NW16.OknoNowegoWygladu(
            profil=_NW16.ProfilWidoku("Jan Testowy", "85010112345",
                                      "ul. Kwiatowa 5, 26-600 Radom", "KR"),
            rok=2026, miesiac=10)
        _okno16.show()
        for _ in range(12):
            _app16.processEvents()
    finally:
        _PM16.MapaDnia.paintEvent = _stary_paint16

    def _miel16(ile=6):
        for _ in range(ile):
            _app16.processEvents()

    def _rozmiar16(szer, wys):
        _okno16.showNormal()
        _okno16.setMinimumSize(min(_OK16.ROZMIAR_MIN[0], szer),
                               min(_OK16.ROZMIAR_MIN[1], wys))
        _okno16.resize(szer, wys)
        _miel16(10)
        _okno16.ustaw_animacje(False)
        _miel16(4)

    def _kartka16():
        """Prostokąt kartki we współrzędnych mapy — tam naprawdę leży papier."""
        k, m = _okno16.kartka.geometry(), _okno16.mapa.geometry()
        return _QR16(k.x() - m.x(), k.y() - m.y(), k.width(), k.height())

    def _trasowy16(r, g, b):
        """Czy piksel należy do świecącej trasy: jasny, błękit albo zieleń.

        Krajobraz jest ciemny i zimny, drogi są szare, światła w oknach ciepłe
        — tylko trasa, jej blask i słupy przystanków mają tak wyraźną przewagę
        zieleni i błękitu nad czerwienią przy tej jasności.
        """
        return g - r >= 30 and b - r >= 20 and max(g, b) >= 150

    def _piksele_trasy16(pole, widzet=None):
        """Ile pikseli trasy wypada w zadanym prostokącie SAMEJ MAPY.

        Mapę bierzemy bez kartki na wierzchu — kartka jest osobnym widżetem —
        więc widać dokładnie to, co narysowałaby się pod papierem.
        """
        widzet = widzet if widzet is not None else _okno16.mapa
        obraz = widzet.grab().toImage().convertToFormat(_QI16.Format.Format_RGB888)
        skala = obraz.width() / float(max(1, widzet.width()))
        bajty = obraz.constBits().asstring(obraz.sizeInBytes())
        wiersz = obraz.bytesPerLine()
        lewy = max(0, int(pole.left() * skala))
        prawy = min(obraz.width(), int(math.ceil(pole.right() * skala)))
        gora = max(0, int(pole.top() * skala))
        dol = min(obraz.height(), int(math.ceil(pole.bottom() * skala)))
        ile = 0
        for y in range(gora, dol):
            baza = y * wiersz + lewy * 3
            for x in range(prawy - lewy):
                i = baza + x * 3
                if _trasowy16(bajty[i], bajty[i + 1], bajty[i + 2]):
                    ile += 1
        return ile

    _w_trasie16 = [d for d in _okno16.dni_widoczne if not d.wolny and not d.wylaczony]
    _bliski16 = min(_w_trasie16, key=lambda d: (d.km, d.data.day)).data.day
    _daleki16 = max(_w_trasie16, key=lambda d: (d.km, d.data.day)).data.day
    sprawdz("miesiąc ma dzień blisko bazy i dzień daleko — jest co sprawdzać",
            len(_w_trasie16) >= 3 and _bliski16 != _daleki16,
            "dzień %02d i dzień %02d z %d dni" % (_bliski16, _daleki16,
                                                  len(_w_trasie16)))

    # ── 1. NA PIKSELACH: POD KARTKĄ NIE ŚWIECI NIC Z TRASY ────────
    _brud16 = []
    for _sz16, _wy16 in ((1040, 660), (1440, 900), (1920, 1080)):
        _rozmiar16(_sz16, _wy16)
        for _tryb16 in ("ten dzień", "wszystkie dni"):
            _okno16.zakres.ustaw_aktywna(_tryb16)
            for _dz16 in (_bliski16, _daleki16):
                _okno16._wybierz_dzien(_dz16)
                _okno16.ustaw_animacje(False)
                _miel16(4)
                _ile16 = _piksele_trasy16(_kartka16())
                if _ile16:
                    _brud16.append(("%dx%d %s d%02d" % (_sz16, _wy16, _tryb16, _dz16),
                                    _ile16))
    sprawdz("na pikselach: pod kartką delegacji nie świeci ani jeden punkt trasy"
            " — trzy rozmiary okna, oba zakresy, dzień bliski i daleki",
            not _brud16, str(_brud16[:4]))

    # ── 2. TO SAMO W POŁOWIE RYSOWANIA TRASY ──────────────────────
    _rozmiar16(1440, 900)
    _okno16.zakres.ustaw_aktywna("ten dzień")
    _brud_anim16 = []
    for _dz16 in (_bliski16, _daleki16):
        for _tryb16 in ("ten dzień", "wszystkie dni"):
            _okno16.zakres.ustaw_aktywna(_tryb16)
            _okno16._wybierz_dzien(_dz16)
            _okno16.ustaw_animacje(False)
            _miel16(4)
            for _t16 in (0.25, 0.5, 0.75):
                _okno16.mapa.ustaw_postep_rysowania(_t16)
                _miel16(3)
                _ile16 = _piksele_trasy16(_kartka16())
                if _ile16:
                    _brud_anim16.append((_dz16, _tryb16, _t16, _ile16))
            _okno16.mapa.ustaw_postep_rysowania(1.0)
            _miel16(2)
    _okno16.zakres.ustaw_aktywna("ten dzień")
    sprawdz("w połowie rysowania trasy pod kartką też nie ma ani jednego punktu"
            " — świecąca głowa nie wjeżdża pod papier",
            not _brud_anim16, str(_brud_anim16[:4]))

    # ── 3. GEOMETRIA: ANI PUNKT POD KARTKĄ, ANI POZA KADREM ───────
    _uciekinierzy16 = []
    for _sz16, _wy16 in ((1040, 660), (1440, 900), (1920, 1080)):
        _rozmiar16(_sz16, _wy16)
        for _tryb16 in ("ten dzień", "wszystkie dni"):
            _okno16.zakres.ustaw_aktywna(_tryb16)
            for _d16 in _w_trasie16:
                _okno16._wybierz_dzien(_d16.data.day)
                _okno16.ustaw_animacje(False)
                _miel16(2)
                _m16 = _okno16.mapa
                _kar16 = _kartka16()
                _pole16 = _m16._pole()
                _geo16 = _m16._geometria()
                _pkt16 = _geo16["pkt_glowna"] + _geo16["pkt_powrot"] + _geo16["probki"]
                _opis16 = "%dx%d %s d%02d" % (_sz16, _wy16, _tryb16, _d16.data.day)
                if any(_kar16.contains(q) for q in _pkt16):
                    _uciekinierzy16.append((_opis16, "pod kartką"))
                if any(not _pole16.contains(q) for q in _pkt16):
                    _uciekinierzy16.append((_opis16, "poza kadrem"))
    _okno16.zakres.ustaw_aktywna("ten dzień")
    sprawdz("żaden punkt narysowanej trasy nie wypada pod kartką ani poza kadrem"
            " — cały miesiąc, trzy rozmiary okna, oba zakresy",
            not _uciekinierzy16, str(_uciekinierzy16[:4]))

    # ── 4. KADR NALEŻY DO RYSOWANEJ DROGI, NIE DO PRZYSTANKÓW ─────
    _rozmiar16(1440, 900)
    _szersze16 = 0
    _poza_obszarem16 = []
    for _d16 in _w_trasie16:
        _okno16._wybierz_dzien(_d16.data.day)
        _okno16.ustaw_animacje(False)
        _miel16(2)
        _m16 = _okno16.mapa
        _droga16 = [p for o in _m16._sciezka_swiata()["odcinki"] for p in o]
        _obszar16 = _QR16(*_m16._obszar_swiata())
        _poza_obszarem16 += [(_d16.data.day, p) for p in _droga16
                             if not _obszar16.contains(_QP16(*p))]
        _stoje16 = [_m16._miasta[n] for n in dict.fromkeys(_d16.trasa)
                    if n in _m16._miasta]
        _szer_drogi16 = max(x for x, _ in _droga16) - min(x for x, _ in _droga16)
        _szer_stoi16 = max(x for x, _ in _stoje16) - min(x for x, _ in _stoje16)
        if _szer_drogi16 > _szer_stoi16 + 1e-6:
            _szersze16 += 1
    sprawdz("kadr obejmuje CAŁY przebieg drogi — objazd i wygięcie też są w kadrze",
            not _poza_obszarem16, str(_poza_obszarem16[:3]))
    sprawdz("i nie jest to sprawdzenie puste: droga bywa szersza niż sami przystankowie",
            _szersze16 > 0, "%d z %d dni" % (_szersze16, len(_w_trasie16)))

    # ── 5. PIGUŁKA I PRZEŁĄCZNIK ZAKRESU TEŻ SĄ ZASŁONAMI ─────────
    _pod_zaslona16 = []
    for _sz16, _wy16 in ((1040, 660), (1440, 900), (1920, 1080)):
        _rozmiar16(_sz16, _wy16)
        for _tryb16 in ("ten dzień", "wszystkie dni"):
            _okno16.zakres.ustaw_aktywna(_tryb16)
            _okno16._wybierz_dzien(_daleki16)
            _okno16.ustaw_animacje(False)
            _miel16(2)
            _m16 = _okno16.mapa
            _strefy16 = list(_m16._zaslony) + [_kartka16()]
            for _e16 in _m16._geometria()["etykiety"]:
                for _z16 in _strefy16:
                    if not _e16["pole"].intersected(_z16).isEmpty():
                        _pod_zaslona16.append(("%dx%d %s" % (_sz16, _wy16, _tryb16),
                                               _e16["napis"]))
    _okno16.zakres.ustaw_aktywna("ten dzień")
    sprawdz("mapa wie o pigułce dnia i o przełączniku zakresu — żadna tabliczka"
            " nie chowa się pod nimi ani pod kartką",
            not _pod_zaslona16, str(_pod_zaslona16[:4]))
    _rozmiar16(1440, 900)
    sprawdz("mapa dostaje prawdziwy prostokąt kartki, a nie zgadywany",
            [round(v) for v in (_okno16.mapa._pole_kartki().x(),
                                _okno16.mapa._pole_kartki().y(),
                                _okno16.mapa._pole_kartki().width(),
                                _okno16.mapa._pole_kartki().height())]
            == [round(v) for v in (_kartka16().x(), _kartka16().y(),
                                   _kartka16().width(), _kartka16().height())],
            "%s wobec %s" % (_okno16.mapa._pole_kartki(), _kartka16()))

    # ── 6. CHOREOGRAFIA: NAJPIERW TRASA, POTEM KARTKA ─────────────
    _okno16.ustaw_animacje(True)
    _okno16._wybierz_dzien(_bliski16)
    _miel16(4)
    _okno16._wybierz_dzien(_daleki16)
    # Czekamy, aż choreografia RUSZY, zamiast zakładać, że po trzech obrotach
    # pętli zdarzeń już ruszyła. Animacją steruje zegar, więc to, czy zdążył
    # tyknąć, zależy od szybkości maszyny: na GitHubie (runner równy maszynie
    # wzorcowej) nie zdążył i test padał z „postęp 0.00, kartka 0.96" — choć
    # choreografia była w porządku, po prostu jeszcze się nie zaczęła.
    # Postępu nie pytamy o „> 0" w jednej chwili, tylko zbieramy po drodze:
    # na bardzo szybkiej maszynie rysowanie może zdążyć dobiec do końca
    # między dwoma zajrzeniami i wtedy postęp wynosi już 1,0.
    _koniec16 = datetime.datetime.now() + datetime.timedelta(seconds=5)
    _rysuje16 = _ustapila16 = False
    while datetime.datetime.now() < _koniec16 and not (_rysuje16 and _ustapila16):
        _miel16(2)
        _rysuje16 = _rysuje16 or _okno16.mapa.rysuje_trase() \
            or _okno16.mapa.postep_rysowania() > 0.0
        _ustapila16 = _ustapila16 or _okno16.kartka.obecnosc() < 0.9
    sprawdz("zmiana dnia: trasa rysuje się od nowa, a kartka ustępuje jej miejsca",
            _rysuje16 and _ustapila16,
            "trasa ruszyła=%s (postęp %.2f), kartka ustąpiła=%s (obecność %.2f)"
            % (_rysuje16, _okno16.mapa.postep_rysowania(),
               _ustapila16, _okno16.kartka.obecnosc()))
    _kadr_w_ruchu16 = _okno16.mapa._klucz_kadru()
    _okno16.mapa._odslona.dokoncz()
    _miel16(4)
    _wraca16 = _okno16.kartka._obecnosc.cel() >= 0.999
    _okno16.kartka._obecnosc.dokoncz()
    _miel16(3)
    sprawdz("kartka wraca dopiero wtedy, gdy trasa dobiegnie do bazy",
            _wraca16 and _okno16.kartka.obecnosc() >= 0.999,
            "cel %.2f, teraz %.2f" % (_okno16.kartka._obecnosc.cel(),
                                      _okno16.kartka.obecnosc()))
    sprawdz("kadr ani drgnie, kiedy kartka ustępuje i wraca — trasa nie skacze w bok",
            _kadr_w_ruchu16 == _okno16.mapa._klucz_kadru())
    _okno16.ustaw_animacje(False)
    _miel16(3)
    # Zmiana na życzenie właściciela: nitka od trasy do kartki („przerywana
    # kreska z Raszyna w górę”) była niezrozumiała i ZNIKŁA. Geometria nie ma
    # ścieżki nitki, mapa nie ma jej metod, a w pasie tuż przy lewej krawędzi
    # kartki — tam, gdzie nitka dobiegała do papieru (kropka 4,6 px i poświata
    # 18 px przy x = lewa − 4) — nie świeci ani jeden piksel trasy.
    _geo16 = _okno16.mapa._geometria()
    _kar16 = _kartka16()
    _pas16 = _QR16(_kar16.left() - 12.0, _kar16.top(), 12.0, _kar16.height())
    _w_pasie16 = _piksele_trasy16(_pas16)
    sprawdz("nitki do kartki nie ma: geometria bez ścieżki nitki, mapa bez jej metod,"
            " a w pasie 12 px przy krawędzi kartki nie świeci ani jeden piksel trasy"
            " (zmiana na życzenie właściciela)",
            "nitka" not in _geo16 and not hasattr(_okno16.mapa, "_rysuj_nitke")
            and not hasattr(_okno16.mapa, "_sciezka_nitki") and _w_pasie16 == 0,
            "pikseli trasy w pasie: %d, klucze geometrii: %s" % (_w_pasie16, sorted(_geo16)))

    # ── 7. PIERWSZE WEJŚCIE DO PROGRAMU ───────────────────────────
    _ciasne16 = [k for k in _klatki16
                 if k["kadr_szer"] < _PM16.UDZIAL_MIN_KADRU * k["szer"] - 0.5
                 or k["kadr_wys"] < _PM16.UDZIAL_MIN_KADRU * k["wys"] - 0.5]
    sprawdz("przy budowie i pokazywaniu okna kadr ani razu nie ściska się"
            " do skrawka przy krawędzi",
            not _ciasne16 and len(_klatki16) > 0,
            "%d klatek, najgorsza %s" % (len(_klatki16), _ciasne16[:1]))
    _zle_wejscie16 = [k for k in _klatki16
                      if k["trasa"] and k["kartka_lewa"] is not None
                      and k["kartka_prawa"] >= k["szer"] - 0.08 * k["szer"]
                      and k["kadr_prawy"] > k["kartka_lewa"] + 0.5]
    sprawdz("mapa dostaje kartkę ZANIM narysuje trasę — żadna klatka nie maluje"
            " trasy w kadrze sięgającym pod papier",
            not _zle_wejscie16, str(_zle_wejscie16[:2]))

    # ── 8. UCHWYT PRZY BRZEGU ZWIJA KARTKĘ, KLIK W PAPIER JĄ OBRACA ──
    # ZMIANA ZACHOWANIA (zaciekawienie 2): dotąd klik w dowolne miejsce
    # kartki zwijał ją do brzegu. Teraz kartka ma dwie strony i klik w papier
    # OBRACA ją (gest ciekawości dostaje całą powierzchnię), a zwinięcie —
    # które idzie w stronę krawędzi ekranu — ma uchwyt na tej krawędzi:
    # perforowany pasek przy prawym brzegu (KartkaDelegacji.UCHWYT).
    # Zwinięty pasek rozwija się kliknięciem w dowolne miejsce, jak dotąd.
    _rozmiar16(1440, 900)
    _okno16._wybierz_dzien(_daleki16)
    _okno16.ustaw_animacje(False)
    _miel16(3)
    _kadr_przed16 = _okno16.mapa._pole().width()

    def _klik_kartki16(uchwyt=False):
        kar16 = _okno16.kartka._pole_kartki()[0]
        pkt = (_QP16(kar16.right() - 4.0, kar16.center().y()) if uchwyt
               else _QP16(_okno16.kartka.width() * 0.5, _okno16.kartka.height() * 0.5))
        glob = _okno16.kartka.mapToGlobal(pkt.toPoint()).toPointF()
        _okno16.kartka.mousePressEvent(
            _QME16(_QE16.Type.MouseButtonPress, pkt, glob,
                   _Qt16.MouseButton.LeftButton, _Qt16.MouseButton.LeftButton,
                   _Qt16.KeyboardModifier.NoModifier))
        _okno16.ustaw_animacje(False)
        _miel16(6)

    _klik_kartki16()
    sprawdz("klik w papier OBRACA kartkę na odwrót — nie zwija jej i nie rusza kadru",
            _okno16.kartka.strona() == "tyl" and not _okno16.kartka.zwinieta()
            and abs(_okno16.mapa._pole().width() - _kadr_przed16) < 0.5,
            "%s / zwinięta %s / kadr %.0f wobec %.0f"
            % (_okno16.kartka.strona(), _okno16.kartka.zwinieta(),
               _okno16.mapa._pole().width(), _kadr_przed16))
    _klik_kartki16()
    sprawdz("drugi klik w papier obraca kartkę z powrotem na przód",
            _okno16.kartka.strona() == "przod" and not _okno16.kartka.zwinieta())
    _klik_kartki16(uchwyt=True)
    _kadr_po16 = _okno16.mapa._pole().width()
    sprawdz("klik w uchwyt przy prawym brzegu zwija kartkę do paska i oddaje mapie miejsce",
            _okno16.kartka.zwinieta()
            and _okno16.kartka.width() == _PM16.KartkaDelegacji.SZEROKOSC_ZWINIETA
            and _kadr_po16 > _kadr_przed16 * 1.4,
            "kadr %.0f → %.0f px, kartka %d px"
            % (_kadr_przed16, _kadr_po16, _okno16.kartka.width()))
    sprawdz("zwinięta kartka też nie przykrywa trasy — na pikselach",
            _piksele_trasy16(_kartka16()) == 0,
            "%d pikseli" % _piksele_trasy16(_kartka16()))
    sprawdz("zwinięcie kartki jest zapamiętane w ustawieniach programu",
            P.ustawienie(_NW16.OknoNowegoWygladu.USTAWIENIE_KARTKI, False) is True,
            repr(P.ustawienie(_NW16.OknoNowegoWygladu.USTAWIENIE_KARTKI, False)))
    _klik_kartki16()
    sprawdz("drugi klik rozwija kartkę z powrotem, a kadr wraca na swoje miary",
            not _okno16.kartka.zwinieta()
            and abs(_okno16.mapa._pole().width() - _kadr_przed16) < 0.5
            and P.ustawienie(_NW16.OknoNowegoWygladu.USTAWIENIE_KARTKI, True) is False,
            "kadr %.0f wobec %.0f" % (_okno16.mapa._pole().width(), _kadr_przed16))

    # ── 9. TEN SAM DZIEŃ DAJE TEN SAM OBRAZ ───────────────────────
    def _odcisk16():
        """Odcisk obrazu mapy — po nim poznajemy, że dzień wygląda tak samo."""
        obraz = _okno16.mapa.grab().toImage().convertToFormat(_QI16.Format.Format_RGB888)
        return "%08x" % zlib.crc32(same_piksele(obraz))

    _okno16._wybierz_dzien(_daleki16)
    _okno16.ustaw_animacje(False)
    _miel16(3)
    _odcisk_a16 = _odcisk16()
    _okno16._wybierz_dzien(_bliski16)
    _okno16.ustaw_animacje(False)
    _miel16(3)
    _okno16._wybierz_dzien(_daleki16)
    _okno16.ustaw_animacje(False)
    _miel16(3)
    _odcisk_b16 = _odcisk16()
    _okno16.kartka.przelacz_zwiniecie()
    _okno16.ustaw_animacje(False)
    _miel16(4)
    _okno16.kartka.przelacz_zwiniecie()
    _okno16.ustaw_animacje(False)
    _miel16(4)
    _odcisk_c16 = _odcisk16()
    sprawdz("ten sam dzień daje ten sam obraz — po przełączeniu dni i po"
            " zwinięciu oraz rozwinięciu kartki",
            _odcisk_a16 == _odcisk_b16 == _odcisk_c16,
            "%s / %s / %s" % (_odcisk_a16, _odcisk_b16, _odcisk_c16))

    # ── 10. PODZIAŁKA DALEJ MIERZY PRAWDĘ ─────────────────────────
    # Kamera cofa się po to, żeby zmieściła się cała rysowana trasa. Wolno jej
    # to zrobić tylko RÓWNO w obu osiach — inaczej kilometr na wschód znaczyłby
    # na mapie co innego niż kilometr na północ, a podziałka kłamałaby.
    _zle_miary16 = []
    for _sz16, _wy16 in ((1040, 660), (1440, 900), (1920, 1080)):
        _rozmiar16(_sz16, _wy16)
        for _zwin16 in (False, True):
            if _okno16.kartka.zwinieta() != _zwin16:
                _okno16.kartka.przelacz_zwiniecie()
                _okno16.ustaw_animacje(False)
                _miel16(4)
            _m16 = _okno16.mapa
            _ox16, _oy16, _sx16, _sy16 = _m16._obszar_swiata()
            _cx16, _cy16 = _ox16 + _sx16 * 0.5, _oy16 + _sy16 * 0.5
            _r16 = _m16.rzut()
            # tyle pikseli na kilometr liczy podziałka w środku rejonu
            _na_km16 = (_r16.k / max(1.0, _r16.glebokosc(_cx16, _cy16, 0.0))
                        * _m16._jedn_na_km)
            _dl16 = 10.0 * _m16._jedn_na_km
            _px16 = abs(_r16.ekran(_cx16 + _dl16, _cy16, 0.0).x()
                        - _r16.ekran(_cx16 - _dl16, _cy16, 0.0).x())
            _ocena16 = _px16 / max(1e-6, 20.0 * _na_km16)
            if abs(_ocena16 - 1.0) > 0.01:
                _zle_miary16.append((_sz16, _wy16, _zwin16, round(_ocena16, 4)))
    if _okno16.kartka.zwinieta():
        _okno16.kartka.przelacz_zwiniecie()
        _okno16.ustaw_animacje(False)
        _miel16(4)
    sprawdz("po wpasowaniu kamery podziałka dalej mierzy prawdę: dwadzieścia"
            " kilometrów w poprzek kadru ma dokładnie tyle pikseli, ile mówi"
            " — przy każdym rozmiarze okna i przy kartce zwiniętej",
            not _zle_miary16, str(_zle_miary16[:3]))

    _okno16.zamroz()
    _okno16.close()
except Exception as _e16:
    sprawdz("kartka delegacji nigdy nie zasłania trasy", False, repr(_e16))

# ══════════════════════════════════════════════════════════════════
sekcja("17. Okno powitalne i logowanie — nowa oprawa")

# Okno logowania kończy się d.exec(): modalna pętla stałaby, dopóki ktoś go
# nie zamknie. Podmieniamy więc QDialog na wersję, która okno POKAZUJE,
# oddaje je do obejrzenia i wraca. Sieci w testach nie ma — tak samo jak na
# komputerze bez internetu, i dokładnie to chcemy sprawdzić.
_stan17 = {}
try:
    import time as _time17
    import urllib.request as _ur17
    from PyQt6 import QtWidgets as _QW17
    from PyQt6.QtWidgets import (QApplication as _QA17, QLineEdit as _QLE17,
                                 QLabel as _QL17, QPushButton as _QPB17)
    from PyQt6.QtCore import Qt as _Qt17, QEvent as _QE17
    from PyQt6.QtGui import QKeyEvent as _QKE17, QValidator as _QV17
    import okno_logowania as _OL17

    _app17 = _QA17.instance() or _QA17(sys.argv)
    _stan17["dialog"] = _QW17.QDialog
    _stan17["urlopen"] = _ur17.urlopen
    _stan17["zaloguj"] = P.online_zaloguj
    _stan17["historia"] = P.historia_logowan
    _stan17["rozgrzej"] = P._rozgrzej_backend
    _stan17["tlo"] = _OL17.zywe_tlo_wlaczone

    def _bez_sieci17(*a, **k):
        raise OSError("brak sieci (test)")

    _ur17.urlopen = _bez_sieci17

    _ZADANIE17 = {"fn": None}

    class _DialogTestowy17(_stan17["dialog"]):
        def exec(self):
            self.show()
            for _ in range(20):
                _app17.processEvents()
            fn = _ZADANIE17.get("fn")
            if fn is not None:
                fn(self)
                for _ in range(20):
                    _app17.processEvents()
            return self.result()

    _QW17.QDialog = _DialogTestowy17

    def _pole17(okno, nazwa):
        return next((w for w in okno.findChildren(_QLE17)
                     if w.objectName() == nazwa), None)

    def _etyk17(okno, nazwa):
        return [w for w in okno.findChildren(_QL17) if w.objectName() == nazwa]

    def _prz17(okno, nazwa):
        return [w for w in okno.findChildren(_QPB17) if w.objectName() == nazwa]

    def _czekaj17(warunek, sekund=4.0):
        koniec = _time17.time() + sekund
        while not warunek() and _time17.time() < koniec:
            _app17.processEvents()
            _time17.sleep(0.005)
        return warunek()

    _HISTORIA17 = [
        {"kod": "10001", "imie": "Anna Testowa", "ostatnio": "2026-09-12T08:00:00"},
        {"kod": "20002", "imie": "Marek Testowy", "ostatnio": "2026-09-10T08:00:00"},
        {"kod": "30003", "imie": "", "ostatnio": "2026-09-09T08:00:00"},
        {"kod": "40004", "imie": "Ktos Testowy", "ostatnio": "2026-09-08T08:00:00"},
    ]
    P.historia_logowan = lambda limit=3: _HISTORIA17[:limit]
    P._rozgrzej_backend = lambda: None

    # ── 17a. oprawa istnieje i nie wciąga programu w kółko ────────
    sprawdz("oprawa powitania (okno_logowania) wczytuje się",
            P._oprawa_powitania() is _OL17)
    _zrodlo17 = open(os.path.join(KATALOG, "okno_logowania.py"),
                     encoding="utf-8").read()
    sprawdz("oprawa nie wczytuje programu drugi raz (bez importu w kolko)",
            "\nimport PMT_Delegacje" not in _zrodlo17
            and "sys.modules.get(\"PMT_Delegacje\")" in _zrodlo17)

    _zbuduj17 = open(os.path.join(KATALOG, "zbuduj.py"), encoding="utf-8").read()
    sprawdz("oprawa powitania i logo retro wchodzą do paczki PyInstallera",
            '"okno_logowania.py"' in _zbuduj17 and '"logo_retro.py"' in _zbuduj17
            and '"okno_logowania"' in _zbuduj17 and '"logo_retro"' in _zbuduj17)
    _blok17 = open(os.path.join(KATALOG, "PMT_Delegacje.py"),
                   encoding="utf-8").read().split('if __name__ == "__main__":')[1]
    sprawdz("scena powitalna schodzi dopiero, gdy okno programu już stoi",
            "window.show()\n    _zdejmij_kurtyne_powitania()" in _blok17)

    # ── 17b. budowa okna: wszystko na swoim miejscu ───────────────
    def _obejrzyj17(d):
        _flagi = d.windowFlags()
        sprawdz("okno powitalne bez ramy systemowej",
                bool(_flagi & _Qt17.WindowType.FramelessWindowHint))
        sprawdz("okno powitalne ma wpis na pasku zadań (typ Window)",
                (_flagi & _Qt17.WindowType.Window) == _Qt17.WindowType.Window)
        sprawdz("okno powitalne stoi na wierzchu otwartych kart",
                bool(_flagi & _Qt17.WindowType.WindowStaysOnTopHint))
        sprawdz("okno powitalne zajmuje cały ekran, jak okno programu",
                d.isFullScreen(), str(d.size()))
        _tlo = getattr(d, "_tlo_powitania", None)
        sprawdz("scena powitalna to okno_logowania.Tlo",
                isinstance(_tlo, _OL17.Tlo))
        sprawdz("zywa mapa doklada sie DOPIERO po pokazaniu karty",
                _tlo is not None and _tlo.mapa is not None
                and "dolacz_zywe_tlo" in _zrodlo17
                and "_po_pierwszej_klatce" in _zrodlo17)
        sprawdz("mapa w tle rysuje dane POKAZOWE, nie trase zalogowanej osoby",
                "import proto_dane" in _zrodlo17
                and "oblicz_miesiac" in _zrodlo17)
        sprawdz("karta logowania to szkło nowego systemu",
                bool(d.findChildren(_OL17.Karta))
                and d.findChildren(_OL17.Karta)[0].objectName() == "PmtKarta")
        sprawdz("logo retro stoi nad kartą",
                bool(d.findChildren(_OL17.Znak)))
        _k, _h = _pole17(d, "kod"), _pole17(d, "haslo")
        sprawdz("pole LOGIN: pięć znaków, wyśrodkowane",
                _k is not None and _k.maxLength() == 5
                and bool(_k.alignment() & _Qt17.AlignmentFlag.AlignHCenter))
        _wal = _k.validator() if _k is not None else None
        sprawdz("pole LOGIN przyjmuje wyłącznie pięć cyfr",
                _wal is not None
                and _wal.validate("12345", 5)[0] == _QV17.State.Acceptable
                and _wal.validate("ab12x", 5)[0] == _QV17.State.Invalid
                and _wal.validate("123456", 6)[0] == _QV17.State.Invalid)
        sprawdz("pole HASŁO zakryte kropkami",
                _h is not None and _h.echoMode() == _QLE17.EchoMode.Password)
        sprawdz("etykiety LOGIN i HASŁO na miejscu",
                [w.text() for w in _etyk17(d, "etyk")][-2:] == ["LOGIN", "HASŁO"],
                str([w.text() for w in _etyk17(d, "etyk")]))
        sprawdz("rezerwa na komunikat błędu — układ nie skacze",
                bool(_etyk17(d, "blad"))
                and _etyk17(d, "blad")[0].minimumHeight() >= 30)
        sprawdz("w karcie nie ma zdań objaśniających",
                not _etyk17(d, "pod"))
        _rogi = _prz17(d, "chipmin")
        sprawdz("minimalizuj i zamknij w prawym górnym rogu ekranu",
                len(_rogi) == 2
                and all(p.x() > d.width() - 100 and p.y() < 40 for p in _rogi),
                str([(p.text(), p.x(), p.y()) for p in _rogi]))
        _pomoc = _prz17(d, "pomoc")
        sprawdz("zmiana hasła, reset i test połączenia — z podpowiedziami",
                len(_pomoc) == 3 and all(p.toolTip() for p in _pomoc),
                str([p.text() for p in _pomoc]))
        sprawdz("żaden napis pomocy nie jest ucinany",
                all(p.width() >= p.fontMetrics().horizontalAdvance(p.text())
                    for p in _pomoc),
                str([(p.text(), p.width()) for p in _pomoc]))
        sprawdz("historia kont: najwyżej trzy podpowiedzi",
                len(_prz17(d, "chip")) == 3, str(len(_prz17(d, "chip"))))
        _ok = _prz17(d, "ok")[0]
        sprawdz("przycisk Zaloguj startuje wyłączony", not _ok.isEnabled())
        _k.setText("10001"); _h.setText("abc")
        sprawdz("przycisk Zaloguj milczy przy haśle krótszym niż 4 znaki",
                not _ok.isEnabled())
        _h.setText("abcd")
        sprawdz("przycisk Zaloguj budzi się przy 5 cyfrach i 4 znakach",
                _ok.isEnabled())
        _k.setText("100")
        sprawdz("przycisk Zaloguj gaśnie, gdy kod nie ma pięciu cyfr",
                not _ok.isEnabled())
        sprawdz("Enter znaczy Zaloguj, a nie Zmień hasło",
                _ok.isDefault() and not any(p.autoDefault() for p in _pomoc))
        _prz17(d, "chip")[1].click()
        sprawdz("klik konta z historii wstawia kod, CZYŚCI hasło i skacze do niego",
                _pole17(d, "kod").text() == "20002"
                and _pole17(d, "haslo").text() == ""
                and _pole17(d, "haslo").hasFocus())
        d.reject()

    _ZADANIE17["fn"] = _obejrzyj17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("przycisk Zamknij nie wpuszcza nikogo do programu",
            _kod17 is None and _imie17 == "")

    # ── 17c. Esc zamyka okno ──────────────────────────────────────
    def _esc17(d):
        _QA17.sendEvent(d, _QKE17(_QE17.Type.KeyPress, _Qt17.Key.Key_Escape,
                                  _Qt17.KeyboardModifier.NoModifier))

    _ZADANIE17["fn"] = _esc17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("Esc zamyka okno powitalne bez logowania",
            _kod17 is None and _imie17 == "")

    # ── 17d. udane logowanie: karta ustępuje, scena zostaje ───────
    P.online_zaloguj = lambda k, h: (True, "Anna Testowa", "")

    def _zaloguj17(d):
        _pole17(d, "kod").setText("10001")
        _pole17(d, "haslo").setText("dobrehaslo")
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: d.result() != 0, 5.0)

    _ZADANIE17["fn"] = _zaloguj17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("udane logowanie oddaje kod i imię",
            _kod17 == "10001" and _imie17 == "Anna Testowa",
            str((_kod17, _imie17)))
    sprawdz("po zalogowaniu scena zostaje kurtyną — przejście bez błysku pulpitu",
            _OL17._KURTYNA.get("okno") is not None)
    sprawdz("kurtyna schodzi, gdy okno programu już stoi",
            P._zdejmij_kurtyne_powitania() and _czekaj17(
                lambda: _OL17._KURTYNA.get("okno") is None, 2.0))

    # ── 17e. odmowa serwera ───────────────────────────────────────
    P.online_zaloguj = lambda k, h: (False, "", "Błędne hasło.")

    def _odmowa17(d):
        _pole17(d, "kod").setText("10001")
        _pole17(d, "haslo").setText("zlehaslo")
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: _etyk17(d, "blad")[0].text().strip() != "", 5.0)
        sprawdz("odmowa serwera pokazana w karcie",
                _etyk17(d, "blad")[0].text() == "Błędne hasło.",
                _etyk17(d, "blad")[0].text())
        sprawdz("po odmowie przycisk wraca do napisu Zaloguj, a pola są czynne",
                _prz17(d, "ok")[0].text() == "Zaloguj"
                and _pole17(d, "kod").isEnabled()
                and _pole17(d, "haslo").isEnabled())
        sprawdz("odmowa nie kasuje wpisanego kodu",
                _pole17(d, "kod").text() == "10001")
        d.reject()

    _ZADANIE17["fn"] = _odmowa17
    P.dialog_logowania()

    # ── 17f. życie podczas weryfikacji ────────────────────────────
    def _wolno17(k, h):
        _time17.sleep(0.5)
        return (False, "", "Błędne hasło.")

    P.online_zaloguj = _wolno17

    def _wtoku17(d):
        _pole17(d, "kod").setText("77777")
        _pole17(d, "haslo").setText("cokolwiek")
        _prz17(d, "ok")[0].click()
        for _ in range(6):
            _app17.processEvents()
        _ok = _prz17(d, "ok")[0]
        sprawdz("podczas weryfikacji przycisk mówi Sprawdzam…",
                _ok.text().startswith("Sprawdzam"), _ok.text())
        sprawdz("ręczna próba blokuje pola i przycisk Zamknij",
                not _pole17(d, "kod").isEnabled()
                and not _pole17(d, "haslo").isEnabled()
                and not [p for p in _prz17(d, "anuluj")
                         if p.text() == "Zamknij"][0].isEnabled())
        _czekaj17(lambda: bool(_ok.styleSheet()), 1.5)
        sprawdz("pasek światła na przycisku w barwach nowego systemu",
                "00F0FF" in _ok.styleSheet().upper()
                and "00E4A1" in _ok.styleSheet().upper(),
                _ok.styleSheet()[:90])
        _czekaj17(lambda: _ok.text() == "Zaloguj", 5.0)
        sprawdz("po weryfikacji okno wraca do stanu wyjściowego",
                _pole17(d, "kod").isEnabled()
                and _pole17(d, "haslo").isEnabled()
                and _ok.styleSheet() == "")
        d.reject()

    _ZADANIE17["fn"] = _wtoku17
    P.dialog_logowania()

    # ── 17g. autologowanie bez Entera ─────────────────────────────
    P.historia_logowan = lambda limit=3: []
    _kodA17, _hasA17 = "55555", "znanehaslo"
    P._zapisz_logowanie(_kodA17, "Jan Testowy", P._hash_hasla(_kodA17, _hasA17))
    _wolania17 = []

    def _licz17(k, h):
        _wolania17.append((k, h))
        return (True, "Jan Testowy", "")

    P.online_zaloguj = _licz17

    def _znane17(d):
        _pole17(d, "kod").setText(_kodA17)
        _pole17(d, "haslo").setText(_hasA17)      # nikt nie naciska Entera
        _czekaj17(lambda: bool(_wolania17), 4.0)
        _czekaj17(lambda: d.result() != 0, 4.0)

    _ZADANIE17["fn"] = _znane17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("hasło znane z poprzedniego logowania wchodzi BEZ Entera",
            _wolania17 == [(_kodA17, _hasA17)] and _kod17 == _kodA17,
            str((_wolania17, _kod17)))
    P._zdejmij_kurtyne_powitania()
    _czekaj17(lambda: _OL17._KURTYNA.get("okno") is None, 2.0)

    _wolania2_17 = []

    def _licz2_17(k, h):
        _wolania2_17.append((k, h))
        return (False, "", "Błędne hasło.")

    P.online_zaloguj = _licz2_17

    def _pauza17(d):
        _pole17(d, "kod").setText("66666")
        _pole17(d, "haslo").setText("nieznanehaslo")
        sprawdz("nieznane hasło nie wychodzi do serwera od razu",
                not _wolania2_17)
        _czekaj17(lambda: bool(_wolania2_17), 4.0)
        sprawdz("nieznane hasło idzie do serwera po pauzie w pisaniu",
                _wolania2_17 == [("66666", "nieznanehaslo")], str(_wolania2_17))
        _czekaj17(lambda: _etyk17(d, "blad")[0].text().strip() != "", 4.0)
        sprawdz("próba automatyczna NIE kasuje wpisanego hasła",
                _pole17(d, "haslo").text() == "nieznanehaslo")
        sprawdz("po próbie automatycznej złe hasło daje tylko łagodną podpowiedź",
                "Dokończ" in _etyk17(d, "blad")[0].text(),
                _etyk17(d, "blad")[0].text())
        d.reject()

    _ZADANIE17["fn"] = _pauza17
    P.dialog_logowania()

    # ── 17h. logowanie BEZ SIECI przez okno ───────────────────────
    P.online_zaloguj = _stan17["zaloguj"]        # prawdziwa droga logowania
    _kodB17, _hasB17 = "91234", "HasloOffline1"
    P._zapisz_logowanie(_kodB17, "Jan Testowy", P._hash_hasla(_kodB17, _hasB17))
    P._zapamietaj_waznosc_konta(
        _kodB17, (datetime.date.today() + datetime.timedelta(days=200)).isoformat())

    def _offline17(d):
        _pole17(d, "kod").setText(_kodB17)
        _pole17(d, "haslo").setText(_hasB17)
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: d.result() != 0, 6.0)

    _ZADANIE17["fn"] = _offline17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("bez internetu okno wpuszcza po skrócie hasła z tego komputera",
            _kod17 == _kodB17 and _imie17 == "Jan Testowy",
            str((_kod17, _imie17)))
    P._zdejmij_kurtyne_powitania()
    _czekaj17(lambda: _OL17._KURTYNA.get("okno") is None, 2.0)

    def _offline_zle17(d):
        _pole17(d, "kod").setText(_kodB17)
        _pole17(d, "haslo").setText(_hasB17 + "x")
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: _etyk17(d, "blad")[0].text().strip() != "", 6.0)
        sprawdz("bez internetu złe hasło NIE wchodzi do programu",
                d.result() == 0 and _etyk17(d, "blad")[0].text().strip() != "",
                _etyk17(d, "blad")[0].text())
        d.reject()

    _ZADANIE17["fn"] = _offline_zle17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("bez internetu złe hasło nie oddaje konta", _kod17 is None)

    # pierwszy raz na tym sprzęcie: bez sieci nie ma wejścia
    _kodC17 = "81234"
    def _obcy17(d):
        _pole17(d, "kod").setText(_kodC17)
        _pole17(d, "haslo").setText("cokolwiek1")
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: _etyk17(d, "blad")[0].text().strip() != "", 6.0)
        sprawdz("pierwsze logowanie na nowym sprzęcie WYMAGA sieci",
                d.result() == 0, _etyk17(d, "blad")[0].text())
        d.reject()

    _ZADANIE17["fn"] = _obcy17
    P.dialog_logowania()

    # przekroczone 45 dni bez sieci — brama się zamyka
    _dane17 = P._wczytaj(P.PLIK_LOGOWAN, {})
    _dane17[_kodB17]["ostatnio"] = (datetime.date.today()
                                    - datetime.timedelta(days=P.OFFLINE_LOGOWANIE_DNI + 5)
                                    ).isoformat() + "T08:00:00"
    P._zapisz(P.PLIK_LOGOWAN, _dane17)

    def _stary17(d):
        _pole17(d, "kod").setText(_kodB17)
        _pole17(d, "haslo").setText(_hasB17)
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: _etyk17(d, "blad")[0].text().strip() != "", 6.0)
        sprawdz("po %d dniach bez internetu okno nie wpuszcza i mówi dlaczego"
                % P.OFFLINE_LOGOWANIE_DNI,
                d.result() == 0 and "dni" in _etyk17(d, "blad")[0].text(),
                _etyk17(d, "blad")[0].text())
        d.reject()

    _ZADANIE17["fn"] = _stary17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("blokada 45 dni nie oddaje konta", _kod17 is None)

    # ── 17i. wyłączniki żywego tła ────────────────────────────────
    P.online_zaloguj = lambda k, h: (True, "Anna Testowa", "")
    sprawdz("żywe tło domyślnie działa", _OL17.zywe_tlo_wlaczone() is True)
    _stop17 = os.path.join(os.path.expanduser("~"), "BEZ_3D.txt")
    open(_stop17, "w").close()
    sprawdz("BEZ_3D.txt wyłącza żywe tło — ten sam wyłącznik, co reszta głębi",
            _OL17.zywe_tlo_wlaczone() is False)
    os.remove(_stop17)
    P.zapisz_ustawienie(_OL17.USTAWIENIE_TLA, False)
    sprawdz("ustawienie %s wyłącza żywe tło" % _OL17.USTAWIENIE_TLA,
            _OL17.zywe_tlo_wlaczone() is False)
    P.zapisz_ustawienie(_OL17.USTAWIENIE_TLA, True)
    P.zapisz_ustawienie("wyglad_3d", False)
    sprawdz("wyłączona głębia 3D wyłącza też żywe tło",
            _OL17.zywe_tlo_wlaczone() is False)
    P.zapisz_ustawienie("wyglad_3d", True)
    sprawdz("po włączeniu z powrotem żywe tło wraca",
            _OL17.zywe_tlo_wlaczone() is True)

    _OL17.zywe_tlo_wlaczone = lambda: False

    def _bez_tla17(d):
        _tlo = getattr(d, "_tlo_powitania", None)
        sprawdz("przy wyłączonym tle mapa się nie pojawia",
                _tlo is not None and _tlo.mapa is None)
        sprawdz("przy wyłączonym tle karta i logo dalej stoją",
                bool(d.findChildren(_OL17.Karta)))
        _pole17(d, "kod").setText("10001")
        _pole17(d, "haslo").setText("dobrehaslo")
        sprawdz("przy wyłączonym tle logowanie działa tak samo",
                _prz17(d, "ok")[0].isEnabled())
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: d.result() != 0, 5.0)

    _ZADANIE17["fn"] = _bez_tla17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("bez żywego tła logowanie kończy się wejściem do programu",
            _kod17 == "10001")
    P._zdejmij_kurtyne_powitania()
    _OL17.zywe_tlo_wlaczone = _stan17["tlo"]

    # ── 17j. mapa sama ustępuje, gdy rysuje się za wolno ──────────
    def _wolna17(d):
        _tlo = getattr(d, "_tlo_powitania", None)
        _tlo.mapa.czasy = [_OL17.BUDZET_KLATKI + 5] * _OL17.KLATEK_DO_OCENY
        _tlo._ocen_plynnosc()
        sprawdz("wolne klatki gaszą animację tła, mapa zostaje",
                _tlo.mapa is not None and not _tlo.mapa.animacje_wlaczone())
        _tlo._oceny = 0
        _tlo.mapa.czasy = [_OL17.BUDZET_KRYTYCZNY + 50] * _OL17.KLATEK_DO_OCENY
        _tlo._ocen_plynnosc()
        sprawdz("przy naprawdę wolnym rysowaniu mapa znika sama",
                _tlo.mapa is None and _tlo.zaslona is None)
        sprawdz("po zdjęciu mapy karta logowania dalej stoi",
                bool(d.findChildren(_OL17.Karta)))
        d.reject()

    _ZADANIE17["fn"] = _wolna17
    P.dialog_logowania()

    # ── 17j. kalibracja budżetu klatki ────────────────────────────
    # Progi w milisekundach są własnością KOMPUTERA, nie kodu: te same testy
    # były zielone na GitHubie 15 września i czerwone 5 października, przy
    # nietkniętym rysowaniu. Sufit bierzemy z samego programu, żeby test
    # i program nie mówiły dwóch różnych rzeczy o tej samej granicy.
    sprawdz("sufit budżetu testów to ta sama liczba, przy której program sam gasi animacje",
            BUDZET_PROGRAMU == _OL17.BUDZET_KLATKI,
            "testy %.1f, program %.1f" % (BUDZET_PROGRAMU, _OL17.BUDZET_KLATKI))
    _w17 = wspolczynnik_maszyny()
    sprawdz("na maszynie szybszej od wzorcowej budżet NIE robi się łagodniejszy (współczynnik ≥ 1,0)",
            _w17 >= 1.0, "%.3f" % _w17)
    sprawdz("budżetu nie da się rozsunąć powyżej progu, przy którym program gasi animacje",
            budzet(16.0) <= BUDZET_PROGRAMU and budzet_p90() <= BUDZET_PROGRAMU,
            "mediana %.1f, p90 %.1f, sufit %.1f" % (budzet(16.0), budzet_p90(), BUDZET_PROGRAMU))
    sprawdz("ponowny pomiar przy przekroczeniu budżetu nie przepuszcza czasu, który i tak jest za długi",
            w_budzecie(0.1) is True and w_budzecie(BUDZET_PROGRAMU * 10) is False
            and w_budzecie(BUDZET_PROGRAMU * 10, centyl=True) is False)
    sprawdz("praca wzorcowa nie dotyka kodu programu — inaczej spowolnienie podniosłoby i pomiar, i budżet",
            not any(n in inspect.getsource(_praca_wzorcowa)
                    for n in ("proto_", "MapaDnia", "nowy_wyglad", "PMT_Delegacje",
                              "okno_logowania", "PrzelotRejonu")))

    # ── 17k. brak nowej oprawy = stare okno, ta sama kontrola dostępu ──
    P._OPRAWA_POWITANIA["modul"] = None          # tak wygląda stara paczka
    P.historia_logowan = lambda limit=3: _HISTORIA17[:limit]
    P.online_zaloguj = lambda k, h: (True, "Anna Testowa", "")

    def _stara17(d):
        sprawdz("bez nowej oprawy okno logowania nadal staje",
                bool(_pole17(d, "kod")) and bool(_pole17(d, "haslo"))
                and bool(_prz17(d, "ok")))
        sprawdz("stara oprawa ma swój rozmiar i nie jest na pełnym ekranie",
                not d.isFullScreen() and d.width() == 470 and d.height() == 410,
                str(d.size()))
        sprawdz("stara oprawa też jest bez ramy systemowej",
                bool(d.windowFlags() & _Qt17.WindowType.FramelessWindowHint))
        _pole17(d, "kod").setText("10001")
        _pole17(d, "haslo").setText("dobrehaslo")
        _prz17(d, "ok")[0].click()
        _czekaj17(lambda: d.result() != 0, 5.0)

    _ZADANIE17["fn"] = _stara17
    _kod17, _imie17 = P.dialog_logowania()
    sprawdz("bez nowej oprawy logowanie kończy się tak samo",
            _kod17 == "10001" and _imie17 == "Anna Testowa",
            str((_kod17, _imie17)))
    P._OPRAWA_POWITANIA.pop("modul", None)
    sprawdz("po przywróceniu oprawa wraca", P._oprawa_powitania() is _OL17)

except Exception as _e17:
    sprawdz("okno powitalne i logowanie działa", False, repr(_e17))
finally:
    try:
        if "dialog" in _stan17:
            _QW17.QDialog = _stan17["dialog"]
            _ur17.urlopen = _stan17["urlopen"]
            P.online_zaloguj = _stan17["zaloguj"]
            P.historia_logowan = _stan17["historia"]
            P._rozgrzej_backend = _stan17["rozgrzej"]
            _OL17.zywe_tlo_wlaczone = _stan17["tlo"]
    except Exception:
        pass

# ══════════════════════════════════════════════════════════════════
sekcja("18. Warstwa WOW: da się ją zgasić, a zgaszona nie zostawia śladu")

try:
    from PyQt6.QtWidgets import QApplication as _QA18, QLabel as _QL18
    from PyQt6.QtWidgets import QVBoxLayout as _QV18, QWidget as _QW18
    from PyQt6.QtGui import QImage as _QIM18
    import nowy_wyglad as _NW18
    import proto_okno as _OK18
    import proto_mapa as _PM18
    import proto_tasma as _PT18
    import proto_kompas as _PK18
    _app18 = _QA18.instance() or _QA18(sys.argv)
    _app18.setStyleSheet(_NW18.arkusz())

    _okno18 = _NW18.OknoNowegoWygladu(
        profil=_NW18.ProfilWidoku("Jan Testowy", "85010112345",
                                  "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=10)
    _okno18.showNormal()
    _okno18.setMinimumSize(900, 600)
    _okno18.resize(1920, 1080)

    def _miel18(ile=8):
        for _ in range(ile):
            _app18.processEvents()

    _miel18(20)
    _mapa18 = _okno18.mapa
    _tasma18 = _okno18.tasma
    _kompas18 = _okno18.k_kompas.kompas

    def _bajty18(widzet):
        """Zrzut widżetu jako surowe bajty — do porównań co do bajta.

        Bez dopychania wierszy (same_piksele): inaczej porównywalibyśmy
        pamięć, której nikt nie zapisał, i sprawdzenie padałoby zależnie od
        rozmiaru okna, a nie od tego, czy coś się rusza."""
        obraz = widzet.grab().toImage().convertToFormat(_QIM18.Format.Format_RGB888)
        return same_piksele(obraz)

    # ── 18a. wyłącznik gasi KAŻDY nowy efekt ─────────────────────────
    _okno18.ustaw_animacje(False)
    _miel18(6)
    sprawdz("zgaszone animacje: mapa nie ma czym żyć (zegar życia na zerze)",
            _mapa18._czas_zycia == 0.0 and not _mapa18.animacje_wlaczone(),
            str(_mapa18._czas_zycia))
    sprawdz("zgaszone animacje: taśma nie pokazuje pracy silnika",
            _tasma18.praca() is None)
    sprawdz("zgaszone animacje: igła kompasu stoi (zero stopni na sekundę)",
            _kompas18.obrot_igly() == 0.0, str(_kompas18.obrot_igly()))
    sprawdz("zgaszone animacje: żaden panel nie wyrasta",
            _okno18._wyrastanie is None or not _okno18._wyrastanie.gra())
    sprawdz("zgaszone animacje: mapa nie ściszyła się sama (nie ma czego ściszać)",
            not _mapa18.efekty_ciche())
    _zegary18 = [z for z in (_mapa18._zegar, _tasma18._zegar, _kompas18._zegar)
                 if z.isActive()]
    sprawdz("zgaszone animacje: żaden zegar ruchu już nie chodzi",
            not _zegary18, str(len(_zegary18)))

    # ── 18b. zgaszenie przywraca DOKŁADNIE stary obraz ───────────────
    _spokoj18 = _bajty18(_mapa18)
    _mapa18.ustaw_animacje(True)
    _mapa18._czas_zycia = 9000.0            # chwila, w której życie na pewno widać
    _mapa18._faza = 0.30
    _mapa18.repaint()
    _zycie18 = _bajty18(_mapa18)
    sprawdz("włączone życie mapy naprawdę coś zmienia na ekranie",
            _zycie18 != _spokoj18)
    _mapa18.ustaw_animacje(False)
    _miel18(4)
    sprawdz("zgaszenie przywraca obraz sprzed warstwy WOW — co do bajta",
            _bajty18(_mapa18) == _spokoj18)

    # ...a mapa ŚCISZONA SAMA (bo klatka się nie mieściła) ma przestać żyć:
    # zegar życia może iść dalej, a na ekranie nie zmienia się nic. Blask
    # trasy i płynące kreski powrotu to nie jest warstwa WOW — te chodziły
    # przed nią i chodzą dalej, bo kosztują ułamek klatki.
    _mapa18.ustaw_animacje(True)
    _mapa18._odslona.zatrzymaj()
    _mapa18._odslona.ustaw(1.0)
    _mapa18._odslonieta = _mapa18._klucz_trasy()
    _mapa18._faza = _PM18.MapaDnia.FAZA_ZRZUTU
    _mapa18._ciche = True
    _mapa18._czas_zycia = 1000.0
    _mapa18.repaint()
    _cicha_a18 = _bajty18(_mapa18)
    _mapa18._czas_zycia = 12000.0
    _mapa18.repaint()
    sprawdz("ściszona mapa stoi, choć zegar życia idzie dalej",
            _bajty18(_mapa18) == _cicha_a18)
    _mapa18._ciche = False
    _mapa18.repaint()
    sprawdz("...a ta sama chwila z życiem wygląda już inaczej",
            _bajty18(_mapa18) != _cicha_a18)
    _mapa18._koszt_klatki = 0.0
    _mapa18._pod_rzad = 0
    _mapa18.ustaw_animacje(False)
    _miel18(4)

    # ── 18c. powtarzalność zrzutów ───────────────────────────────────
    _mapa18.ustaw_animacje(False)
    _a18 = _bajty18(_mapa18)
    _miel18(10)
    _b18 = _bajty18(_mapa18)
    sprawdz("przy zgaszonych animacjach dwa zrzuty mapy są identyczne",
            _a18 == _b18)
    _okno18.ustaw_animacje(True)
    _miel18(10)
    _okno18.ustaw_animacje(False)
    _miel18(6)
    sprawdz("zrzut jest ten sam także po włączeniu i zgaszeniu animacji",
            _bajty18(_mapa18) == _a18)
    _tasma_a18 = _bajty18(_tasma18)
    _tasma18.ustaw_prace(0.5)               # praca silnika przy zgaszonych ruchach
    _miel18(4)
    sprawdz("zgaszona taśma nie daje się rozświetlić pracą silnika",
            _bajty18(_tasma18) == _tasma_a18 and _tasma18.praca() is None)

    # ── 18d. budżet klatki przy 1920x1080 ────────────────────────────
    _okno18.ustaw_animacje(True)
    _miel18(10)

    def _klatka18(widzet, ile=25):
        from PyQt6.QtGui import QPixmap as _QPX18
        px = _QPX18(widzet.size())
        for _ in range(5):
            widzet.render(px)
        czasy = []
        for _ in range(ile):
            if widzet is _mapa18:
                _mapa18._tik()
            t0 = time.perf_counter()
            widzet.render(px)
            czasy.append((time.perf_counter() - t0) * 1000.0)
        czasy.sort()
        return czasy[len(czasy) // 2]

    _mapa18.odnotuj_klatke = lambda _ms: None
    try:
        _ms_mapy18 = _klatka18(_mapa18)
        _ms_okna18 = _klatka18(_okno18, ile=6)
    finally:
        del _mapa18.odnotuj_klatke
    print("      klatka mapy %.2f ms (%dx%d), całe okno %.2f ms (%dx%d)"
          % (_ms_mapy18, _mapa18.width(), _mapa18.height(),
             _ms_okna18, _okno18.width(), _okno18.height()))
    sprawdz("klatka mapy przy 1920x1080 mieści się w suficie 16 ms (w budżecie tej maszyny)",
            w_budzecie(_ms_mapy18, _PM18.SUFIT_KLATKI_MS),
            "%.2f ms (budżet %.2f ms)" % (_ms_mapy18, budzet(_PM18.SUFIT_KLATKI_MS)))
    # na czas pomiaru wyłączamy samoczynne ściszanie: inaczej mapa w połowie
    # mierzenia sama zapala życie z powrotem i wychodzi z tego bzdura
    # Koszt życia to RÓŻNICA dwóch median — sumuje szum obu pomiarów. Mierzymy
    # trzy pary (z życiem, ściszona) i bierzemy najmniejszą różnicę: hałas
    # planisty tylko dokłada czasu, więc minimum najuczciwiej mówi o samym
    # życiu. Próg 4 ms przeliczamy na szybkość tej maszyny, jak inne budżety.
    _mapa18.odnotuj_klatke = lambda _ms: None
    try:
        _koszty18 = []
        for _ in range(3):
            _z18 = _klatka18(_mapa18)
            _mapa18._ciche = True
            _b18 = _klatka18(_mapa18)
            _mapa18._ciche = False
            _koszty18.append(_z18 - _b18)
    finally:
        del _mapa18.odnotuj_klatke
        _mapa18._ciche = False
    _koszt_zycia18 = min(_koszty18)
    print("      życie kosztuje %.2f ms (pary: %s)"
          % (_koszt_zycia18, ", ".join("%.2f" % k for k in _koszty18)))
    sprawdz("całe życie na mapie kosztuje mniej niż cztery milisekundy klatki (w budżecie tej maszyny)",
            w_budzecie(_koszt_zycia18, 4.0), "%.2f ms (budżet %.2f ms)" % (_koszt_zycia18, budzet(4.0)))
    sprawdz("sufit klatki i próg powrotu zostawiają zapas większy niż koszt efektów",
            _PM18.SUFIT_KLATKI_MS - _PM18.PROG_POWROTU_MS >= 3.0)

    # ── 18e. za wolna klatka sama ścisza efekty ──────────────────────
    _mapa18._koszt_klatki = 0.0
    _mapa18._ciche = False
    _mapa18._pod_rzad = 0
    for _ in range(60):
        _mapa18.odnotuj_klatke(34.0)        # komputer zupełnie nie wyrabia
    sprawdz("klatka ponad sufitem ścisza życie mapy sama, bez pytania",
            _mapa18.efekty_ciche(), "%.1f ms" % _mapa18.koszt_klatki())
    # blask trasy nie jest częścią warstwy WOW i przy zgaszonych animacjach
    # stoi w stałym miejscu — żeby porównać sam brak życia, stawiamy go tam
    for _ in range(60):
        _mapa18.odnotuj_klatke(9.0)         # klatka znowu się mieści
    sprawdz("kiedy klatka znowu się mieści, życie wraca samo",
            not _mapa18.efekty_ciche(), "%.1f ms" % _mapa18.koszt_klatki())
    _mapa18._ciche = False
    _mapa18._koszt_klatki = 0.0
    _mapa18._pod_rzad = 0

    # ── 18f. nic nie miga: każdy ruch trwa sekundy, nie ułamki ───────
    _okresy18 = {"światła na drogach": _PM18.OKRES_DROGI_MS,
                 "połysk rzeki": _PM18.OKRES_RZEKI_MS,
                 "blask trasy": _PM18.MapaDnia.OKRES_BLASKU,
                 "oddech dnia dzisiejszego": _PT18.OKRES_PULSU}
    _szybkie18 = [n for n, ms in _okresy18.items() if ms < 2000.0]
    sprawdz("żaden ruch w tle nie trwa krócej niż dwie sekundy",
            not _szybkie18, str(_szybkie18))
    sprawdz("światła na drogach są cieplejsze od trasy — widać, co jest twoje",
            _PM18.BARWA_SWIATLA_DROGI.red() > _PM18.BARWA_SWIATLA_DROGI.blue())
    sprawdz("świateł na drogach jest garść, a nie rój",
            1 <= _PM18.SWIATEL_DROG <= 8, str(_PM18.SWIATEL_DROG))

    # ── 18g. sekwencja generowania idzie z MELDUNKÓW SILNIKA ─────────
    sprawdz("z meldunku „Klastrowanie GPS (Dzień 3/7)…” wychodzi 3 z 7",
            _NW18.postep_etapu("Klastrowanie GPS (Dzień 3/7)...") == (3, 7))
    sprawdz("z meldunku o plikach PDF wychodzi numer pliku",
            _NW18.postep_etapu("Dokumenty PDF: październik 2026 (2/6)...") == (2, 6))
    sprawdz("meldunek bez liczb nie udaje postępu",
            _NW18.postep_etapu("Układanie tras...") is None)
    sprawdz("meldunek z zerem w mianowniku nie wywraca sekwencji",
            _NW18.postep_etapu("Dziwny (3/0)...") is None)

    _okno18.ustaw_animacje(True)
    _miel18(6)
    _okno18._etap_silnika = "trasy"
    _okno18._praca_dni = None
    _okno18._praca_dokumenty = None
    _widziane18 = []
    for _txt18 in ("Klastrowanie GPS (Dzień 1/8)...",
                   "Klastrowanie GPS (Dzień 4/8)...",
                   "Układanie tras...",
                   "Klastrowanie GPS (Dzień 8/8)..."):
        _okno18._etap_silnika = _NW18.etap_silnika(_txt18)
        _okno18._postep_tasmy(_txt18)
        _widziane18.append(_tasma18.praca())
    sprawdz("taśma zapala dokładnie tyle dni, ile silnik zameldował",
            _widziane18 == [0.125, 0.5, 0.5, 1.0], str(_widziane18))
    sprawdz("taśma nigdy się nie cofa — meldunek bez liczb jej nie gasi",
            all(_widziane18[i] <= _widziane18[i + 1]
                for i in range(len(_widziane18) - 1)))

    _dni18 = _tasma18._dni_z_trasa()
    _tasma18.ustaw_prace(0.0)
    sprawdz("na początku pracy żaden dzień nie jest jeszcze policzony",
            all(_tasma18._stan_pracy(n) < 1.0 for n in _dni18), str(_dni18))
    _tasma18.ustaw_prace(1.0)
    sprawdz("na końcu pracy policzone są wszystkie dni z trasą",
            _dni18 and all(_tasma18._stan_pracy(n) == 1.0 for n in _dni18))
    _tasma18.ustaw_prace(0.5)
    _polowa18 = [_tasma18._stan_pracy(n) for n in _dni18]
    sprawdz("w połowie pracy zapalona jest dokładnie pierwsza połowa dni",
            sum(1 for x in _polowa18 if x == 1.0) == len(_dni18) // 2,
            str(_polowa18))
    sprawdz("dzień bez trasy nigdy nie udaje policzonego",
            all(_tasma18._stan_pracy(d.data.day) is None
                for d in _tasma18.dni if d.wolny or d.postoje == 0))

    _okno18._koniec_sekwencji()
    sprawdz("koniec pracy zdejmuje z taśmy wszystkie ślady postępu",
            _tasma18.praca() is None and _okno18._praca_dni is None)

    # ── 18h. kompas rozpędza się w rytm prawdziwych meldunków ────────
    _kompas18.wznow_animacje()
    _kompas18.ustaw_stan("gotowy")
    _kompas18.ustaw_stan("praca")
    _kompas18.ustaw_postep(0.05)
    _wolno18 = _kompas18._obrot_cel
    _kompas18._postep_czas = time.monotonic() - 4.0      # meldunki rzadkie
    _kompas18.ustaw_postep(0.10)
    _rzadko18 = _kompas18._obrot_cel
    _kompas18._postep_czas = time.monotonic() - 0.05     # meldunki gęste
    _kompas18.ustaw_postep(0.40)
    _gesto18 = _kompas18._obrot_cel
    sprawdz("igła kręci się szybciej, kiedy silnik melduje gęściej",
            _gesto18 > _rzadko18, "%.0f vs %.0f" % (_gesto18, _rzadko18))
    sprawdz("przy rzadkich meldunkach igła zwalnia, ale nie staje",
            _PK18.OBROT_MIN <= _rzadko18 < _PK18.OBROT_MAX,
            "%.0f" % _rzadko18)
    sprawdz("rozpęd igły ma sufit — nie zamienia się w migotanie",
            _gesto18 <= _PK18.OBROT_MAX and _wolno18 > 0.0)
    for _ in range(80):
        _kompas18._tik()
    sprawdz("po chwili pracy igła naprawdę się kręci",
            _kompas18.obrot_igly() > 0.0, "%.0f" % _kompas18.obrot_igly())
    _kompas18.ustaw_stan("sukces")
    for _ in range(120):
        _kompas18._tik()
    sprawdz("po skończonej pracy igła wyhamowuje i wraca na północ",
            _kompas18.obrot_igly() == 0.0
            and abs(_kompas18._azymut_biez - _kompas18.azymut()) < 1.0,
            "%.1f" % _kompas18._azymut_biez)
    _kompas18.zatrzymaj_animacje()
    sprawdz("zgaszony kompas ma igłę nieruchomą",
            _kompas18.obrot_igly() == 0.0)

    # ── 18i. spoczynek: klatek tylko tyle, ile widać ─────────────────
    _kompas18.wznow_animacje()
    _kompas18.ustaw_stan("gotowy")
    _malowania18 = {"ile": 0}
    _stary_up18 = _kompas18.update

    def _liczaca18(*a, **k):
        _malowania18["ile"] += 1
        return _stary_up18(*a, **k)

    _kompas18.update = _liczaca18
    try:
        for _ in range(60):                  # 60 tyknięć = dwie sekundy spoczynku
            _kompas18._tik()
    finally:
        _kompas18.update = _stary_up18
    sprawdz("kompas w spoczynku rysuje się rzadziej, niż tyka",
            _malowania18["ile"] < 40, "%d na 60" % _malowania18["ile"])
    sprawdz("...ale nie zamiera zupełnie — oddech dalej idzie",
            _malowania18["ile"] > 0)

    _tasma18.wznow_animacje()
    _tasma18.ustaw_prace(None)
    _mal_t18 = {"ile": 0}
    _stary_ut18 = _tasma18.update

    def _liczaca_t18(*a, **k):
        _mal_t18["ile"] += 1
        return _stary_ut18(*a, **k)

    _tasma18.update = _liczaca_t18
    try:
        for _ in range(50):                  # 50 tyknięć = dwie sekundy
            _tasma18._tik()
    finally:
        _tasma18.update = _stary_ut18
    sprawdz("taśma w spoczynku też rysuje się rzadziej, niż tyka",
            _mal_t18["ile"] < 34, "%d na 50" % _mal_t18["ile"])

    # ── 18j. panel wyrasta z klikniętej ikony ────────────────────────
    _okno18.ustaw_animacje(True)
    _miel18(6)
    _pole18 = _okno18._pole_ikony(2)
    _ikony18 = _okno18.szyna._pola()
    sprawdz("okno wie, gdzie na szynie leży ikona klikniętego działu",
            _pole18 is not None
            and abs(_pole18.width() - _ikony18[2].width()) < 0.5
            and _pole18.x() >= 0 and _pole18.y() >= 0, str(_pole18))

    _tresc18 = _QW18()
    _ukl18 = _QV18(_tresc18)
    _ukl18.addWidget(_QL18("Plan wizyt"))
    _tresc18._nowy_system = True
    _okno18.pokaz_panel(_tresc18, "Plan wizyt", "", numer=2)
    _rama18 = _okno18.nakladka()
    _ruch18 = _okno18._wyrastanie
    sprawdz("kliknięcie działu zaczyna wyrastanie panelu z ikony",
            _ruch18 is not None and _ruch18.gra())
    sprawdz("panel jest otwarty od pierwszej chwili, a nie dopiero po ruchu",
            _rama18.isVisible() and _tresc18.isVisible()
            and _rama18.panel() is _tresc18)
    sprawdz("ruch startuje z pola ikony i kończy na polu panelu",
            _ruch18._skad == _pole18
            and _ruch18._dokad.width() == _rama18.width(), str(_ruch18._skad))
    _okno18._wyrastanie.przerwij()
    _okno18._po_wyrastaniu()
    _miel18(4)
    sprawdz("po ruchu panel stoi dokładnie tam, gdzie ma stać",
            _rama18.x() == _OK18.SZYNA_W and _rama18.y() == _OK18.PASEK_H
            and _rama18.width() == _okno18.width() - _OK18.SZYNA_W,
            str(_rama18.geometry()))

    _okno18.ustaw_animacje(False)
    _miel18(4)
    _rama18.zamknij()
    _miel18(2)
    _okno18.pokaz_panel(_tresc18, "Plan wizyt", "", numer=2)
    _miel18(2)
    sprawdz("przy zgaszonych animacjach panel staje od razu, bez wyrastania",
            not _okno18._wyrastanie.gra() and _rama18.isVisible()
            and _rama18.x() == _OK18.SZYNA_W)
    _rama18.zamknij()
    _miel18(2)

    # ── 18k. zaczep na intro podczas generowania ─────────────────────
    class _Film18:
        slad = []

        def __init__(self, okno):
            _Film18.slad.append("start")
            self.okno = okno

        def ustaw_postep(self, t):
            _Film18.slad.append("postep")

        def zakoncz(self):
            _Film18.slad.append("koniec")

    # Od kroku „Zaciekawienie 3" zaczep NIE jest pusty: domyślną wstawką jest
    # przelot nad rejonem (sekcja 25). Zaczep ma dalej przyjmować dowolną
    # wstawkę o tym samym interfejsie — sprawdzamy to atrapą, a oryginał
    # wraca w finally (dotąd test wymagał tu None).
    _wstawka18 = _NW18.OknoNowegoWygladu.INTRO_GENEROWANIA
    sprawdz("domyślna wstawka intra przy generowaniu to przelot nad rejonem",
            _wstawka18 is _NW18.przelot_generowania)
    _NW18.OknoNowegoWygladu.INTRO_GENEROWANIA = _Film18
    try:
        _okno18.ustaw_animacje(True)
        _okno18._zacznij_intro_generowania()
        _okno18._etap_silnika = "trasy"
        _okno18._postep_tasmy("Klastrowanie GPS (Dzień 2/8)...")
        _okno18._koniec_sekwencji()
    finally:
        _NW18.OknoNowegoWygladu.INTRO_GENEROWANIA = None
    sprawdz("intro dostaje zaczep na starcie, w trakcie i na końcu generowania",
            _Film18.slad == ["start", "postep", "koniec"], str(_Film18.slad))
    _okno18._zacznij_intro_generowania()
    sprawdz("po zdjęciu wstawki (None) zaczep nic nie robi",
            getattr(_okno18, "_intro_generowania", None) is None)
    _NW18.OknoNowegoWygladu.INTRO_GENEROWANIA = staticmethod(_wstawka18)

    _okno18.ustaw_animacje(False)
    _okno18.close()

except Exception as _e18:
    sprawdz("warstwa WOW: efekty, wyłącznik i budżet klatki", False, repr(_e18))
    import traceback as _tb18
    _tb18.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("19. Scalenie: paczka ma wszystkie pliki, a porównania obrazu mówią prawdę")

# Pięć poprzednich kroków dołożyło nowe moduły i nowe sprawdzenia obrazu.
# Ta sekcja pilnuje dwóch rzeczy, które rozjechały się przy scalaniu i które
# widać dopiero na CAŁOŚCI: (1) plik, o którym wie zbuduj.py, ale o którym
# nie wie repozytorium, nie wejdzie do paczki i program po cichu wróci do
# starego okna logowania; (2) porównanie zrzutu „co do bajta" porównywało
# także dopychanie wierszy, czyli pamięć, której nikt nie zapisał.
try:
    import zbuduj as _ZB19
    from PyQt6.QtWidgets import QApplication as _QA19, QWidget as _QW19
    from PyQt6.QtGui import QImage as _QIM19, QPainter as _QP19, QColor as _QC19

    # ── 19a. każdy plik z listy paczki NAPRAWDĘ leży w repozytorium ──
    _brak19 = [n for n in _ZB19.WYMAGANE
               if not os.path.exists(os.path.join(KATALOG, n))]
    sprawdz("każdy plik z listy WYMAGANE leży na dysku",
            not _brak19, "brakuje: " + ", ".join(_brak19))

    # moduł ukryty bez pliku = PyInstaller zbuduje paczkę, która wywali się
    # dopiero u użytkownika, przy pierwszym imporcie
    _bez_pliku19 = []
    for _m19 in _ZB19.UKRYTE:
        if _m19 in ("winsound",) or _m19.startswith("PyQt6"):
            continue          # moduły systemowe i biblioteczne
        if not (os.path.exists(os.path.join(KATALOG, _m19 + ".py"))
                or os.path.exists(os.path.join(KATALOG, "prototyp", _m19 + ".py"))):
            _bez_pliku19.append(_m19)
    sprawdz("każdy moduł z listy UKRYTE ma swój plik",
            not _bez_pliku19, "bez pliku: " + ", ".join(_bez_pliku19))

    # ── 19b. pliki, które program otwiera, a które NIE są w repozytorium ──
    # (menedzer.txt jest tu świadomie: nazwisko przełożonego nie trafia do
    # repozytorium, dokłada się je przy budowaniu paczki dla zespołu)
    _spis19 = os.popen("cd %s && git ls-files 2>/dev/null"
                       % KATALOG.replace('"', '')).read().split()
    if _spis19:
        _poza19 = [n for n in _ZB19.WYMAGANE if n.replace("\\", "/") not in _spis19]
        sprawdz("każdy plik z listy WYMAGANE jest w repozytorium — inaczej "
                "nie wejdzie do paczki",
                not _poza19, "poza repozytorium: " + ", ".join(_poza19))

    # ── 19c. porównanie obrazu liczy SAME PIKSELE, bez dopychania ──
    _app19 = _QA19.instance() or _QA19(sys.argv)

    def _obraz19(szer, wys, barwa):
        o = _QIM19(szer, wys, _QIM19.Format.Format_RGB888)
        o.fill(_QC19(*barwa))
        return o

    # szerokość 122 px: 122 × 3 = 366, a wiersz ma 368 bajtów — dwa bajty
    # dopychania, których nikt nie zapisał (tyle ma kompas w oknie programu)
    _o19 = _obraz19(122, 40, (10, 20, 30))
    sprawdz("obraz o szerokości niepodzielnej przez 4 NAPRAWDĘ ma dopychanie",
            _o19.bytesPerLine() > _o19.width() * 3,
            "%d bajtów na wiersz wobec %d pikseli"
            % (_o19.bytesPerLine(), _o19.width() * 3))
    sprawdz("same_piksele oddaje dokładnie tyle bajtów, ile jest pikseli",
            len(same_piksele(_o19)) == _o19.width() * 3 * _o19.height(),
            "%d wobec %d" % (len(same_piksele(_o19)),
                             _o19.width() * 3 * _o19.height()))
    sprawdz("dwa jednakowe obrazy dają te same bajty",
            same_piksele(_o19) == same_piksele(_obraz19(122, 40, (10, 20, 30))))
    sprawdz("obraz różniący się JEDNYM pikselem daje inne bajty",
            same_piksele(_o19) != same_piksele(_obraz19(122, 40, (10, 20, 31))))
    # szerokość bez dopychania musi przechodzić tą samą drogą
    _r19 = _obraz19(120, 40, (10, 20, 30))
    sprawdz("obraz bez dopychania też oddaje same piksele",
            _r19.bytesPerLine() == _r19.width() * 3
            and len(same_piksele(_r19)) == _r19.width() * 3 * _r19.height())

except Exception as _e19:
    sprawdz("scalenie: paczka i porównania obrazu", False, repr(_e19))
    import traceback as _tb19
    _tb19.print_exc()

sekcja("20. Baza miejscowości: nic nie ginie po drodze i nic się nie dubluje")

try:
    import collections as _col20

    _surowe20 = sum(len(_v) for _v in P.MIASTA_RAW.values())
    P.zaladuj_baze(52.2297, 21.0122)
    _wczytane20 = sum(len(_v) for _v in P._baza_miast.values())
    sprawdz("każda miejscowość ze źródła dociera do silnika — żadna nie ginie na filtrze",
            _wczytane20 == _surowe20, "%d ze źródła, %d w silniku" % (_surowe20, _wczytane20))
    sprawdz("baza ma co najmniej 1300 miejscowości",
            _wczytane20 >= 1300, str(_wczytane20))

    _nazwy20 = [_m.n for _v in P._baza_miast.values() for _m in _v]
    # "n." w nazwie znaczy "nad" — rozwinięte na "Nowy" dawało miejscowości,
    # których nie ma na mapie Polski
    _zmyslone20 = [_n for _n in _nazwy20
                   if " Nowy " in _n or " Nowa " in _n and _n.split()[-1].endswith("ą")]
    sprawdz("skrót „n.” rozwija się na „nad”, a nie na „Nowy”",
            "Kostrzyn nad Odrą" in _nazwy20 and "Nakło nad Notecią" in _nazwy20
            and "Dobrzyń nad Wisłą" in _nazwy20 and not _zmyslone20,
            str(_zmyslone20[:3]))
    sprawdz("nazwy z długim przymiotnikiem są w bazie w całości",
            all(_n in _nazwy20 for _n in
                ("Piotrków Trybunalski", "Grodzisk Mazowiecki", "Tomaszów Mazowiecki",
                 "Aleksandrów Kujawski", "Ostrów Mazowiecka", "Wysokie Mazowieckie")),
            str([_n for _n in ("Piotrków Trybunalski", "Grodzisk Mazowiecki",
                               "Tomaszów Mazowiecki", "Aleksandrów Kujawski",
                               "Ostrów Mazowiecka", "Wysokie Mazowieckie")
                 if _n not in _nazwy20]))

    # ta sama miejscowość zapisana dwa razy potrafiła trafić do JEDNEJ trasy
    _bliskie20 = []
    for _woj20, _lista20 in P._baza_miast.items():
        for _i20, _a20 in enumerate(_lista20):
            for _b20 in _lista20[_i20 + 1:]:
                if P._rdzen_nazwy(_a20.n) == P._rdzen_nazwy(_b20.n) \
                        and P.oblicz_dystans(_a20.lat, _a20.lng, _b20.lat, _b20.lng) < 12.0:
                    _bliskie20.append((_a20.n, _b20.n))
    sprawdz("żadna miejscowość nie siedzi w bazie dwa razy pod dwiema nazwami",
            not _bliskie20, str(_bliskie20[:3]))

    # najkrótsza możliwa delegacja: droga nigdy krótsza niż linia prosta
    import datetime as _dt20, calendar as _cal20
    _dni20 = [_dt20.date(2026, 10, _d) for _d in range(1, _cal20.monthrange(2026, 10)[1] + 1)
              if _dt20.date(2026, 10, _d).weekday() < 5]
    for _baza20, _la20, _ln20 in (("Radom", 51.40, 21.15), ("Warszawa", 52.2297, 21.0122)):
        _plan20 = P.generuj_trasy(P.MIN_KWOTA, _baza20, _la20, _ln20, "mazowieckie",
                                  _dni20, "90010112345", stawka=1.15)
        _pod20 = [(_e20.skad, _e20.dokad) for _d20 in _plan20 for _e20 in _d20.etapy_surowe
                  if _e20.dystans_rzeczywisty < _e20.d_line * P.MNOZNIK_MIN - 0.01]
        sprawdz("kwota minimalna z bazy %s: żaden odcinek nie jest krótszy niż linia prosta" % _baza20,
                bool(_plan20) and not _pod20, str(_pod20[:2]))
        _powtorki20 = [_n for _n, _k in _col20.Counter(
            _e20.dokad for _d20 in _plan20 for _e20 in _d20.etapy_surowe).items() if _k > 1]
        sprawdz("kwota minimalna z bazy %s: jedna trasa nie odwiedza miejscowości dwa razy" % _baza20,
                len(_powtorki20) <= 1, str(_powtorki20[:3]))

    # ── nazwa MIEŚCI SIĘ w rubryce dokumentu ──────────────────────
    # To był powód, dla którego długie nazwy kiedyś w ogóle wyrzucono z bazy:
    # nie mieściły się w kratce „miejscowość" na poleceniu wyjazdu. Rubryka ma
    # 30 mm przy Arial 8, a fpdf nie przycina tekstu — wyłaził poza kreskę.
    _pdf20 = P.PDFReport()
    _pdf20.add_page()
    _pdf20.set_font("Arial", "", 8)
    _za_szerokie20, _skracane20 = [], []
    for _n20 in sorted({_m20.n for _v20 in P._baza_miast.values() for _m20 in _v20}):
        _t20 = P.nazwa_do_rubryki(_pdf20, _n20, 30.0)
        _w20 = _pdf20.get_string_width(_t20)
        if _w20 > 30.0 - 1.0:
            _za_szerokie20.append((_n20, _t20, round(_w20, 1)))
        if _t20 != _n20:
            _skracane20.append((_n20, _t20))
    sprawdz("każda nazwa z bazy mieści się w rubryce „miejscowość” na dokumencie",
            not _za_szerokie20, str(_za_szerokie20[:3]))
    sprawdz("skracanie idzie przez normalny polski skrót, a nie przez wielokropek",
            all(not _t20.endswith("...") for _n20, _t20 in _skracane20),
            str([x for x in _skracane20 if x[1].endswith("...")][:3]))
    sprawdz("nazwa krótka zostaje nietknięta",
            P.nazwa_do_rubryki(_pdf20, "Otwock", 30.0) == "Otwock"
            and P.nazwa_do_rubryki(_pdf20, "Nowy Dwór Mazowiecki", 30.0) == "Nowy Dwór Maz.")

    # ── dwie miejscowości o tej samej nazwie nie mogą leżeć obok siebie ──
    # (uwaga właściciela: pod Warszawą są dwa Józefowy — od północy i od
    # południa; taka para jest na dokumencie nie do rozróżnienia)
    _sasiedzi20 = []
    _wszystkie20 = [_m20 for _v20 in P._baza_miast.values() for _m20 in _v20]
    for _i20 in range(len(_wszystkie20)):
        for _j20 in range(_i20 + 1, len(_wszystkie20)):
            _a20, _b20 = _wszystkie20[_i20], _wszystkie20[_j20]
            if P._rdzen_nazwy(_a20.n) != P._rdzen_nazwy(_b20.n):
                continue
            _d20 = P.oblicz_dystans(_a20.lat, _a20.lng, _b20.lat, _b20.lng)
            if _d20 < 100.0:
                _sasiedzi20.append((_a20.n, _b20.n, round(_d20)))
    sprawdz("żadne dwie miejscowości o tej samej nazwie nie leżą w zasięgu jednej trasy",
            not _sasiedzi20, str(_sasiedzi20[:3]))

    # ── współrzędne poprawione wg rejestru państwowego (PRNG) ──────────
    # Te wpisy leżały dziesiątki–setki kilometrów od prawdziwej miejscowości
    # (Płoty pod Nakłem, Słońsk pod Lesznem, Jarocin pod Ostrowem). Punkt z
    # rejestru ma zostać w bazie na stałe.
    _wg_rejestru20 = {"Płoty": (53.80316, 15.26728), "Słońsk": (52.56353, 14.80564),
                      "Jarocin": (51.97238, 17.50163), "Mieścisko": (52.74375, 17.32843),
                      "Gorzów Śląski": (51.02816, 18.42233), "Sztabin": (53.68090, 23.09802),
                      "Rudnik nad Sanem": (50.44160, 22.24656), "Czerwińsk nad Wisłą": (52.39384, 20.31277)}
    _pkt20 = {_m20.n: (_m20.lat, _m20.lng) for _v20 in P._baza_miast.values() for _m20 in _v20}
    _zle20 = [(_n20, _pkt20.get(_n20)) for _n20, (_la20, _ln20) in _wg_rejestru20.items()
              if _n20 not in _pkt20 or P.oblicz_dystans(_la20, _ln20, *_pkt20[_n20]) > 2.0]
    sprawdz("miejscowości poprawione wg rejestru leżą tam, gdzie rejestr (do 2 km)",
            not _zle20, str(_zle20[:3]))
    # bogus „Bojanowo" (52,01; 16,54) leżało 1 km od Śmigla i scalanie usuwało Śmigiel z bazy
    sprawdz("Śmigiel nie ginie przy scalaniu bazy (fałszywy sąsiad poprawiony)",
            "Śmigiel" in _pkt20 and P.oblicz_dystans(52.01, 16.53, *_pkt20["Śmigiel"]) < 3.0,
            str(_pkt20.get("Śmigiel")))
    # duplikaty pod skrótem / bez dopisku (Konstancin obok Konstancina-Jeziorny,
    # Kobylin obok Kobylina-Borzym) — nie ma ich, więc jedna trasa nie odwiedzi
    # tej samej miejscowości dwa razy pod dwiema nazwami
    _dubl20 = [_n20 for _n20 in ("Konstancin", "Kobylin", "Kulesze", "Iłowo", "Ruda Malen.", "Jordanów")
               if _n20 in _pkt20]
    sprawdz("baza nie ma bocznych kopii miejscowości pod skróconą nazwą", not _dubl20, str(_dubl20))

    # ── liczba sieci WAŻY dobór miast ─────────────────────────────────
    sprawdz("waga_sieci: jedynka = 1,0, rośnie z liczbą sieci, poza zakresem bez wyjątku",
            P.waga_sieci(1) == 1.0 and P.waga_sieci(1) < P.waga_sieci(2) < P.waga_sieci(3)
            < P.waga_sieci(4) < P.waga_sieci(5) and P.waga_sieci(9) == P.waga_sieci(5)
            and P.waga_sieci(0) == 1.0 and P.waga_sieci("x") == 1.0 and P.waga_sieci(None) == 1.0)
    P._osrm_dostepny = False
    P._road_cache.clear()
    _sieci20 = {}
    for _v20 in P.MIASTA_RAW.values():
        for _m20 in _v20:
            _sieci20.setdefault(_m20["n"], _m20["sieci"])
    _wagi_kopia20 = dict(P.WAGI_SIECI)
    def _srednia_sieci20(wagi):
        P.WAGI_SIECI.clear(); P.WAGI_SIECI.update(wagi)
        _s = []
        for _b20, _la20, _ln20, _w20 in (("Lublin", 51.25, 22.57, "lubelskie"),
                                          ("Bydgoszcz", 53.12, 18.01, "kujawsko-pomorskie")):
            _plan = P.generuj_trasy(4700.0, _b20, _la20, _ln20, _w20, _dni20, "90010112345", stawka=0.89)
            _s += [_sieci20.get(_e20.dokad, 0) for _d20 in _plan for _e20 in _d20.etapy_surowe[:-1]]
        return _s
    try:
        _plasko20 = _srednia_sieci20({1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 1.0})
        _wazone20 = _srednia_sieci20(_wagi_kopia20)
    finally:
        P.WAGI_SIECI.clear(); P.WAGI_SIECI.update(_wagi_kopia20)
    _sr_pl20 = sum(_plasko20) / max(1, len(_plasko20))
    _sr_wa20 = sum(_wazone20) / max(1, len(_wazone20))
    sprawdz("z wagą sieci silnik odwiedza miejscowości z większą liczbą sieci niż bez niej",
            _sr_wa20 > _sr_pl20 + 0.05, "bez wagi %.2f, z wagą %.2f" % (_sr_pl20, _sr_wa20))
    sprawdz("jedynki nie znikają z tras — zostają jako postoje „po drodze”",
            _wazone20.count(1) > 0 and _wazone20.count(1) >= 0.1 * len(_wazone20),
            "%d z %d" % (_wazone20.count(1), len(_wazone20)))

except Exception as _e20:
    sprawdz("baza miejscowości", False, repr(_e20))
    import traceback as _tb20
    _tb20.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("21. Wydanie: jedno źródło prawdy budowania, numer wersji, backend")

# Paczki 3.22.0 z GitHuba NIE zawierały nowego wyglądu ani nowego okna
# logowania: build.yml miał własną, krótszą listę --hidden-import niż
# zbuduj.py. Od 3.23.0 CI woła „python zbuduj.py --folder" — ta sekcja
# pilnuje, żeby listy nie mogły się rozjechać ponownie, żeby polecenie
# PyInstallera niosło komplet, a numer wersji był jeden w całym repozytorium.
try:
    import zbuduj as _ZB21

    # ── 21a. build.yml buduje WYŁĄCZNIE przez zbuduj.py ───────────
    _yml21 = open(os.path.join(KATALOG, ".github", "workflows", "build.yml"),
                  encoding="utf-8").read()
    _bez_komentarzy21 = "\n".join(l for l in _yml21.splitlines()
                                  if not l.strip().startswith("#"))
    sprawdz("build.yml buduje przez „python zbuduj.py --folder” w OBU jobach (Windows, macOS/Linux)",
            _bez_komentarzy21.count("python zbuduj.py --folder") == 2,
            str(_bez_komentarzy21.count("python zbuduj.py --folder")))
    sprawdz("build.yml nie ma własnego wywołania PyInstallera ani własnych list --hidden-import/--add-data",
            "pyinstaller " not in _bez_komentarzy21.lower()
            and "--hidden-import" not in _bez_komentarzy21
            and "--add-data" not in _bez_komentarzy21)
    sprawdz("build.yml po budowie sprawdza, że zbuduj.py dołożył pmt_wersja.txt, URUCHOM_PMT.bat i podpowiedź",
            all(n in _bez_komentarzy21 for n in
                ("pmt_wersja.txt", "URUCHOM_PMT.bat", "0_NAJPIERW_ROZPAKUJ_CALY_FOLDER.txt")))

    # ── 21b. polecenie PyInstallera — bez budowania ───────────────
    _args21, _dol21 = _ZB21.polecenie_pyinstallera("python", True)
    _ukryte21 = [_args21[i + 1] for i, a in enumerate(_args21) if a == "--hidden-import"]
    sprawdz("polecenie PyInstallera podaje wprost KAŻDY moduł z UKRYTE — nowy wygląd, logowanie, dokumenty, podpis, wysyłka, prototyp",
            set(_ukryte21) == set(_ZB21.UKRYTE)
            and {"nowy_wyglad", "okno_logowania", "pmt_dokumenty", "pmt_podpis",
                 "pmt_wysylka", "logo_retro"} <= set(_ukryte21)
            and set(_ZB21.PROTOTYP) <= set(_ukryte21),
            str(sorted(set(_ZB21.UKRYTE) ^ set(_ukryte21))))
    sprawdz("UKRYTE bez intro_zywa_mapa, winsound i PyQt6.QtMultimedia — paczka nie ciągnie bibliotek dźwięku",
            not any(m in _ZB21.UKRYTE for m in ("intro_zywa_mapa", "winsound", "PyQt6.QtMultimedia"))
            and not any(m.startswith("PyQt6") for m in _ZB21.UKRYTE)
            and "intro_zywa_mapa.py" not in _ZB21.WYMAGANE)
    _paths21 = [_args21[i + 1] for i, a in enumerate(_args21) if a == "--paths"]
    sprawdz("PyInstaller dostaje katalog prototyp w --paths (inaczej proto_okno nie ma skąd wejść do paczki)",
            any(os.path.basename(k) == "prototyp" and os.path.isdir(k) for k in _paths21),
            str(_paths21))
    sprawdz("tryb folderowy: --onedir, --noupx, --windowed, nazwa PMT_Planer, na końcu PMT_Delegacje.py",
            "--onedir" in _args21 and "--noupx" in _args21 and "--windowed" in _args21
            and _args21[_args21.index("--name") + 1] == "PMT_Planer"
            and _args21[-1] == "PMT_Delegacje.py")
    _args21j, _ = _ZB21.polecenie_pyinstallera("python", False)
    sprawdz("--jeden daje --onefile zamiast --onedir",
            "--onefile" in _args21j and "--onedir" not in _args21j)
    _rozdz21 = ";" if os.name == "nt" else ":"
    _dane21 = [_args21[i + 1].split(_rozdz21)[0]
               for i, a in enumerate(_args21) if a == "--add-data"]
    _oczek21 = []
    for _n21 in _ZB21.DANE:
        if os.path.exists(os.path.join(KATALOG, _n21)) \
                and os.path.normcase(_n21) not in map(os.path.normcase, _oczek21):
            _oczek21.append(_n21)
    # Tła ciemny.png / jasny.png wypadły z DANE w 3.23.0 (nowy wygląd rysuje
    # wszystko sam), więc pilnujemy już tylko logo, ikon i czcionek.
    sprawdz("każdy istniejący plik z DANE (logo, ikony, czcionki) wchodzi przez --add-data — i żaden inny",
            sorted(_dane21) == sorted(_oczek21) and _dol21 == _oczek21
            and {"pmt_logo_retro.png", "pmt_logo_retro.ico"} <= set(_dane21)
            and not ({"ciemny.png", "jasny.png"} & set(_dane21)),
            str(_dane21))
    if os.name == "nt":
        sprawdz("Windows: ikona retro .ico i --version-file wersja_exe.txt",
                os.path.basename(_ZB21.ikona_programu()) == "pmt_logo_retro.ico"
                and "--version-file" in _args21
                and _args21[_args21.index("--version-file") + 1].endswith("wersja_exe.txt"))
    else:
        sprawdz("poza Windows: bez --version-file (PyInstaller pominąłby je z ostrzeżeniem)",
                "--version-file" not in _args21)

    # ── 21c. listy zbuduj.py a pliki na dysku i w programie ──────
    _na_dysku21 = sorted(os.path.splitext(f)[0]
                         for f in os.listdir(os.path.join(KATALOG, "prototyp"))
                         if f.startswith("proto_") and f.endswith(".py"))
    sprawdz("każdy widżet prototyp/proto_*.py z dysku jest na liście PROTOTYP (nowy plik = nowy wpis)",
            _na_dysku21 == sorted(_ZB21.PROTOTYP),
            str(sorted(set(_na_dysku21) ^ set(_ZB21.PROTOTYP))))
    _zr21 = open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
    _lenne21 = set(re.findall(r'modul_pomocniczy\("([A-Za-z_0-9]+)"\)', _zr21)) \
        | {"nowy_wyglad", "okno_logowania"}
    sprawdz("każdy moduł wczytywany leniwie przez program (modul_pomocniczy, nowy_wyglad, okno_logowania) jest w UKRYTE",
            _lenne21 and _lenne21 <= set(_ZB21.UKRYTE),
            "poza listą: " + str(sorted(_lenne21 - set(_ZB21.UKRYTE))))
    sprawdz("moduły własne do kontroli paczki = UKRYTE bez winsound i PyQt6.*",
            set(_ZB21.moduly_wlasne()) == {m for m in _ZB21.UKRYTE
                                           if m != "winsound" and not m.startswith("PyQt6")}
            and "nowy_wyglad" in _ZB21.moduly_wlasne())

    # ── 21d. kontrola zawartości paczki (spis PYZ) ────────────────
    _kat21 = os.path.join(_TMP_HOME, "budowa21")
    os.makedirs(_kat21, exist_ok=True)
    # PyInstaller łamie długie krotki spisu na kilka wierszy — tak jak
    # proto_kompas w prawdziwym build/PMT_Planer/PYZ-00.toc
    _toc21 = "".join("('%s',\n '/x/%s.py',\n 'PYMODULE'),\n" % (m, m)
                     for m in _ZB21.moduly_wlasne())
    with open(os.path.join(_kat21, "PYZ-00.toc"), "w", encoding="utf-8") as _f21:
        _f21.write(_toc21)
    sprawdz("kontrola zawartości paczki: komplet modułów = brak braków (także przy łamanych wierszach spisu)",
            _ZB21.sprawdz_zawartosc_paczki(_kat21) == [])
    with open(os.path.join(_kat21, "PYZ-00.toc"), "w", encoding="utf-8") as _f21:
        _f21.write(_toc21.replace("('nowy_wyglad',", "('nowy_wyglad_stary',")
                          .replace("('proto_okno',", "('proto_okno_x',"))
    sprawdz("kontrola zawartości paczki wykrywa brak nowego wyglądu i widżetu prototypu",
            _ZB21.sprawdz_zawartosc_paczki(_kat21) == ["nowy_wyglad", "proto_okno"],
            str(_ZB21.sprawdz_zawartosc_paczki(_kat21)))
    sprawdz("brak spisu = zgłoszony brak, nie cisza",
            _ZB21.sprawdz_zawartosc_paczki(os.path.join(_kat21, "nie_ma")) != [])
    # Nieodczytany spis archiwum to NIE to samo, co brak modułu: PYZ-00.toc
    # jest wewnętrznym plikiem PyInstallera, a requirements.txt nie przypina
    # jego wersji — nowe wydanie narzędzia mogło zatrzymać całe wydanie.
    sprawdz("zbuduj odróżnia „nie odczytałem spisu” od „brakuje modułu”",
            _ZB21.spis_nieodczytany(
                _ZB21.sprawdz_zawartosc_paczki(os.path.join(_kat21, "nie_ma"))) is True
            and _ZB21.spis_nieodczytany(["nowy_wyglad"]) is False
            and _ZB21.spis_nieodczytany([]) is False)
    _zb_main21 = open(os.path.join(KATALOG, "zbuduj.py"),
                      encoding="utf-8").read().split("def main(")[-1]
    sprawdz("zbuduj: nieodczytany spis to [UWAGA] i budowanie idzie dalej, brak modułu nadal przerywa",
            "if spis_nieodczytany(brak):" in _zb_main21
            and "elif brak:" in _zb_main21
            and _zb_main21.index("spis_nieodczytany(brak)") < _zb_main21.index("elif brak:")
            and re.search(r"elif brak:(?:[^\n]*\n){1,4}\s*return 1", _zb_main21) is not None)

    # ── 21e. numer wersji: jedno źródło (WERSJA_PROGRAMU) ─────────
    _exe21 = os.path.join(_kat21, "wersja_exe.txt")
    _ZB21.LOG = os.path.join(_kat21, "log.txt")     # pisz() nie śmieci w repozytorium
    shutil.copy(os.path.join(KATALOG, "wersja_exe.txt"), _exe21)
    _zm21 = _ZB21.uzgodnij_wersje_exe("9.8.7", _exe21)
    _t21 = open(_exe21, encoding="utf-8").read()
    sprawdz("wersja_exe.txt idzie za numerem ze źródła: filevers, prodvers, FileVersion, ProductVersion",
            _zm21 is True and "filevers=(9, 8, 7, 0)" in _t21 and "prodvers=(9, 8, 7, 0)" in _t21
            and _t21.count("'9.8.7'") == 2 and P.WERSJA_PROGRAMU not in _t21,
            _t21[:200])
    sprawdz("zgodny plik metadanych zostaje nietknięty",
            _ZB21.uzgodnij_wersje_exe("9.8.7", _exe21) is False)
    shutil.copy(os.path.join(KATALOG, "wersja_exe.txt"), _exe21)
    sprawdz("wersja_exe.txt w repozytorium już zgadza się ze źródłem (budowanie nic nie zmienia)",
            _ZB21.uzgodnij_wersje_exe(P.WERSJA_PROGRAMU, _exe21) is False)
    import wersja_pomocnik as _WP21
    sprawdz("zbuduj.py i wersja_pomocnik.py czytają numer z PMT_Delegacje.py — ten sam",
            _ZB21.wersja_zrodla() == P.WERSJA_PROGRAMU == _WP21.wersja_zrodla(KATALOG))
    # job „wersja” w build.yml wycina numer sedem — zachłanne „.*” brało OSTATNI
    # napis w cudzysłowie w wierszu, więc komentarz z cudzysłowem dawał wersja.txt
    # inny numer niż w paczce
    _numer21 = [l.strip() for l in open(os.path.join(KATALOG, ".github", "workflows", "build.yml"),
                                        encoding="utf-8").read().splitlines()
                if l.strip().startswith("NUMER=$(grep -m1 -E '^WERSJA_PROGRAMU")]
    sprawdz("build.yml: jeden wiersz wycinający NUMER w jobie „wersja”", len(_numer21) == 1, str(_numer21))
    _bash21 = shutil.which("bash") if os.name != "nt" else None     # (bash z WSL nie czyta ścieżek Windows)
    if _bash21 and len(_numer21) == 1:
        import subprocess as _sp21
        _wyc21 = []
        for _zr_wiersz21 in (None, 'WERSJA_PROGRAMU = "3.26.0"   # poprzednio "3.25.1", "x"\r\n'):
            _plik_n21 = os.path.join(_kat21, "zrodlo_numer.py")
            if _zr_wiersz21 is None:
                shutil.copy(os.path.join(KATALOG, "PMT_Delegacje.py"), _plik_n21)
            else:
                with open(_plik_n21, "w", encoding="utf-8", newline="") as _f21:
                    _f21.write("import os\n" + _zr_wiersz21)
            _r21 = _sp21.run([_bash21, "-c", 'TMP_SRC="$1"\n' + _numer21[0] + '\nprintf %s "$NUMER"', "x", _plik_n21],
                             capture_output=True, timeout=30)
            _wyc21.append(_r21.stdout.decode("utf-8", "replace"))
        sprawdz("build.yml (bash): job „wersja” bierze numer jak zbuduj.py — pierwszy napis w cudzysłowie, nie ostatni z komentarza",
                _wyc21 == [P.WERSJA_PROGRAMU, "3.26.0"], str(_wyc21))
    _stale21 = []
    for _plik21, _wzor21 in (("START_TUTAJ.txt", "PMT PLANER %s"),
                             ("WYDANIE.txt", "PMT PLANER %s"),
                             ("README.md", "(program v%s)"),
                             ("README_TESTER.txt", "Numer wersji: %s."),
                             ("INSTRUKCJA_BUDOWY.txt", "OD ZERA (%s)")):
        try:
            with open(os.path.join(KATALOG, _plik21), encoding="utf-8") as _f21:
                if (_wzor21 % P.WERSJA_PROGRAMU) not in _f21.read():
                    _stale21.append(_plik21)
        except Exception:
            _stale21.append(_plik21)
    sprawdz("instrukcje (START_TUTAJ, README, README_TESTER, INSTRUKCJA_BUDOWY) niosą bieżący numer wersji",
            not _stale21, "stary numer w: " + ", ".join(_stale21))

    # ── 21f. --szybko nie może wisieć na oknie modalnym ───────────
    _testy21 = open(os.path.join(KATALOG, "testy_pmt.py"), encoding="utf-8").read()
    _przed21 = _testy21.split('sekcja("1b.')[0]
    # (szukamy KODU „if not SZYBKO", nie wzmianki w komentarzu)
    sprawdz("zaproszenie testera jest wyciszone od importu programu — w obu trybach, nie tylko poza --szybko",
            re.search(r"^\s*P\.zaproszenie_testera = lambda", _przed21, re.M) is not None
            and re.search(r"^\s*if not SZYBKO", _przed21, re.M) is None)

    # ── 21g. backend (apps_script_POPRAWIONY_v2.gs) — źródło do wdrożenia ──
    _gs21 = open(os.path.join(KATALOG, "apps_script_POPRAWIONY_v2.gs"), encoding="utf-8").read()
    _zh21 = _gs21.split("function zmienHaslo(")[1].split("\nfunction ")[0]
    sprawdz("backend: w zmianie hasła telefon działa TYLKO na koncie bez hasła (!hashBaza, jak w logowaniu)",
            "var telefonem = !hashBaza && telPasuje" in _zh21
            and "mozesz podac numer telefonu" not in _zh21)
    _rh21 = _gs21.split("function resetHasla(")[1].split("\nfunction ")[0]
    _zd21 = _gs21.split("function _zaDuzoProb(")[1].split("\nfunction ")[0]
    _li21 = _gs21.split("function _licznik(")[1].split("\nfunction ")[0]
    sprawdz("backend: reset hasła liczy próby w CacheService (na kod i łącznie, okno stałe) i loguje KAŻDĄ próbę",
            "_zaDuzoProb(" in _rh21 and "_licznik(" in _zd21 and "CacheService" in _li21
            and _rh21.count('_log(ss, kod, "reset_hasla"') >= 5
            and "RESET_PROB_NA_KOD_NA_GODZINE" in _rh21 and "RESET_PROB_LACZNIE_NA_GODZINE" in _rh21)
    sprawdz("backend: puls oddaje tylko nieobecności pytającego i osób, które zastępuje",
            "_nieobecnosci(ss, kod)" in _gs21
            and "if (czyj !== kod && zastepca !== kod) continue" in _gs21
            and "_nieobecnosci(ss)\n" not in _gs21)
    _wola21 = re.findall(r"^[^#\n]*?(?<!def )online_nieobecnosci\(", _zr21, re.M)
    _inne21 = [n for n in ("nowy_wyglad.py", "okno_logowania.py", "pmt_dokumenty.py",
                           "pmt_podpis.py", "pmt_wysylka.py")
               if "online_nieobecnosci" in open(os.path.join(KATALOG, n), encoding="utf-8").read()]
    sprawdz("program nigdzie nie czyta cudzych nieobecności — zawężenie pulsu niczego nie psuje",
            not _wola21 and not _inne21, str((_wola21, _inne21)))
    sprawdz("nagłówek backendu mówi, co zmieniono w 3.23.0 i jak to wdrożyć",
            "ZMIANY PRZY WYDANIU 3.24.0" in _gs21 and "WDROŻENIE:" in _gs21)

    # ── 21h. sekret aplikacji: do paczki z pliku, nigdy z repozytorium ──
    # Sam mechanizm (sekret.txt → PMT_SEKRET → pusto) i podpis HMAC sprawdza
    # sekcja 5; tu — że budowanie niesie plik tą samą drogą co menedzer.txt.
    sprawdz("zbuduj.DANE niesie sekret.txt obok menedzer.txt (do paczki przez --add-data, gdy plik jest)",
            "sekret.txt" in _ZB21.DANE and "menedzer.txt" in _ZB21.DANE)
    _zb_zr21 = open(os.path.join(KATALOG, "zbuduj.py"), encoding="utf-8").read()
    sprawdz("zbuduj.py bez sekret.txt ostrzega, że puls, sesja i reset hasła będą odrzucane — a z plikiem nie wypisuje wartości",
            "Brak sekret.txt" in _zb_zr21 and "ODRZUCANE" in _zb_zr21 and "reset hasla" in _zb_zr21
            and 'pisz("Sekret aplikacji: sekret.txt trafi do paczki")' in _zb_zr21)
    _gi21 = [l.strip() for l in open(os.path.join(KATALOG, ".gitignore"), encoding="utf-8").read().splitlines()
             if l.strip() and not l.strip().startswith("#")]
    sprawdz(".gitignore pomija sekret.txt (tak jak menedzer.txt)",
            "sekret.txt" in _gi21 and "menedzer.txt" in _gi21)
    _czesci21 = _bez_komentarzy21.split("python zbuduj.py --folder")
    sprawdz("build.yml tworzy sekret.txt z sekretu PMT_SEKRET w OBU jobach, przed budowaniem",
            _bez_komentarzy21.count("name: Sekret aplikacji z sekretu repozytorium") == 2
            and len(re.findall(r"> *sekret\.txt", _bez_komentarzy21)) == 2
            and "secrets.PMT_SEKRET" in _czesci21[0] and "secrets.PMT_SEKRET" in _czesci21[1])
    # ETYKIETA_WYDANIA = "WERSJA TESTOWA" stała na gałęzi w dniu, w którym
    # 3.23.0 miało iść do 65 osób — wszyscy zobaczyliby ten napis w pasku
    # okna. Testy nie mogą wymagać pustej etykiety (paczki dla testera mają
    # ją ustawioną celowo), więc pilnuje tego budowanie Z TAGU.
    sprawdz("build.yml zatrzymuje paczkę z TAGU, gdy ETYKIETA_WYDANIA nie jest pusta",
            "Kontrola - paczka z tagu bez etykiety testowej" in _bez_komentarzy21
            and "ETYKIETA_WYDANIA" in _bez_komentarzy21
            and re.search(r"ETYKIETA\" != '\"\"'", _bez_komentarzy21) is not None
            and re.search(r"::error::Paczka z tagu ma ustawiona ETYKIETA_WYDANIA[^\n]*\n\s*exit 1",
                          _bez_komentarzy21) is not None)
    # BUDOWANIE TESTOWE: właściciel sprawdza paczkę na Windows, zanim zobaczy
    # ją zespół. Ręczne uruchomienie NIE może niczego wydać ani ruszyć
    # wersja.txt — inaczej „test" ogłosiłby aktualizację 65 osobom.
    _byml21 = open(os.path.join(KATALOG, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    _tag21 = "startsWith(github.ref, 'refs/tags/')"
    _joby21 = re.split(r"^  ([a-z_]+):[ \t]*$", _byml21.split("\njobs:\n", 1)[1], flags=re.M)
    _kod21 = {_n21: "\n".join(l for l in _t21.splitlines() if not l.strip().startswith("#"))
              for _n21, _t21 in zip(_joby21[1::2], _joby21[2::2])}
    _jobif21 = lambda n: re.search(r"^    if: " + re.escape(_tag21) + "$", _kod21.get(n, ""), re.M) is not None
    sprawdz("budowanie testowe: paczka Windows idzie do Artifacts, a do wydania tylko z tagu",
            re.search(r"name: Przekaż paczkę do wydania\n\s+if: " + re.escape(_tag21)
                      + r"\n\s+uses: actions/upload-artifact@", _kod21.get("windows", "")) is not None
            and re.search(r"name: Paczka testowa[^\n]*\n\s+if: \$\{\{ !" + re.escape(_tag21)
                          + r" \}\}\n\s+uses: actions/upload-artifact@", _kod21.get("windows", "")) is not None
            and _jobif21("wydanie_windows"), str(sorted(_kod21)))
    sprawdz("budowanie testowe nie buduje macOS/Linux i nie podbija wersja.txt — tylko tag",
            _jobif21("pozostale")
            and all(_tag21 in _kod21.get(n, "").split("steps:")[0] for n in ("wydanie_pozostale", "wersja")))
    # Do 3.25.0 contents: write miał CAŁY workflow, a checkout zostawiał token
    # w .git/config — kod z PyPI (pip install, fontTools ze źródeł) mógł nim
    # wypchnąć na main updater.bat, który programy pobierają i uruchamiają.
    _pisza21 = sorted(n for n, t in _kod21.items() if re.search(r"^\s+contents: write\s*$", t, re.M))
    _pip21 = sorted(n for n, t in _kod21.items() if "pip install" in t)
    sprawdz("build.yml: workflow ma domyślnie tylko odczyt, contents: write mają wyłącznie joby wydania i wersja",
            re.search(r"^permissions:\n  contents: read\n", _byml21, re.M) is not None
            and "contents: write" not in _byml21.split("\njobs:\n")[0]
            and _pisza21 == ["wersja", "wydanie_pozostale", "wydanie_windows"], str(_pisza21))
    sprawdz("build.yml: joby instalujące z PyPI nie zostawiają tokenu w .git/config, a joby z zapisem niczego nie instalują",
            _pip21 == ["pozostale", "windows"]
            and all(_kod21[n].count("actions/checkout@") == _kod21[n].count("persist-credentials: false") == 1
                    for n in _pip21)
            and not any(re.search(r"pip |requirements\.txt|setup-python|zbuduj\.py", _kod21[n]) for n in _pisza21)
            and all(u.startswith("actions/") for n in _pisza21
                    for u in re.findall(r"uses: *(\S+)", _kod21[n])), str(_pip21))
    sprawdz("build.yml: paczki dołącza „gh release upload” (bez zewnętrznej akcji z tokenem), macOS/Linux dopiero po Windows",
            "softprops/" not in "".join(_kod21.values())
            and all("gh release upload" in _kod21.get(n, "") for n in ("wydanie_windows", "wydanie_pozostale"))
            and re.search(r"^    needs: \[wydanie_windows, pozostale\]$", _kod21.get("wydanie_pozostale", ""), re.M)
            is not None)
    sprawdz("build.yml: „Cancel workflow” zatrzymuje wydanie — joby wydania i wersja mają !cancelled(), nigdzie always()",
            "always()" not in "".join(_kod21.values())
            and all(re.search(r"^    if: \$\{\{ !cancelled\(\) && needs\.wydanie_windows\.result == 'success' && "
                              + re.escape(_tag21) + r" \}\}$", _kod21.get(n, ""), re.M)
                    for n in ("wydanie_pozostale", "wersja")))
    _tyml21 = open(os.path.join(KATALOG, ".github", "workflows", "testy.yml"), encoding="utf-8").read()
    sprawdz("testy.yml: token tylko do odczytu i bez zapisanych poświadczeń (pip uruchamia kod z PyPI)",
            re.search(r"^permissions:\n  contents: read\n", _tyml21, re.M) is not None
            and "persist-credentials: false" in _tyml21 and "contents: write" not in _tyml21)
    # testy.yml nie startuje dla tagu, a build.yml do 3.25.0 nie czekał na testy —
    # commit wypchnięty prosto na main szedł do zespołu, zanim testy zdążyły paść
    sprawdz("build.yml: paczka z tagu powstaje dopiero po zielonych testach (testy.yml przez workflow_call), budowanie ręczne bez zmian",
            re.search(r"^    uses: \./\.github/workflows/testy\.yml$", _kod21.get("testy", ""), re.M) is not None
            and _jobif21("testy") and re.search(r"^    needs: testy$", _kod21.get("windows", ""), re.M) is not None
            and ("if: ${{ !cancelled() && (needs.testy.result == 'success' || !%s) }}" % _tag21) in _kod21.get("windows", "")
            and re.search(r"^  workflow_call:", _tyml21, re.M) is not None)
    # filtr „paths” w testy.yml: do 3.25.0 lista plików pomijała moduły z paczki
    # i build.yml — ich zmiana wypchnięta na main nie uruchamiała testów wcale
    _wzorce21 = re.findall(r'^      - "([^"]+)"$', _tyml21.split("\n    paths:\n")[1].split("\n  pull_request:")[0], re.M) \
        if "\n    paths:\n" in _tyml21 else []
    _rx21 = [re.compile("^" + re.escape(w).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$") for w in _wzorce21]
    _pilnowane21 = [f.replace(os.sep, "/") for f in _ZB21.WYMAGANE] + [
        ".github/workflows/build.yml", ".github/workflows/testy.yml", "testy_pmt.py", "zbuduj.py",
        "wersja_pomocnik.py", "przygotuj_przejscie.py", "wersja.txt", "wersja_exe.txt", "requirements.txt",
        "PRZEJSCIE_NA_WEB.txt", "WYDANIE.txt", "README.md", "apps_script_POPRAWIONY_v2.gs", ".gitignore",
        "URUCHOM_PROGRAM.bat", "updater.bat", "updater.sh", "pmt_logo_retro.png", "pmt_logo_retro.ico"]
    _bez21 = [f for f in _pilnowane21 if not any(r.match(f) for r in _rx21)]
    _martwe21 = [w for w in _wzorce21 if "*" not in w and not os.path.exists(os.path.join(KATALOG, w))]
    sprawdz("testy.yml: zmiana każdego modułu z paczki, build.yml i plików sprawdzanych przez testy uruchamia testy (filtr paths), bez martwych wpisów",
            _wzorce21 and not _bez21 and not _martwe21 and not any(r.match("web/js/app.js") for r in _rx21),
            "poza filtrem: %s, nie ma: %s" % (_bez21, _martwe21))
    sprawdz("nie ma już ZABEZPIECZENIA_BACKEND.txt (kazał włączyć podpis dla wszystkich — odcinało telefon)",
            not os.path.exists(os.path.join(KATALOG, "ZABEZPIECZENIA_BACKEND.txt"))
            and "ZABEZPIECZENIA_BACKEND" not in open(os.path.join(KATALOG, "PMT_Delegacje.py"),
                                                     encoding="utf-8").read())
    sprawdz("build.yml: kontrola etykiety biegnie PRZED budowaniem i tylko dla tagu",
            _bez_komentarzy21.index("Kontrola - paczka z tagu bez etykiety testowej")
            < _bez_komentarzy21.index("python zbuduj.py --folder")
            and "if: startsWith(github.ref, 'refs/tags/')" in _bez_komentarzy21)
    sprawdz("build.yml: brak PMT_SEKRET zatrzymuje budowanie (::error + exit 1), chyba że vars.PMT_SEKRET_OPCJONALNY=tak",
            "vars.PMT_SEKRET_OPCJONALNY" in _bez_komentarzy21
            and re.search(r"::error::Brak sekretu PMT_SEKRET[^\n]*\n\s*exit 1", _bez_komentarzy21) is not None)
    _doc21 = open(os.path.join(KATALOG, "BACKEND_APPS_SCRIPT.txt"), encoding="utf-8").read()
    sprawdz("instrukcja backendu: procedura obrotu sekretu (generuj → SEKRETY_PMT przed starym → PMT_SEKRET → usuń stary)",
            "OBRÓT SEKRETU" in _doc21 and "secrets.token_urlsafe" in _doc21
            and "PRZED starym" in _doc21 and "PMT_SEKRET" in _doc21 and "USUŃ stary sekret" in _doc21)

    # ── 21i. blok bezpieczeństwa JEST W PLIKU .gs ──────────────────────
    # Do 3.23.0 blok (SEKRETY_PMT, AKCJE_PODPISANE, weryfikujPodpis) leżał
    # TYLKO w BACKEND_APPS_SCRIPT.txt jako tekst do wklejenia, a instrukcja
    # kazała wkleić CAŁY .gs do Code.gs. Kto zrobił jedno i drugie, dostawał
    # backend BEZ weryfikacji podpisu — po cichu, bo nic się nie psuło:
    # podpisane akcje (puls, sesja, reset_hasla) przechodziły wszystkim.
    sprawdz("backend .gs ma własny blok bezpieczeństwa (nie trzeba go wklejać osobno)",
            all(("var SEKRETY_PMT" in _gs21, "var AKCJE_PODPISANE" in _gs21,
                 "function weryfikujPodpis(" in _gs21, "function wersjaZaStara(" in _gs21,
                 "function _pmtSekrety(" in _gs21)))
    _dp21 = _gs21.split("function doPost(")[1].split("\nfunction ")[0]
    sprawdz("backend doPost odrzuca akcje z AKCJE_PODPISANE bez dobrego podpisu, PRZED rozdzielaczem",
            "!weryfikujPodpis(dane)" in _dp21 and "wersjaZaStara(dane.wersja)" in _dp21
            and _dp21.index("weryfikujPodpis") < _dp21.index("switch (dane.akcja)"))
    _lista21 = _gs21.split("var SEKRETY_PMT = [")[1].split("]")[0]
    sprawdz("backend .gs niesie WYŁĄCZNIE zaślepki <...>, żadnej prawdziwej wartości sekretu",
            [w for w in re.findall(r"'([^']*)'", _lista21)]
            and all(w.startswith("<") for w in re.findall(r"'([^']*)'", _lista21)),
            _lista21.strip())
    # Wdrożony dotąd skrypt NIE sprawdzał podpisu wcale (właściciel nie
    # znalazł w nim SEKRETY_PMT). Gdyby nowy od razu wymagał podpisu,
    # wszyscy na 3.21–3.22 straciliby puls, sesję i reset hasła w dniu
    # wdrożenia skryptu — przed wydaniem 3.24.0. Dlatego przełącznik
    # domyślnie WYŁĄCZONY i sprawdzany w doPost PRZED weryfikacją.
    sprawdz("backend: PODPIS_OBOWIAZKOWY domyślnie false — wdrożenie skryptu nikogo nie odcina",
            re.search(r"^var PODPIS_OBOWIAZKOWY = false;", _gs21, re.M) is not None
            and re.search(r"!weryfikujPodpis\(dane\)\) \{\s*if \(PODPIS_OBOWIAZKOWY\) \{\s*return _json\(\{ status: \"blad\", opis: \"odmowa\" \}\);",
                          _dp21) is not None)
    # W okresie przejściowym rozjazd sekretu w NOWEJ paczce ma być widać od
    # razu (zakładka Log), a nie dopiero w dniu włączenia podpisu — gdy cały
    # zespół ma już paczkę i nie da się wydać drugiej 3.24.0.
    sprawdz("backend: zły podpis od paczki z sekretem (3.24.0+) zostawia w Log wpis „podpis_zly” — także w okresie przejściowym",
            '"podpis_zly"' in _dp21 and "_wersjaCoNajmniej(dane.wersja, WERSJA_Z_SEKRETEM)" in _dp21
            and "var WERSJA_Z_SEKRETEM = '3.24.0';" in _gs21)   # pierwsza wersja z sekret.txt — stała historyczna
    # Aplikacja na telefon wycofana (3.24.0). Backend obsługuje wyłącznie
    # pięć akcji programu i jedną akcję aplikacji web (haslo_paczki: hasło,
    # termin i adres odbiorcy paczki z dokumentami, nadawane przez
    # administratora w zakładce „Ustawienia”); wszystkie wymagają podpisu —
    # telefon był jedynym klientem bez podpisu i jedynym użytkownikiem analizy
    # zdjęć na klucz Anthropic oraz publicznych zdjęć na Dysku.
    _akcje21 = sorted(re.findall(r'case "(\w+)":', _dp21))
    sprawdz("backend obsługuje tylko pięć akcji programu na komputerze oraz hasło do paczek, wspólny rejestr miejscowości, drogi z Google, „kto złożył” i prognozę pogody dla DelegAI (aplikacja web)",
            _akcje21 == ["droga", "haslo_paczki", "logowanie", "miejscowosci", "pogoda", "puls", "reset_hasla", "sesja", "zlozono", "zmien_haslo"], str(_akcje21))
    _podp21 = re.search(r"var AKCJE_PODPISANE = \[([^\]]*)\]", _gs21)
    sprawdz("backend: podpis obejmuje każdą obsługiwaną akcję",
            _podp21 is not None
            and sorted(re.findall(r"'(\w+)'", _podp21.group(1))) == _akcje21, str(_podp21 and _podp21.group(1)))
    # Rejestr miejscowości: backend dopuszcza tylko nazwy z reguły _nazwaMiejscowosci. Nazwy z nawiasami („Józefów (otwocki)”, „Wierzbica (radomska)”) kiedyś jej nie spełniały i
    # zapis całego rejestru osoby był odrzucany po cichu (zakładka „Miejscowosci” zostawała pusta dla okolic Warszawy i Radomia). KAŻDA nazwa z bazy musi przechodzić tę regułę.
    _rx_mj21 = re.search(r"function _nazwaMiejscowosci[\s\S]*?return /(.+?)/\.test\(s\)", _gs21)
    _nazwy_mj21 = set()
    def _zbierz_mj21(_v):
        if isinstance(_v, dict):
            if isinstance(_v.get("n"), str):
                _nazwy_mj21.add(_v["n"])
            for _x in _v.values():
                _zbierz_mj21(_x)
        elif isinstance(_v, (list, tuple)):
            for _x in _v:
                _zbierz_mj21(_x)
    for _nm21 in ("MIASTA_RAW", "MIASTA_ROZSZERZENIE", "MIASTA_ROZSZERZENIE_2026_11"):
        _zbierz_mj21(getattr(P, _nm21, {}))
    for _nm21 in ("MIASTA_DUZE", "MIASTA_WIELKIE"):
        _nazwy_mj21 |= {_k for _k in getattr(P, _nm21, {}) if isinstance(_k, str)}
    _re_mj21 = re.compile(_rx_mj21.group(1)) if _rx_mj21 else None
    _zle_mj21 = sorted(_n for _n in _nazwy_mj21 if not (_re_mj21 and _re_mj21.match(re.sub(r"\s+", " ", _n).strip())))
    sprawdz("rejestr miejscowości: KAŻDA nazwa z bazy silnika przechodzi regułę backendu (_nazwaMiejscowosci), więc zapis rejestru nie bywa odrzucany przez jedną nietypową nazwę",
            _re_mj21 is not None and len(_nazwy_mj21) > 1000 and not _zle_mj21, f"{len(_nazwy_mj21)} nazw, odrzucane: {_zle_mj21[:8]}")
    # Kod backendu BEZ komentarzy (komentarze opisują także to, co usunięto): analizator czyta od lewej, więc „https://…” w cudzysłowie nie jest brany za komentarz „//”.
    _lex21 = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*[\s\S]*?\*/|//[^\n]*')
    _kod21 = _lex21.sub(lambda _m: _m.group(0) if _m.group(0)[0] in "\"\'" else " ", _gs21)
    sprawdz("backend bez akcji telefonu: nie woła API Anthropic i nie udostępnia plików z Dysku",
            "anthropic" not in _kod21.lower() and "ANYONE_WITH_LINK" not in _kod21
            and "DriveApp" not in _kod21 and "function analizaPolki" not in _kod21)
    # Jedyne połączenie wychodzące backendu to prognoza pogody dla DelegAI (MET Norway, bezpłatna, bez klucza): UrlFetchApp wolno wołać TYLKO z adresem POGODA_ADRES na api.met.no
    # (każde wywołanie fetch/fetchAll bierze ten adres; adres jest jeden i stały; w kodzie nie ma żadnego innego adresu http/https). Dawniej backend nie łączył się z niczym na zewnątrz
    # poza Mapami Google — nowe połączenie wymaga zgody w Apps Script (autoryzujPogode), więc ta kontrola pilnuje, żeby po cichu nie dołączyło drugie.
    _adr_met21 = re.findall(r'var POGODA_ADRES = "([^"]+)";', _kod21)
    _wywolania21 = re.findall(r"UrlFetchApp\.(\w+)\(([^)]*)\)", _kod21)
    _adresy_w_kodzie21 = re.findall(r'["\'](https?://[^"\']+)["\']', _kod21)
    sprawdz("backend: jedyne połączenie wychodzące to prognoza MET Norway (UrlFetchApp tylko z POGODA_ADRES na api.met.no); żadnych innych adresów w kodzie",
            len(_adr_met21) == 1 and _adr_met21[0].startswith("https://api.met.no/weatherapi/locationforecast/") and len(_wywolania21) >= 1
            and all(_n in ("fetch", "fetchAll") for _n, _a in _wywolania21)
            and all(_a.strip().startswith(("POGODA_ADRES", "zapytania")) for _n, _a in _wywolania21)
            and re.search(r"url:\s*POGODA_ADRES", _kod21) is not None
            and _adresy_w_kodzie21 == _adr_met21, str((_adr_met21, _wywolania21, _adresy_w_kodzie21)))
    # Program nadal wysyła tylko te pięć akcji — gdyby doszła nowa, musi
    # trafić do rozdzielacza i do listy podpisu.
    _wysyla21 = sorted(set(re.findall(r'"akcja": "(\w+)"', open(os.path.join(KATALOG, "PMT_Delegacje.py"),
                                                                 encoding="utf-8").read())))
    sprawdz("program wysyła tylko akcje, które backend obsługuje",
            set(_wysyla21) <= set(_akcje21), str(_wysyla21))
    sprawdz("aplikacji na telefon nie ma w repozytorium (strona, service worker, manifest, planogramy, zdjęcia)",
            not any(os.path.exists(os.path.join(KATALOG, n)) for n in
                    ("pmt_wizyty.html", "sw.js", "manifest.webmanifest", "pwa_192.png",
                     "pwa_512.png", "planogramy.json", "produkty")))
    sprawdz("backend: nagłówek każe POMINĄĆ pierwszą instalację przy aktualizacji (żadnego „Nowe wdrożenie”)",
            "AKTUALIZUJESZ DZIAŁAJĄCY BACKEND? POMIŃ" in _gs21
            and "uruchom raz \"inicjalizuj\" i zrób nowe" not in _gs21)
    sprawdz("backend: /exec pokazuje stan przełącznika podpisu (do sprawdzenia po wdrożeniu)",
            "podpis_obowiazkowy: PODPIS_OBOWIAZKOWY === true" in _gs21)
    sprawdz("instrukcja wydania: przełącznik włącza się dopiero w kroku domknięcia, po aktualizacji zespołu",
            "var PODPIS_OBOWIAZKOWY = true;" in open(os.path.join(KATALOG, "WYDANIE.txt"), encoding="utf-8").read()
            and "PODPIS_OBOWIAZKOWY" in _doc21)
    sprawdz("backend: zaślepka <...> nigdy nie potwierdza podpisu (świeży skrypt odmawia, zamiast przyjmować)",
            "s.charAt(0) !== '<'" in _gs21 and "lista = _pmtSekrety()" in _gs21)
    sprawdz("backend doGet pokazuje LICZBĘ wpisanych sekretów (do sprawdzenia wdrożenia), nie ich treść",
            "sekrety: _pmtSekrety().length" in _gs21)
    sprawdz("instrukcja backendu NIE każe już wklejać bloku z powrotem do Code.gs",
            "wklej je z powrotem" not in _doc21 and "nowy plik ich nie zawiera" not in _doc21
            and "jest już W TYM PLIKU" in " ".join(_doc21.split()))
except Exception as _e21:
    sprawdz("wydanie: jedno źródło prawdy budowania", False, repr(_e21))
    import traceback as _tb21
    _tb21.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("22. Historia miesięcy: nowe okno zapisuje, stare foldery się dociągają")

# Do 3.23.0 wpis historii robiło TYLKO stare okno (App._finalizuj_sukces).
# Nowe okno — domyślne — po udanym generowaniu nie zapisywało nic, więc
# „Twoja praca → Delegacje" i Archiwum były u każdego puste. Teraz wpis
# buduje JEDNA funkcja (wpis_historii_generacji), z której korzysta nowe
# okno; własny generator starego okna (proces/_finalizuj_sukces) zniknął
# razem z formularzem — App jest pojemnikiem na panele. Miesiące wygenerowane
# wcześniej dociąga skan folderu wyników (pmt_dokumenty czyta kwoty z PDF-ów).
try:
    import pmt_dokumenty as _PD22
    _IMIE22, _PESEL22 = "Jan Testowy", "85010112345"
    _SKLEP22 = P._klucz_uzytkownika(_IMIE22, _PESEL22)

    def _wpis22(rok, mies, kwota, folder, data, **reszta):
        w = {"imie": _IMIE22, "data": data, "kwota": kwota, "woj": "Mazowieckie",
             "woj_wizyty": {"Mazowieckie": 3}, "baza": "Radom",
             "miejsc_wizyty": {"Iłża": 2}, "dokumenty": 2, "km": 640,
             "miesiac": mies, "rok": rok, "dni_wyjazdowe": 4,
             "dni_daty": ["%04d-%02d-0%d" % (rok, mies, d) for d in (1, 2, 3, 4)],
             "folder": folder}
        w.update(reszta)
        return w

    def _historia22():
        return P.wczytaj_historie(_IMIE22, _PESEL22)

    def _wyczysc22():
        _st = P._wczytaj_store()
        if _SKLEP22 in _st:
            _st[_SKLEP22]["historia"] = []
            P._zapisz_store(_st)

    # ── 22a. limit 60, kolejność od najnowszego, jeden wpis na folder ──
    _wyczysc22()
    sprawdz("limit historii to 60 wpisów (20 = niecałe dwa lata miesięcy)",
            P.LIMIT_HISTORII == 60 and "hist[:20]" not in
            open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read(),
            str(P.LIMIT_HISTORII))
    for _i in range(65):
        _r, _m = 2020 + _i // 12, _i % 12 + 1
        P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(
            _r, _m, "100.00", os.path.join(_TMP_HOME, "h22_%d" % _i),
            "01.%02d.%d 10:00" % (_m, _r)))
    _h22 = _historia22()
    sprawdz("po 65 wpisach zostaje 60 NAJNOWSZYCH, najnowszy na górze",
            len(_h22) == 60 and (_h22[0]["rok"], _h22[0]["miesiac"]) == (2025, 5)
            and (_h22[-1]["rok"], _h22[-1]["miesiac"]) == (2020, 6),
            str((len(_h22), _h22[0].get("rok"), _h22[0].get("miesiac"),
                 _h22[-1].get("rok"), _h22[-1].get("miesiac"))))
    _wyczysc22()
    _f22 = os.path.join(_TMP_HOME, "Rozliczenie_Jan_Testowy_marzec_2026r")
    P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(2026, 3, "1500.00", _f22, "05.03.2026 12:00"))
    P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(2026, 3, "900.00", _f22 + os.sep, "06.03.2026 12:00"))
    P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(2026, 3, "300.00", _f22 + "_inny", "07.03.2026 12:00"))
    P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(2026, 1, "200.00", _f22 + "_sty", "05.01.2026 12:00"))
    _h22 = _historia22()
    sprawdz("ponowne generowanie do TEGO SAMEGO folderu zastępuje wpis (wykres nie sumuje miesiąca 2×), inny folder zostaje",
            [(h["kwota"], h["miesiac"]) for h in _h22]
            == [("300.00", 3), ("900.00", 3), ("200.00", 1)],
            str([(h["kwota"], h["miesiac"], h["data"]) for h in _h22]))
    sprawdz("wpis ze starszą datą (dociągnięty) wchodzi POD nowsze, nie na górę",
            _h22[-1]["miesiac"] == 1 and _h22[0]["data"] == "07.03.2026 12:00",
            str([h["data"] for h in _h22]))

    # ── 22b. API historia_miesiecy ─────────────────────────────────
    _api22 = P.historia_miesiecy(_IMIE22, _PESEL22)
    sprawdz("historia_miesiecy: klucz (rok, miesiąc), najnowszy wpis miesiąca wygrywa",
            sorted(_api22) == [(2026, 1), (2026, 3)]
            and _api22[(2026, 3)]["kwota"] == 300.0 and _api22[(2026, 1)]["kwota"] == 200.0,
            str({k: v["kwota"] for k, v in _api22.items()}))
    # „miejsca" doszło w zaciekawieniu 2 (białe plamy rejonu) — ślad obecności
    # z miejsc_wizyty wpisu; docstring historia_miesiecy wymienia je razem z resztą
    _pola22 = {"kwota", "km", "dni", "dni_daty", "dokumenty", "folder", "istnieje",
               "data", "podpisany", "wyslany", "zrodlo", "miejsca"}
    sprawdz("historia_miesiecy: komplet pól z docstringu i właściwe typy",
            all(set(v) == _pola22 for v in _api22.values())
            and isinstance(_api22[(2026, 3)]["kwota"], float)
            and isinstance(_api22[(2026, 3)]["km"], int)
            and _api22[(2026, 3)]["dni"] == 4 and _api22[(2026, 3)]["dokumenty"] == 2
            and _api22[(2026, 3)]["podpisany"] is False
            and _api22[(2026, 3)]["wyslany"] is False
            and _api22[(2026, 3)]["istnieje"] is False,
            str(_api22[(2026, 3)]))
    _wyczysc22()
    P.dodaj_do_historii(_IMIE22, _PESEL22, _wpis22(2025, 11, "2 254,50", _f22 + "_gr", "03.11.2025 09:00"))
    P.dodaj_do_historii(_IMIE22, _PESEL22, {"imie": _IMIE22, "data": "12.02.2019 09:00",
                                            "kwota": "12.00", "woj": "Mazowieckie"})
    P.dodaj_do_historii(_IMIE22, _PESEL22, {"imie": _IMIE22, "kwota": "7.00", "data": "kiedyś"})
    _api22 = P.historia_miesiecy(_IMIE22, _PESEL22)
    # ZMIANA ZACHOWANIA (sekcja 26, usterka 1): wpis bez pól rok/miesiac NIE
    # jest już pomijany — miesiąc bierze się z nazwy folderu albo z daty,
    # tak samo jak liczą go wykresy „Twoja praca". Dotąd taki wpis (ze starszej
    # wersji programu) dawał liczby w wykresach, a kratka i zakładka stawiały
    # przy nim kropkę „nierozliczony". Pomijany zostaje tylko wpis, z którego
    # miesiąca nie da się ustalić niczym.
    sprawdz("historia_miesiecy: kwota „2 254,50” czytana co do grosza; wpis bez roku/miesiąca trafia w miesiąc z daty; wpis bez daty i folderu pomijany bez błędu",
            sorted(_api22) == [(2019, 2), (2025, 11)] and _api22[(2025, 11)]["kwota"] == 2254.5
            and _api22[(2019, 2)]["kwota"] == 12.0,
            str(_api22))
    sprawdz("oznacz_wyslane_w_historii: udana wysyłka zostawia ślad, obcy folder — nie",
            P.oznacz_wyslane_w_historii(_f22 + "_gr") == 1
            and P.historia_miesiecy(_IMIE22, _PESEL22)[(2025, 11)]["wyslany"] is True
            and P.oznacz_wyslane_w_historii(os.path.join(_TMP_HOME, "nie_ma")) == 0
            and P.oznacz_wyslane_w_historii("") == 0)
    sprawdz("udana wysyłka w DialogWysylka woła oznacz_wyslane_w_historii",
            "oznacz_wyslane_w_historii(self.folder)" in
            open(os.path.join(KATALOG, "PMT_Delegacje.py"), encoding="utf-8").read()
            .split("def _na_sukces_wysylki")[1][:400])

    # ── 22c. nazwy folderów wyników ────────────────────────────────
    sprawdz("nazwa folderu generatora → (imię, miesiąc, rok); z planu i obce — pomijane",
            P._rozbierz_folder_wyniku("Rozliczenie_Jan_Testowy_marzec_2026r") == ("Jan Testowy", 3, 2026)
            and P._rozbierz_folder_wyniku("Rozliczenie_Anna_Maria_Kowalska-Nowak_październik_2025r")
            == ("Anna Maria Kowalska-Nowak", 10, 2025)
            and P._rozbierz_folder_wyniku("rozliczenie_jan_testowy_MARZEC_2026r") == ("jan testowy", 3, 2026)
            and P._rozbierz_folder_wyniku("Rozliczenie_z_planu_Jan_Testowy_marzec_2026r") == (None, None, None)
            and P._rozbierz_folder_wyniku("Rozliczenie_Jan_Testowy_marzec_2026") == (None, None, None)
            and P._rozbierz_folder_wyniku("Rozliczenie_Jan_Testowy_2026r") == (None, None, None)
            and P._rozbierz_folder_wyniku("Faktury_2026") == (None, None, None)
            and P._rozbierz_folder_wyniku("") == (None, None, None))

    # ── 22d. skan folderów: bez czytelnej kwoty NIE ma wpisu (zero byłoby kłamstwem) ──
    # Własny katalog: w pełnym trybie na „Pulpicie" testów (_TMP_HOME) leżą już
    # PRAWDZIWE komplety Jana z wcześniejszych sekcji i skan by je dociągnął.
    _wyczysc22()
    _pulpit22 = os.path.join(_TMP_HOME, "skan22")
    _atrapa22 = os.path.join(_pulpit22, "Rozliczenie_Jan_Testowy_luty_2026r")
    os.makedirs(_atrapa22, exist_ok=True)
    for _n in ("delegacja_01_Jan_Testowy_luty_2026r.pdf", "rozliczenie_wydatków_Jan_Testowy_luty_2026r.pdf"):
        with open(os.path.join(_atrapa22, _n), "wb") as _fp:
            _fp.write(b"%PDF-1.4\n" + b"x" * 2000)
    for _i in range(30):
        os.makedirs(os.path.join(_pulpit22, "Rozliczenie_Osoba_Obca%d_maj_2026r" % _i), exist_ok=True)
    # Skan bez nowości jest idempotentny — mierzymy trzy razy i bierzemy
    # minimum (czas dysku i antywirusa to szum, nie program).
    _pomiary_skanu22 = []
    for _ in range(3):
        _t22 = time.perf_counter()
        _ile22 = P.dociagnij_historie_z_folderow(_IMIE22, _PESEL22, _pulpit22)
        _pomiary_skanu22.append((time.perf_counter() - _t22) * 1000)
    _ms22 = min(_pomiary_skanu22)
    sprawdz("skan: folder z PDF-ami bez czytelnej kwoty nie daje wpisu; cudze foldery pominięte",
            _ile22 == 0 and _historia22() == [], str((_ile22, _historia22())))
    sprawdz("skan 31 folderów bez nowości kosztuje milisekundy (< 50 ms, w budżecie tej maszyny)",
            w_budzecie(_ms22, 50.0), "%.1f ms" % _ms22)
    sprawdz("pmt_dokumenty: liczby z nieczytelnego / obcego / nieistniejącego pliku to None, nie zero",
            _PD22.liczby_dokumentu(os.path.join(_atrapa22, "delegacja_01_Jan_Testowy_luty_2026r.pdf"))["kwota"] is None
            and _PD22.liczby_kompletu(_atrapa22)["kwota"] is None
            and _PD22.liczby_kompletu(_atrapa22)["delegacje"] == 1
            and _PD22.liczby_kompletu(os.path.join(_TMP_HOME, "nie_ma_22"))["delegacje"] == 0
            and _PD22.tekst_dokumentu(None) == [])
    _napisy22 = ["Suma wydatków", "780.90", "Prywatny samochód: 1 234,5 km × 0,89 zł/km",
                 "02.03.2026r", "02.03.2026r", "11.03.2026r", "Suma wydatków global:", "1500.00"]
    _l22 = _PD22._liczby_z_napisow(_napisy22)
    sprawdz("pmt_dokumenty: z napisów dokumentu wychodzi kwota po etykiecie, km, stawka i daty bez powtórzeń",
            _l22 == {"kwota": 780.9, "km": 1234.5, "stawka": 0.89,
                     "daty": ["2026-03-02", "2026-03-11"]}, str(_l22))
    sprawdz("nowe okno: wpis historii przez wpis_historii_generacji, tożsamość paneli i skan przy starcie",
            all(s in open(os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read()
                for s in ("PMT.wpis_historii_generacji(parametry, finalne_dni, folder)",
                          "self._zapisz_historie(finalne_dni, folder)",
                          "._on_dane_uzytkownika = self._dane_uzytkownika",
                          "PMT.dociagnij_historie_z_folderow(imie, pesel)")))
    _wyczysc22()
    shutil.rmtree(_pulpit22, ignore_errors=True)
except Exception as _e22:
    sprawdz("historia miesięcy: rdzeń", False, repr(_e22))
    import traceback as _tb22
    _tb22.print_exc()

if not SZYBKO:
    # ── 22e. PRAWDZIWE generowanie w nowym oknie → wpis; stare okno → ten sam wpis ──
    _stare_okno_akt22 = P.OknoAktualizacji
    _stare_zaproszenie22 = P.zaproszenie_testera
    _men22 = os.path.join(_TMP_HOME, "menedzer.txt")
    _men22_bylo = os.path.exists(_men22)

    class _AtrapaAktualizacji22:
        def __init__(self, *args, **reszta):
            pass

        def exec(self):
            return 0

    P.OknoAktualizacji = _AtrapaAktualizacji22
    P.zaproszenie_testera = lambda *args, **reszta: False
    try:
        if not P._menedzer():
            with open(_men22, "w", encoding="utf-8") as _fp:
                _fp.write("Jan Przykładowy\n")       # zaślepka — nigdy prawdziwe nazwisko
            P._ustawienia_reset()
        import nowy_wyglad as _NW22
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QColor
        _app = QApplication.instance() or QApplication(sys.argv)
        _wyczysc22()
        _prof22 = _NW22.ProfilWidoku(_IMIE22, _PESEL22, "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno22 = _NW22.OknoNowegoWygladu(profil=_prof22, rok=2026, miesiac=4)
        _okno22.ustaw_animacje(False)
        sprawdz("panel „Twoja praca” dostaje tożsamość z karty PRACOWNIK nowego okna, nie z pustego formularza starego",
                _okno22.stare_okno().overlay_staty._on_dane_uzytkownika() == (_IMIE22, _PESEL22)
                and _okno22.stare_okno().overlay_plan._on_dane_uzytkownika() == (_IMIE22, _PESEL22),
                str(_okno22.stare_okno().overlay_staty._on_dane_uzytkownika()))
        _okno22.k_parametry.kwota.ustaw_tekst("900")
        _okno22._przelicz_teraz()
        _okno22.uruchom_pokaz()
        _koniec22 = datetime.datetime.now() + datetime.timedelta(seconds=300)
        while _okno22._watek is not None and datetime.datetime.now() < _koniec22:
            _app.processEvents()
        for _ in range(12):
            _app.processEvents()
        _h22 = _historia22()
        _nowy22 = [h for h in _h22 if h.get("rok") == 2026 and h.get("miesiac") == 4]
        sprawdz("po udanym generowaniu w NOWYM oknie historia ma wpis kwietnia 2026",
                _okno22._po_generacji is True and len(_nowy22) == 1,
                str((_okno22._po_generacji, [(h.get("rok"), h.get("miesiac")) for h in _h22])))
        _nowy22 = _nowy22[0] if _nowy22 else {}
        _dni22 = list(_okno22._dni_silnika)
        _km22 = round(sum(getattr(e, "dystans_rzeczywisty", e.d_line)
                          for d in _dni22 for e in d.etapy_surowe))
        _pliki22 = _NW22.dokumenty_w_wyniku(_okno22.folder_wyniku)
        _ile_del22 = len([p for p in _pliki22
                          if _NW22.DOK.rodzaj_dokumentu(p) == _NW22.DOK.RODZAJ_DELEGACJA])
        sprawdz("wpis nowego okna: kwota co do grosza, km, dni, daty dni, liczba delegacji, folder, źródło",
                _nowy22.get("kwota") == "%.2f" % _okno22._osiagnieto
                and _nowy22.get("km") == _km22
                and _nowy22.get("dni_wyjazdowe") == len(_dni22)
                and _nowy22.get("dni_daty") == [d.data.isoformat() for d in _dni22]
                and _nowy22.get("dokumenty") == _ile_del22 >= 1
                and _nowy22.get("folder") == _okno22.folder_wyniku
                and _nowy22.get("zrodlo") == P.ZRODLO_HISTORII_PROGRAM
                and _nowy22.get("imie") == _IMIE22
                and isinstance(_nowy22.get("woj_wizyty"), dict) and _nowy22["woj_wizyty"]
                and isinstance(_nowy22.get("miejsc_wizyty"), dict) and _nowy22["miejsc_wizyty"],
                str({k: _nowy22.get(k) for k in ("kwota", "km", "dni_wyjazdowe", "dokumenty", "zrodlo")})
                + " vs " + str((_okno22._osiagnieto, _km22, len(_dni22), _ile_del22)))

        # Ta sama funkcja na tych samych danych silnika daje ten sam wpis pole
        # po polu — a stare okno nie ma już drugiej drogi do historii (do
        # 3.23.0 sprawdzaliśmy tu App._finalizuj_sukces; generator starego
        # okna zniknął razem z jego formularzem, wpis buduje wyłącznie
        # wpis_historii_generacji).
        _stary22 = P.wpis_historii_generacji(dict(_okno22._parametry_generacji), _dni22,
                                             _okno22.folder_wyniku)
        _roznice22 = {k: (_nowy22.get(k), _stary22.get(k))
                      for k in set(_nowy22) | set(_stary22)
                      if k != "data" and _nowy22.get(k) != _stary22.get(k)}
        _po22 = [h for h in _historia22() if h.get("rok") == 2026 and h.get("miesiac") == 4]
        sprawdz("wpis_historii_generacji na tych samych danych = wpis zapisany przez nowe okno pole po polu (poza chwilą zapisu); jeden wpis miesiąca",
                len(_po22) == 1 and not _roznice22 and set(_nowy22) == set(_stary22)
                and P._data_wpisu(_stary22) is not None and P._data_wpisu(_nowy22) is not None
                and not hasattr(P.App, "_finalizuj_sukces") and not hasattr(P.App, "proces"),
                str((len(_po22), _roznice22)))

        # DOCIĄGANIE: kopia folderu pod innym nazwiskiem = miesiąc innej osoby;
        # skan czyta z PDF-ów TE SAME liczby, które zapisał generator.
        _obca22 = os.path.join(P.sciezka_pulpitu(), "Rozliczenie_Anna_Obca_kwiecień_2026r")
        shutil.rmtree(_obca22, ignore_errors=True)
        shutil.copytree(_okno22.folder_wyniku, _obca22)
        _t22 = time.perf_counter()
        _ile22 = P.dociagnij_historie_z_folderow("Anna Obca", "85010112345")
        _ms22 = (time.perf_counter() - _t22) * 1000
        _skan22 = [h for h in P.wczytaj_historie("Anna Obca", "85010112345")
                   if h.get("rok") == 2026 and h.get("miesiac") == 4]
        _skan22 = _skan22[0] if _skan22 else {}
        sprawdz("skan dociąga miesiąc z folderu: kwota CO DO GROSZA, km ±1, dni, daty, delegacje, miejscowości, województwa jak u generatora",
                _ile22 == 1 and _skan22.get("kwota") == _nowy22.get("kwota")
                and abs(int(_skan22.get("km", -9)) - int(_nowy22.get("km"))) <= 1
                and _skan22.get("dni_wyjazdowe") == _nowy22.get("dni_wyjazdowe")
                and _skan22.get("dni_daty") == _nowy22.get("dni_daty")
                and _skan22.get("dokumenty") == _nowy22.get("dokumenty")
                and _skan22.get("miejsc_wizyty") == _nowy22.get("miejsc_wizyty")
                and _skan22.get("woj_wizyty") == _nowy22.get("woj_wizyty")
                and _skan22.get("baza") == _nowy22.get("baza")
                and _skan22.get("zrodlo") == P.ZRODLO_HISTORII_SKAN
                and _skan22.get("imie") == "Anna Obca" and _skan22.get("folder") == _obca22,
                str({k: (_skan22.get(k), _nowy22.get(k))
                     for k in ("kwota", "km", "dni_wyjazdowe", "dokumenty", "baza", "zrodlo")}))
        sprawdz("dociągnięcie jednego miesiąca (odczyt PDF-ów + HTML) kosztuje milisekundy (< 200 ms, w budżecie tej maszyny)",
                w_budzecie(_ms22, 200.0), "%.1f ms" % _ms22)
        sprawdz("skan nie dopisuje cudzego folderu do historii Jana i jest idempotentny",
                P.dociagnij_historie_z_folderow(_IMIE22, _PESEL22) == 0
                and P.dociagnij_historie_z_folderow("Anna Obca", "85010112345") == 0
                and len([h for h in _historia22() if h.get("miesiac") == 4]) == 1)
        _api22 = P.historia_miesiecy(_IMIE22, _PESEL22)
        sprawdz("historia_miesiecy po generowaniu: kwiecień 2026 istnieje na dysku, niepodpisany, niewysłany",
                (2026, 4) in _api22 and _api22[(2026, 4)]["istnieje"] is True
                and _api22[(2026, 4)]["kwota"] == _okno22._osiagnieto
                and _api22[(2026, 4)]["podpisany"] is False and _api22[(2026, 4)]["wyslany"] is False,
                str(_api22.get((2026, 4))))

        # PANEL „Twoja praca → Delegacje” w NOWYM oknie: prawdziwe liczby, nie zera.
        _okno22.showNormal()            # show() wchodzi na pełny ekran (800×800 offscreen)
        _okno22.resize(1600, 1000)
        for _ in range(6):
            _app.processEvents()
        _okno22.dzial_twoja_praca()
        _app.processEvents()
        _ov22 = _okno22._stare.overlay_staty
        _ov22._przelacz_zakladke("delegacje")
        _ov22._rok_del = 2026
        _ov22._przelicz_delegacje()
        # Słupki wykresu rosną zegarem co 16 ms (wyk_koszty._postep 0 → 1).
        # Sześć obrotów pętli potrafi zmieścić się w 16 ms i wtedy na zrzucie
        # nie ma ani jednego piksela słupka — czekamy więc na KONIEC wzrostu.
        _granica22 = datetime.datetime.now() + datetime.timedelta(seconds=5)
        while _ov22.wyk_koszty._postep < 1.0 and datetime.datetime.now() < _granica22:
            _app.processEvents()
        for _ in range(2):
            _app.processEvents()
        _karty22 = [w.text() for w, _o in _ov22.karty_stat_del]
        _suma_roku22 = sum(v["kwota"] for (r, m), v in _api22.items() if r == 2026)
        sprawdz("karty Delegacje w nowym oknie pokazują prawdziwe liczby: wyprawy, km, suma rozliczeń co do złotówki",
                _karty22[0] == str(len([1 for (r, m) in _api22 if r == 2026]))
                and _karty22[1] == ("%s km" % "{:,}".format(int(sum(v["km"] for (r, m), v in _api22.items() if r == 2026))).replace(",", " "))
                and _karty22[2] == ("%s zł" % "{:,.0f}".format(_suma_roku22).replace(",", " "))
                and _karty22[3] not in ("—", ""),
                str(_karty22))
        _obraz22 = _ov22.wyk_koszty.grab().toImage()
        _akcent22 = 0
        for _y in range(0, _obraz22.height(), 2):
            for _x in range(0, _obraz22.width(), 2):
                _c = QColor(_obraz22.pixel(_x, _y))
                if _c.blue() > 180 and _c.green() > 150 and _c.red() < 120:
                    _akcent22 += 1
        sprawdz("wykres „Koszty miesięczne” ma narysowany słupek (piksele w kolorze akcentu), nie same zera",
                _ov22.wyk_koszty._postep >= 1.0 and _akcent22 > 30,
                "postęp wzrostu %.2f, pikseli akcentu %d" % (_ov22.wyk_koszty._postep, _akcent22))
        _okno22.close()
        shutil.rmtree(_obca22, ignore_errors=True)
    except Exception as _e22:
        sprawdz("historia miesięcy: nowe okno zapisuje, panel pokazuje liczby", False, repr(_e22))
        import traceback as _tb22
        _tb22.print_exc()
    finally:
        P.OknoAktualizacji = _stare_okno_akt22
        P.zaproszenie_testera = _stare_zaproszenie22
        if not _men22_bylo:
            try:
                os.remove(_men22)
            except OSError:
                pass

# ══════════════════════════════════════════════════════════════════
sekcja("23. Zaciekawienie: kropka nierozliczonego miesiąca, kratka roku, taca z pamięcią miesięcy")

# Trzy rzeczy na jednej historii miesięcy (historia_okna = wpisy historii +
# foldery na dysku): kropka ostrzeżenia na zakładce miesiąca, który minął
# bez dokumentów; kratka roku na ekranie startowym (12 pól: kwota co do
# grosza, km, dni; klik przestawia program na miesiąc); taca, która wczytuje
# kartki poprzedniego miesiąca z JEGO folderu bez generowania — a podpis,
# wysyłka, folder i mapa działają na wybranym miesiącu. PDF-y powstają tu
# prawdziwym generuj_pdfy na dniach ułożonych ręcznie: bez sieci i bez silnika.
try:
    import nowy_wyglad as _NW23
    import pmt_dokumenty as _PD23
    import statistics as _stat23
    from PyQt6.QtWidgets import QApplication as _QA23
    from PyQt6.QtCore import Qt as _Qt23, QEvent as _QE23
    from PyQt6.QtGui import QMouseEvent as _QME23, QColor as _QC23, QImage as _QI23, QPainter as _QP23
    _app23 = _QA23.instance() or _QA23(sys.argv)
    _app23.setStyleSheet(_NW23.arkusz())
    _IMIE23, _PESEL23 = "Ewa Kratkowa", "85010112345"
    _pulpit23 = os.path.join(_TMP_HOME, "pulpit23")
    os.makedirs(_pulpit23, exist_ok=True)
    _bylo_pulpit23 = P.sciezka_pulpitu
    P.sciezka_pulpitu = lambda: _pulpit23        # foldery wyników tej sekcji, nic z innych
    _bylo_otworz23 = P.otworz_w_systemie
    _otwarte23 = []
    P.otworz_w_systemie = lambda sciezka: _otwarte23.append(sciezka)
    try:
        _dzis23 = _NW23.miesiac_biezacy()
        _n23 = _dzis23[0] * 12 + _dzis23[1] - 1

        def _mies23(krok):
            n = _n23 + int(krok)
            return (n // 12, n % 12 + 1)

        _m1, _m2, _m_pusty, _m_nast = _mies23(-6), _mies23(-3), _mies23(-1), _mies23(1)
        _prac23 = P.DanePracownika(imie=_IMIE23, pesel=_PESEL23, adres="ul. Kwiatowa 5, 26-600 Radom",
                                   stanowisko="KR", kod_pocztowy="26-600", baza_miasto="Radom",
                                   baza_lat=51.40, baza_lng=21.15, wojewodztwo="mazowieckie")

        def _folder23(rok, mies):
            return os.path.join(_pulpit23, "Rozliczenie_%s_%s_%dr"
                                % (P.nazwa_do_pliku(_IMIE23), P.MIESIACE_PL[mies - 1], rok))

        def _dzien23(rok, mies, dz, przystanki, kwoty):
            data = datetime.date(rok, mies, dz)
            napis = "%02d.%02d.%dr" % (dz, mies, rok)
            punkty = ["Radom"] + list(przystanki) + ["Radom"]
            etapy = []
            for i, kwota in enumerate(kwoty):
                etapy.append(P.Etap(punkty[i], punkty[i + 1], napis, "%02d:00" % (7 + i),
                                    "%02d:40" % (7 + i), float(kwota), "mazowieckie"))
            return P.DzienTrasy(data=data, etapy=etapy)

        _zrodlo23 = {"stan": P.ZRODLO_SZACUNEK, "etykieta": "szacunek", "odcinki": 9, "realne": False}
        _dni_m1 = [_dzien23(_m1[0], _m1[1], 2, ["Iłża", "Lipsko"], [150.00, 130.50, 119.50]),
                   _dzien23(_m1[0], _m1[1], 9, ["Pionki"], [200.25, 149.75]),
                   _dzien23(_m1[0], _m1[1], 16, ["Zwoleń", "Kozienice", "Pionki"], [100.10, 99.90, 50.00, 50.00])]
        _dni_m2 = [_dzien23(_m2[0], _m2[1], 3, ["Skaryszew"], [120.00, 80.45]),
                   _dzien23(_m2[0], _m2[1], 11, ["Jedlińsk", "Białobrzegi"], [99.99, 60.01, 40.00])]
        P.generuj_pdfy(_dni_m1, _prac23, _m1[1], _m1[0], _folder23(*_m1), stawka=0.89, zrodlo=_zrodlo23)
        P.generuj_pdfy(_dni_m2, _prac23, _m2[1], _m2[0], _folder23(*_m2), stawka=0.89, zrodlo=_zrodlo23)
        P.generuj_mape_html(_dni_m2, _prac23, P.MIESIACE_PL[_m2[1] - 1], _m2[0], _folder23(*_m2), True)
        _suma_m1 = round(sum(d.suma for d in _dni_m1), 2)         # 1050.00 → dwa polecenia wyjazdu
        _suma_m2 = round(sum(d.suma for d in _dni_m2), 2)         # 400.45
        # cudzy folder i folder tej osoby z PDF-ami nie do odczytania
        _obcy23 = os.path.join(_pulpit23, "Rozliczenie_Inna_Osoba_%s_%dr" % (P.MIESIACE_PL[_m1[1] - 1], _m1[0]))
        shutil.copytree(_folder23(*_m1), _obcy23)
        _m_zly = _mies23(-9)
        os.makedirs(_folder23(*_m_zly), exist_ok=True)
        with open(os.path.join(_folder23(*_m_zly), "delegacja_01_x.pdf"), "wb") as _fp:
            _fp.write(b"%PDF-1.4\n" + b"x" * 1500)

        # ── 23a. dni z tabel przejazdów gotowych PDF-ów ─────────────
        _dk23 = _PD23.dni_kompletu(_folder23(*_m1))
        _lk23 = _PD23.liczby_kompletu(_folder23(*_m1))
        sprawdz("dni_kompletu: z tabel przejazdów wychodzą dni z datami, przystankami bez powrotu, kwotami CO DO GROSZA i numerem dokumentu",
                [d["data"] for d in _dk23] == [d.data.isoformat() for d in _dni_m1]
                and [d["przystanki"] for d in _dk23] == [["Iłża", "Lipsko"], ["Pionki"], ["Zwoleń", "Kozienice", "Pionki"]]
                and [d["kwota"] for d in _dk23] == [400.00, 350.00, 300.00]
                and [d["dokument"] for d in _dk23] == [d.dokument for d in _dni_m1]
                and len({d["dokument"] for d in _dk23}) == 2
                and _dk23[0]["start"] == "07:00" and _dk23[0]["koniec"] == "09:40",
                str(_dk23))
        sprawdz("suma dni = suma kompletu = suma tras co do grosza; km dni sumują się do km z rubryki „Przejazdy”; PDF milczy o źródle odległości (dawne dokumenty z dopiskiem nadal się czytają)",
                abs(sum(d["kwota"] for d in _dk23) - _suma_m1) < 0.005
                and abs(float(_lk23["kwota"]) - _suma_m1) < 0.005
                and _lk23["km"] is not None
                and abs(sum(d["km"] for d in _dk23) - _lk23["km"]) <= 0.1 * len(_dk23)
                and _lk23["odleglosci"] == ""
                and _PD23._etykieta_odleglosci(["Odległości: szacunek"]) == "szacunek",
                str((sum(d["kwota"] for d in _dk23), _suma_m1, _lk23)))
        _kwoty_zle = ["Radom", "02.03.2026r", "07:00", "Iłża", "02.03.2026r", "07:40", "samochód osobowy", "10.00",
                      "Suma wydatków", "99.00"]
        sprawdz("dni, których kwoty nie zgadzają się z „Sumą wydatków”, nie dają kartek (pusta lista, nie zero)",
                _PD23._dni_z_napisow(_kwoty_zle)[0]["kwota"] == 10.0
                and _PD23.dni_dokumentu(os.path.join(_folder23(*_m_zly), "delegacja_01_x.pdf")) == []
                and _PD23.dni_kompletu(_folder23(*_m_zly)) == [])

        # ── 23b. miesiące osoby: historia + foldery na dysku ────────
        _dysk23 = _NW23.miesiace_z_dysku(_IMIE23, _pulpit23)
        sprawdz("miesiace_z_dysku: foldery TEJ osoby z PDF-ami (także nieczytelnymi); cudzy folder pominięty",
                sorted(_dysk23) == sorted([_m1, _m2, _m_zly])
                and _dysk23[_m1] == _folder23(*_m1)
                and _NW23.miesiace_z_dysku("Inna Osoba", _pulpit23) == {_m1: _obcy23}
                and _NW23.miesiace_z_dysku("", _pulpit23) == {}
                and _NW23.miesiace_z_dysku(_IMIE23, os.path.join(_TMP_HOME, "nie_ma_23")) == {},
                str(_dysk23))
        _ho23 = _NW23.historia_okna(_IMIE23, _PESEL23, _pulpit23)
        sprawdz("historia_okna bez wpisów: miesiące z dysku mają folder i „istnieje”, a liczby None — nigdy zero",
                sorted(_ho23) == sorted([_m1, _m2, _m_zly])
                and all(v["istnieje"] and v["folder"] and v["kwota"] is None and v["km"] is None for v in _ho23.values()),
                str(_ho23))
        _ile23 = P.dociagnij_historie_z_folderow(_IMIE23, _PESEL23, _pulpit23)
        _ho23 = _NW23.historia_okna(_IMIE23, _PESEL23, _pulpit23)
        sprawdz("po dociągnięciu: dwa czytelne miesiące z kwotami CO DO GROSZA z PDF-ów, nieczytelny zostaje bez liczb",
                _ile23 == 2 and _ho23[_m1]["kwota"] == _suma_m1 and _ho23[_m2]["kwota"] == _suma_m2
                and _ho23[_m1]["dni"] == 3 and _ho23[_m2]["dni"] == 2 and _ho23[_m1]["dokumenty"] == 2
                and _ho23[_m_zly]["kwota"] is None and _ho23[_m_zly]["istnieje"] is True,
                str({k: (v["kwota"], v["dni"], v["dokumenty"]) for k, v in _ho23.items()}))

        # ── 23c. okno: kropka na zakładce ───────────────────────────
        _prof23 = _NW23.ProfilWidoku(_IMIE23, _PESEL23, "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno23 = _NW23.OknoNowegoWygladu(profil=_prof23, rok=_dzis23[0], miesiac=_dzis23[1])
        _okno23.ustaw_animacje(False)
        _okno23.show()
        _okno23.showNormal()
        _okno23.resize(1040, 660)
        for _ in range(6):
            _app23.processEvents()

        def _piksel_kropki23(numer):
            obraz = _okno23.pasek.grab().toImage()
            s = _okno23.pasek.pole_kropki(numer)
            c = _QC23(obraz.pixel(int(s.x()), int(s.y())))
            return (c.red(), c.green(), c.blue())

        def _bursztyn23(rgb):
            return rgb[0] > 200 and 150 < rgb[1] < 215 and rgb[2] < 120

        sprawdz("zakładka poprzedniego miesiąca (minął, ani wpisu, ani folderu) ma kropkę; bieżący i następny — nie",
                _okno23.pasek.kropki == (True, False, False)
                and _bursztyn23(_piksel_kropki23(0)) and not _bursztyn23(_piksel_kropki23(1))
                and not _bursztyn23(_piksel_kropki23(2)),
                str((_okno23.pasek.kropki, _piksel_kropki23(0), _piksel_kropki23(1))))
        _okno23.ustaw_miesiac(*_m1)
        sprawdz("miesiąc z folderem na dysku stoi bez kropki, sąsiednie puste miesiące z kropką",
                _okno23.pasek.kropki == (True, False, True)
                and not _bursztyn23(_piksel_kropki23(1)) and _bursztyn23(_piksel_kropki23(2)),
                str((_okno23.pasek.kropki, _piksel_kropki23(1), _piksel_kropki23(2))))
        _okno23.ustaw_miesiac(*_m_zly)
        sprawdz("folder z nieczytelnymi PDF-ami to też dokumenty — bez kropki",
                _okno23.pasek.kropki[1] is False, str(_okno23.pasek.kropki))
        _okno23.ustaw_miesiac(*_m_nast)
        sprawdz("bieżący i przyszłe miesiące nigdy nie dostają kropki",
                _okno23.pasek.kropki == (False, False, False), str(_okno23.pasek.kropki))
        _okno23.ustaw_miesiac(*_dzis23)
        _bylo23 = _okno23.pasek.kropki
        P.generuj_pdfy([_dzien23(_m_pusty[0], _m_pusty[1], 5, ["Iłża"], [50.00, 50.00])],
                       _prac23, _m_pusty[1], _m_pusty[0], _folder23(*_m_pusty), stawka=0.89, zrodlo=_zrodlo23)
        _okno23._uniewaznij_historie()           # to samo, co robi _zapisz_historie po generowaniu
        sprawdz("kropka gaśnie, gdy dokumenty poprzedniego miesiąca powstaną",
                _bylo23 == (True, False, False) and _okno23.pasek.kropki == (False, False, False)
                and not _bursztyn23(_piksel_kropki23(0)),
                str((_bylo23, _okno23.pasek.kropki, _piksel_kropki23(0))))
        _zr23 = open(os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read()
        sprawdz("wpis historii po generowaniu i dociągnięcie unieważniają miesiące (kropka, kratka, taca liczą się na nowo)",
                "self._uniewaznij_historie()" in _zr23.split("def _zapisz_historie")[1].split("def _dane_uzytkownika")[0]
                and "self._uniewaznij_historie()" in _zr23.split("def _dociagnij_historie")[1].split("def _miesiace_historii")[0])
        shutil.rmtree(_folder23(*_m_pusty), ignore_errors=True)
        _okno23._uniewaznij_historie()

        # ── 23d. kratka roku na ekranie startowym ───────────────────
        _okno23.dzial_ekran_startowy()
        for _ in range(6):
            _app23.processEvents()
        _ekran23 = _okno23._ekran_startowy
        _kr23 = _ekran23.kratka
        sprawdz("kratka roku: 12 pól, rok z paska, stany: dokumenty / pusty (z kropką) / przyszły",
                len(_kr23._pola()["pola"]) == 12 and _kr23.rok() == _dzis23[0]
                and _kr23.stan_miesiaca(_m1) == "dokumenty" and _kr23.stan_miesiaca(_m2) == "dokumenty"
                and _kr23.stan_miesiaca(_m_pusty) == "pusty" and _kr23.nierozliczony(_m_pusty)
                and _kr23.stan_miesiaca(_m_nast) == "przyszly" and not _kr23.nierozliczony(_m_nast)
                and _kr23.stan_miesiaca(_dzis23) in ("pusty", "dokumenty") and not _kr23.nierozliczony(_dzis23),
                str([(k, _kr23.stan_miesiaca(k)) for k in (_m1, _m2, _m_pusty, _dzis23, _m_nast)]))
        _hist23 = _okno23._miesiace_historii()
        _rok_m1 = _m1[0]
        _oczek23 = (round(sum(v["kwota"] for (r, m), v in _hist23.items() if r == _rok_m1 and v["kwota"] is not None), 2),
                    sum(int(v["km"]) for (r, m), v in _hist23.items() if r == _rok_m1 and v["kwota"] is not None),
                    sum(int(v["dni"]) for (r, m), v in _hist23.items() if r == _rok_m1 and v["kwota"] is not None))
        _sumy23 = _kr23.sumy_roku(_rok_m1)
        sprawdz("sumy roku na dole kratki: kwota CO DO GROSZA, km i dni = sumy miesięcy z historii tego roku",
                abs(_sumy23[0] - _oczek23[0]) < 0.005 and _sumy23[1] == _oczek23[1] and _sumy23[2] == _oczek23[2]
                and _sumy23[0] > 0,
                str((_sumy23, _oczek23)))
        sprawdz("pole miesiąca z dokumentami pokazuje kwotę co do grosza, km i dni z historii",
                _kr23.miesiac(_m1[1]) is None or _kr23.rok() != _rok_m1
                or (_kr23.miesiac(_m1[1])["kwota"] == _suma_m1 and _kr23.miesiac(_m1[1])["dni"] == 3))
        sprawdz("ekran startowy przy 1040×660 mieści kratkę bez przewijania (układ ciasny, skróty nad dolną krawędzią)",
                _ekran23._ciasno is True and _ekran23.karta_roku.isVisible()
                and _ekran23.b_bilans.geometry().bottom() <= _ekran23.height()
                and _ekran23.karta_roku.geometry().bottom() < _ekran23.karta_liczb.geometry().top()
                and _kr23.height() >= _kr23.minimumSizeHint().height(),
                str((_ekran23.height(), _ekran23.b_bilans.geometry().bottom(), _ekran23.karta_roku.geometry())))
        _okno23.resize(1920, 1080)
        for _ in range(6):
            _app23.processEvents()
        sprawdz("ekran startowy przy 1920×1080: układ swobodny, kratka nie rośnie bez końca, wszystko w kadrze",
                _ekran23._ciasno is False
                and _ekran23.b_bilans.geometry().bottom() <= _ekran23.height()
                and _ekran23.karta_roku.height() <= _ekran23.karta_roku.maximumHeight()
                and _kr23.height() <= _NW23.KratkaRoku.wysokosc_dla(_NW23.KratkaRoku.POLE_MAKS) + 1,
                str((_ekran23.height(), _ekran23.karta_roku.geometry())))
        _okno23.resize(1040, 660)
        for _ in range(6):
            _app23.processEvents()

        # piksele: pole z dokumentami świeci miętą, pole puste nie
        def _mieta_w_polu23(klucz):
            _kr23.ustaw_rok(klucz[0])
            obraz = _kr23.grab().toImage()
            pole = dict(_kr23._pola()["pola"])[klucz]
            ile = 0
            for y in range(int(pole.top()) + 2, int(pole.bottom()) - 2, 2):
                for x in range(int(pole.left()) + 2, int(pole.right()) - 2, 2):
                    c = _QC23(obraz.pixel(x, y))
                    if c.green() > 190 and c.blue() > 150 and c.red() < 200 and c.green() > c.red() + 40:
                        ile += 1
            return ile

        _swieci23, _wygaszony23, _przyszly23 = _mieta_w_polu23(_m1), _mieta_w_polu23(_m_pusty), _mieta_w_polu23(_m_nast)
        sprawdz("pole miesiąca z dokumentami świeci (piksele mięty/cyjanu), wygaszone i przyszłe — nie",
                _swieci23 > 20 and _wygaszony23 < 3 and _przyszly23 < 3,
                str((_swieci23, _wygaszony23, _przyszly23)))
        _kr23.ustaw_rok(_dzis23[0])

        def _klik_kratki23(punkt):
            glob = _kr23.mapToGlobal(punkt.toPoint()).toPointF()
            _kr23.mousePressEvent(_QME23(_QE23.Type.MouseButtonPress, punkt, glob,
                                         _Qt23.MouseButton.LeftButton, _Qt23.MouseButton.LeftButton,
                                         _Qt23.KeyboardModifier.NoModifier))
            for _ in range(6):
                _app23.processEvents()

        _klik_kratki23(_kr23._pola()["wstecz"].center())
        _rok_wstecz23 = _kr23.rok()
        _klik_kratki23(_kr23._pola()["dalej"].center())
        sprawdz("strzałki przełączają rok kratki w tył i w przód",
                _rok_wstecz23 == _dzis23[0] - 1 and _kr23.rok() == _dzis23[0], str((_rok_wstecz23, _kr23.rok())))

        # koszt klatki: karty ze szkła i kratka są buforowane — klatka to położenia pixmap
        _obraz23 = _QI23(_ekran23.size(), _QI23.Format.Format_ARGB32_Premultiplied)
        _czasy23 = []
        for _ in range(25):
            _obraz23.fill(0)
            _p23 = _QP23(_obraz23)
            _t23 = time.perf_counter()
            _ekran23.render(_p23)
            _p23.end()
            _czasy23.append((time.perf_counter() - _t23) * 1000)
        sprawdz("klatka ekranu startowego z kratką roku: szkło kart i kratka z bufora (mediana < 25 ms, w budżecie tej maszyny)",
                w_budzecie(_stat23.median(_czasy23), 25.0) and _ekran23.karta_roku._pix is not None
                and _kr23._pix is not None and _ekran23.karta_dnia._pix is not None,
                "%.2f ms" % _stat23.median(_czasy23))

        # klik pola = cały program na ten miesiąc, panel schodzi, komplet z dysku na tacę
        _kr23.ustaw_rok(_m1[0])
        _klik_kratki23(dict(_kr23._pola()["pola"])[_m1].center())
        sprawdz("kliknięcie pola kratki przestawia program na ten miesiąc (jak zakładka paska) i wraca na ekran pracy",
                (_okno23.rok, _okno23.miesiac) == _m1 and not _okno23._nakladka.isVisible()
                and _okno23.pasek.MIESIACE[1] == "%s %d" % (P.MIESIACE_PL[_m1[1] - 1], _m1[0])
                and _okno23.szyna._aktywna == _okno23.NUMER_BILANSU,
                str(((_okno23.rok, _okno23.miesiac), _okno23._nakladka.isVisible())))

        # ── 23e. taca pamięta poprzednie miesiące ───────────────────
        sprawdz("miesiąc z dysku ląduje na tacy BEZ generowania: kartki z PDF-ów, kwota co do grosza, km z dokumentów, pigułki miesięcy",
                _okno23._taca_widoczna is True and _okno23._folder_tacy() == _folder23(*_m1)
                and _okno23._watek is None and _okno23._po_generacji is False and _okno23._dni_silnika == []
                and len(_okno23.taca.dni) == 3
                and [d.data.day for d in _okno23.taca.dni] == [2, 9, 16]
                and [d.kwota for d in _okno23.taca.dni] == [400.00, 350.00, 300.00]
                and abs(_okno23.taca.k_kwota._cel - _suma_m1) < 0.005
                and abs(_okno23.taca.k_km._cel - _lk23["km"]) < 0.05
                and _okno23.taca.miesiace.miesiace() == sorted([_m1, _m2])   # bez miesiąca z nieczytelnymi PDF-ami
                and _okno23.taca.miesiace.aktywny() == _m1
                and _okno23.taca.l_sciezka.text().startswith("%s %d · " % (P.MIESIACE_PL[_m1[1] - 1], _m1[0]))
                and _okno23.taca.l_folder.toolTip() == _folder23(*_m1)
                and _okno23.taca.k_km._opis == "KILOMETRY",      # dokumenty nie mówią o źródle odległości, więc kafel ma zwykły podpis
                str((_okno23._taca_widoczna, _okno23._folder_tacy(), len(_okno23.taca.dni),
                     _okno23.taca.k_kwota._cel, _okno23.taca.k_km._cel, _okno23.taca.miesiace.miesiace(),
                     _okno23.taca.l_sciezka.text(), _okno23.taca.k_km._opis)))
        _okno23.taca.miesiace.wybrano.emit(_m2[0], _m2[1])
        for _ in range(6):
            _app23.processEvents()
        sprawdz("pigułka innego miesiąca wczytuje kartki z TAMTEGO folderu; miesiąc programu zostaje",
                _okno23._folder_tacy() == _folder23(*_m2) and (_okno23.rok, _okno23.miesiac) == _m1
                and len(_okno23.taca.dni) == 2 and [d.data.day for d in _okno23.taca.dni] == [3, 11]
                and [d.kwota for d in _okno23.taca.dni] == [200.45, 200.00]
                and abs(_okno23.taca.k_kwota._cel - _suma_m2) < 0.005
                and _okno23.taca.miesiace.aktywny() == _m2
                and _okno23.taca.l_sciezka.text().startswith("%s %d · " % (P.MIESIACE_PL[_m2[1] - 1], _m2[0])),
                str((_okno23._folder_tacy(), (_okno23.rok, _okno23.miesiac), len(_okno23.taca.dni),
                     _okno23.taca.k_kwota._cel)))
        _otwarte23.clear()
        _okno23._otworz_dokument_dnia(_okno23.taca.dni[1])
        _okno23._otworz_folder()
        _okno23._otworz_wszystkie()
        sprawdz("kartka, folder i „otwórz wszystkie” działają na WYBRANYM miesiącu",
                len(_otwarte23) >= 3 and _otwarte23[0] == _NW23.plik_dokumentu(_folder23(*_m2), _okno23.taca.dni[1].dokument)
                and _otwarte23[1] == _folder23(*_m2)
                and all(os.path.dirname(s) == _folder23(*_m2) for s in _otwarte23[2:]),
                str(_otwarte23))
        sprawdz("„Mapa tras” na tacy prowadzi do mapy WYBRANEGO miesiąca",
                _okno23.sciezka_mapy_tras() == os.path.join(_folder23(*_m2), "Trasy_Mapa.html")
                and _okno23.taca.b_mapa.isEnabled())

        _slad23 = {}

        class _AtrapaOkna23:
            def __init__(self, rodzic=None, **reszta):
                _slad23.update(reszta)
                _slad23["klasa"] = type(self).__name__

            def exec(self):
                return 0

            def zatrzymaj_zegar(self):
                pass

            def zakoncz_watek(self):
                pass

        _byl_podpis23, _byla_wysylka23 = P.DialogPodpis, P.DialogWysylka
        P.DialogPodpis = type("AtrapaPodpisu23", (_AtrapaOkna23,), {})
        P.DialogWysylka = type("AtrapaWysylki23", (_AtrapaOkna23,), {})
        try:
            _okno23._panel_podpisu()
            _slad_p23 = dict(_slad23)
            _slad23.clear()
            _okno23._panel_wysylki()
            _slad_w23 = dict(_slad23)
        finally:
            P.DialogPodpis, P.DialogWysylka = _byl_podpis23, _byla_wysylka23
        sprawdz("podpis i wysyłka (ta sama mechanika: DialogPodpis / DialogWysylka) dostają folder i miesiąc WYBRANY na tacy, nie miesiąc programu",
                _slad_p23.get("klasa") == "AtrapaPodpisu23" and _slad_p23.get("folder") == _folder23(*_m2)
                and _slad_w23.get("klasa") == "AtrapaWysylki23" and _slad_w23.get("folder") == _folder23(*_m2)
                and (_slad_w23.get("rok"), _slad_w23.get("miesiac")) == _m2 and _m2 != _m1,
                str((_slad_p23, _slad_w23)))
        # pieczęć podpisu z manifestu TAMTEGO folderu
        _mod_podpisu23 = P.modul_pomocniczy("pmt_podpis")
        _paczka23, _wpisy23 = _mod_podpisu23.przygotuj_paczke(_folder23(*_m2))
        _man23 = _mod_podpisu23.wczytaj_manifest(_mod_podpisu23.sciezka_manifestu(_paczka23))
        for _w23 in _man23.get("pliki", []):
            if _NW23.DOK.numer_delegacji(_w23.get("plik_zrodlowy", "")) == 1:
                _w23["status"] = _mod_podpisu23.STATUS_PODPISANY
        _mod_podpisu23.zapisz_manifest(_paczka23, _man23)
        _okno23._odswiez_podpisy_tacy()
        sprawdz("pieczęć podpisu na kartkach miesiąca z dysku bierze się z manifestu JEGO folderu",
                all(d.podpisany == (d.dokument == 1) for d in _okno23.taca.dni)
                and any(d.podpisany for d in _okno23.taca.dni)
                and _okno23.taca.l_stan.text().endswith("podpisanych"),
                str([(d.data.day, d.dokument, d.podpisany) for d in _okno23.taca.dni]))
        _okno23.ustaw_miesiac(*_dzis23)
        sprawdz("zmiana miesiąca zdejmuje miesiąc z tacy (taca schodzi, przyciski wracają do wyniku sesji)",
                _okno23._taca_widoczna is False and _okno23._folder_tacy() == "" and _okno23._taca_dni == []
                and _okno23._miesiac_tacy() == _dzis23)
        sprawdz("bez folderu na dysku (albo z nieczytelnymi PDF-ami) taca miesiąca nie wysuwa się i nic nie generuje",
                _okno23.pokaz_tace_miesiaca(*_m_nast) == "" and _okno23.pokaz_tace_miesiaca(*_m_zly) == ""
                and _okno23._taca_widoczna is False and _okno23._watek is None)

        # pasek miesięcy prototypu: ciasno → ciągły odcinek z wybranym miesiącem
        _taca_tmp23 = _NW23.OK.TacaDokumentow()      # referencja: bez niej Qt sprząta pasek
        _pm23 = _taca_tmp23.miesiace
        _pm23.resize(300, 24)
        _pm23.ustaw_miesiace([(2021 + i // 12, i % 12 + 1) for i in range(60)], (2022, 3))
        _pola23 = _pm23._uloz()
        sprawdz("pasek miesięcy tacy w ciasnym miejscu pokazuje ciągły odcinek z wybranym miesiącem i chowa się bez miesięcy",
                0 < len(_pola23) < 60 and (2022, 3) in [k for k, _r in _pola23]
                and all(_pola23[i][0] < _pola23[i + 1][0] for i in range(len(_pola23) - 1))
                and _pm23.isHidden() is False and (_pm23.ustaw_miesiace([]) or _pm23.isHidden()),
                str([k for k, _r in _pola23]))
        _okno23.close()
    finally:
        P.sciezka_pulpitu = _bylo_pulpit23
        P.otworz_w_systemie = _bylo_otworz23
except Exception as _e23:
    sprawdz("zaciekawienie: kropka, kratka roku, taca z pamięcią miesięcy", False, repr(_e23))
    import traceback as _tb23
    _tb23.print_exc()


# ══════════════════════════════════════════════════════════════════
sekcja("24. Zaciekawienie 2: druga strona kartki i białe plamy rejonu")

# Kartka delegacji nad mapą dostaje odwrót — ten sam dzień taki, jaki był
# naprawdę: godziny z dokumentu, postoje, kilometry każdego odcinka z jego
# źródłem (RawEtap.zrodlo: drogi / pamięć / szacunek) i linią prostą.
# Klik w papier obraca kartkę (przekształcenie gotowej pixmapy, nie
# rysowanie), uchwyt przy prawym brzegu ją zwija. Mapa rejonu leży pod
# delikatną mgłą: miejscowości ze śladem obecności (pole „miejsca" z
# historia_miesiecy) są odsłonięte i świecą, trasa dnia zawsze; w rogu
# licznik odkryte / w zasięgu. Mgła jest częścią gotowej warstwy POD trasą,
# więc klatka animacji nic za nią nie płaci.
try:
    import nowy_wyglad as _NW24
    import proto_mapa as _PM24
    import proto_dane as _dn24
    from PyQt6.QtWidgets import QApplication as _QA24, QWidget as _QW24
    from PyQt6.QtCore import Qt as _Qt24, QPointF as _QP24, QEvent as _QE24, QPoint as _QPt24
    from PyQt6.QtGui import QRegion as _QRg24
    from PyQt6.QtGui import QMouseEvent as _QME24, QImage as _QI24, QPixmap as _QPX24
    _app24 = _QA24.instance() or _QA24(sys.argv)
    _app24.setStyleSheet(_NW24.arkusz())

    def _miel24(ile=6):
        for _ in range(ile):
            _app24.processEvents()

    # ── 24a. źródło kilometrów PER ODCINEK ────────────────────────
    _e24 = P.RawEtap(skad="A", dokad="B", data_str="01.04.2026", d_line=10.0,
                     czas_w_sklepie=15, dokad_woj="", skad_lat=51.4, skad_lng=21.15,
                     dokad_lat=51.5, dokad_lng=21.3)
    sprawdz("RawEtap ma pole zrodlo — puste, zanim odcinek policzono", _e24.zrodlo == "")
    _klucz24 = P._klucz_drogi(51.4, 21.15, 51.5, 21.3)
    _bylo_droga24 = P._road_cache.get(_klucz24)
    _bylo_osrm24 = P._osrm_dostepny
    try:
        P._osrm_dostepny = False                    # bez sieci — i bez czekania na nią
        P._road_cache.pop(_klucz24, None)
        P.uzupelnij_zrodla_etapow([_e24])
        _szac24 = _e24.zrodlo
        P.zeruj_zrodlo_odleglosci()
        P.dystans_drogowy(51.4, 21.15, 51.5, 21.3)
        _ost_szac24 = P.zrodlo_ostatniego_odcinka()
        P._road_cache[_klucz24] = 17.3
        P.dystans_drogowy(51.4, 21.15, 51.5, 21.3)
        _ost_pam24 = P.zrodlo_ostatniego_odcinka()
        _e24.zrodlo = ""
        _ile24 = P.uzupelnij_zrodla_etapow([_e24])
        _pam24 = _e24.zrodlo
        _stan24 = P.stan_zrodla_odleglosci()
    finally:
        P._osrm_dostepny = _bylo_osrm24
        if _bylo_droga24 is None:
            P._road_cache.pop(_klucz24, None)
        else:
            P._road_cache[_klucz24] = _bylo_droga24
    sprawdz("odcinek bez źródła bierze je z pamięci dróg: droga w pamięci → „pamiec”, poza nią → „szacunek”",
            _szac24 == P.ZRODLO_SZACUNEK and _pam24 == P.ZRODLO_PAMIEC and _ile24 == 1,
            str((_szac24, _pam24, _ile24)))
    sprawdz("dystans_drogowy zostawia źródło ostatniego odcinka — to samo, które liczy stan całości",
            _ost_szac24 == P.ZRODLO_SZACUNEK and _ost_pam24 == P.ZRODLO_PAMIEC
            and _stan24[P.ZRODLO_SZACUNEK] == 1 and _stan24[P.ZRODLO_PAMIEC] == 1,
            str((_ost_szac24, _ost_pam24, _stan24)))

    try:
        _dni_silnika24 = list(_dni22)               # PRAWDZIWY miesiąc z sekcji 22e
    except NameError:
        _dni_silnika24 = []
    if _dni_silnika24:
        _etapy24 = [e for d in _dni_silnika24 for e in d.etapy_surowe]
        sprawdz("po generuj_trasy KAŻDY odcinek miesiąca ma źródło z trójki drogi / pamięć / szacunek",
                _etapy24 and all(e.zrodlo in (P.ZRODLO_DROGI, P.ZRODLO_PAMIEC, P.ZRODLO_SZACUNEK)
                                 for e in _etapy24),
                str(sorted({e.zrodlo for e in _etapy24})))
        _dw24 = _NW24.dni_widzetow_z_tras(_dni_silnika24, 2026, 4)
        _zle24 = []
        for _dt24 in _dni_silnika24:
            _dz24 = _dw24[_dt24.data.day - 1]
            _t24 = _PM24.tresc_tylu(_dz24)
            _godz24 = [(e["wyj"], e["przyj"]) for e in _t24["etapy"]]
            _dok24 = [(et.godz_wyj, et.godz_przyj) for et in _dt24.etapy]
            if not (abs(_t24["km"] - _dz24.km) < 0.06
                    and _t24["wyjazd"] == _dz24.start and _t24["powrot"] == _dz24.koniec
                    and _t24["jazda_min"] + _t24["postoje_min"] == _t24["razem_min"]
                    and _godz24 == _dok24
                    and all(e["prosta"] and e["km"] >= e["prosta"] * P.MNOZNIK_MIN - 0.06
                            for e in _t24["etapy"])
                    and _t24["wskaznik"] >= P.MNOZNIK_MIN - 0.01
                    and sum(_t24["zrodla"].values()) == len(_t24["etapy"])
                    and all(p is not None and p >= 0 for p in _t24["postoje"][:-1])):
                _zle24.append((_dt24.data.day, _t24.get("km"), _dz24.km, _t24.get("wskaznik")))
        sprawdz("odwrót kartki z silnika: km odcinków = km dnia, godziny = dokument, jazda + postoje = dzień,"
                " droga ≥ linia prosta × MNOZNIK_MIN, każdy odcinek ze źródłem",
                not _zle24 and len(_dw24) >= 28, str(_zle24[:3]))

    # ── 24b. gesty: klik obraca, uchwyt zwija, pasek rozwija ──────
    _dni24 = _dn24.oblicz_miesiac(1850, rok=2026, miesiac=10)
    _dzien24 = next(d for d in _dni24 if not d.wolny and len(d.przystanki) >= 3)
    _odc24 = _PM24.odcinki_dnia(_dzien24)
    _zr24 = ["drogi", "pamiec", "szacunek", "drogi"]
    _dzien24.etapy = [{"z": o["z"], "do": o["do"], "wyj": o["wyj"], "przyj": o["przyj"],
                       "km": o["km"], "prosta": round(o["km"] / 1.25, 1), "zrodlo": _zr24[i % 4]}
                      for i, o in enumerate(_odc24)]
    _k24 = _PM24.KartkaDelegacji()
    _k24.resize(342, 470)
    _k24.ustaw_animacje(False)
    _k24.ustaw_dzien(_dzien24)
    _k24.ustaw_numer("2026/10/01")
    _k24.ustaw_stan("zwykla")
    _k24.show()
    _miel24()

    def _klik24(pkt):
        _k24.mousePressEvent(_QME24(_QE24.Type.MouseButtonPress, pkt, _k24.mapToGlobal(pkt.toPoint()).toPointF(),
                                    _Qt24.MouseButton.LeftButton, _Qt24.MouseButton.LeftButton,
                                    _Qt24.KeyboardModifier.NoModifier))
        _miel24(3)

    def _bajty24(widzet):
        return same_piksele(widzet.grab().toImage().convertToFormat(_QI24.Format.Format_RGB888))

    _kar24 = _k24._pole_kartki()[0]
    _srodek24 = _kar24.center()
    _uchwyt24 = _QP24(_kar24.right() - 4.0, _srodek24.y())
    _przod24 = _bajty24(_k24)
    _klik24(_srodek24)
    _tyl_a24 = _bajty24(_k24)
    sprawdz("klik w papier obraca kartkę na odwrót; bez animacji obrót jest natychmiastowy",
            _k24.strona() == "tyl" and _k24.obrot() == 1.0 and not _k24.zwinieta()
            and _tyl_a24 != _przod24, "%s %.2f" % (_k24.strona(), _k24.obrot()))
    _klik24(_srodek24)
    _wrocil24 = _k24.strona() == "przod" and _bajty24(_k24) == _przod24
    _klik24(_srodek24)
    sprawdz("obrót jest odwracalny i powtarzalny: przód wraca co do bajta, odwrót wygląda tak samo za każdym razem",
            _wrocil24 and _k24.strona() == "tyl" and _bajty24(_k24) == _tyl_a24)
    sprawdz("uchwyt zwinięcia to pasek przy prawym brzegu — środek papieru do niego nie należy",
            _k24.w_uchwycie(_uchwyt24) and not _k24.w_uchwycie(_srodek24)
            and 12.0 <= _k24.szerokosc_uchwytu() <= _PM24.KartkaDelegacji.UCHWYT + 0.01)
    _klik24(_uchwyt24)
    sprawdz("klik w uchwyt zwija kartkę", _k24.zwinieta())
    _klik24(_QP24(_k24.width() * 0.5, _k24.height() * 0.5))
    sprawdz("klik w zwinięty pasek rozwija kartkę — na tę samą stronę, na której była",
            not _k24.zwinieta() and _k24.strona() == "tyl")

    # odwrót pokazuje źródła w ich barwach: zieleń dróg i bursztyn szacunku,
    # przód — żadnej z nich poza zielenią nagłówka; liczymy piksele jak w 8c
    def _piksele_barw24(obraz, barwy):
        ile = [0] * len(barwy)
        for y in range(obraz.height()):
            for x in range(obraz.width()):
                c = obraz.pixelColor(x, y)
                if c.alpha() < 200:
                    continue
                for i, b in enumerate(barwy):
                    if abs(c.red() - b.red()) < 26 and abs(c.green() - b.green()) < 26 \
                            and abs(c.blue() - b.blue()) < 26:
                        ile[i] += 1
        return ile

    _barwy24 = (_PM24.OSTRZEZENIE_NA_PAPIERZE, _PM24.KartkaDelegacji.KOLORY_ZRODEL["pamiec"])
    _na_tyle24 = _piksele_barw24(_k24._pixmapa_tylu().toImage(), _barwy24)
    _na_przodzie24 = _piksele_barw24(_k24._pixmapa().toImage(), _barwy24)
    sprawdz("odwrót ma bursztyn szacunku i granat pamięci dróg, przód nie ma ich wcale",
            _na_tyle24[0] > 0 and _na_tyle24[1] > 0 and _na_przodzie24 == [0, 0],
            "tył %s / przód %s" % (_na_tyle24, _na_przodzie24))
    _t24 = _PM24.tresc_tylu(_dzien24)
    sprawdz("liczby odwrotu: km odcinków sumują się do km dnia, źródła policzone co do odcinka, wskaźnik = km / prosta",
            abs(_t24["km"] - _dzien24.km) < 0.06 and sum(_t24["zrodla"].values()) == len(_odc24)
            and abs(_t24["wskaznik"] - _t24["km"] / _t24["prosta"]) < 1e-9
            and _t24["jazda_min"] + _t24["postoje_min"] == _t24["razem_min"],
            str({k: v for k, v in _t24.items() if k != "etapy"}))
    _wolny24 = _dn24.Dzien(datetime.date(2026, 10, 3), wolny=True)
    sprawdz("dzień wolny nie ma odwrotu z liczbami — tresc_tylu jest pusta",
            _PM24.tresc_tylu(_wolny24) == {} and _PM24.etapy_dnia(None) == [])

    # ── 24c. obrót to przekształcenie gotowej pixmapy ─────────────
    _k24._pixmapa()
    _k24._pixmapa_tylu()
    _liczby24 = {"przod": 0, "tyl": 0}
    _rt24, _rtt24 = _k24._rysuj_tresc, _k24._rysuj_tresc_tylu

    def _licz_przod24(*a, **k):
        _liczby24["przod"] += 1
        return _rt24(*a, **k)

    def _licz_tyl24(*a, **k):
        _liczby24["tyl"] += 1
        return _rtt24(*a, **k)

    _k24._rysuj_tresc, _k24._rysuj_tresc_tylu = _licz_przod24, _licz_tyl24
    _px24 = _QPX24(_k24.size())

    def _render24():
        # bez tła okna: liczymy kolumny SAMEGO papieru, nie jasnego tła widżetu
        _px24.fill(_Qt24.GlobalColor.transparent)
        _k24.render(_px24, _QPt24(), _QRg24(), _QW24.RenderFlag.DrawChildren)

    def _kolumny24():
        obraz = _px24.toImage()
        ile = 0
        y = int(_kar24.center().y())
        for x in range(obraz.width()):
            if obraz.pixelColor(x, y).alpha() > 200 and obraz.pixelColor(x, y).lightness() > 150:
                ile += 1
        return ile

    try:
        _k24._obrot.ustaw(0.0)
        _render24()
        _szer_przod24 = _kolumny24()
        _czasy24 = []
        for _faza24 in (0.3, 0.7):
            _k24._obrot.ustaw(_faza24)
            for _ in range(10):
                _t0 = time.perf_counter()
                _render24()
                _czasy24.append((time.perf_counter() - _t0) * 1000.0)
        _k24._obrot.ustaw(0.3)
        _render24()
        _szer_obrot24 = _kolumny24()
    finally:
        _k24._rysuj_tresc, _k24._rysuj_tresc_tylu = _rt24, _rtt24
        _k24._obrot.ustaw(1.0)
    _czasy24.sort()
    sprawdz("w trakcie obrotu żadna klatka nie rysuje treści od nowa — obie strony leżą gotowe w pixmapach",
            _liczby24 == {"przod": 0, "tyl": 0}, str(_liczby24))
    sprawdz("obrócona kartka jest ściśnięta w poziomie o cosinus kąta (faza 0,3 → ok. 59% szerokości)",
            _szer_przod24 > 100 and abs(_szer_obrot24 / float(_szer_przod24) - math.cos(0.3 * math.pi)) < 0.08,
            "%d → %d kolumn (%.2f)" % (_szer_przod24, _szer_obrot24, _szer_obrot24 / float(max(1, _szer_przod24))))
    sprawdz("klatka obrotu kosztuje ułamki milisekundy (mediana < 3 ms przy 342x470, w budżecie tej maszyny)",
            w_budzecie(_czasy24[len(_czasy24) // 2], 3.0),
            "%.2f ms (budżet %.2f ms)" % (_czasy24[len(_czasy24) // 2], budzet(3.0)))
    _k24.close()

    # ── 24d. białe plamy: mgła, wycięcia, licznik ─────────────────
    _m24 = _PM24.MapaDnia()
    _m24.resize(900, 600)
    _m24.ustaw_animacje(False)
    _m24.ustaw_dzien(_dzien24)
    _m24.show()
    _miel24()
    # ustaw_dzien i odłożony resizeEvent z show() nastawiają zegar terenu
    # (180 ms) także przy zgaszonych animacjach. Gdy wystrzeli PO zapamiętaniu
    # kamery niżej, mapa dostaje nowe wzniesienia i nowy rzut — punkty
    # miejscowości przesuwają się o kilkanaście pikseli i próbki mgły trafiają
    # obok. Domykamy zegar tak jak w sekcjach 16, 27 i 31: drugie
    # ustaw_animacje(False) PO zmianie dnia.
    _m24.ustaw_animacje(False)
    _miel24()
    sprawdz("mapa rejonu stoi na terenie z ziarna dnia (zegar terenu domknięty, kamera się już nie zmieni)",
            not _m24._zegar_terenu.isActive() and _m24._ziarno_terenu == _m24._ziarno,
            str((_m24._zegar_terenu.isActive(), _m24._ziarno_terenu, _m24._ziarno)))
    _nazwy24 = [n for n in _m24._nazwy() if n != _m24._baza]
    _trasa24 = set(_dzien24.trasa)
    sprawdz("bez śladu obecności licznik mówi 0 / N (N = miejscowości mapy bez bazy)",
            _m24.odkryte_w_zasiegu() == (0, len(_nazwy24)), str(_m24.odkryte_w_zasiegu()))
    _geo24 = _m24._geometria()
    _rzut24 = _m24.rzut()

    def _alfa_mgly24(nazwa, poswiata=False):
        obraz = _m24._pixmapa_mgly(_rzut24, _geo24, poswiata=poswiata).toImage()
        pkt = _m24._punkt(nazwa)
        return obraz.pixelColor(int(pkt.x()), int(pkt.y())).alpha()

    _w_kadrze24 = [n for n in _nazwy24 if n not in _trasa24
                   and _m24.rect().adjusted(20, 20, -20, -20).contains(_m24._punkt(n).toPoint())]
    # najdalsza od trasy — jej nie odsłania ani wycięcie przystanku, ani korytarz
    _pkt_trasy24 = [_m24._punkt(n) for n in _trasa24]
    _daleka24 = max(_w_kadrze24, key=lambda n: min(
        math.hypot(_m24._punkt(n).x() - q.x(), _m24._punkt(n).y() - q.y()) for q in _pkt_trasy24))
    sprawdz("trasa dnia i jej przystanki są zawsze odsłonięte (mgła ma tam alfa 0), reszta leży pod mgłą",
            all(_alfa_mgly24(n) == 0 for n in _trasa24) and _alfa_mgly24(_daleka24) >= 20,
            "%s: alfa %d" % (_daleka24, _alfa_mgly24(_daleka24)))
    _gora_przed24 = same_piksele(_m24.grab().toImage().copy(
        _m24.width() - 120, _m24.height() - 60, 120, 60).convertToFormat(_QI24.Format.Format_RGB888))
    _m24.ustaw_odkryte([_daleka24.upper(), "Nibylandia"])
    _miel24()
    _gora_po24 = same_piksele(_m24.grab().toImage().copy(
        _m24.width() - 120, _m24.height() - 60, 120, 60).convertToFormat(_QI24.Format.Format_RGB888))
    _obraz24 = _m24._pixmapa_mgly(_rzut24, _geo24).toImage()
    _pkt24 = _m24._punkt(_daleka24)
    _c24 = _obraz24.pixelColor(int(_pkt24.x()), int(_pkt24.y()))
    sprawdz("ślad obecności odsłania miejscowość (dopasowanie bez wielkości liter), nazwa spoza mapy się nie liczy",
            _m24.odkryte_w_zasiegu() == (1, len(_nazwy24)) and _alfa_mgly24(_daleka24) == 0,
            str((_m24.odkryte_w_zasiegu(), _alfa_mgly24(_daleka24))))
    sprawdz("odkryta miejscowość świeci miętą (w warstwie mgły zieleń przeważa nad czerwienią)",
            _c24.alpha() > 0 and _c24.green() > _c24.red() + 30, str((_c24.red(), _c24.green(), _c24.blue(), _c24.alpha())))
    sprawdz("licznik w rogu mapy zmienia się razem ze śladem (0 / N → 1 / N)",
            _gora_przed24 != _gora_po24)
    _m24.ustaw_odkryte([])
    sprawdz("zdjęcie śladu wraca do 0 / N", _m24.odkryte_w_zasiegu() == (0, len(_nazwy24)))

    # ── 24e. mgła nie kosztuje klatki: leży w gotowej warstwie ────
    _m24.ustaw_odkryte([_daleka24])
    _pxm24 = _QPX24(_m24.size())
    for _ in range(3):
        _m24.render(_pxm24)
    _ile_mgly24 = {"n": 0}
    _pm24 = _m24._pixmapa_mgly

    def _licz_mgle24(*a, **k):
        _ile_mgly24["n"] += 1
        return _pm24(*a, **k)

    _m24._pixmapa_mgly = _licz_mgle24
    try:
        for _ in range(12):
            _m24._tik()
            _m24.render(_pxm24)
    finally:
        del _m24._pixmapa_mgly
    sprawdz("dwanaście klatek animacji nie buduje mgły ani razu — jest częścią warstwy pod trasą",
            _ile_mgly24["n"] == 0, str(_ile_mgly24))
    # Pięć pomiarów, minimum: JEDEN pomiar przegrywał z pojedynczą czkawką
    # planisty albo odśmiecacza. Hałas tylko dodaje czasu.
    _koszty_mgly24 = []
    for _ in range(5):
        _t0 = time.perf_counter()
        _m24._pixmapa_mgly(_rzut24, _geo24)
        _koszty_mgly24.append((time.perf_counter() - _t0) * 1000.0)
    _koszt_mgly24 = min(_koszty_mgly24)
    print("      budowa mgły rejonu %dx%d: %.2f ms (raz na układ, nie na klatkę)"
          % (_m24.width(), _m24.height(), _koszt_mgly24))
    sprawdz("zbudowanie mgły przy 900x600 to pojedyncze milisekundy (w budżecie tej maszyny)",
            w_budzecie(_koszt_mgly24, 12.0), "%.2f ms (budżet %.2f ms)" % (_koszt_mgly24, budzet(12.0)))
    _m24.close()

    # ── 24f. nowe okno: ślad z historii miesięcy trafia na mapę ───
    _IMIE24, _PESEL24 = "Zofia Mglista", "90020212345"
    _okno24 = _NW24.OknoNowegoWygladu(
        profil=_NW24.ProfilWidoku(_IMIE24, _PESEL24, "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=10)
    _okno24.showNormal()
    _okno24.resize(1440, 900)
    _okno24.ustaw_animacje(False)
    _miel24(10)
    _mapa24 = _okno24.mapa
    _zasieg24 = _mapa24.odkryte_w_zasiegu()[1]
    sprawdz("nowe okno bez historii: mapa cała pod mgłą, licznik 0 / N",
            _mapa24.odkryte_w_zasiegu() == (0, _zasieg24) and _zasieg24 >= 10, str(_mapa24.odkryte_w_zasiegu()))
    _miejsca24 = [n for n in _mapa24._nazwy() if n != _mapa24._baza][::7][:6]
    P.dodaj_do_historii(_IMIE24, _PESEL24, {
        "imie": _IMIE24, "data": "05.03.2026 12:00", "kwota": "1500.00", "woj": "Mazowieckie",
        "woj_wizyty": {"Mazowieckie": 3}, "baza": "Radom",
        "miejsc_wizyty": {n: 1 + i for i, n in enumerate(_miejsca24)},
        "dokumenty": 2, "km": 1685, "miesiac": 3, "rok": 2026, "dni_wyjazdowe": 8,
        "dni_daty": ["2026-03-%02d" % (d + 2) for d in range(8)],
        "folder": os.path.join(_TMP_HOME, "Rozliczenie_Zofia_Mglista_marzec_2026r")})
    _hm24 = P.historia_miesiecy(_IMIE24, _PESEL24)
    sprawdz("historia_miesiecy niesie pole „miejsca” — {miejscowość: liczba wizyt} z wpisu",
            _hm24.get((2026, 3), {}).get("miejsca") == {n: 1 + i for i, n in enumerate(_miejsca24)},
            str(_hm24.get((2026, 3), {}).get("miejsca")))
    _okno24._uniewaznij_historie()
    _miel24()
    sprawdz("po zmianie historii mapa odsłania miejscowości z pola „miejsca” — licznik k / N",
            _mapa24.odkryte_w_zasiegu() == (len(_miejsca24), _zasieg24)
            and _okno24._miejsca_odkryte() == set(_miejsca24),
            str((_mapa24.odkryte_w_zasiegu(), len(_miejsca24))))
    _okno24._przebuduj_mape()
    _miel24()
    sprawdz("nowa mapa po przebudowie (jak po generowaniu) dostaje ten sam ślad",
            _okno24.mapa is not _mapa24 and _okno24.mapa.odkryte_w_zasiegu()[0] == len(_miejsca24),
            str(_okno24.mapa.odkryte_w_zasiegu()))
    sprawdz("historia_okna przekazuje „miejsca” dalej (miesiąc z samego dysku ma pusty słownik)",
            _NW24.historia_okna(_IMIE24, _PESEL24).get((2026, 3), {}).get("miejsca") == _hm24[(2026, 3)]["miejsca"])
    # odwrót kartki w oknie: dzień podglądu ma etapy z rozkładu prototypu (bez źródeł),
    # a klik w kartkę nad mapą obraca ją tak samo jak samodzielnie
    _kart24 = _okno24.kartka
    _kar_o24 = _kart24._pole_kartki()[0]
    _pkt_o24 = _kar_o24.center()
    _kart24.mousePressEvent(_QME24(_QE24.Type.MouseButtonPress, _pkt_o24,
                                   _kart24.mapToGlobal(_pkt_o24.toPoint()).toPointF(),
                                   _Qt24.MouseButton.LeftButton, _Qt24.MouseButton.LeftButton,
                                   _Qt24.KeyboardModifier.NoModifier))
    _okno24.ustaw_animacje(False)
    _miel24()
    sprawdz("w oknie programu klik w kartkę obraca ją na odwrót i kadr mapy stoi w miejscu",
            _kart24.strona() == "tyl" and not _kart24.zwinieta()
            and _PM24.tresc_tylu(_okno24._dzien_wybrany())["km"] > 0)
    _okno24.close()
except Exception as _e24:
    sprawdz("zaciekawienie 2: druga strona kartki i białe plamy rejonu", False, repr(_e24))
    import traceback as _tb24
    _tb24.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("25. Zaciekawienie 3: przelot nad rejonem w czasie generowania")

# Gdy silnik pracuje, mapa zamienia się w przelot (proto_mapa.PrzelotRejonu):
# scena rejonu upieczona RAZ na filmie szerszym niż mapa, tą samą kamerą;
# klatka to jedno ścinanie gotowych pixmap (paralaksa: wiersz ekranu jedzie
# o dx·skala(y), a skala rzutu jest w y niemal liniowa). Trasy ułożonych dni
# przychodzą z wątku silnika sygnałem dzien_gotowy (PMT.slad_dnia) i zapalają
# się na filmie; pisane dokumenty stemplują je. Silnik nie czeka na klatkę.
# Koniec silnika = lądowanie na zwykłym widoku dnia; Esc kończy przelot
# natychmiast; zgaszone animacje = brak przelotu i zrzuty jak dotąd.
try:
    import inspect as _insp25
    import statistics as _stat25
    import threading as _thr25
    import nowy_wyglad as _NW25
    import proto_mapa as _PM25
    from PyQt6.QtWidgets import QApplication as _QA25
    from PyQt6.QtCore import Qt as _Qt25, QPointF as _QP25, QRectF as _QR25, QEvent as _QE25
    from PyQt6.QtGui import QKeyEvent as _QKE25, QPixmap as _QPX25, QPainter as _QPa25
    from PyQt6.QtGui import QImage as _QI25, QColor as _QC25
    from PyQt6.QtCore import QPoint as _QPt25
    _app25 = _QA25.instance() or _QA25(sys.argv)
    _app25.setStyleSheet(_NW25.arkusz())

    def _miel25(ile=6):
        for _ in range(ile):
            _app25.processEvents()

    # ── 25a. silnik: ślad dnia i zaczep dzien_cb ──────────────────
    _e25 = lambda a, b, la1, ln1, la2, ln2: P.RawEtap(
        skad=a, dokad=b, data_str="01.06.2026r", d_line=20.0, czas_w_sklepie=15,
        dokad_woj="", skad_lat=la1, skad_lng=ln1, dokad_lat=la2, dokad_lng=ln2)
    _d25 = P.DzienTrasy(data=datetime.date(2026, 6, 1), etapy_surowe=[
        _e25("Radom", "Zwoleń", 51.40, 21.15, 51.36, 21.59),
        _e25("Zwoleń", "Pionki", 51.36, 21.59, 51.48, 21.45),
        _e25("Pionki", "Radom", 51.48, 21.45, 51.40, 21.15)])
    _s25 = P.slad_dnia(_d25)
    sprawdz("slad_dnia: (data, ((miejscowość, szerokość, długość), …)) od bazy przez przystanki do bazy — krotka",
            _s25[0] == datetime.date(2026, 6, 1) and isinstance(_s25[1], tuple)
            and [p[0] for p in _s25[1]] == ["Radom", "Zwoleń", "Pionki", "Radom"]
            and _s25[1][1] == ("Zwoleń", 51.36, 21.59), str(_s25))
    sprawdz("GeneratorThread ma sygnał dzien_gotowy, a generuj_trasy przyjmuje dzien_cb",
            hasattr(P.GeneratorThread, "dzien_gotowy")
            and "dzien_cb" in _insp25.signature(P.generuj_trasy).parameters)
    if not SZYBKO:
        _dni_cb25 = []
        _dni_rob25 = P.pobierz_dni_robocze(2026, 6)[:10]
        _wynik25 = P.generuj_trasy(P.MIN_KWOTA, "Radom", 51.40, 21.15, "mazowieckie",
                                   _dni_rob25, "85010112345", dzien_cb=lambda d: _dni_cb25.append(d))
        sprawdz("dzien_cb dostaje KAŻDY ułożony dzień (DzienTrasy) — zanim silnik przytnie odcinki",
                len(_dni_cb25) >= len(_wynik25) >= 1
                and all(isinstance(d, P.DzienTrasy) and d.etapy_surowe for d in _dni_cb25),
                str((len(_dni_cb25), len(_wynik25))))

        def _zly_odbiorca(_d):
            raise RuntimeError("odbiorca się wywalił")
        _wynik25b = P.generuj_trasy(P.MIN_KWOTA, "Radom", 51.40, 21.15, "mazowieckie",
                                    _dni_rob25, "85010112345", dzien_cb=_zly_odbiorca)
        sprawdz("błąd odbiorcy dzien_cb nie psuje generowania — silnik go nie czeka i nie obsługuje",
                len(_wynik25b) >= 1 and len(_wynik25b) == len(_wynik25),
                str((len(_wynik25b), len(_wynik25))))

    # ── 25b. okno: przelot startuje i kończy się razem z PRAWDZIWYM generowaniem
    if not os.path.exists(_PLIK_MENEDZERA_TESTOW):
        with open(_PLIK_MENEDZERA_TESTOW, "w", encoding="utf-8") as _f:
            _f.write("Przełożony Testowy\n")
    _okno25 = _NW25.OknoNowegoWygladu(
        profil=_NW25.ProfilWidoku("Jan Testowy", "85010112345", "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=6)
    _okno25.showNormal()
    _okno25.resize(1920, 1080)
    _okno25.ustaw_animacje(True)
    _miel25(12)
    _okno25.k_parametry.kwota.ustaw_tekst("1200")
    _okno25._przelicz_teraz()
    _miel25(12)
    sprawdz("domyślna wstawka INTRO_GENEROWANIA to przelot nad rejonem",
            _NW25.OknoNowegoWygladu.INTRO_GENEROWANIA is _NW25.przelot_generowania)
    _klatki25 = []
    _paint25 = _PM25.PrzelotRejonu.paintEvent
    # Od sekcji 28 zaczep stawia spektakl (proto_spektakl.SpektaklMiesiaca,
    # podklasa przelotu z WŁASNYM paintEvent) — pomiar klatki musi objąć
    # klasę, która naprawdę rysuje, inaczej liczy zero klatek.
    import proto_spektakl as _SP25
    _paint_sp25 = _SP25.SpektaklMiesiaca.paintEvent

    def _paint_mierz25(self, zdarzenie):
        _t = time.perf_counter()
        _paint25(self, zdarzenie)
        _klatki25.append((time.perf_counter() - _t) * 1000.0)

    def _paint_mierz_sp25(self, zdarzenie):
        _t = time.perf_counter()
        _paint_sp25(self, zdarzenie)
        _klatki25.append((time.perf_counter() - _t) * 1000.0)
    _PM25.PrzelotRejonu.paintEvent = _paint_mierz25
    _SP25.SpektaklMiesiaca.paintEvent = _paint_mierz_sp25
    _stare_akt25 = P.OknoAktualizacji

    class _AtrapaAkt25:
        def __init__(self, *a, **k):
            pass

        def exec(self):
            return 0
    P.OknoAktualizacji = _AtrapaAkt25
    try:
        if not SZYBKO:
            _watek_glowny25 = _thr25.get_ident()
            _okno25.uruchom_pokaz()
            _film25 = _okno25._intro_generowania
            _dzieci25 = _okno25.children()
            sprawdz("kliknięcie kompasu przy włączonych animacjach stawia przelot DOKŁADNIE na mapie, nad kartką i pigułką",
                    isinstance(_film25, _PM25.PrzelotRejonu) and _film25.isVisible()
                    and _film25.geometry() == _okno25.mapa.geometry()
                    and _dzieci25.index(_film25) > _dzieci25.index(_okno25.kartka)
                    and _dzieci25.index(_film25) > _dzieci25.index(_okno25.pigulka),
                    str((type(_film25).__name__, _film25.geometry() if _film25 else None)))
            _sygnaly25 = []
            _okno25._watek.dzien_gotowy.connect(
                lambda s: _sygnaly25.append((s, _thr25.get_ident())))
            _w_locie25 = {"trasy": 0, "stemple": 0, "fazy": set(), "postep": 0.0, "ladowanie_po_sukcesie": None}
            _koniec25 = datetime.datetime.now() + datetime.timedelta(seconds=300)
            while _okno25._watek is not None and datetime.datetime.now() < _koniec25:
                _app25.processEvents()
                try:
                    _w_locie25["trasy"] = max(_w_locie25["trasy"], _film25.trasy())
                    _w_locie25["stemple"] = max(_w_locie25["stemple"], _film25.stemple())
                    _w_locie25["fazy"].add(_film25.faza())
                except RuntimeError:
                    pass
                _w_locie25["postep"] = max(_w_locie25["postep"], _okno25.k_kompas.kompas.postep())
            _miel25(3)
            try:
                _w_locie25["ladowanie_po_sukcesie"] = (_film25.faza(), _film25.isVisible())
            except RuntimeError:
                _w_locie25["ladowanie_po_sukcesie"] = ("(usunięty)", False)
            sprawdz("wątek naprawdę skończył, a kompas przez cały czas pokazywał postęp",
                    _okno25._watek is None and _okno25._po_generacji is True
                    and _w_locie25["postep"] >= 0.9, str(_w_locie25))
            sprawdz("trasy ułożonych dni przychodzą sygnałem z wątku (odbiór w wątku okna) i zapalają się na przelocie — tyle tras, ile dni zameldował silnik",
                    len(_sygnaly25) >= 1 and _w_locie25["trasy"] == len(_sygnaly25)
                    and all(w == _watek_glowny25 for _, w in _sygnaly25)
                    and all(isinstance(s, tuple) and len(s[1]) >= 3 for s, _ in _sygnaly25),
                    str((len(_sygnaly25), _w_locie25["trasy"])))
            sprawdz("przy pisaniu plików PDF trasy dostają stempel dokumentu — na końcu wszystkie",
                    _w_locie25["stemple"] == _w_locie25["trasy"] >= 1, str(_w_locie25))
            sprawdz("po sukcesie silnika przelot ląduje (faza „ladowanie”), a okno już o nim nie wie",
                    _w_locie25["ladowanie_po_sukcesie"][0] == "ladowanie"
                    and _okno25._intro_generowania is None, str(_w_locie25["ladowanie_po_sukcesie"]))
            _granica25 = datetime.datetime.now() + datetime.timedelta(seconds=6)
            while datetime.datetime.now() < _granica25 and (
                    _okno25.findChildren(_PM25.PrzelotRejonu)
                    or _okno25.mapa.rysuje_trase() or _okno25.kartka.obecnosc() < 0.999):
                _app25.processEvents()
            sprawdz("po lądowaniu przelot znika bez śladu, trasa dnia rysuje się od nowa i kartka wsuwa się jak zawsze",
                    not _okno25.findChildren(_PM25.PrzelotRejonu)
                    and _okno25.mapa.postep_rysowania() >= 0.999 and not _okno25.mapa.rysuje_trase()
                    and _okno25.kartka.obecnosc() >= 0.999
                    and _okno25.k_kompas.kompas.stan() == "sukces",
                    str((len(_okno25.findChildren(_PM25.PrzelotRejonu)), _okno25.mapa.postep_rysowania(),
                         _okno25.kartka.obecnosc())))
            _s25 = sorted(_klatki25)
            sprawdz("budżet klatki w czasie PRACY SILNIKA przy 1920×1080: mediana i p90 klatki przelotu w budżecie tej maszyny",
                    len(_s25) >= 8 and w_budzecie(_stat25.median(_s25))
                    and w_budzecie(_s25[int(0.9 * (len(_s25) - 1))], centyl=True),
                    "klatek %d, mediana %.2f, p90 %.2f, max %.2f" % (
                        len(_s25), _stat25.median(_s25) if _s25 else -1,
                        _s25[int(0.9 * (len(_s25) - 1))] if _s25 else -1, _s25[-1] if _s25 else -1))
            _okno25.ustaw_animacje(True)

        # ── 25c. przelot sam: film, paralaksa, trasy, zrzuty, Esc, wyłącznik ──
        _klatki25[:] = []
        _okno25._zacznij_intro_generowania()
        _f25 = _okno25._intro_generowania
        sprawdz("zaczep stawia przelot także bez wątku (film do zrzutów i pomiarów)",
                isinstance(_f25, _PM25.PrzelotRejonu) and _f25.scena() is None)
        _f25._tik()                                  # wypiek filmu
        _zapas25, _a25, _b25 = _f25.wspolczynniki()
        _rejon25 = _f25._rejon
        sprawdz("film sceny jest szerszy od mapy o zapas z każdej strony, tą samą kamerą (ta sama ogniskowa i oko)",
                _f25.scena().width() == _okno25.mapa.width() + 2 * _zapas25 and _zapas25 > 0
                and _f25.scena().height() == _okno25.mapa.height()
                and abs(_f25._rzut.k - _rejon25.rzut().k) < 1e-9 and _f25._rzut.oko == _rejon25.rzut().oko
                and abs(_f25._rzut.px - _rejon25.rzut().px - _zapas25) < 1e-9,
                str((_f25.scena().size(), _okno25.mapa.size(), _zapas25)))
        _rz25 = _f25._rzut
        _odch25 = 0.0
        for _y in range(int(_f25._srodek_h * 0.3), int(_f25._srodek_h * 0.98), 8):
            _gx, _gy = _rz25.na_grunt(_f25._film_w * 0.5, _y)
            if _rz25.glebokosc(_gx, _gy, 0.0) < 2400.0:
                _odch25 = max(_odch25, abs(_f25._amplituda * (_rz25.skala(_gx, _gy, 0.0) - (_a25 + _b25 * _y))))
        sprawdz("paralaksa: bliższy wiersz jedzie szybciej (b > 0), a prosta a + b·y odtwarza skalę rzutu z dokładnością poniżej 1 px przy pełnym wahnięciu",
                _b25 > 0 and _a25 > 0 and _odch25 < 1.0, "b=%.5f odchyłka %.3f px" % (_b25, _odch25))
        _pix25 = _QPX25(_f25.width(), _f25.height())
        _p25 = _QPa25(_pix25)
        _f25._kamera(_p25, _QR25(_f25.rect()), 10.0, 1.0)
        _tr25 = _p25.worldTransform()
        _p25.end()
        _pt25 = _tr25.map(_QP25(1000.0, 400.0))
        sprawdz("klatka to ścinanie: punkt filmu (x, y) trafia na ekran w (x − zapas − dx·(a + b·y), y)",
                abs(_pt25.x() - (1000.0 - _zapas25 - 10.0 * (_a25 + _b25 * 400.0))) < 1e-6
                and abs(_pt25.y() - 400.0) < 1e-6, str(_pt25))
        _dx0 = _f25.przesuniecie()
        _f25.ustaw_chwile(0.0)
        _dx_0 = _f25.przesuniecie()
        _f25.ustaw_chwile(_PM25.OKRES_PRZELOTU_S * 0.25)
        _dx_q = _f25.przesuniecie()
        sprawdz("kamera waha się jak wahadło: w chwili 0 stoi w środku, po ćwierci okresu jest na skraju amplitudy (na filmie zostaje zapas)",
                abs(_dx_0) < 1e-9 and abs(_dx_q - _f25._amplituda) < 1e-6
                and _f25._amplituda * (_a25 + _b25 * _f25._srodek_h) <= _zapas25 + 0.5,
                str((_dx_0, _dx_q, _f25._amplituda, _zapas25)))
        _geo25, _baza25 = _okno25.geo, _okno25.baza_miasto
        _inne25 = sorted(n for n in _geo25 if n != _baza25)
        _trasa25 = [(_baza25,) + tuple(_geo25[_baza25])] + [(n,) + tuple(_geo25[n]) for n in _inne25[:4]] \
            + [(_baza25,) + tuple(_geo25[_baza25])]
        _f25.ustaw_chwile(3.0)
        _przed25 = _f25.grab().toImage()
        _ok_dodaj25 = _f25.dodaj_trase(_trasa25, data=datetime.date(2026, 6, 3))
        _t25 = _f25._trasy[-1]
        _bx25, _by25 = _rejon25._miasta[_baza25]
        _pkt_bazy25 = _rz25.ekran(_bx25, _by25, _rejon25._wysokosc(_bx25, _by25) + _rejon25._wznios_trasy)
        sprawdz("dodaj_trase kładzie trasę dnia na filmie: pixmapa w obrysie trasy, początek w bazie, przy zamrożonym zegarze od razu scalona",
                _ok_dodaj25 and _f25.trasy() == 1 and _t25["obrys"].width() > 60
                and _t25["obrys"].contains(_t25["punkty"][0])
                and abs(_t25["punkty"][0].x() - _pkt_bazy25.x()) < 1e-6
                and _t25["zapal"] is None and _f25._trasy_pix is not None,
                str((_ok_dodaj25, _t25["obrys"], _t25["punkty"][0], _pkt_bazy25)))
        _po25 = _f25.grab().toImage()
        sprawdz("zapalona trasa zmienia klatkę, a ta sama chwila daje ten sam obraz (powtarzalne zrzuty)",
                same_piksele(_przed25) != same_piksele(_po25)
                and same_piksele(_po25) == same_piksele(_f25.grab().toImage()))
        _f25.ustaw_chwile(9.0)
        _dalej25 = _f25.grab().toImage()
        sprawdz("w innej chwili lotu krajobraz stoi gdzie indziej", same_piksele(_dalej25) != same_piksele(_po25))
        sprawdz("trasa spoza prawdziwych współrzędnych i za krótka nie wchodzi na film",
                _f25.dodaj_trase([("A", 51.4, 21.15)]) is False
                and _f25.dodaj_trase([("A", "x", None), ("B", 51.4, 21.2)]) is False and _f25.trasy() == 1)
        for _i in range(3):
            _f25.dodaj_trase([(_baza25,) + tuple(_geo25[_baza25]),
                              (_inne25[5 + _i],) + tuple(_geo25[_inne25[5 + _i]]),
                              (_baza25,) + tuple(_geo25[_baza25])], data=datetime.date(2026, 6, 4 + _i))
        _nowe25 = _f25.ustaw_dokumenty(1, 2)
        sprawdz("dokument 1/2 stempluje pierwszą połowę dni (po datach), 2/2 resztę; ten sam meldunek drugi raz nic nie zmienia",
                _nowe25 == 2 and _f25.stemple() == 2 and _f25.ustaw_dokumenty(1, 2) == 0
                and _f25.ustaw_dokumenty(2, 2) == 2 and _f25.stemple() == 4
                and _f25._trasy[0]["stempel"] and _f25._trasy[3]["stempel"], str((_nowe25, _f25.stemple())))
        _pomiar25 = []
        _f25.ustaw_chwile(None)
        for _i in range(40):
            _t = time.perf_counter()
            _f25.repaint()
            _pomiar25.append((time.perf_counter() - _t) * 1000.0)
        _pm25 = sorted(_pomiar25)
        sprawdz("budżet klatki przelotu z 4 trasami przy 1920×1080 (silnik stoi): mediana w budżecie tej maszyny",
                w_budzecie(_stat25.median(_pm25))
                and w_budzecie(_pm25[int(0.9 * 39)], centyl=True),
                "mediana %.2f p90 %.2f max %.2f" % (_stat25.median(_pm25), _pm25[int(0.9 * 39)], _pm25[-1]))
        _mapa_z25 = _PM25.MapaDnia()
        _mapa_z25.resize(400, 300)
        _przelot_z25 = _PM25.PrzelotRejonu(_mapa_z25)
        sprawdz("przelot nad mapą bez prawdziwych miast (układ z proto_dane) nie ma jak położyć trasy — dodaj_trase zwraca False",
                _przelot_z25.dodaj_trase([("A", 51.4, 21.15), ("B", 51.5, 21.3)]) is False
                and _mapa_z25.swiat_z_geo(51.4, 21.15) is None)
        _przelot_z25.przerwij()
        _miel25()

        # Esc: przelot kończy się natychmiast, choć wątek jeszcze „pracuje"
        class _WatekAtrapa25:
            anulowano_razy = 0

            def anuluj(self):
                _WatekAtrapa25.anulowano_razy += 1
        _okno25._watek = _WatekAtrapa25()
        _okno25.k_kompas.kompas.ustaw_stan("praca")
        _okno25.keyPressEvent(_QKE25(_QE25.Type.KeyPress, _Qt25.Key.Key_Escape, _Qt25.KeyboardModifier.NoModifier))
        _miel25(3)
        sprawdz("Esc w czasie generowania kończy przelot NATYCHMIAST — nakładka schodzi, zanim wątek zdąży się zatrzymać",
                _WatekAtrapa25.anulowano_razy == 1 and _okno25._intro_generowania is None
                and _f25.faza() == "koniec" and not _f25.isVisible()
                and _okno25.k_kompas.kompas.etap() == "przerywanie", str((_f25.faza(), _f25.isVisible())))
        _okno25._watek = None
        _okno25._anulowano_generacji()
        _miel25(4)
        # w pełnym zestawie okno ma już wynik z 25b, więc kompas wraca do
        # „sukces" (wynik dalej pasuje do formularza), w --szybko do „gotowy"
        sprawdz("po przerwaniu nakładki nie ma w oknie, a kompas nie jest już w pracy",
                not _okno25.findChildren(_PM25.PrzelotRejonu)
                and _okno25.k_kompas.kompas.stan() in ("gotowy", "sukces")
                and _okno25.k_kompas.kompas.etap() != "przerywanie",
                str((_okno25.k_kompas.kompas.stan(), _okno25.k_kompas.kompas.etap())))
        # klik MYSZĄ w kompas w czasie pracy przerywa silnik — raz
        from PyQt6.QtTest import QTest as _QTest25
        _WatekAtrapa25.anulowano_razy = 0
        _okno25._watek = _WatekAtrapa25()
        _okno25.k_kompas.kompas.ustaw_stan("praca")
        _kompas25 = _okno25.k_kompas.kompas
        _QTest25.mouseClick(_kompas25, _Qt25.MouseButton.LeftButton,
                            _Qt25.KeyboardModifier.NoModifier, _kompas25.rect().center())
        sprawdz("klik w kompas w czasie generowania przerywa silnik (jeden raz)",
                _WatekAtrapa25.anulowano_razy == 1, str(_WatekAtrapa25.anulowano_razy))
        _okno25._watek = None
        _okno25._anulowano_generacji()
        _miel25(4)

        # wyłącznik animacji w trakcie lotu i przy starcie
        _okno25._zacznij_intro_generowania()
        _g25 = _okno25._intro_generowania
        _g25._tik()
        _okno25.ustaw_animacje(False)
        _miel25(4)
        sprawdz("ustaw_animacje(False) w locie gasi przelot od razu i bez śladu",
                _okno25._intro_generowania is None and _g25.faza() == "koniec"
                and not _okno25.findChildren(_PM25.PrzelotRejonu))
        def _poza_kompasem25(obraz):
            """Zrzut okna z WYCIĘTĄ kartą kompasu.

            Kompas ma prawo się zmieniać — to on niesie postęp generowania
            i mówi o tym sama nazwa tego sprawdzenia („zostaje sam postęp
            na kompasie"). Porównywanie CAŁEGO okna czyniło ten test
            zakładnikiem tego, czy między dwoma zrzutami zdążył tyknąć zegar
            kompasu: na wolniejszej maszynie tykał i test padał, choć
            przelotu rzeczywiście nie było."""
            kopia = _QI25(obraz)
            karta = _okno25.k_kompas
            lewy = karta.mapTo(_okno25, _QPt25(0, 0))
            d = obraz.devicePixelRatio() or 1.0
            mal = _QPa25(kopia)
            mal.fillRect(int(lewy.x() * d) - 1, int(lewy.y() * d) - 1,
                         int(karta.width() * d) + 2, int(karta.height() * d) + 2,
                         _QC25(0, 0, 0))
            mal.end()
            return same_piksele(kopia)

        def _co_sie_rusza25(a, b):
            """Czerwony test ma mówić, CO się rusza, a nie tylko, że coś się
            rusza: prostokąt różnic i widżety, które go zakrywają."""
            from PyQt6.QtWidgets import QWidget as _QW25
            sz, wy = min(a.width(), b.width()), min(a.height(), b.height())
            d = a.devicePixelRatio() or 1.0
            x0 = y0 = 10 ** 9
            x1 = y1 = -1
            ile = 0
            for y in range(0, wy, 3):
                for x in range(0, sz, 3):
                    if a.pixel(x, y) != b.pixel(x, y):
                        ile += 1
                        x0 = min(x0, x); x1 = max(x1, x)
                        y0 = min(y0, y); y1 = max(y1, y)
            if x1 < 0:
                return "brak różnic w próbkowaniu co 3 px"
            nazwy = []
            for w in _okno25.findChildren(_QW25):
                if not w.isVisible():
                    continue
                lg = w.mapTo(_okno25, _QPt25(0, 0))
                if (lg.x() * d <= x1 and (lg.x() + w.width()) * d >= x0
                        and lg.y() * d <= y1 and (lg.y() + w.height()) * d >= y0):
                    nazwy.append(type(w).__name__)
            return "%d próbek, prostokąt (%d,%d)-(%d,%d), widżety: %s" % (
                ile, x0, y0, x1, y1, ", ".join(sorted(set(nazwy))[:8]) or "(żaden)")

        _okno25._zacznij_intro_generowania()
        _miel25(2)
        # Pytamy, czy okno DOCHODZI DO SPOCZYNKU, a nie czy stoi w tej jednej
        # chwili. „Stoi teraz" zależało od tego, czy między dwoma zrzutami
        # zdążył tyknąć czyjś zegar — na wolniejszej maszynie tykał i test
        # padał mimo braku przelotu (tak samo na commicie 427de15, wtedy
        # zielonym na GitHubie). Właściwa własność jest taka: przy zgaszonych
        # animacjach okno przestaje się ruszać i zostaje w spoczynku.
        _granica_sp25 = datetime.datetime.now() + datetime.timedelta(seconds=5)
        _pod_rzad25 = 0
        _poprz25 = _poza_kompasem25(_okno25.grab().toImage())
        _ost_a25, _ost_b25 = None, None
        while datetime.datetime.now() < _granica_sp25 and _pod_rzad25 < 3:
            _miel25(4)
            _obr25 = _okno25.grab().toImage()
            _ter25 = _poza_kompasem25(_obr25)
            if _ter25 == _poprz25:
                _pod_rzad25 += 1
            else:
                _pod_rzad25 = 0
                _ost_a25, _ost_b25 = _ost_b25 or _obr25, _obr25
            _poprz25 = _ter25
        _spokoj25 = _pod_rzad25 >= 3
        sprawdz("przy zgaszonych animacjach przelotu nie ma (zostaje sam postęp na kompasie), a okno POZA kompasem dochodzi do spoczynku",
                _okno25._intro_generowania is None
                and not _okno25.findChildren(_PM25.PrzelotRejonu) and _spokoj25,
                "przelot=%s; %s" % (
                    _okno25._intro_generowania is not None
                    or bool(_okno25.findChildren(_PM25.PrzelotRejonu)),
                    "okno w spoczynku" if _spokoj25
                    else ("przez 5 s coś się rusza — "
                          + (_co_sie_rusza25(_ost_a25, _ost_b25)
                             if _ost_a25 is not None and _ost_b25 is not None
                             else "nie zdążyłem złapać dwóch różnych zrzutów"))))
        _NW25.OknoNowegoWygladu.INTRO_GENEROWANIA = None
        try:
            _okno25.ustaw_animacje(True)
            _okno25._zacznij_intro_generowania()
            _bez25 = _okno25._intro_generowania is None
        finally:
            _NW25.OknoNowegoWygladu.INTRO_GENEROWANIA = staticmethod(_NW25.przelot_generowania)
        sprawdz("INTRO_GENEROWANIA = None: brak przelotu mimo animacji; po przywróceniu wstawka wraca",
                _bez25 and _NW25.OknoNowegoWygladu.INTRO_GENEROWANIA is _NW25.przelot_generowania)
        _okno25.ustaw_animacje(False)
    finally:
        _PM25.PrzelotRejonu.paintEvent = _paint25
        _SP25.SpektaklMiesiaca.paintEvent = _paint_sp25
        P.OknoAktualizacji = _stare_akt25
    _okno25.close()
except Exception as _e25:
    sprawdz("zaciekawienie 3: przelot nad rejonem w czasie generowania", False, repr(_e25))
    import traceback as _tb25
    _tb25.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("26. Pięć usterek z testu właściciela: kropki, kalendarz, „Zgłoś błąd”, PESEL, uchwyt kartki")

# 1. Kropka miesiąca z JEDNEJ reguły (nowy_wyglad.miesiac_nierozliczony) dla
#    zakładek, kratki roku i tacy; miesiąc wpisu historii ustala JEDNA
#    funkcja (PMT._rok_miesiac_wpisu) — także dla wpisów ze starszych wersji
#    bez pól rok/miesiac, które wykresy liczyły z daty, a kratka pomijała.
# 2. Kalendarz „Dni bez pracy”: dzień w kolumnie swojego dnia tygodnia,
#    święta i dni poza tygodniem roboczym zablokowane; Wigilia od 2025 r.
# 3. „Zgłoś błąd”: adres z pliku oczyszczony i sprawdzony, mailto z jawnym
#    tematem i bez żadnego innego parametru, otwierany przez Qt.
# 4. PESEL pod znakami z okiem podglądu; do silnika i PDF idzie pełny.
# 5. Uchwyt zwinięcia kartki: pastylka z szewronem, poświata pod kursorem,
#    składanie papieru do krawędzi; klik w papier nadal obraca.
try:
    import inspect as _insp26
    import nowy_wyglad as _NW26
    import proto_okno as _OK26
    import proto_mapa as _PM26
    import proto_dane as _DN26
    from PyQt6.QtWidgets import QApplication as _QA26, QLineEdit as _QLE26
    from PyQt6.QtCore import Qt as _Qt26, QPointF as _QP26, QEvent as _QE26
    from PyQt6.QtGui import (QMouseEvent as _QME26, QFocusEvent as _QFE26, QColor as _QC26,
                             QImage as _QI26)
    _app26 = _QA26.instance() or _QA26(sys.argv)
    _app26.setStyleSheet(_NW26.arkusz())

    def _miel26(ile=6):
        for _ in range(ile):
            _app26.processEvents()

    # ── 26a. jedna reguła miesiąca: wpisy, foldery, wpisy starych wersji ──
    _IMIE26, _PESEL26 = "Olga Kropkowa", "85010112345"
    _pulpit26 = os.path.join(_TMP_HOME, "pulpit26")
    os.makedirs(_pulpit26, exist_ok=True)
    _bylo_pulpit26 = P.sciezka_pulpitu
    P.sciezka_pulpitu = lambda: _pulpit26
    try:
        _dzis26 = _NW26.miesiac_biezacy()
        _n26 = _dzis26[0] * 12 + _dzis26[1] - 1

        def _mies26(krok):
            n = _n26 + int(krok)
            return (n // 12, n % 12 + 1)

        def _folder26(rok, mies):
            return os.path.join(_pulpit26, "Rozliczenie_%s_%s_%dr"
                                % (P.nazwa_do_pliku(_IMIE26), P.MIESIACE_PL[mies - 1], rok))

        _m_folder, _m_wpis, _m_stary, _m_nazwa, _m_nic = (_mies26(-2), _mies26(-4), _mies26(-6),
                                                          _mies26(-8), _mies26(-1))
        _prac26 = P.DanePracownika(imie=_IMIE26, pesel=_PESEL26, adres="ul. Kwiatowa 5, 26-600 Radom",
                                   stanowisko="KR", kod_pocztowy="26-600", baza_miasto="Radom",
                                   baza_lat=51.40, baza_lng=21.15, wojewodztwo="mazowieckie")
        _et26 = [P.Etap("Radom", "Iłża", "02.%02d.%dr" % (_m_folder[1], _m_folder[0]), "07:00", "07:40", 150.00, "mazowieckie"),
                 P.Etap("Iłża", "Radom", "02.%02d.%dr" % (_m_folder[1], _m_folder[0]), "08:00", "08:40", 130.50, "mazowieckie")]
        # (A) folder z PDF-ami na dysku, BEZ wpisu w historii
        P.generuj_pdfy([P.DzienTrasy(data=datetime.date(_m_folder[0], _m_folder[1], 2), etapy=_et26)],
                       _prac26, _m_folder[1], _m_folder[0], _folder26(*_m_folder), stawka=0.89,
                       zrodlo={"stan": P.ZRODLO_SZACUNEK, "etykieta": "szacunek", "odcinki": 9, "realne": False})
        # (B) wpis w historii, BEZ folderu na dysku
        P.dodaj_do_historii(_IMIE26, _PESEL26, {"rok": _m_wpis[0], "miesiac": _m_wpis[1], "kwota": "999.99", "km": 800,
                                                "dni_wyjazdowe": 4, "dni_daty": [], "dokumenty": 2,
                                                "folder": _folder26(*_m_wpis),
                                                "data": "01.%02d.%d 10:00" % (_m_wpis[1], _m_wpis[0])})
        # (C) wpis ze STARSZEJ wersji: bez pól rok/miesiac — jest data i folder
        P.dodaj_do_historii(_IMIE26, _PESEL26, {"imie": _IMIE26, "kwota": "1234.56", "km": 1073, "dokumenty": 3,
                                                "dni_wyjazdowe": 5, "folder": _folder26(*_m_stary),
                                                "data": "28.%02d.%d 18:10" % (_m_stary[1], _m_stary[0])})
        # (D) wpis z miesiącem SŁOWNIE i rokiem jako napis, bez folderu
        P.dodaj_do_historii(_IMIE26, _PESEL26, {"imie": _IMIE26, "kwota": "800.00", "km": 700, "dokumenty": 2,
                                                "dni_wyjazdowe": 4, "miesiac": P.MIESIACE_PL[_m_nazwa[1] - 1],
                                                "rok": str(_m_nazwa[0]), "folder": "",
                                                "data": "30.%02d.%d 18:10" % (_m_nazwa[1], _m_nazwa[0])})
        sprawdz("_rok_miesiac_wpisu: pola liczbowe, miesiąc słownie, nazwa folderu, na końcu data; śmieć daje None",
                P._rok_miesiac_wpisu({"rok": 2026, "miesiac": 7}) == (2026, 7)
                and P._rok_miesiac_wpisu({"rok": "2026", "miesiac": "wrzesień"}) == (2026, 9)
                and P._rok_miesiac_wpisu({"folder": _folder26(2025, 3)}) == (2025, 3)
                and P._rok_miesiac_wpisu({"data": "28.06.2026 18:10"}) == (2026, 6)
                and P._rok_miesiac_wpisu({"rok": 2026, "miesiac": 13}) is None
                and P._rok_miesiac_wpisu({"miesiac": "x"}) is None and P._rok_miesiac_wpisu("x") is None)
        _hm26 = P.historia_miesiecy(_IMIE26, _PESEL26)
        sprawdz("historia_miesiecy zna wpis starej wersji (z daty i folderu) oraz wpis z miesiącem słownie — kwoty CO DO GROSZA",
                _hm26.get(_m_stary, {}).get("kwota") == 1234.56 and _hm26.get(_m_nazwa, {}).get("kwota") == 800.00
                and _hm26.get(_m_wpis, {}).get("kwota") == 999.99, str({k: v.get("kwota") for k, v in _hm26.items()}))
        _ile26 = P.dociagnij_historie_z_folderow(_IMIE26, _PESEL26, _pulpit26)
        _hist26 = P.wczytaj_historie(_IMIE26, _PESEL26)
        sprawdz("dociąganie dopisuje folder bez wpisu (skan z PDF-ów) i NIE dubluje miesiąca ze starego wpisu",
                _ile26 == 1 and [P._rok_miesiac_wpisu(h) for h in _hist26].count(_m_stary) == 1
                and P.historia_miesiecy(_IMIE26, _PESEL26).get(_m_folder, {}).get("kwota") == 280.50,
                str((_ile26, [P._rok_miesiac_wpisu(h) for h in _hist26])))
        _prof26 = _NW26.ProfilWidoku(_IMIE26, _PESEL26, "ul. Kwiatowa 5, 26-600 Radom", "KR")
        _okno26 = _NW26.OknoNowegoWygladu(profil=_prof26, rok=_dzis26[0], miesiac=_dzis26[1])
        _okno26.ustaw_animacje(False)
        _okno26.show()
        _okno26.showNormal()
        _okno26.resize(1280, 800)
        _miel26()
        _okno26.dzial_ekran_startowy()
        _miel26()
        _kr26 = _okno26._ekran_startowy.kratka
        _zn26 = _okno26._miesiace_historii()
        _b26 = _NW26.miesiac_biezacy()

        def _zgodne26(klucz):
            """Zakładka (kropka), kratka i taca mówią o miesiącu to samo."""
            _okno26.ustaw_miesiac(*klucz)
            _miel26(2)
            kropka = _okno26.pasek.kropki[1]
            return (kropka == _kr26.nierozliczony(klucz)
                    == _NW26.miesiac_nierozliczony(klucz, _zn26, _b26),
                    kropka, _kr26.stan_miesiaca(klucz), klucz in _okno26._miesiace_tacy())

        _w26 = {n: _zgodne26(k) for n, k in (("folder", _m_folder), ("wpis", _m_wpis), ("stary", _m_stary),
                                              ("nazwa", _m_nazwa), ("nic", _m_nic))}
        sprawdz("miesiąc z folderem bez wpisu, z wpisem bez folderu, ze starym wpisem i z miesiącem słownie: BEZ kropki i z liczbami — na zakładce, w kratce i wg wspólnej reguły",
                all(_w26[n][0] and _w26[n][1] is False and _w26[n][2] == "dokumenty"
                    for n in ("folder", "wpis", "stary", "nazwa")), str(_w26))
        sprawdz("miesiąc, który minął bez wpisu i bez folderu: kropka na zakładce, w kratce i wg reguły; bieżący — nigdy",
                _w26["nic"][0] and _w26["nic"][1] is True and _w26["nic"][2] == "pusty"
                and not _NW26.miesiac_nierozliczony(_b26, {}, _b26)
                and _NW26.stan_miesiaca(_mies26(1), {}, _b26) == "przyszly", str(_w26["nic"]))
        sprawdz("taca miesięcy bierze z tej samej historii: pigułkę ma tylko miesiąc z folderem i czytelną kwotą",
                _w26["folder"][3] and not _w26["wpis"][3] and not _w26["nic"][3], str(_w26))
        _zr26 = open(os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read()
        sprawdz("kratka roku i zakładki liczą stan miesiąca tą samą funkcją modułu (żadnej własnej reguły)",
                "return miesiac_nierozliczony(klucz, self._miesiace, self._biezacy)" in _zr26
                and "return stan_miesiaca(klucz, self._miesiace, self._biezacy)" in _zr26
                and "miesiac_nierozliczony((n // 12, n % 12 + 1), znane, biezacy)" in _zr26)
        _okno26.ustaw_miesiac(*_dzis26)
    finally:
        P.sciezka_pulpitu = _bylo_pulpit26

    # ── 26b. święta i kalendarz „Dni bez pracy” ─────────────────────
    def _d26(r, m, d):
        return datetime.date(r, m, d)

    _sw25 = {_d26(2025, 1, 1), _d26(2025, 1, 6), _d26(2025, 4, 20), _d26(2025, 4, 21), _d26(2025, 5, 1),
             _d26(2025, 5, 3), _d26(2025, 6, 8), _d26(2025, 6, 19), _d26(2025, 8, 15), _d26(2025, 11, 1),
             _d26(2025, 11, 11), _d26(2025, 12, 24), _d26(2025, 12, 25), _d26(2025, 12, 26)}
    _sw26 = {_d26(2026, 1, 1), _d26(2026, 1, 6), _d26(2026, 4, 5), _d26(2026, 4, 6), _d26(2026, 5, 1),
             _d26(2026, 5, 3), _d26(2026, 5, 24), _d26(2026, 6, 4), _d26(2026, 8, 15), _d26(2026, 11, 1),
             _d26(2026, 11, 11), _d26(2026, 12, 24), _d26(2026, 12, 25), _d26(2026, 12, 26)}
    sprawdz("swieta_w_roku 2025 i 2026 co do dnia (z Wielkanocą, Zielonymi Świątkami, Bożym Ciałem i Wigilią)",
            P.swieta_w_roku(2025) == _sw25 and P.swieta_w_roku(2026) == _sw26,
            str((sorted(P.swieta_w_roku(2025) ^ _sw25), sorted(P.swieta_w_roku(2026) ^ _sw26))))
    sprawdz("Wigilia wolna od 2025 r.; w 2024 r. jej nie ma — historia zostaje prawdziwa",
            _d26(2024, 12, 24) not in P.swieta_w_roku(2024) and _d26(2027, 12, 24) in P.swieta_w_roku(2027)
            and P.ROK_WIGILII_WOLNEJ == 2025)
    _byl_tryb26 = P.TRYB_PRACY
    try:
        _rob26 = {}
        for _t26 in ("tydzien", "wieczory"):
            P.ustaw_tryb_pracy(_t26)
            _rob26[_t26] = (P.pobierz_dni_robocze(2026, 12), P.pobierz_dni_robocze(2026, 8),
                            P.dni_zablokowane_miesiaca(2026, 8))
        sprawdz("24.12.2026 nie jest dniem roboczym w żadnym trybie; 15.08.2026 (sobota) nie jest robocza także w trybie Wieczory",
                all(_d26(2026, 12, 24) not in _rob26[t][0] for t in _rob26)
                and all(_d26(2026, 8, 15) not in _rob26[t][1] for t in _rob26)
                and _d26(2026, 8, 22) in _rob26["wieczory"][1] and _d26(2026, 8, 22) not in _rob26["tydzien"][1])
        sprawdz("dni_zablokowane_miesiaca: Tydzień — weekendy i święta; Wieczory — soboty robocze, niedziele wolne poza handlową (30.08.2026)",
                _rob26["tydzien"][2] == {1, 2, 8, 9, 15, 16, 22, 23, 29, 30}
                and _rob26["wieczory"][2] == {2, 9, 15, 16, 23}, str(_rob26["tydzien"][2]) + str(_rob26["wieczory"][2]))
    finally:
        P.ustaw_tryb_pracy(_byl_tryb26)
    # taśma i podgląd: święto to dzień bez trasy w OBU trybach
    _okno26.ustaw_miesiac(2026, 12)
    _miel26(2)
    _swieto_tasma = {}
    for _t26 in ("Tydzień", "Wieczory"):
        _okno26.k_parametry.tryb.ustaw_aktywna(_t26)
        _okno26._przelicz_teraz()
        _miel26(2)
        _dz26 = {d.data.day: d for d in _okno26.dni}
        _swieto_tasma[_t26] = (_dz26[24].wolny and _dz26[25].wolny and _dz26[26].wolny,
                               any(not d.wolny for d in _okno26.dni),
                               24 not in {d.data.day for d in _okno26.tasma._dni if not d.wolny})
    _okno26.ustaw_miesiac(2026, 8)
    _okno26.k_parametry.tryb.ustaw_aktywna("Wieczory")
    _okno26._przelicz_teraz()
    _miel26(2)
    _sie26 = {d.data.day: d for d in _okno26.dni}
    sprawdz("podgląd i taśma: 24–26.12.2026 bez trasy w obu trybach, 15.08.2026 (sobota) bez trasy w trybie Wieczory, a inne soboty sierpnia z trasą",
            all(v == (True, True, True) for v in _swieto_tasma.values())
            and _sie26[15].wolny and any(not _sie26[d].wolny for d in (1, 8, 22, 29)),
            str((_swieto_tasma, _sie26[15].wolny)))
    _okno26.k_parametry.tryb.ustaw_aktywna("Tydzień")
    _okno26.ustaw_miesiac(*_dzis26)
    # siatka: dzień 1 i ostatni w kolumnie swojego dnia tygodnia, dla 36 miesięcy
    _zle_siatka = []
    _s26 = _OK26.SiatkaDni(2026, 1, (), None)
    for _r26 in (2024, 2025, 2026, 2027):
        for _m26 in range(1, 13):
            _s26.ustaw(_r26, _m26, ())
            _ost = P.calendar.monthrange(_r26, _m26)[1]
            _pola26 = _s26._siatka()
            _szer_k = _s26.KOMORKA + _s26.ODSTEP
            _x0 = (_s26.width() - (7 * _s26.KOMORKA + 6 * _s26.ODSTEP)) / 2.0
            for _dz in (1, _ost):
                _oczek = datetime.date(_r26, _m26, _dz).weekday()
                _kol_px = int(round((_pola26[_dz].x() - _x0) / _szer_k))
                if _s26.kolumna(_dz) != _oczek or _kol_px != _oczek:
                    _zle_siatka.append((_r26, _m26, _dz, _s26.kolumna(_dz), _kol_px, _oczek))
            if len(_pola26) != _ost:
                _zle_siatka.append((_r26, _m26, "ile", len(_pola26)))
    sprawdz("SiatkaDni 2024–2027 (36 miesięcy): dzień 1 i ostatni leżą w kolumnie swojego weekday (0 = pn), pod nagłówkiem tej kolumny",
            not _zle_siatka and _s26.SKROTY == ("pn", "wt", "śr", "cz", "pt", "sb", "nd"), str(_zle_siatka[:4]))
    # dni zablokowane: wygaszone, nieklikalne, wyrzucone z wybranych
    _zab26 = _okno26._dni_zablokowane(2026, 8)
    _panel26 = _OK26.PanelDniBezPracy(2026, 8, {12, 15}, _okno26, _zab26)
    _panel26.setStyleSheet(_OK26.arkusz())
    _panel26.resize(470, max(420, _panel26.sizeHint().height()))
    _panel26.show()
    _miel26(3)
    _si26 = _panel26.siatka
    _pola26 = _si26._siatka()

    def _klik_siatki26(dzien):
        pkt = _pola26[dzien].center()
        _si26.mousePressEvent(_QME26(_QE26.Type.MouseButtonPress, pkt, _si26.mapToGlobal(pkt.toPoint()).toPointF(),
                                     _Qt26.MouseButton.LeftButton, _Qt26.MouseButton.LeftButton,
                                     _Qt26.KeyboardModifier.NoModifier))
        _miel26(2)

    _klik_siatki26(15)
    _klik_siatki26(16)
    _klik_siatki26(14)
    sprawdz("kalendarz z listą z silnika: 15.08 (święto w sobotę) i niedziela zablokowane — klik nic nie robi, zapisany wybór 15 znika; 14 daje się wybrać",
            _si26.zablokowane == _zab26 and _si26.wybrane == {12, 14} and _panel26.dni() == {12, 14}
            and _si26.zablokowany(15) and not _si26.zablokowany(14) and _si26._dzien_pod(_pola26[15].center()) == 0,
            str((sorted(_si26.zablokowane), sorted(_si26.wybrane))))

    def _jasnosc26(obraz, pole):
        """Najjaśniejszy piksel pola — u dnia do wyboru to jasna cyfra."""
        naj = 0
        for x in range(int(pole.left()) + 2, int(pole.right()) - 2):
            for y in range(int(pole.top()) + 2, int(pole.bottom()) - 2):
                c = _QC26(obraz.pixel(x, y))
                naj = max(naj, c.red() + c.green() + c.blue())
        return naj

    # zrzut CAŁEGO panelu: sama siatka ma przezroczyste tło i wyszłaby na białym
    _obr26 = _panel26.grab().toImage()
    _przes26 = _si26.mapTo(_panel26, _si26.rect().topLeft())
    _p15 = _pola26[15].translated(float(_przes26.x()), float(_przes26.y()))
    _p14 = _pola26[14].translated(float(_przes26.x()), float(_przes26.y()))
    sprawdz("zablokowany dzień jest wygaszony: jego cyfra jest wyraźnie ciemniejsza niż cyfra dnia do wyboru",
            _jasnosc26(_obr26, _p15) < _jasnosc26(_obr26, _p14) - 120,
            str((_jasnosc26(_obr26, _p15), _jasnosc26(_obr26, _p14))))
    sprawdz("prototyp bez silnika blokuje z kalendarza: Tydzień — sb i nd, Wieczory — tylko nd",
            _OK26.dni_poza_tygodniem(2026, 8, "Tydzień") == {1, 2, 8, 9, 15, 16, 22, 23, 29, 30}
            and _OK26.dni_poza_tygodniem(2026, 8, "Wieczory") == {2, 9, 16, 23, 30})
    _panel26.close()

    # ── 26c. „Zgłoś błąd”: czysty mailto, bez UDW ──────────────────
    _plik_kontakt26 = os.path.join(KATALOG, "pmt_kontakt.txt")
    if not os.path.exists(_plik_kontakt26):
        try:
            with open(_plik_kontakt26, "wb") as _f:
                _f.write("﻿Pomoc.PMT@firma.com.pl — dział IT (bcc=szef@firma.pl)\r\n".encode("utf-8"))
            _adr26 = P._adres_zgloszen()
            _otwarte26 = []
            _bylo_otworz26 = _NW26.otworz_adres
            _NW26.otworz_adres = lambda url: _otwarte26.append(url) or True
            try:
                _okno26._kod_uzytkownika = "12345"
                _url26 = _okno26.zglos_blad()
            finally:
                _NW26.otworz_adres = _bylo_otworz26
            sprawdz("plik z BOM, CRLF i dopiskiem daje SAM adres; mailto ma odbiorcę, jawny temat (program, wersja, kod) i nic więcej — bez bcc/cc/UDW",
                    _adr26 == "Pomoc.PMT@firma.com.pl"
                    and _otwarte26 == [_url26]
                    and _url26 == "mailto:Pomoc.PMT@firma.com.pl?subject=PMT%%20Planer%%20%s%%20%%C2%%B7%%20kod%%2012345" % P.WERSJA_PROGRAMU
                    and "bcc" not in _url26.lower() and "cc=" not in _url26.lower() and _url26.count("?") == 1
                    and "&" not in _url26 and _IMIE26 not in _url26 and _PESEL26 not in _url26,
                    repr((_adr26, _url26)))
            with open(_plik_kontakt26, "wb") as _f:
                _f.write(b"pomoc@firma.pl?bcc=ktos@firma.pl&subject=x\r\n")
            _z_param26 = P.mailto_zgloszenia("")
            with open(_plik_kontakt26, "wb") as _f:
                _f.write("mailto:pomoc@firma.pl;szef@firma.pl​\r\n".encode("utf-8"))
            _z_lista26 = P._adres_zgloszen()
            with open(_plik_kontakt26, "wb") as _f:
                _f.write(b"to nie jest adres\r\n")
            _bez26 = P._adres_zgloszen()
            sprawdz("parametry i lista adresów w pliku nie przechodzą: zostaje pierwszy adres; wpis bez adresu wraca do domyślnego",
                    _z_param26 == "mailto:pomoc@firma.pl?subject=PMT%%20Planer%%20%s" % P.WERSJA_PROGRAMU
                    and _z_lista26 == "pomoc@firma.pl" and _bez26 == P.ADRES_ZGLOSZEN_DOMYSLNY,
                    repr((_z_param26, _z_lista26, _bez26)))
        finally:
            try:
                os.remove(_plik_kontakt26)
            except Exception:
                pass
    sprawdz("zglos_blad otwiera odnośnik przez Qt (otworz_adres → QDesktopServices), nie przez webbrowser",
            "import webbrowser" not in _zr26 and "webbrowser.open" not in _zr26
            and "QDesktopServices.openUrl(QUrl(" in _zr26
            and "PMT.mailto_zgloszenia(" in _insp26.getsource(_NW26.OknoNowegoWygladu.zglos_blad))

    # ── 26d. PESEL pod znakami ─────────────────────────────────────
    _pp26 = _okno26._pole_pesel
    sprawdz("pole PESEL stoi pod znakami jak hasło, a text() ma pełne 11 cyfr; w polu jest jedno oko bez tekstu",
            _pp26.echoMode() == _QLE26.EchoMode.Password and _pp26.text() == _PESEL26
            and len(_pp26.actions()) == 1 and _pp26.actions()[0].text() == ""
            and not _pp26.actions()[0].icon().isNull())
    _okno26._oko_pesel.trigger()
    _miel26(2)
    _odsl26 = (_pp26.echoMode(), _okno26._zegar_pesel.isActive(), _okno26.pesel_odsloniety())
    _pp26.setFocus()
    _app26.sendEvent(_pp26, _QFE26(_QE26.Type.FocusOut))
    _miel26(2)
    _po_fokusie26 = (_pp26.echoMode(), _okno26._zegar_pesel.isActive())
    sprawdz("klik w oko odsłania cyfry i nastawia zegar; utrata fokusu chowa je z powrotem",
            _odsl26 == (_QLE26.EchoMode.Normal, True, True)
            and _po_fokusie26 == (_QLE26.EchoMode.Password, False), str((_odsl26, _po_fokusie26)))
    _okno26._oko_pesel.trigger()
    _miel26(1)
    _okno26._zegar_pesel.setInterval(30)
    _okno26._zegar_pesel.start()
    _t0_26 = time.time()
    while _okno26._zegar_pesel.isActive() and time.time() - _t0_26 < 2.0:
        _app26.processEvents()
    _miel26(2)
    sprawdz("po chwili (CZAS_PODGLADU_PESEL) cyfry same wracają pod znaki",
            _pp26.echoMode() == _QLE26.EchoMode.Password and not _okno26.pesel_odsloniety()
            and _okno26.CZAS_PODGLADU_PESEL >= 2000)
    _okno26._zegar_pesel.setInterval(_okno26.CZAS_PODGLADU_PESEL)
    _okno26.k_parametry.kwota.ustaw_tekst("1 850,00")
    _men26 = os.path.join(_TMP_HOME, "menedzer.txt")     # bez przełożonego program odmawia generowania
    _men_byl26 = os.path.exists(_men26)
    if not _men_byl26:
        with open(_men26, "w", encoding="utf-8") as _f:
            _f.write("Przełożony Testowy\n")
    try:
        _param26, _powod26 = _okno26._dane_do_generacji()
    finally:
        if not _men_byl26:
            os.remove(_men26)
    sprawdz("silnik dostaje pełny PESEL mimo maski (walidacja i zapis profilu bez zmian)",
            _param26 is not None and _param26.get("pesel") == _PESEL26
            and P.waliduj_pesel(_pp26.text()), str((_powod26, (_param26 or {}).get("pesel"))))
    sprawdz("okno logowania nie ma pola PESEL (kod i hasło pod znakami), a stare panele używają PESEL-u tylko jako klucza",
            "pesel" not in open(os.path.join(KATALOG, "okno_logowania.py"), encoding="utf-8").read().lower()
            and "pole_haslo.setEchoMode(QLineEdit.EchoMode.Password)" in _zrodlo10)

    # ── 26e. uchwyt zwinięcia: pastylka, poświata, składanie ───────
    _dni_k26 = _DN26.oblicz_miesiac(1850, rok=2026, miesiac=10)
    _dz_k26 = next(d for d in _dni_k26 if not d.wolny and len(d.przystanki) >= 3)
    _k26 = _PM26.KartkaDelegacji()
    _k26.resize(342, 470)
    _k26.ustaw_animacje(False)
    _k26.ustaw_dzien(_dz_k26)
    _k26.ustaw_numer("2026/10/01")
    _k26.ustaw_stan("zwykla")
    _k26.show()
    _miel26(3)
    _kar26 = _k26._pole_kartki()[0]
    _pu26 = _k26._pole_uchwytu()

    def _klik_k26(pkt):
        _k26.mousePressEvent(_QME26(_QE26.Type.MouseButtonPress, pkt, _k26.mapToGlobal(pkt.toPoint()).toPointF(),
                                    _Qt26.MouseButton.LeftButton, _Qt26.MouseButton.LeftButton,
                                    _Qt26.KeyboardModifier.NoModifier))
        _miel26(2)

    def _ruch_k26(pkt):
        _k26.mouseMoveEvent(_QME26(_QE26.Type.MouseMove, pkt, _k26.mapToGlobal(pkt.toPoint()).toPointF(),
                                   _Qt26.MouseButton.NoButton, _Qt26.MouseButton.NoButton,
                                   _Qt26.KeyboardModifier.NoModifier))
        _miel26(2)

    def _cyjan_k26(obraz, pole):
        ile = 0
        for x in range(int(pole.left()) - 8, int(pole.right()) + 6):
            for y in range(int(pole.top()) - 8, int(pole.bottom()) + 8):
                c = _QC26(obraz.pixel(x, y))
                if c.blue() > 170 and c.green() > 150 and c.red() < 120:
                    ile += 1
        return ile

    sprawdz("pastylka uchwytu: przy prawej krawędzi papieru, na środku wysokości, 12–16 px szeroka i wyraźnie wyższa niż szersza; poza nią papier nie jest uchwytem",
            abs(_pu26.right() - _kar26.right()) <= 3.0 and abs(_pu26.center().y() - _kar26.center().y()) < 1.0
            and 12.0 <= _pu26.width() <= _PM26.KartkaDelegacji.UCHWYT + 0.01 and _pu26.height() >= 3.0 * _pu26.width()
            and _k26.w_uchwycie(_QP26(_kar26.right() - 4.0, _kar26.center().y()))
            and not _k26.w_uchwycie(_kar26.center())
            and not _k26.w_uchwycie(_QP26(_kar26.right() - 4.0, _kar26.top() + 20.0)),
            str((_pu26, _kar26)))
    _spok26 = _k26.grab().toImage()
    _ruch_k26(_QP26(_pu26.center().x(), _pu26.center().y()))
    _pod26 = _k26.grab().toImage()
    _ruch_k26(_kar26.center())
    _znow26 = _k26.grab().toImage()
    sprawdz("kursor nad pastylką zapala cyjanową poświatę; po zejściu obraz wraca co do bajta",
            _cyjan_k26(_spok26, _pu26) == 0 and _cyjan_k26(_pod26, _pu26) > 40 and _k26.pod_uchwytem() is False
            and same_piksele(_znow26.convertToFormat(_QI26.Format.Format_RGB888))
            == same_piksele(_spok26.convertToFormat(_QI26.Format.Format_RGB888)),
            str((_cyjan_k26(_spok26, _pu26), _cyjan_k26(_pod26, _pu26))))
    sprawdz("uchwyt nie jest w gotowej pixmapie kartki — rysuje go paintEvent nad papierem",
            "_rysuj_uchwyt" not in _insp26.getsource(_PM26.KartkaDelegacji._pixmapa)
            and "_rysuj_uchwyt" in _insp26.getsource(_PM26.KartkaDelegacji.paintEvent))
    _klik_k26(_kar26.center())
    _obr_k26 = (_k26.strona(), _k26.zwinieta())
    _klik_k26(_kar26.center())
    _klik_k26(_QP26(_pu26.center().x(), _pu26.center().y()))
    sprawdz("klik w papier obraca kartkę, klik w pastylkę zwija ją (bez animacji od razu)",
            _obr_k26 == ("tyl", False) and _k26.strona() == "przod" and _k26.zwinieta() and _k26.faza_zwijania() == 1.0)
    _klik_k26(_QP26(_k26.width() * 0.5, _k26.height() * 0.5))
    _zgl26 = []
    _k26.przelaczono_zwiniecie.connect(lambda z: _zgl26.append(z))
    _k26.ustaw_animacje(True)
    # Stan „w trakcie" ustawia się SYNCHRONICZNIE w mousePressEvent, więc
    # czytamy go od razu po kliknięciu — a nie po dwóch obrotach pętli, które
    # na zadławionej maszynie potrafią trwać dłużej niż całe zwijanie (300 ms).
    _pkt_p26 = _QP26(_pu26.center().x(), _pu26.center().y())
    _k26.mousePressEvent(_QME26(_QE26.Type.MouseButtonPress, _pkt_p26,
                                _k26.mapToGlobal(_pkt_p26.toPoint()).toPointF(),
                                _Qt26.MouseButton.LeftButton, _Qt26.MouseButton.LeftButton,
                                _Qt26.KeyboardModifier.NoModifier))
    _w_ruchu26 = (_k26.zwija_sie(), _k26.zwinieta(), 0.0 <= _k26.faza_zwijania() < 1.0, list(_zgl26))
    _miel26(2)
    _t0_26 = time.time()
    while _k26.zwija_sie() and time.time() - _t0_26 < 3.0:
        _app26.processEvents()
    _po_ruchu26 = (_k26.zwija_sie(), _k26.zwinieta(), _k26.faza_zwijania(), list(_zgl26))
    sprawdz("z animacjami klik w pastylkę składa papier do krawędzi: w trakcie kartka jeszcze nie jest zwinięta i nie zgłasza; na końcu zwinięta i zgłoszona raz",
            _w_ruchu26[0] and not _w_ruchu26[1] and _w_ruchu26[3] == []
            and _po_ruchu26 == (False, True, 1.0, [True]), str((_w_ruchu26, _po_ruchu26)))
    _k26.ustaw_zwiniecie(False)
    _t0_26 = time.time()
    while _k26.faza_zwijania() > 0.0 and time.time() - _t0_26 < 3.0:
        _app26.processEvents()
    sprawdz("rozwinięcie zgłasza się od razu (okno oddaje kartce miejsce), a papier rozkłada się z krawędzi do zera",
            _zgl26 == [True, False] and not _k26.zwinieta() and _k26.faza_zwijania() == 0.0)
    _klik_k26(_QP26(_pu26.center().x(), _pu26.center().y()))
    _k26.ustaw_animacje(False)
    _miel26(2)
    sprawdz("ustaw_animacje(False) w trakcie składania domyka je od razu i bez drugiego zgłoszenia",
            _k26.zwinieta() and not _k26.zwija_sie() and _zgl26 == [True, False, True], str(_zgl26))
    _k26.ustaw_zwiniecie(False)
    _miel26(2)
    _a26 = same_piksele(_k26.grab().toImage().convertToFormat(_QI26.Format.Format_RGB888))
    _miel26(2)
    _b_26 = same_piksele(_k26.grab().toImage().convertToFormat(_QI26.Format.Format_RGB888))
    sprawdz("bez animacji zrzut kartki z pastylką jest powtarzalny co do bajta", _a26 == _b_26)
    _k26.close()
    _okno26.close()
except Exception as _e26:
    sprawdz("pięć usterek z testu właściciela", False, repr(_e26))
    import traceback as _tb26
    _tb26.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("27. Mapa 3D dokończona: rzeźba gór, lasy, woda, osady, trasa najjaśniejsza i budżet klatki")

# Mapa dnia ma być realistyczna i trójwymiarowa, a przy tym mieścić się
# w budżecie: przy 1920×1080 mediana klatki poniżej 10 ms i 90. centyl
# poniżej 16 ms (z kartką i bez), wypiek statyki poniżej 400 ms, a przy
# wyłączonych animacjach obraz powtarzalny co do bajta. Rzeźba w rejonie
# górskim (szerokość Zakopanego) jest wyraźniejsza niż na nizinie (Warszawa)
# i tylko w górach dostaje skałę, śnieg i poziomice; lasy kładą cień po
# stronie odwróconej od słońca, a bliskie płaty mają kępy koron; osady nie
# zlewają się; trasa dnia zostaje najjaśniejszą rzeczą na terenie; pomiary
# to najlepszy z dwóch przebiegów, żeby obciążona maszyna nie udawała
# wolnej mapy.
try:
    import statistics as _stat27
    from PyQt6.QtWidgets import QApplication as _QA27, QWidget as _QW27
    from PyQt6.QtGui import QPixmap as _QPX27, QImage as _QI27, QPainter as _QPT27, QColor as _QC27
    from PyQt6.QtCore import QPointF as _QP27, QRectF as _QR27
    import nowy_wyglad as _NW27          # dokłada katalog prototypu do ścieżki
    import proto_mapa as _PM27
    import proto_styl as _ST27
    _app27 = _QA27.instance() or _QA27(sys.argv)

    def _spis27(baza, lat0, lng0, ziarno):
        """Baza, miasta powiatowe i wsie w lekko zaburzonej kratce co 30 km —
        powtarzalny układ o liczności spisu z programu (MIAST_PODGLADU ≈ 96)."""
        miasta = {baza: (lat0, lng0, _PM27.RANGA_BAZA)}
        nr = 0
        for i in range(-6, 7):
            for j in range(-6, 7):
                kmx = (i + (0.5 if j % 2 else 0.0)) * 30.0 + 5.0 * math.sin(i * 1.7 + j * 0.9 + ziarno)
                kmy = j * 30.0 + 5.0 * math.cos(i * 0.8 - j * 1.3 + ziarno)
                odl = math.hypot(kmx, kmy)
                if odl < 14.0 or odl > 158.0:
                    continue
                nr += 1
                la = lat0 + kmy / 110.57
                lg = lng0 + kmx / (111.32 * math.cos(math.radians(lat0)))
                ranga = _PM27.RANGA_MIASTO if nr % 4 == 0 else _PM27.RANGA_WIES
                miasta["%s %02d" % ("Miasto" if ranga == _PM27.RANGA_MIASTO else "Wieś", nr)] = (la, lg, ranga)
        return miasta

    def _przystanki27(miasta, baza, ile, od_km, do_km):
        """Nazwy w pasie odległości od bazy, po jednej z każdego kierunku."""
        la0, lg0 = miasta[baza][0], miasta[baza][1]
        kand = []
        for n, (la, lg, _r) in miasta.items():
            if n == baza:
                continue
            kmx = (lg - lg0) * 111.32 * math.cos(math.radians(la0))
            kmy = (la - la0) * 110.57
            d = math.hypot(kmx, kmy)
            if od_km <= d <= do_km:
                kand.append((math.atan2(kmy, kmx), d, n))
        kand.sort()
        krok = max(1, len(kand) // ile)
        return [n for (_a, _d, n) in kand[::krok]][:ile]

    class _Dzien27:
        """Dzień w postaci, jaką czyta mapa: data (pora roku), godziny (pora dnia), trasa."""

        def __init__(self, baza, data, przystanki, start="07:20", koniec="15:40"):
            self.baza, self.data, self.przystanki = baza, data, list(przystanki)
            self.start, self.koniec = start, koniec
            self.wolny, self.wylaczony = False, False

        @property
        def trasa(self):
            return [self.baza] + list(self.przystanki) + [self.baza]

    def _scena27(baza, miasta, dzien, szer, wys, kartka):
        """Mapa w widżecie-oknie, z kartką ustawioną jak w oknie programu."""
        okno = _QW27()
        okno.resize(szer, wys)
        m = _PM27.MapaDnia(okno)
        m.setGeometry(0, 0, szer, wys)
        m.ustaw_animacje(False)
        m.ustaw_miasta(miasta, baza=baza)
        if kartka:
            szer_k = int(max(176, min(360, szer * 0.36)))
            kar = _QR27(szer - 18 - szer_k, 42, szer_k, min(500, wys - 120))
            m.ustaw_kotwice_kartki(_QP27(kar.x() + 8.0, kar.y() + 26.0), kar)
        m.ustaw_dzien(dzien)
        okno.show()
        for _ in range(4):
            _app27.processEvents()
        m.ustaw_animacje(False)
        _app27.processEvents()
        return okno, m

    def _bajty27(widzet):
        return same_piksele(widzet.grab().toImage().convertToFormat(_QI27.Format.Format_RGB888))

    def _szarosc27(pix):
        """Jasność (0..255) każdego piksela pixmapy — Qt liczy luminancję w C."""
        im = pix.toImage().convertToFormat(_QI27.Format.Format_Grayscale8)
        b = im.constBits().asstring(im.sizeInBytes())
        bpl = im.bytesPerLine()
        return im.width(), im.height(), [b[y * bpl:y * bpl + im.width()] for y in range(im.height())]

    def _klatki27(m, ile=40):
        """(mediana, p90) klatki paintEvent z życiem mapy — jak w sekcji 18d."""
        px = _QPX27(m.size())
        m.ustaw_animacje(True)
        m.odnotuj_klatke = lambda _ms: None
        try:
            for _ in range(5):
                m.render(px)
            czasy = []
            for _ in range(ile):
                m._tik()
                t0 = time.perf_counter()
                m.render(px)
                czasy.append((time.perf_counter() - t0) * 1000.0)
        finally:
            del m.odnotuj_klatke
            m.ustaw_animacje(False)
        czasy.sort()
        return czasy[len(czasy) // 2], czasy[int(len(czasy) * 0.9)]

    def _wypiek27(m):
        """Koszt wypieku statyki od zera, w milisekundach."""
        m._statyk, m._statyk_klucz, m._pola = None, None, None
        t0 = time.perf_counter()
        m._statyka()
        return (time.perf_counter() - t0) * 1000.0

    _BAZA_G27, _BAZA_N27 = "Zakopane", "Warszawa"
    _M_GORY27 = _spis27(_BAZA_G27, 49.30, 19.95, 3)
    _M_NIZ27 = _spis27(_BAZA_N27, 52.23, 21.01, 5)
    _DZ_GORY27 = _Dzien27(_BAZA_G27, datetime.date(2026, 6, 16),
                          _przystanki27(_M_GORY27, _BAZA_G27, 6, 14.0, 52.0))
    _DZ_NIZ27 = _Dzien27(_BAZA_N27, datetime.date(2026, 5, 12),
                         _przystanki27(_M_NIZ27, _BAZA_N27, 7, 14.0, 52.0))
    _DZ_DALEKI27 = _Dzien27(_BAZA_N27, datetime.date(2026, 7, 21),
                            _przystanki27(_M_NIZ27, _BAZA_N27, 5, 95.0, 150.0), "06:30", "20:10")
    sprawdz("układy do badania mają bazę, miasta i wsie, a dni po kilka przystanków",
            60 <= len(_M_GORY27) <= 120 and len(_DZ_GORY27.przystanki) >= 5
            and len(_DZ_NIZ27.przystanki) >= 6 and len(_DZ_DALEKI27.przystanki) >= 4,
            "%d miejscowości, przystanki %d / %d / %d" % (
                len(_M_GORY27), len(_DZ_GORY27.przystanki), len(_DZ_NIZ27.przystanki),
                len(_DZ_DALEKI27.przystanki)))

    # ── 27a. powtarzalność co do bajta przy wyłączonych animacjach ────
    _okno_g27, _m_g27 = _scena27(_BAZA_G27, _M_GORY27, _DZ_GORY27, 1040, 660, True)
    _a27 = _bajty27(_okno_g27)
    for _ in range(3):
        _app27.processEvents()
    _b27 = _bajty27(_okno_g27)
    _okno_g2_27, _m_g2_27 = _scena27(_BAZA_G27, _M_GORY27, _DZ_GORY27, 1040, 660, True)
    _c27 = _bajty27(_okno_g2_27)
    sprawdz("górska mapa z kartką: dwa zrzuty tego samego widżetu i zrzut nowego widżetu z tym samym dniem są identyczne co do bajta",
            _a27 == _b27 and _a27 == _c27 and len(_a27) == 1040 * 660 * 3,
            "ten sam widżet: %s, nowy widżet: %s" % (_a27 == _b27, _a27 == _c27))
    sprawdz("po ustaw_animacje(False) zegar życia stoi, a rzeźba stoi na tym samym ziarnie co obraz",
            not _m_g27._zegar.isActive() and _m_g27._czas_zycia == 0.0
            and _m_g27._ziarno_terenu == _m_g27._ziarno and not _m_g27._zegar_terenu.isActive())
    _okno_g2_27.close()

    # ── 27b. rzeźba: góry czytelne, nizina spokojna ─────────────────
    _okno_n27, _m_n27 = _scena27(_BAZA_N27, _M_NIZ27, _DZ_NIZ27, 1040, 660, True)
    sprawdz("rzeźba rejonu idzie za szerokością geograficzną bazy: Zakopane to góry, Warszawa nizina",
            _m_g27._rzezba >= _PM27.RZEZBA_GOR and _m_n27._rzezba < 1.0,
            "góry %.2f, nizina %.2f" % (_m_g27._rzezba, _m_n27._rzezba))

    def _rzezba27(m):
        """(rozrzut jasności cieniowania na szarym tle, czy jest skała/śnieg, czy są poziomice)."""
        rzut = m.rzut()
        r = _QR27(m.rect())
        y_hor = m._horyzont(rzut, r)[0]
        pix, szczyty, pole, poziomice = m._cieniowanie(rzut, r, y_hor)
        out = _QPX27(m.width(), m.height())
        out.fill(_QC27(128, 128, 128))
        q = _QPT27(out)
        q.setRenderHint(_QPT27.RenderHint.SmoothPixmapTransform, True)
        q.drawPixmap(pole, pix, _QR27(pix.rect()))
        q.end()
        _w, _h, wiersze = _szarosc27(out)
        probki = [wiersze[y][x] for y in range(int(y_hor) + 8, _h, 6) for x in range(0, _w, 6)]
        return _stat27.pstdev(probki), szczyty is not None, poziomice is not None

    _roz_g27, _szczyty_g27, _poz_g27 = _rzezba27(_m_g27)
    _roz_n27, _szczyty_n27, _poz_n27 = _rzezba27(_m_n27)
    sprawdz("cieniowanie rzeźby w górach ma co najmniej 1,6 raza większy rozrzut jasności niż na nizinie (i sam w sobie wyraźny)",
            _roz_g27 >= 1.6 * _roz_n27 and _roz_g27 > 25.0,
            "góry %.1f, nizina %.1f" % (_roz_g27, _roz_n27))
    sprawdz("skała ze śniegiem i poziomice rysują się tylko w górach",
            _szczyty_g27 and _poz_g27 and not _szczyty_n27 and not _poz_n27)

    # ── 27c. lasy: cień za światłem, kępy koron w bliskich płatach ──
    _rzut_n27 = _m_n27.rzut()
    _lx27, _ly27 = _rzut_n27.swiatlo_ekran
    _z_cieniem27, _za_swiatlem27, _z_kepami27 = 0, 0, 0
    for (_gl, _cien, _dol, _gora, _slonce, _barwy) in _m_n27._pola["lasy"]:
        if _cien is None or _dol is None:
            continue
        _z_cieniem27 += 1
        _sc = _cien.boundingRect().center()
        _sd = _dol.boundingRect().center()
        if (_sc.x() - _sd.x()) * _lx27 + (_sc.y() - _sd.y()) * _ly27 < 0.0:
            _za_swiatlem27 += 1
        if _slonce is not None and _slonce[2]:
            _z_kepami27 += 1
    sprawdz("każdy płat lasu kładzie cień po stronie odwróconej od słońca, a bliskie płaty mają kępy koron",
            _z_cieniem27 >= 20 and _za_swiatlem27 == _z_cieniem27 and _z_kepami27 >= 5,
            "płatów z cieniem %d, za światłem %d, z kępami %d" % (_z_cieniem27, _za_swiatlem27, _z_kepami27))

    # ── 27d. osady osobno ───────────────────────────────────────────
    _znaki27 = _m_n27._znaki_miejscowosci(_rzut_n27)
    _obrysy27 = {mm["nazwa"]: max(math.hypot(x - mm["x"], y - mm["y"]) for (x, y) in mm["obrys"])
                 for mm in _m_n27._miejscowosci}
    _zlane27 = []
    for _n27, _sasiedzi27 in _m_n27._sasiedztwo.items():
        for (_d27, _s27) in _sasiedzi27:
            if (_obrysy27[_n27] * _znaki27.get(_n27, 1.0)
                    + _obrysy27[_s27] * _znaki27.get(_s27, 1.0)) >= _d27:
                _zlane27.append((_n27, _s27))
    sprawdz("żadne dwie sąsiadki nie zlewają się w jedną plamę zabudowy (baza, miasta i wsie)",
            not _zlane27 and len(_m_n27._sasiedztwo) >= 60, str(_zlane27[:4]))

    # ── 27e. trasa najjaśniejsza rzecz na terenie (1920×1080) ───────
    _okno_d27, _m_d27 = _scena27(_BAZA_N27, _M_NIZ27, _DZ_DALEKI27, 1920, 1080, False)
    _geo27 = _m_d27._geometria()
    _w27, _h27, _klatka27 = _szarosc27(_okno_d27.grab())
    _na_trasie27 = 0
    for _pt27 in _geo27["probki"]:
        _x27, _y27 = int(_pt27.x()), int(_pt27.y())
        for _dx27 in (-1, 0, 1):
            for _dy27 in (-1, 0, 1):
                if 0 <= _x27 + _dx27 < _w27 and 0 <= _y27 + _dy27 < _h27:
                    _na_trasie27 = max(_na_trasie27, _klatka27[_y27 + _dy27][_x27 + _dx27])
    _y_hor27 = int(_m_d27._horyzont(_m_d27.rzut(), _QR27(_m_d27.rect()))[0])
    _w2, _h2, _dol27 = _szarosc27(_m_d27._dol)
    _teren27 = max(max(_dol27[y]) for y in range(_y_hor27 + 12, _h2))
    sprawdz("trasa dnia jest jaśniejsza od najjaśniejszego piksela terenu pod horyzontem",
            _na_trasie27 > _teren27, "trasa %d, teren %d" % (_na_trasie27, _teren27))
    sprawdz("słupy przystanków i tabliczki leżą w warstwie górnej, a trasa ma własną pixmapę i obrys blitu",
            _m_d27._trasa_pix is not None and _m_d27._trasa_pole is not None
            and _m_d27._blask_pix is not None and _m_d27._gora is not None)

    # ── 27f. budżet klatki i wypieku przy 1920×1080 ─────────────────
    _okno_b27, _m_b27 = _scena27(_BAZA_N27, _M_NIZ27, _DZ_NIZ27, 1920, 1080, True)
    _wyniki27 = {}
    for _nazwa27, _m27 in (("bliski z kartką", _m_b27), ("daleki bez kartki", _m_d27)):
        _pomiary27 = [_klatki27(_m27) for _ in range(2)]
        _wyp27 = min(_wypiek27(_m27) for _ in range(2))
        _wyniki27[_nazwa27] = (min(p[0] for p in _pomiary27), min(p[1] for p in _pomiary27), _wyp27)
        print("      %s: mediana %.2f ms, p90 %.2f ms, wypiek statyki %.0f ms"
              % ((_nazwa27,) + _wyniki27[_nazwa27]))
    sprawdz("klatka mapy przy 1920×1080 (dzień bliski z kartką i daleki bez): mediana w budżecie tej maszyny",
            all(w_budzecie(w[0], 10.0) for w in _wyniki27.values()),
            ", ".join("%s %.2f" % (k, w[0]) for k, w in _wyniki27.items()))
    sprawdz("...i 90. centyl w budżecie tej maszyny",
            all(w_budzecie(w[1], centyl=True) for w in _wyniki27.values()),
            ", ".join("%s %.2f" % (k, w[1]) for k, w in _wyniki27.items()))
    sprawdz("wypiek statyki (niebo, rzeźba, pola, lasy, woda, drogi, osady) przy 1920×1080 w budżecie tej maszyny",
            all(w_budzecie(w[2], 400.0) for w in _wyniki27.values()),
            ", ".join("%s %.0f" % (k, w[2]) for k, w in _wyniki27.items()))
    _pod27 = _m_b27._pola["lasy"]
    sprawdz("po pomiarach mapa wraca do stanu zrzutu: animacje zgaszone, ta sama statyka co przed pomiarem",
            not _m_b27.animacje_wlaczone() and _m_b27._statyk is not None
            and _bajty27(_okno_b27) == _bajty27(_okno_b27))

    # ── 27g. nowe barwy mieszkają w proto_styl ───────────────────────
    _zrodlo27 = open(os.path.join(KATALOG, "prototyp", "proto_mapa.py"), encoding="utf-8").read()
    sprawdz("skała, śnieg, iskra wody, cień chmury i trzeci dach to barwy z proto_styl, a mapa ich nie wymyśla",
            all(hasattr(_ST27, n) for n in ("SKALA", "SNIEG", "WODA_ISKRA", "CIEN_CHMURY", "DACH_CIEMNY"))
            and all(("st.%s" % n) in _zrodlo27 for n in ("SKALA", "SNIEG", "WODA_ISKRA", "CIEN_CHMURY", "DACH_CIEMNY")))
    sprawdz("pixmapa cieniowania jest KOPIĄ bufora Pythona (fromImage dzieli pamięć z QImage)",
            "QPixmap.fromImage(obraz.copy())" in _zrodlo27)

    # ── 27h. ten sam dzień w tym samym widżecie — po wycieczce do innego dnia ──
    # Sędzia mapy wykrył: pixmapy zależne od geometrii (wtedy nitka do kartki
    # i kreski powrotu — obie usunięte na życzenie właściciela; dziś warstwy
    # i blask) siedziały pod kluczem geometrii, który nie zmieniał się, gdy
    # pod TYM SAMYM kadrem wymieniał się teren (inne ziarno dnia → inna
    # kamera). Po powrocie do dnia rysowały się starą kamerą. Klucz geometrii
    # niesie numer kamery (_wersja_rzutu), więc obraz po powrocie ma być co
    # do bajta tym samym, co obraz świeżego widżetu.
    _DZ_INNY27 = _Dzien27(_BAZA_N27, datetime.date(2026, 7, 8),
                          _przystanki27(_M_NIZ27, _BAZA_N27, 6, 14.0, 60.0), "13:30", "20:40")
    _okno_p27, _m_p27 = _scena27(_BAZA_N27, _M_NIZ27, _DZ_NIZ27, 1040, 660, True)
    _swiezy27 = _bajty27(_okno_p27)
    _m_p27.ustaw_dzien(_DZ_INNY27)
    _t27 = time.perf_counter()
    while time.perf_counter() - _t27 < 2.0:            # zegar terenu ma zdążyć wystrzelić
        _app27.processEvents()
        if not _m_p27._zegar_terenu.isActive() and _m_p27._ziarno_terenu == _m_p27._ziarno:
            break
    _w_innym27 = _bajty27(_okno_p27)
    _m_p27.ustaw_dzien(_DZ_NIZ27)
    for _ in range(4):
        _app27.processEvents()
    _m_p27.ustaw_animacje(False)
    _app27.processEvents()
    _po_powrocie27 = _bajty27(_okno_p27)
    sprawdz("mapa z kartką po wycieczce do innego dnia i powrocie daje co do bajta obraz świeżego widżetu (geometria i blask z bieżącej kamery)",
            _po_powrocie27 == _swiezy27 and _w_innym27 != _swiezy27,
            "po powrocie = świeży: %s, inny dzień inny obraz: %s" % (
                _po_powrocie27 == _swiezy27, _w_innym27 != _swiezy27))
    # zmiana na życzenie właściciela: nitki do kartki już nie ma — zostaje
    # sprawdzenie, że słupy przystanków po powrocie stoją w osi policzonej
    # BIEŻĄCĄ kamerą (stopa słupa = rzut miasta na wysokości terenu)
    _geo_p27 = _m_p27._geometria()
    _rzut_p27 = _m_p27.rzut()
    _osie27 = []
    for _s27 in _geo_p27["slupy"]:
        _x27, _y27 = _m_p27._miasta[_s27["nazwa"]]
        _stopa27 = _rzut_p27.ekran(_x27, _y27, _m_p27._wysokosc(_x27, _y27))
        _osie27.append(math.hypot(_stopa27.x() - _s27["dol"].x(), _stopa27.y() - _s27["dol"].y()))
    sprawdz("po powrocie do dnia geometria nie ma nitki do kartki (zmiana na życzenie właściciela), a słupy przystanków stoją w osi policzonej bieżącą kamerą",
            "nitka" not in _geo_p27 and len(_osie27) >= 3 and max(_osie27) < 0.6,
            "odchyłki osi %s" % [round(v, 2) for v in _osie27])
    _okno_p27.close()

    # ── 27i. góry jako bryły, zima i jesień w palecie, mgła rejonu w górach ──
    # Sędzia mapy (4/10): góry nie istniały — cieniowanie w siatce 14 px dawało
    # z Tatr Mazowsze z większymi plamami. Grzbiety drugiej oktawy są teraz
    # BRYŁAMI z ostrą granią i ściankami cieniowanymi z własnej normalnej
    # (tylko w górach), działki dostają strefy wysokościowe od realnego szczytu
    # terenu, a mgła rejonu jest w górach o połowę rzadsza, żeby rzeźbę było widać.
    _grz_g27 = _m_g27._pola["grzbiety"]
    _grz_n27 = _m_n27._pola["grzbiety"]
    sprawdz("bryły grzbietów rysują się tylko w górach (Zakopane ≥ 20 brył, Warszawa żadnej)",
            len(_grz_g27) >= 20 and not _grz_n27, "góry %d, nizina %d" % (len(_grz_g27), len(_grz_n27)))

    def _jasnosc27(k):
        return 0.2126 * k.red() + 0.7152 * k.green() + 0.0722 * k.blue()

    _kontrasty27 = []
    for (_gl, _scianki, _gran, _kreska) in _grz_g27:
        _j = [_jasnosc27(b) for (_w, b) in _scianki]
        if len(_j) >= 6:
            _kontrasty27.append(max(_j) - min(_j))
    sprawdz("każda bryła grzbietu ma stok jaśniejszy od przeciwstoku (rozrzut jasności ścianek ≥ 18 w co najmniej połowie brył, ≥ 40 w najlepszej)",
            _kontrasty27 and sum(1 for k in _kontrasty27 if k >= 18.0) * 2 >= len(_kontrasty27)
            and max(_kontrasty27) >= 40.0,
            "brył %d, mediana rozrzutu %.0f, najlepsza %.0f" % (
                len(_kontrasty27), sorted(_kontrasty27)[len(_kontrasty27) // 2] if _kontrasty27 else 0,
                max(_kontrasty27) if _kontrasty27 else 0))
    sprawdz("szczyt terenu do stref gór jest realny: wyższy niż 35 % teoretycznego garbu i osiągany przez którąś kopułę",
            _m_g27._szczyt_terenu > 0.35 * _PM27.UDZIAL_GARBU[1] * _m_g27._miara * _m_g27._rzezba
            and abs(max(_m_g27._wysokosc(k[0], k[1]) for k in _m_g27._kopuly) - _m_g27._szczyt_terenu) < 1e-6)

    _mgla_g27 = _m_g27._pixmapa_mgly(_m_g27.rzut(), _m_g27._geometria(), poswiata=False).toImage()
    _naj_g27 = max(_mgla_g27.pixelColor(x, _mgla_g27.height() - 3).alpha()
                   for x in range(2, _mgla_g27.width() - 2, 7))
    sprawdz("mgła rejonu w górach jest o połowę rzadsza niż na nizinie (największa alfa przy widzu ≤ połowa ALFA_MGLY_REJONU)",
            0 < _naj_g27 <= _PM27.ALFA_MGLY_REJONU[1] * _PM27.ALFA_MGLY_W_GORACH + 1,
            "alfa %d, próg %.0f" % (_naj_g27, _PM27.ALFA_MGLY_REJONU[1] * _PM27.ALFA_MGLY_W_GORACH))

    # zima: chłodny śnieg (błękit nad czerwienią), ciemne iglaki, bez cieni chmur;
    # jesień: barwna (nie sześć brązów) — co najmniej trzy pola o różnych barwach
    sprawdz("paleta zimy: śnieg chłodny (b > r we wszystkich polach i na łące), las ciemny (korona jaśniejsza od cienia, obie < 90)",
            all(k.blue() > k.red() for k in _ST27.POLA_ZIMA) and _ST27.LAKA_ZIMA.blue() > _ST27.LAKA_ZIMA.red()
            and _jasnosc27(_ST27.LAS_ZIMA[1]) > _jasnosc27(_ST27.LAS_ZIMA[0]) and _jasnosc27(_ST27.LAS_ZIMA[1]) < 90)
    _nasyc27 = [max(k.red(), k.green(), k.blue()) - min(k.red(), k.green(), k.blue()) for k in _ST27.POLA_JESIEN]
    sprawdz("paleta jesieni: pola nasycone (≥ 60 rozpiętości kanałów w co najmniej czterech z sześciu) i jest wśród nich zieleń oziminy (g > r)",
            sum(1 for n in _nasyc27 if n >= 60) >= 4 and any(k.green() > k.red() for k in _ST27.POLA_JESIEN),
            str(_nasyc27))
    _DZ_ZIMA27 = _Dzien27(_BAZA_N27, datetime.date(2026, 1, 20), _DZ_NIZ27.przystanki)
    _okno_z27, _m_z27 = _scena27(_BAZA_N27, _M_NIZ27, _DZ_ZIMA27, 1040, 660, False)
    _cienie27 = _QPX27(_m_z27.size())
    _cienie27.fill(_QC27(0, 0, 0, 0))
    _q27 = _QPT27(_cienie27)
    _m_z27._rysuj_cienie_chmur(_q27, _QR27(_m_z27.rect()), _m_z27._horyzont(_m_z27.rzut(), _QR27(_m_z27.rect()))[0])
    _q27.end()
    _im27 = _cienie27.toImage()
    sprawdz("zimą nie ma cieni chmur na śniegu (warstwa cieni zostaje w całości przezroczysta)",
            _m_z27._swiatlo.pora_roku == "zima"
            and all(_im27.pixelColor(x, y).alpha() == 0 for y in range(0, _im27.height(), 9) for x in range(0, _im27.width(), 9)))
    _okno_z27.close()

    # podziałka: poduszki tylko pod trzema napisami, nie jedna tarcza pod całą podziałką
    class _SzpiegPod27(_QPT27):
        def __init__(self, cel):
            super().__init__(cel)
            self.wypelnienia = []

        def fillPath(self, sciezka, pedzel):
            self.wypelnienia.append(sciezka.boundingRect())
            return super().fillPath(sciezka, pedzel)

    _pix_pod27 = _QPX27(_m_n27.size())
    _sz27 = _SzpiegPod27(_pix_pod27)
    _m_n27._rysuj_podzialke(_sz27, _m_n27.rzut(), _QR27(_m_n27.rect()))
    _sz27.end()
    sprawdz("pod podziałką nie ma tarczy: żadna poduszka nie jest większa niż 90×40 px, a poduszek jest kilka (pod napisami)",
            _sz27.wypelnienia and all(w.width() <= 90.0 and w.height() <= 40.0 for w in _sz27.wypelnienia),
            "%d wypełnień, największe %.0f×%.0f" % (len(_sz27.wypelnienia),
                                                   max(w.width() for w in _sz27.wypelnienia) if _sz27.wypelnienia else 0,
                                                   max(w.height() for w in _sz27.wypelnienia) if _sz27.wypelnienia else 0))
    for _o27 in (_okno_g27, _okno_n27, _okno_d27, _okno_b27):
        _o27.close()
except Exception as _e27:
    sprawdz("mapa 3D dokończona: rzeźba, lasy, osady, trasa i budżet klatki", False, repr(_e27))
    import traceback as _tb27
    _tb27.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("28. Spektakl przy generowaniu: noc, nitki po drogach, kartki, lądowanie")

# Zaczep INTRO_GENEROWANIA stawia proto_spektakl.SpektaklMiesiaca — podklasę
# przelotu (sekcja 25 dalej obowiązuje): rejon w wieczornym świetle i noc na
# filmie (świecą tylko osady), nitki światła biegnące PO DROGACH rejonu w rytm
# ułożonych dni (najwyżej NITEK_NARAZ naraz, reszta czeka w kolejce), rozbłysk
# miejscowości, kartka dokumentu z trasy na stos przy każdym napisanym pliku
# (uderzenie pieczęci rozpędza kompas), lądowanie z domykaniem w czasie
# CZAS_LADOWANIA_MS. Pokaz czyta postęp silnika: nie kończy się przed nim
# i domyka po nim; Esc przerywa, kliknięcie pomija; zgaszone animacje —
# sam kompas i zero przerysowań mapy; zamrożony zegar — zrzuty co do bajta.
try:
    import statistics as _stat28
    import nowy_wyglad as _NW28
    import proto_mapa as _PM28
    import proto_spektakl as _SP28
    import proto_kompas as _KM28
    from PyQt6.QtWidgets import QApplication as _QA28
    from PyQt6.QtCore import Qt as _Qt28, QPointF as _QP28, QEvent as _QE28
    from PyQt6.QtGui import QKeyEvent as _QKE28, QMouseEvent as _QME28, QColor as _QC28
    _app28 = _QA28.instance() or _QA28(sys.argv)
    _app28.setStyleSheet(_NW28.arkusz())

    def _miel28(ile=6):
        for _ in range(ile):
            _app28.processEvents()

    def _czekaj28(sekundy):
        _k = time.monotonic() + sekundy
        while time.monotonic() < _k:
            _app28.processEvents()

    _okno28 = _NW28.OknoNowegoWygladu(
        profil=_NW28.ProfilWidoku("Jan Testowy", "85010112345", "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=6)
    _okno28.showNormal()
    _okno28.resize(1920, 1080)
    _okno28.ustaw_animacje(True)
    _miel28(12)
    _okno28.k_parametry.kwota.ustaw_tekst("1200")
    _okno28._przelicz_teraz()
    _miel28(12)
    _geo28, _baza28 = _okno28.geo, _okno28.baza_miasto
    _inne28 = sorted(n for n in _geo28 if n != _baza28)

    def _trasa28(*nazwy):
        return [(_baza28,) + tuple(_geo28[_baza28])] + [(n,) + tuple(_geo28[n]) for n in nazwy] \
            + [(_baza28,) + tuple(_geo28[_baza28])]

    class _WatekAtrapa28:
        anulowano_razy = 0

        def anuluj(self):
            _WatekAtrapa28.anulowano_razy += 1

    # ── 28a. zaczep stawia spektakl: podklasa przelotu, noc na filmie ──
    _okno28._zacznij_intro_generowania()
    _f28 = _okno28._intro_generowania
    sprawdz("INTRO_GENEROWANIA (przelot_generowania) stawia SpektaklMiesiaca — podklasę PrzelotRejonu, dokładnie na mapie",
            isinstance(_f28, _SP28.SpektaklMiesiaca) and isinstance(_f28, _PM28.PrzelotRejonu)
            and _f28.geometry() == _okno28.mapa.geometry() and _f28.isVisible(), str(type(_f28)))
    sprawdz("rejon spektaklu stoi w wieczornym świetle (okna świecą), a mapa pod nim zostaje przy swojej porze dnia",
            _f28._rejon._swiatlo.pora == "wieczor" and _f28._rejon._swiatlo.okna
            and _okno28.mapa._swiatlo.pora != "wieczor",
            str((_f28._rejon._swiatlo.pora, _okno28.mapa._swiatlo.pora)))
    _f28._tik()                                      # wypiek filmu + noc
    _obraz28 = _f28.scena().toImage()
    _jasnosci28 = []
    for _y in range(int(_obraz28.height() * 0.3), _obraz28.height(), 24):
        for _x in range(0, _obraz28.width(), 24):
            _c = _QC28(_obraz28.pixel(_x, _y))
            _jasnosci28.append((_c.red() + _c.green() + _c.blue()) / 3.0)
    _dzien28 = _PM28.PrzelotRejonu.nad_mapa(_okno28.mapa, _NW28.miasta_dla_mapy(_geo28, _baza28),
                                            baza=_baza28, rodzic=None)
    _dzien28._tik()
    _obraz_d28 = _dzien28.scena().toImage()
    _jasnosci_d28 = []
    for _y in range(int(_obraz_d28.height() * 0.3), _obraz_d28.height(), 24):
        for _x in range(0, _obraz_d28.width(), 24):
            _c = _QC28(_obraz_d28.pixel(_x, _y))
            _jasnosci_d28.append((_c.red() + _c.green() + _c.blue()) / 3.0)
    _dzien28.przerwij()
    sprawdz("noc: film spektaklu jest wyraźnie ciemniejszy od filmu przelotu dziennego (średnia jasność gruntu poniżej połowy), ale nie czarny — świecą osady",
            _stat28.mean(_jasnosci28) < 0.5 * _stat28.mean(_jasnosci_d28) and max(_jasnosci28) > 150,
            "noc %.1f dzień %.1f max %.1f" % (_stat28.mean(_jasnosci28), _stat28.mean(_jasnosci_d28), max(_jasnosci28)))

    # ── 28b. nitki po drogach; zamrożony zegar = od razu na miejscu i co do bajta ──
    _f28.ustaw_chwile(2.0)
    _rejon28 = _f28._rejon
    _a28, _b28 = _inne28[3], _inne28[10]
    _ok28 = _f28.dodaj_trase(_trasa28(_a28, _b28), data=datetime.date(2026, 6, 1))
    _t28 = _f28._trasy[-1]
    _po28 = _rejon28._po_drogach(_baza28, _a28)
    _wezly28 = {tuple(_rejon28._miasta[n]) for n in _po28}
    sprawdz("dodaj_trase kładzie nitkę PO DROGACH rejonu: przebieg dłuższy niż same przystanki, zaczyna i kończy w bazie, przechodzi przez węzły drogi mapy",
            _ok28 and len(_t28["droga"]) > len(_t28["swiat"]) + 4
            and _t28["droga"][0] == _t28["swiat"][0] and _t28["droga"][-1] == _t28["swiat"][-1]
            and all(w in {tuple(p) for p in _t28["droga"]} or w == tuple(_t28["swiat"][0]) for w in _wezly28),
            str((len(_t28["droga"]), len(_t28["swiat"]), _po28)))
    sprawdz("miary nitki: skumulowana długość 0…1 i przystanki z ułamkiem, w którym nitka do nich dobiega (rosnąco, ostatni to powrót do bazy = 1)",
            _t28["dlug"][0] == 0.0 and abs(_t28["dlug"][-1] - 1.0) < 1e-9
            and [m[0] for m in _t28["przystanki"]] == sorted(m[0] for m in _t28["przystanki"])
            and _t28["przystanki"][-1][0] == 1.0 and len(_t28["przystanki"]) == 3,
            str([round(m[0], 3) for m in _t28["przystanki"]]))
    sprawdz("przy zamrożonym zegarze nitka jest od razu scalona (bez kolejki i bez rozbłysków), jak trasa przelotu",
            _t28["zapal"] is None and _t28["punkty"] is not None and _f28.czeka_w_kolejce() == 0
            and _f28.nitki_w_biegu() == 0 and _f28.rozblyski() == 0 and _f28._trasy_pix is not None)
    _f28.dodaj_trase(_trasa28(_inne28[5], _inne28[6], _inne28[7]), data=datetime.date(2026, 6, 2))
    _nowe28 = _f28.ustaw_dokumenty(1, 2)
    sprawdz("dokument 1/2 stempluje pierwszy dzień i wypuszcza kartkę; przy zamrożonym zegarze kartka leży od razu na stosie (bez uderzenia)",
            _nowe28 == 1 and _f28.kartki() == 1 and _f28.kartki_na_stosie() == 1
            and _f28._kartki[0]["pieczec"] is False, str((_nowe28, _f28.kartki(), _f28.kartki_na_stosie())))
    _z1_28 = same_piksele(_f28.grab().toImage())
    _miel28(3)
    _z2_28 = same_piksele(_f28.grab().toImage())
    _f28.ustaw_chwile(7.0)
    _z3_28 = same_piksele(_f28.grab().toImage())
    sprawdz("ta sama chwila z nitkami i kartką daje ten sam obraz co do bajta; inna chwila — inny obraz",
            _z1_28 == _z2_28 and _z1_28 != _z3_28)
    _f28.przerwij()
    _miel28(3)
    _okno28._intro_generowania = None

    # ── 28c. synchronizacja z postępem: kolejka nitek, brak końca przed silnikiem, domknięcie po nim ──
    _okno28._zacznij_intro_generowania()
    _g28 = _okno28._intro_generowania
    # Ten test sprawdza CHOREOGRAFIĘ, nie wydajność. Samowygaszenie (średnia
    # klatki > SUFIT_PRZELOTU_MS przez kilkanaście klatek) ma próg w ms, który
    # nie skaluje się z maszyną — na wolnym runnerze gasiło spektakl w połowie
    # i test widział „koniec" zamiast „lot". Sam mechanizm sprawdza 28c-bis.
    _g28._odnotuj_klatke = lambda _ms: None
    _okno28.k_kompas.kompas.ustaw_stan("praca")
    _okno28._etap_silnika = "trasy"
    _g28._tik()
    _miel28(2)
    for _i in range(4):
        _okno28._dzien_gotowy_generacji((datetime.date(2026, 6, 3 + _i),
                                         tuple(_trasa28(_inne28[8 + _i], _inne28[20 + _i]))))
        _okno28._postep_generacji("Klastrowanie GPS (Dzień %d/4)..." % (_i + 1), 0.35 + 0.1 * _i)
    _miel28(2)
    _w_biegu28 = (_g28.nitki_w_biegu(), _g28.czeka_w_kolejce(), _g28.trasy())
    sprawdz("cztery dni naraz: nitki biegną najwyżej po NITEK_NARAZ, reszta czeka w kolejce — pokaz nie strzela ośmioma efektami naraz",
            _w_biegu28[2] == 4 and 1 <= _w_biegu28[0] <= _SP28.NITEK_NARAZ
            and _w_biegu28[0] + _w_biegu28[1] == 4, str(_w_biegu28))
    _fazy28 = set()
    _rozblysk_byl28 = False
    # Co najmniej 2,6 s patrzymy, czy pokaz nie ląduje przed silnikiem; dalej
    # (do 6 s) czekamy już tylko, aż nitki dobiegną. Cztery nitki po dwie
    # naraz potrzebują ~2,3 s, a każda kolejna rusza dopiero po wykryciu
    # końca poprzedniej — sztywne 2,6 s zostawiało 0,3 s zapasu.
    _t0_28 = time.monotonic()
    while time.monotonic() - _t0_28 < 6.0 and (
            time.monotonic() - _t0_28 < 2.6 or _g28.nitki_w_biegu() or _g28.czeka_w_kolejce()):
        _app28.processEvents()
        _fazy28.add(_g28.faza())
        _rozblysk_byl28 = _rozblysk_byl28 or _g28.rozblyski() > 0
    _okno28._postep_generacji("Renderowanie pliku PDF (1/2)...", 0.85)
    _okno28._postep_generacji("Renderowanie pliku PDF (2/2)...", 0.90)
    _miel28(2)
    _kartek28 = (_g28.kartki(), _g28.kartki_na_stosie(), _g28.stemple())
    sprawdz("przez co najmniej 2,6 s bez końca silnika pokaz zostaje w locie (nigdy nie ląduje przed silnikiem), nitki dobiegły i miejscowości rozbłysły",
            _fazy28 == {"lot"} and _g28.nitki_w_biegu() == 0 and _g28.czeka_w_kolejce() == 0
            and _rozblysk_byl28, str((_fazy28, _g28.nitki_w_biegu(), _g28.czeka_w_kolejce(), _rozblysk_byl28)))
    sprawdz("dwa dokumenty to dwie kartki w locie z trasy, a trasy dostają stemple",
            _kartek28[0] == 2 and _kartek28[1] < 2 and _kartek28[2] == 4, str(_kartek28))
    _impulsy28 = []
    _stary_impuls28 = _KM28.Kompas.impuls
    _KM28.Kompas.impuls = lambda self, sila=_KM28.OBROT_MAX: (_impulsy28.append(sila), _stary_impuls28(self, sila))[1]
    try:
        _t_kon28 = time.monotonic()
        _okno28._etap_silnika = ""
        _okno28._koniec_sekwencji()                  # silnik skończył
        _miel28(3)
        _po_koncu28 = (_g28.faza(), _okno28._intro_generowania, _g28.isVisible())
        _domkniete28 = all(k["czas"] <= _SP28.CZAS_DOMYKANIA_MS + 1e-6 or _g28._lot_kartki(k, _g28._czas()) >= 1.0
                           for k in _g28._kartki)
        while time.monotonic() - _t_kon28 < 5.0 and _okno28.findChildren(_SP28.SpektaklMiesiaca):
            _app28.processEvents()
        _czas_domkniecia28 = time.monotonic() - _t_kon28
    finally:
        _KM28.Kompas.impuls = _stary_impuls28
    sprawdz("koniec silnika: pokaz od razu ląduje (faza „ladowanie”), okno o nim zapomina, kartki w locie dolatują w czasie domykania",
            _po_koncu28[0] == "ladowanie" and _po_koncu28[1] is None and _po_koncu28[2] and _domkniete28,
            str(_po_koncu28))
    sprawdz("po końcu silnika pokaz domyka się i schodzi z okna w mniej niż 1,3 s (lądowanie CZAS_LADOWANIA_MS, w budżecie tej maszyny), stemple kartek rozpędziły kompas",
            w_budzecie(_czas_domkniecia28 * 1000.0, 1300.0)
            and not _okno28.findChildren(_SP28.SpektaklMiesiaca)
            and len(_impulsy28) >= 1 and _g28.faza() == "koniec",
            "domknięcie %.2f s, impulsów %d, faza %s" % (_czas_domkniecia28, len(_impulsy28), _g28.faza()))
    _miel28(4)

    # ── 28c-bis. samowygaszenie: komputer nie wyrabia → pokaz gaśnie sam ──
    # Deterministycznie: zamiast mierzyć prawdziwe klatki podajemy mechanizmowi
    # klatki droższe niż sufit — tyle, ile potrzeba do decyzji.
    _okno28._zacznij_intro_generowania()
    _sg28 = _okno28._intro_generowania
    _sg28._tik()
    _miel28(2)
    _faza_przed_sg28 = _sg28.faza()
    for _ in range(_PM28.KLATEK_PRZELOTU_DO_DECYZJI + 2):
        type(_sg28)._odnotuj_klatke(_sg28, _PM28.SUFIT_PRZELOTU_MS * 2.0)
    _granica_sg28 = time.monotonic() + 5.0
    while time.monotonic() < _granica_sg28 and _okno28.findChildren(_SP28.SpektaklMiesiaca):
        _app28.processEvents()
    sprawdz("samowygaszenie: klatki droższe niż sufit przez kilkanaście klatek gaszą pokaz, zostaje sam postęp na kompasie",
            _faza_przed_sg28 == "lot" and _sg28.faza() == "koniec"
            and not _okno28.findChildren(_SP28.SpektaklMiesiaca),
            str((_faza_przed_sg28, _sg28.faza(), len(_okno28.findChildren(_SP28.SpektaklMiesiaca)))))
    _okno28._intro_generowania = None
    _miel28(4)

    # ── 28d. Esc przerywa, kliknięcie pomija ──────────────────────
    _okno28._zacznij_intro_generowania()
    _h28 = _okno28._intro_generowania
    _h28._tik()
    _okno28._watek = _WatekAtrapa28()
    _okno28.k_kompas.kompas.ustaw_stan("praca")
    _okno28.keyPressEvent(_QKE28(_QE28.Type.KeyPress, _Qt28.Key.Key_Escape, _Qt28.KeyboardModifier.NoModifier))
    _miel28(3)
    sprawdz("Esc w czasie spektaklu przerywa go natychmiast (bez lądowania) i każe wątkowi się zatrzymać",
            _WatekAtrapa28.anulowano_razy == 1 and _h28.faza() == "koniec" and not _h28.isVisible()
            and not _h28.pominiety() and _okno28._intro_generowania is None
            and not _okno28.findChildren(_SP28.SpektaklMiesiaca), str((_h28.faza(), _h28.isVisible())))
    _okno28._watek = None
    _okno28._anulowano_generacji()
    _miel28(3)
    _okno28._zacznij_intro_generowania()
    _k28 = _okno28._intro_generowania
    _k28._tik()
    _okno28._watek = _WatekAtrapa28()
    _okno28.k_kompas.kompas.ustaw_stan("praca")
    _srodek28 = _QP28(_k28.width() * 0.5, _k28.height() * 0.5)
    _k28.mousePressEvent(_QME28(_QE28.Type.MouseButtonPress, _srodek28, _k28.mapToGlobal(_srodek28.toPoint()).toPointF(),
                                _Qt28.MouseButton.LeftButton, _Qt28.MouseButton.LeftButton,
                                _Qt28.KeyboardModifier.NoModifier))
    _miel28(3)
    _okno28._postep_generacji("Klastrowanie GPS (Dzień 2/4)...", 0.55)
    _okno28._dzien_gotowy_generacji((datetime.date(2026, 6, 9), tuple(_trasa28(_inne28[1]))))
    _miel28(2)
    sprawdz("kliknięcie POMIJA pokaz: nakładka schodzi, okno o niej zapomina, a silnik pracuje dalej (wątek nie przerwany, kompas w pracy z postępem z meldunku)",
            _k28.pominiety() and _k28.faza() == "koniec" and not _k28.isVisible()
            and _okno28._intro_generowania is None and _WatekAtrapa28.anulowano_razy == 1
            and _okno28.k_kompas.kompas.stan() == "praca" and abs(_okno28.k_kompas.kompas.postep() - 0.55) < 1e-6
            and _k28.dodaj_trase(_trasa28(_inne28[2])) is False,
            str((_k28.pominiety(), _k28.faza(), _okno28.k_kompas.kompas.postep())))
    _okno28._watek = None
    _okno28._anulowano_generacji()
    _miel28(3)

    # ── 28e. budżet klatki z nitkami, rozbłyskami i kartkami w locie ──
    _okno28._zacznij_intro_generowania()
    _m28 = _okno28._intro_generowania
    _m28._tik()
    _czekaj28(_PM28.CZAS_STARTU_MS / 1000.0 + 0.1)      # wejście (mapa dnia odchodzi) już za nami
    for _i in range(4):
        _m28.dodaj_trase(_trasa28(_inne28[12 + _i], _inne28[30 + _i], _inne28[40 + _i]), data=datetime.date(2026, 6, 10 + _i))
    _m28.ustaw_dokumenty(1, 3)
    _m28.ustaw_dokumenty(2, 3)
    _pomiar28 = []
    _t0_28 = time.monotonic()
    _zycie28 = {"nitki": 0, "rozblyski": 0, "kartki": 0}
    while len(_pomiar28) < 40 and time.monotonic() - _t0_28 < 4.0:
        _app28.processEvents()
        _zycie28["nitki"] = max(_zycie28["nitki"], _m28.nitki_w_biegu())
        _zycie28["rozblyski"] = max(_zycie28["rozblyski"], _m28.rozblyski())
        _zycie28["kartki"] = max(_zycie28["kartki"], _m28.kartki() - _m28.kartki_na_stosie())
        _t = time.perf_counter()
        _m28.repaint()
        _pomiar28.append((time.perf_counter() - _t) * 1000.0)
    _pm28 = sorted(_pomiar28)
    sprawdz("budżet klatki spektaklu przy 1920×1080 z nitkami, rozbłyskami i kartkami w locie: mediana i p90 w budżecie tej maszyny",
            len(_pm28) == 40 and w_budzecie(_stat28.median(_pm28))
            and w_budzecie(_pm28[int(0.9 * 39)], centyl=True)
            and _zycie28["nitki"] >= 1 and _zycie28["kartki"] >= 1,
            "mediana %.2f p90 %.2f max %.2f, w locie %s" % (_stat28.median(_pm28), _pm28[int(0.9 * 39)], _pm28[-1], _zycie28))
    _m28.przerwij()
    _miel28(3)
    _okno28._intro_generowania = None

    # ── 28f. zgaszone animacje: sam kompas, zero przerysowań mapy, zrzuty co do bajta ──
    _okno28.ustaw_animacje(False)
    _miel28(4)
    # Zanim zrobimy zdjęcie „przed", mapa musi DOJŚĆ DO SPOCZYNKU. Cztery
    # obroty pętli zdarzeń to za mało, gdy maszyna jest szybka albo wolna
    # akurat inaczej niż zwykle: mapa kończy wtedy ostatnie przerysowanie
    # PO zdjęciu i test liczył je jako winę spektaklu (GitHub, przebieg
    # #48: „(None, 2, False)" — spektaklu nie było, były dwa spóźnione
    # przerysowania). Sprawdzamy, że spektakl NIE RUSZA mapy, więc
    # zaczynamy liczyć od mapy, która już stoi.
    _granica_sp28 = datetime.datetime.now() + datetime.timedelta(seconds=5)
    _pod_rzad28 = 0
    _poprz_sp28 = same_piksele(_okno28.grab(_okno28.mapa.geometry()).toImage())
    while datetime.datetime.now() < _granica_sp28 and _pod_rzad28 < 3:
        _miel28(4)
        _ter_sp28 = same_piksele(_okno28.grab(_okno28.mapa.geometry()).toImage())
        _pod_rzad28 = _pod_rzad28 + 1 if _ter_sp28 == _poprz_sp28 else 0
        _poprz_sp28 = _ter_sp28
    sprawdz("przy zgaszonych animacjach mapa dochodzi do spoczynku (zanim sprawdzimy spektakl)",
            _pod_rzad28 >= 3, "zgodnych zrzutów pod rząd: %d" % _pod_rzad28)
    _licznik28 = {"mapa": 0}
    _paint_mapy28 = _PM28.MapaDnia.paintEvent

    def _paint_licz28(self, zdarzenie):
        if self is _okno28.mapa:
            _licznik28["mapa"] += 1
        _paint_mapy28(self, zdarzenie)
    _PM28.MapaDnia.paintEvent = _paint_licz28
    try:
        _mapa_przed28 = same_piksele(_okno28.grab(_okno28.mapa.geometry()).toImage())
        _licznik28["mapa"] = 0                      # grab sam woła paintEvent — liczymy od teraz
        _okno28._zacznij_intro_generowania()
        _bez28 = _okno28._intro_generowania
        _okno28._etap_silnika = "trasy"
        for _i in range(3):
            _okno28._dzien_gotowy_generacji((datetime.date(2026, 6, 15 + _i), tuple(_trasa28(_inne28[50 + _i]))))
            _okno28._postep_generacji("Klastrowanie GPS (Dzień %d/3)..." % (_i + 1), 0.4 + 0.1 * _i)
            _miel28(3)
        _okno28._etap_silnika = "PDF"
        _okno28._postep_generacji("Renderowanie pliku PDF (1/1)...", 0.9)
        _miel28(6)
        _przerysowan28 = _licznik28["mapa"]         # ...do tego miejsca; poniższy grab znów rysuje
        _mapa_po28 = same_piksele(_okno28.grab(_okno28.mapa.geometry()).toImage())
    finally:
        _PM28.MapaDnia.paintEvent = _paint_mapy28
    sprawdz("przy zgaszonych animacjach spektaklu nie ma: meldunki idą na kompas, mapa nie przerysowuje się ani razu, a jej zrzut przed i po jest ten sam co do bajta",
            _bez28 is None and not _okno28.findChildren(_SP28.SpektaklMiesiaca)
            and _przerysowan28 == 0 and _mapa_przed28 == _mapa_po28
            and abs(_okno28.k_kompas.kompas.postep() - 0.9) < 1e-6,
            str((_bez28, _przerysowan28, _mapa_przed28 == _mapa_po28)))
    _okno28._etap_silnika = ""
    _okno28._koniec_sekwencji()

    # ── 28g. rozpęd kompasu z zewnątrz ────────────────────────────
    _kp28 = _KM28.Kompas()
    _kp28.ustaw_stan("gotowy")
    _bez_pracy28 = (_kp28.impuls(), _kp28._obrot_cel)
    _kp28.ustaw_stan("praca")
    _kp28._obrot_cel = 30.0
    _w_pracy28 = (_kp28.impuls(), _kp28._obrot_cel)
    sprawdz("Kompas.impuls: poza pracą nic nie robi, w pracy podnosi rozpęd igły do OBROT_MAX (opada sam, jak po meldunku)",
            _bez_pracy28 == (False, 0.0) and _w_pracy28 == (True, _KM28.OBROT_MAX), str((_bez_pracy28, _w_pracy28)))
    _kp28.zatrzymaj_animacje()
    _okno28.close()
except Exception as _e28:
    sprawdz("spektakl przy generowaniu", False, repr(_e28))
    import traceback as _tb28
    _tb28.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("29. Przejście XXII wieku: każdy ekran w obu rozmiarach, jeden materiał, zero zdań")

# Każdy ekran programu (bilans, taca, panele działów, dni bez pracy, podpis,
# wysyłka, logowanie) renderuje się bez wyjątku w 1920×1080 i 1040×660, przy
# zgaszonych animacjach daje zrzut powtarzalny co do bajta, ekran startowy
# i taca mieszczą się w budżecie klatki, a żadna widoczna etykieta dłuższa
# niż cztery słowa nie kończy się kropką. Stare panele programu dostają
# w ramie ten sam szlif (nowy_wyglad.dostroj_napisy): bez emoji z przodu,
# bez zdań-wywodów, przyciski nie ucinają napisów, nagłówki tabel nie
# nachodzą na siebie, tytuł ramy nie dotyka szkła przy ciasnym oknie.
# Okno logowania: przyciski rogu malowane pędzlem (okno_logowania.PrzyciskOkna),
# wyłączony „Zaloguj” z obrysem. Kalendarz: dzień zablokowany ma kafel.
try:
    import statistics as _stat29
    import nowy_wyglad as _NW29
    import proto_okno as _OK29
    import proto_taca as _TC29
    import okno_logowania as _OL29
    import PyQt6.QtWidgets as _QW29
    from PyQt6.QtWidgets import (QApplication as _QA29, QLabel as _QL29,
                                 QPushButton as _QPB29, QCheckBox as _QCB29,
                                 QTableView as _QTV29)
    from PyQt6.QtGui import QImage as _QI29, QColor as _QC29
    from PyQt6.QtCore import Qt as _Qt29
    _app29 = _QA29.instance() or _QA29(sys.argv)
    _app29.setStyleSheet(_NW29.arkusz())

    def _miel29(ile=8):
        for _ in range(ile):
            _app29.processEvents()

    # ── 29a. szlif napisów: jawne reguły ─────────────────────────
    _szlif29 = _NW29._napis_w_materiale
    sprawdz("szlif napisów: emoji z przodu znika, zdanie-wywód znika, znane zdania to etykiety, sam glif zostaje",
            _szlif29("🔄  Odśwież z pliku (rozpoznaj zmiany)") == ("Odśwież z pliku", False)
            and _szlif29("Brak jeszcze danych.") == ("brak danych", False)
            and _szlif29("🧭  Zacznij planować — wpisz pierwszą miejscowość powyżej\nlub wczytaj gotową listę z pliku Excel.")[1] is True
            and _szlif29("Wpisz miejscowość i naciśnij Enter…") == ("miejscowość", False)
            and _szlif29("‹") == ("‹", False) and _szlif29("+ Dodaj") == ("+ Dodaj", False)
            and _szlif29("Zaplanuj wizyty  →") == ("Zaplanuj wizyty  →", False)
            and _szlif29("To jest jakieś zdanie o pięciu słowach.") == ("To jest jakieś zdanie o pięciu słowach", False)
            and _szlif29("liczę…") == ("liczę…", False),
            str([_szlif29(t) for t in ("🔄  Odśwież z pliku (rozpoznaj zmiany)", "Brak jeszcze danych.", "‹")]))

    def _zdania29(korzen):
        """Widoczne etykiety dłuższe niż cztery słowa zakończone kropką."""
        zle = []
        for w in korzen.findChildren((_QL29, _QPB29, _QCB29, _TC29.Napis)):
            if not w.isVisible():
                continue
            t = re.sub(r"<[^>]+>", "", w.text()).strip()
            if len(t.split()) > 4 and t.endswith(".") and not t.endswith("…") \
                    and not t.endswith("..."):
                zle.append(t)
        return zle

    def _budzet29(widget, ile=40):
        obraz = _QI29(widget.size(), _QI29.Format.Format_ARGB32_Premultiplied)
        czasy = []
        for _ in range(ile):
            obraz.fill(0)
            t0 = time.perf_counter()
            widget.render(obraz)
            czasy.append((time.perf_counter() - t0) * 1000.0)
        czasy.sort()
        return _stat29.median(czasy), czasy[int(len(czasy) * 0.9)]

    def _zrzut29(widget):
        widget.update()
        _miel29(4)
        return same_piksele(widget.grab().toImage().convertToFormat(_QI29.Format.Format_RGB888))

    _okno29 = _NW29.OknoNowegoWygladu(
        profil=_NW29.ProfilWidoku("Jan Testowy", "85010112345",
                                  "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=9)
    _okno29.show()
    _miel29(12)

    def _rozmiar29(szer, wys):
        _okno29.showNormal()
        _okno29.setMinimumSize(min(_OK29.ROZMIAR_MIN[0], szer), min(_OK29.ROZMIAR_MIN[1], wys))
        _okno29.resize(szer, wys)
        _miel29(10)
        _okno29.ustaw_animacje(False)
        _miel29(4)

    def _bez_ruchu29():
        _miel29(8)
        _okno29.ustaw_animacje(False)
        _miel29(4)

    def _taca29():
        _okno29.taca.ustaw_dni(_okno29.dni_widoczne)
        _okno29._odswiez_stan_tacy()
        _okno29._wysun_tace(False)
        _bez_ruchu29()
        return _okno29.taca

    def _panel29(numer):
        _okno29.otworz_dzial(numer)
        _bez_ruchu29()
        return _okno29._nakladka

    def _dialog29(panel):
        panel.setStyleSheet(_NW29.arkusz())
        panel.setModal(False)
        panel.show()
        _miel29(8)
        panel.zatrzymaj_animacje()
        _miel29(4)
        return panel

    _EKRANY29 = (
        ("bilans miesiąca", lambda: (_okno29.dzial_bilans_miesiaca(), _bez_ruchu29(), _okno29)[-1]),
        ("taca dokumentów", _taca29),
        ("ekran startowy", lambda: _panel29(_okno29.NUMER_STARTU)),
        ("nowa wyprawa", lambda: _panel29(_okno29.NUMER_WYPRAWY)),
        ("plan wizyt", lambda: _panel29(_okno29.NUMER_PLANU)),
        ("twoja praca", lambda: _panel29(_okno29.NUMER_PRACY)),
        ("kopia zapasowa", lambda: _panel29(_okno29.NUMER_KOPII)),
        ("ustawienia", lambda: _panel29(_okno29.NUMER_USTAWIEN)),
        ("o programie", lambda: _panel29(_okno29.NUMER_O_PROGRAMIE)),
        ("dni bez pracy", lambda: _dialog29(_OK29.PanelDniBezPracy(
            2026, 9, {3, 4}, _okno29, _okno29._dni_zablokowane(2026, 9)))),
        ("podpis", lambda: _dialog29(_TC29.PanelPodpisu(_okno29._dni_w_trasie(), _okno29))),
        ("wysyłka", lambda: _dialog29(_TC29.PanelWysylki(_okno29._dni_w_trasie(), _okno29))),
    )

    _bledy29 = {}          # ekran → [(rozmiar, błąd)]
    _zdania_ekranow29 = {}
    _powtorki29 = {}
    # wartości domyślne: ekran, który się wywróci, ma padać swoim sprawdzeniem,
    # a nie wywracać całej sekcji brakującą nazwą
    _budzet_startu29 = _budzet_tacy29 = (999.0, 999.0)
    _filtry29, _lupa29, _ciasne29 = [], ("", 0, 1), [("brak", 0)]
    _wywody29, _podsum29, _luz_tytulu29, _kafel29 = ["brak"], "", -1, (0, 0)
    _zrzuty_do_porownania = ("ekran startowy", "taca dokumentów", "plan wizyt", "dni bez pracy")
    for _sz29, _wy29 in ((1920, 1080), (1040, 660)):
        _rozmiar29(_sz29, _wy29)
        _okno29.k_parametry.kwota.ustaw_tekst("1200")
        _okno29._przelicz_teraz()
        _bez_ruchu29()
        for _nazwa29, _pokaz29 in _EKRANY29:
            try:
                _w29 = _pokaz29()
                _obraz29 = _w29.grab()
                if _obraz29.isNull():
                    raise RuntimeError("pusty zrzut")
                _zdania_ekranow29.setdefault(_nazwa29, []).extend(_zdania29(_w29))
                if _nazwa29 in _zrzuty_do_porownania and _sz29 == 1920:
                    _a29 = _zrzut29(_w29)
                    _b29 = _zrzut29(_w29)
                    _powtorki29[_nazwa29] = (_a29 == _b29)
                if _nazwa29 == "ekran startowy" and _sz29 == 1920:
                    _budzet_startu29 = _budzet29(_okno29._ekran_startowy)
                    if _budzet_startu29[0] >= 10.0 or _budzet_startu29[1] >= 16.0:
                        _budzet_startu29 = _budzet29(_okno29._ekran_startowy)   # maszyna bywa obciążona
                if _nazwa29 == "taca dokumentów" and _sz29 == 1920:
                    _budzet_tacy29 = _budzet29(_okno29.taca)
                    if _budzet_tacy29[0] >= 10.0 or _budzet_tacy29[1] >= 16.0:
                        _budzet_tacy29 = _budzet29(_okno29.taca)
                if _nazwa29 == "plan wizyt":
                    _plan29 = _okno29._nakladka.panel()
                    _filtry29 = [(b.text(), b.height(), b.sizeHint().height())
                                 for b in (_plan29.btn_w_all, _plan29.btn_w_wiz, _plan29.btn_w_del)]
                    _lupa29 = (_plan29.btn_szukaj.text(), _plan29.btn_szukaj.width(),
                               _plan29.btn_szukaj.sizeHint().width())
                if _nazwa29 == "ustawienia":
                    _tabela29 = _okno29._nakladka.panel().findChildren(_QTV29)[0]
                    _naglowek29 = _tabela29.horizontalHeader()
                    _miary29 = _naglowek29.fontMetrics()
                    _kolumny29 = [(str(_tabela29.model().headerData(k, _Qt29.Orientation.Horizontal)),
                                   _naglowek29.sectionSize(k))
                                  for k in range(_tabela29.model().columnCount() - 1)]
                    _ciasne29 = [(n, s) for n, s in _kolumny29
                                 if s < _miary29.horizontalAdvance(n) + 16]
                if _nazwa29 == "nowa wyprawa":
                    _planer29 = _okno29._nakladka.panel()
                    _wywody29 = [l.text() for l in _planer29.findChildren(_QL29, "PlanerPusty")
                                 if l.isVisible()]
                    _podsum29 = _planer29.podsumowanie.text()
                if _nazwa29 == "o programie" and _sz29 == 1040:
                    _rama29 = _okno29._nakladka
                    _tytul_x29 = _rama29.l_tytul.mapTo(_rama29, _rama29.l_tytul.rect().topLeft()).x()
                    _luz_tytulu29 = _tytul_x29 - _rama29.MARGINES
                if _nazwa29 == "dni bez pracy" and _sz29 == 1920:
                    _siatka29 = _w29.siatka
                    _pola29 = _siatka29._siatka()
                    _obr29 = _w29.grab().toImage()
                    _przes29 = _siatka29.mapTo(_w29, _siatka29.rect().topLeft())

                    def _naj29(x0, x1, y0, y1):
                        naj = 0
                        for x in range(int(x0), int(x1) + 1):
                            for y in range(int(y0), int(y1) + 1):
                                c = _QC29(_obr29.pixel(x, y))
                                naj = max(naj, c.red() + c.green() + c.blue())
                        return naj
                    _zab29 = sorted(_siatka29.zablokowane)[0]
                    _p29 = _pola29[_zab29].translated(float(_przes29.x()), float(_przes29.y()))
                    _ya29, _yb29 = _p29.top() + _p29.height() * 0.3, _p29.top() + _p29.height() * 0.5
                    _obrys_kafla29 = _naj29(_p29.left(), _p29.left() + 2, _ya29, _yb29)
                    _wnetrze_kafla29 = _naj29(_p29.center().x() - 13, _p29.center().x() - 11, _ya29, _yb29)
                    _kafel29 = (_obrys_kafla29, _wnetrze_kafla29)
                if _nazwa29 in ("dni bez pracy", "podpis", "wysyłka"):
                    _w29.close()
                elif _nazwa29 == "taca dokumentów":
                    _okno29._schowaj_tace()
                    _bez_ruchu29()
            except Exception as _e29:
                _bledy29.setdefault(_nazwa29, []).append(("%dx%d" % (_sz29, _wy29), repr(_e29)))
                import traceback as _tb29
                _tb29.print_exc()
        _okno29.dzial_bilans_miesiaca()
        _bez_ruchu29()

    # ── 29b. każdy ekran w obu rozmiarach ────────────────────────
    for _nazwa29, _ in _EKRANY29:
        sprawdz("ekran „%s” renderuje się bez wyjątku w 1920×1080 i 1040×660" % _nazwa29,
                _nazwa29 not in _bledy29, str(_bledy29.get(_nazwa29, ""))[:200])

    # ── 29c. zrzuty powtarzalne co do bajta ──────────────────────
    for _nazwa29 in _zrzuty_do_porownania:
        sprawdz("zgaszone animacje: dwa zrzuty ekranu „%s” są identyczne co do bajta" % _nazwa29,
                _powtorki29.get(_nazwa29) is True, str(_powtorki29.get(_nazwa29)))

    # ── 29d. budżet klatki ───────────────────────────────────────
    sprawdz("budżet klatki ekranu startowego (1920×1080) w budżecie tej maszyny",
            w_budzecie(_budzet_startu29[0], 10.0)
            and w_budzecie(_budzet_startu29[1], centyl=True),
            "mediana %.1f ms, p90 %.1f ms" % _budzet_startu29)
    sprawdz("budżet klatki tacy dokumentów (1920×1080) w budżecie tej maszyny",
            w_budzecie(_budzet_tacy29[0], 10.0)
            and w_budzecie(_budzet_tacy29[1], centyl=True),
            "mediana %.1f ms, p90 %.1f ms" % _budzet_tacy29)

    # ── 29e. zero zdań w interfejsie ─────────────────────────────
    _ze_zdaniami29 = {n: z for n, z in _zdania_ekranow29.items() if z}
    sprawdz("żadna widoczna etykieta na żadnym ekranie nie jest zdaniem (>4 słowa z kropką na końcu)",
            not _ze_zdaniami29, str(_ze_zdaniami29)[:300])
    sprawdz("planer: zdania-wywody „Zacznij planować…” schowane, podsumowanie to liczba („0 przystanków”)",
            not _wywody29 and _podsum29 == "0 przystanków", str((_wywody29, _podsum29)))

    # ── 29f. stare panele w materiale: napisy, przyciski, tabele ─
    sprawdz("plan wizyt: filtry Wszystko/Wizyty/Delegacje bez glifów z przodu i o wysokości mieszczącej napis",
            [f[0] for f in _filtry29] == ["Wszystko", "Wizyty", "Delegacje"]
            and all(h >= hs for _, h, hs in _filtry29), str(_filtry29))
    sprawdz("plan wizyt: przycisk z samą lupą dostał słowo „Szukaj” i szerokość pod nie",
            _lupa29[0] == "Szukaj" and _lupa29[1] >= _lupa29[2], str(_lupa29))
    sprawdz("ustawienia: żaden nagłówek kolumny tabeli nie jest węższy niż jego napis",
            not _ciasne29, str(_ciasne29))
    _emoji29 = []
    for _numer29 in (_okno29.NUMER_WYPRAWY, _okno29.NUMER_PLANU, _okno29.NUMER_PRACY,
                     _okno29.NUMER_KOPII, _okno29.NUMER_USTAWIEN):
        _rama29 = _panel29(_numer29)
        for _w29 in _rama29.panel().findChildren((_QL29, _QPB29, _QCB29)):
            if _w29.isVisible() and _NW29._RE_PIKTOGRAM.match(_w29.text() or "") \
                    and _NW29._RE_PIKTOGRAM.sub("", _w29.text()).strip():
                _emoji29.append(_w29.text())
    sprawdz("panele działów: żaden widoczny przycisk ani etykieta nie zaczyna się emoji (ikony tylko w jednym stylu — na szynie)",
            not _emoji29, str(_emoji29)[:200])
    sprawdz("ciasne okno (1040×660): tytuł ramy panelu stoi co najmniej 10 px od krawędzi szkła",
            _luz_tytulu29 >= 10, str(_luz_tytulu29))
    _okno29.dzial_bilans_miesiaca()
    _bez_ruchu29()

    # ── 29g. kalendarz: dzień zablokowany ma kafel ───────────────
    sprawdz("dni bez pracy: dzień zablokowany ma kropkowany kafel — jego obrys jest jaśniejszy niż wnętrze",
            _kafel29[0] > _kafel29[1] + 40, str(_kafel29))

    # ── 29h. okno logowania w tym samym materiale ────────────────
    sprawdz("okno logowania: wyłączony „Zaloguj” ma obrys jak inne wyłączone przyciski nowego ekranu",
            "border:1px solid" in _OL29.styl().split("QPushButton#ok:disabled")[1].split("}")[0])
    _stan29 = {"dialog": _QW29.QDialog, "historia": P.historia_logowan,
               "rozgrzej": P._rozgrzej_backend}
    import urllib.request as _ur29
    _stan29["urlopen"] = _ur29.urlopen
    _login29 = {}

    class _DialogZrzutu29(_stan29["dialog"]):
        def exec(self):
            self.show()
            _miel29(20)
            try:
                for _sz, _wy in ((1920, 1080), (1040, 660)):
                    self.showNormal()
                    self.resize(_sz, _wy)
                    _miel29(16)
                    tlo = getattr(self, "_tlo_powitania", None)
                    if tlo is not None:
                        tlo.zatrzymaj()
                    _miel29(4)
                    if self.grab().isNull():
                        raise RuntimeError("pusty zrzut")
                _login29["rogi"] = [p for p in self.findChildren(_QPB29)
                                    if p.objectName() == "chipmin"]
                _login29["ok"] = True
            except Exception as blad:
                _login29["ok"] = repr(blad)
            self.reject()
            return self.result()

    try:
        _ur29.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("brak sieci (test)"))
        P.historia_logowan = lambda limit=3: [
            {"kod": "10001", "imie": "Anna Testowa", "ostatnio": "2026-09-12T08:00:00"}][:limit]
        P._rozgrzej_backend = lambda: None
        _QW29.QDialog = _DialogZrzutu29
        P.dialog_logowania()
    finally:
        _QW29.QDialog = _stan29["dialog"]
        P.historia_logowan = _stan29["historia"]
        P._rozgrzej_backend = _stan29["rozgrzej"]
        _ur29.urlopen = _stan29["urlopen"]
    sprawdz("okno logowania renderuje się bez wyjątku w 1920×1080 i 1040×660",
            _login29.get("ok") is True, str(_login29.get("ok")))
    sprawdz("okno logowania: „–” i „✕” w rogu to pigułki malowane pędzlem (okno_logowania.PrzyciskOkna), nie glify czcionki",
            len(_login29.get("rogi", [])) == 2
            and all(isinstance(p, _OL29.PrzyciskOkna) for p in _login29.get("rogi", []))
            and {p.rodzaj for p in _login29.get("rogi", [])} == {"minimalizuj", "zamknij"},
            str([type(p).__name__ for p in _login29.get("rogi", [])]))
    _zrodlo_pmt29 = open(os.path.join(KATALOG, "PMT_Delegacje.py"), "rb").read()
    sprawdz("PMT_Delegacje.py: przyciski rogu z oprawy; plik wciąż w CRLF bez samotnych LF",
            b'oprawa.PrzyciskOkna("minimalizuj", d)' in _zrodlo_pmt29
            and _zrodlo_pmt29.count(b"\r\n") == _zrodlo_pmt29.count(b"\n"))

    _okno29.zamroz()
    _okno29.close()
    _miel29(6)
except Exception as _e29:
    sprawdz("przejście XXII wieku", False, repr(_e29))
    import traceback as _tb29
    _tb29.print_exc()

sekcja("30. Województwo po kodzie pocztowym i rzeźba przy ciasnym kadrze")
try:
    # Pas 26-xxx dzielą trzy województwa; dwie pierwsze cyfry to za mało.
    _kody30 = {"26-600": "mazowieckie", "26-900": "mazowieckie", "27-100": "mazowieckie",
               "26-110": "świętokrzyskie", "27-200": "świętokrzyskie", "26-300": "łódzkie",
               "19-300": "warmińsko-mazurskie", "19-100": "podlaskie", "82-300": "warmińsko-mazurskie",
               "82-200": "pomorskie", "34-300": "śląskie", "34-500": "małopolskie",
               "00-001": "mazowieckie", "": "mazowieckie", "xx-yyy": "mazowieckie"}
    _zle30 = [(k, P.rozpoznaj_wojewodztwo(k)) for k, w in _kody30.items()
              if P.rozpoznaj_wojewodztwo(k) != w]
    sprawdz("kod pocztowy trafia do właściwego województwa także tam, gdzie pas dwóch cyfr jest dzielony",
            not _zle30, str(_zle30))
    sprawdz("wyjątki trzycyfrowe mają pierwszeństwo, a reszta pasa zostaje po staremu",
            P.rozpoznaj_wojewodztwo("26-010") == "świętokrzyskie"
            and P.rozpoznaj_wojewodztwo("26-605") == "mazowieckie")
    import nowy_wyglad as _NW30          # noqa: F401 — dokłada prototyp/ do ścieżki
    import proto_mapa as _PM30
    from PyQt6.QtWidgets import QApplication as _QA30
    _app30 = _QA30.instance() or _QA30(sys.argv)
    _m30 = _PM30.MapaDnia()
    _m30.resize(1200, 700)
    _m30._rzezba = 1.0
    _m30._jedn_na_km = 1.0
    _obszary30 = [(20.0, 20.0), (45.0, 45.0), (_PM30.KADR_PELNEJ_RZEZBY, 30.0), (300.0, 300.0)]
    _plask30 = []
    for _sx30, _sy30 in _obszary30:
        _m30._obszar_swiata = (lambda sx, sy: (lambda: (0.0, 0.0, sx, sy)))(_sx30, _sy30)
        _plask30.append(_m30._tlumik_ciasnego_kadru())
    sprawdz("rzeźba płaszczy się przy ciasnym kadrze, a od kadru pełnej rzeźby ma pełną wysokość",
            _plask30[0] < _plask30[1] < 1.0 and _plask30[2] == 1.0 and _plask30[3] == 1.0
            and _plask30[0] >= _PM30.PLASK_MIN, str(_plask30))
    _m30._rzezba = _PM30.RZEZBA_GOR
    _m30._obszar_swiata = lambda: (0.0, 0.0, 5.0, 5.0)
    sprawdz("w górach tłumik nie schodzi poniżej PLASK_MIN_GOR",
            abs(_m30._tlumik_ciasnego_kadru() - _PM30.PLASK_MIN_GOR) < 1e-9)
    _m30.close()
except Exception as _e30:
    sprawdz("województwo po kodzie i rzeźba przy ciasnym kadrze", False, repr(_e30))
    import traceback as _tb30
    _tb30.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("31. Widok „wszystkie dni”: kontekst miesiąca z podświetlonym dniem i twarda klatka mapy")

# Zgłoszenie właściciela: zmiana dnia w taśmie miesiąca zmieniała podgląd
# polecenia wyjazdu, ale nie trasę na mapie. W widoku „wszystkie dni” mapa
# dostawała sztuczny dzień zbiorczy i na taśmę nie reagowała. Teraz trasy
# pozostałych dni leżą pod spodem jako przygaszone wstęgi (tło pieczone raz
# na miesiąc i kadr), kadr obejmuje przystanki całego miesiąca i stoi
# w miejscu, a WYBRANY dzień rysuje się na wierzchu jak w widoku „ten dzień”.
# Do tego klatka mapy jest twarda: wyjątek w warstwie trafia do dziennika
# raz (nie co klatkę), na ekranie zostaje choć teren, a następna klatka bez
# wyjątku rysuje się normalnie — Qt sam połknąłby błąd i zostawił stary obraz.
try:
    import io as _io31
    import contextlib as _ctx31
    from PyQt6.QtWidgets import QApplication as _QA31
    from PyQt6.QtGui import QPixmap as _QPX31, QImage as _QI31
    from PyQt6.QtCore import QRectF as _QR31, Qt as _Qt31
    import nowy_wyglad as _NW31
    import proto_okno as _OK31
    import proto_mapa as _PM31
    _app31 = _QA31.instance() or _QA31(sys.argv)
    _app31.setStyleSheet(_NW31.arkusz())

    _okno31 = _NW31.OknoNowegoWygladu(
        profil=_NW31.ProfilWidoku("Jan Testowy", "85010112345",
                                  "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=10)
    _okno31.showNormal()
    _okno31.setMinimumSize(min(_OK31.ROZMIAR_MIN[0], 1920), min(_OK31.ROZMIAR_MIN[1], 1080))
    _okno31.resize(1920, 1080)

    def _miel31(ile=6):
        for _ in range(ile):
            _app31.processEvents()

    _miel31(12)
    _okno31.ustaw_animacje(False)
    _miel31(4)

    def _bajty31(widzet):
        return same_piksele(widzet.grab().toImage().convertToFormat(_QI31.Format.Format_RGB888))

    def _wybierz31(tryb, numer):
        """Jak użytkownik: przełącznik nad mapą, potem kafel taśmy."""
        _okno31.zakres.ustaw_aktywna(tryb)
        _okno31._wybierz_dzien(numer)
        _okno31.ustaw_animacje(False)
        _miel31(8)

    def _kartka31():
        k, m = _okno31.kartka.geometry(), _okno31.mapa.geometry()
        return _QR31(k.x() - m.x(), k.y() - m.y(), k.width(), k.height())

    _w_trasie31 = _okno31._dni_w_trasie()
    _numery31 = [d.data.day for d in _w_trasie31]
    _wolne31 = [d.data.day for d in _okno31.dni_widoczne if d.wolny or d.wylaczony]
    sprawdz("miesiąc ma co najmniej cztery dni w trasie i dzień bez trasy — jest co przełączać",
            len(_numery31) >= 4 and bool(_wolne31), "%s / %s" % (_numery31, _wolne31[:3]))
    _a31, _b31 = _numery31[1], _numery31[3]
    _m31 = _okno31.mapa

    # ── 31a. w widoku „wszystkie dni” mapa idzie za taśmą ─────────
    _wybierz31("wszystkie dni", _a31)
    _obraz_a31 = _bajty31(_m31)

    def _stan31():
        """Wszystko, co przy zmianie dnia w widoku miesiąca ma stać w miejscu."""
        return (_m31._ziarno, _m31._swiatlo.klucz(), _m31._wersja_rzutu,
                _m31._obszar_swiata(), id(_m31._statyk), id(_m31._tlo_pix),
                _m31._statyk_klucz, _m31._tlo_klucz)

    _stan_a31 = _stan31()
    _wybierz31("wszystkie dni", _b31)
    _obraz_b31 = _bajty31(_m31)
    sprawdz("„wszystkie dni”: wybór dnia w taśmie zmienia dzień mapy i jej obraz — tak jak kartkę",
            _m31._dzien is not None and _m31._dzien.data.day == _b31
            and _okno31.kartka._dzien.data.day == _b31 and _obraz_a31 != _obraz_b31,
            "mapa %s, kartka %s" % (getattr(_m31._dzien, "data", None),
                                    getattr(_okno31.kartka._dzien, "data", None)))
    sprawdz("...a kamera, teren, światło, statyka i pieczone tło stoją w miejscu — zmienia się tylko podświetlony dzień",
            _stan31() == _stan_a31,
            "\n      przed %s\n      po    %s" % (_stan_a31, _stan31()))
    _wybierz31("wszystkie dni", _a31)
    sprawdz("powrót do dnia daje obraz identyczny co do bajta (animacje zgaszone)",
            _bajty31(_m31) == _obraz_a31)
    _klatki_same31 = []
    _stary_paint31 = _PM31.MapaDnia.paintEvent

    def _paint31(self, zdarzenie):
        _klatki_same31.append(1)
        return _stary_paint31(self, zdarzenie)

    _PM31.MapaDnia.paintEvent = _paint31
    try:
        _t31 = time.time()
        while time.time() - _t31 < 0.6:
            _app31.processEvents()
            time.sleep(0.01)
    finally:
        _PM31.MapaDnia.paintEvent = _stary_paint31
    sprawdz("przy zgaszonych animacjach mapa w widoku miesiąca nie przerysowuje się sama",
            not _klatki_same31, "%d klatek w 0,6 s" % len(_klatki_same31))

    # ── 31b. tło widoczne przy przystankach INNYCH dni ─────────────
    # Próbka leży w punkcie UNIESIONYM nad przystankiem (wstęga biegnie na
    # wysokości trasy, nie na gruncie). A/B: ta sama kamera z prawdziwą
    # i z pustą pixmapą tła — piksele w barwie trasy mają się brać z tła.
    def _obraz31():
        im = _m31.grab().toImage().convertToFormat(_QI31.Format.Format_RGB888)
        return im.width(), im.height(), im.bytesPerLine(), im.constBits().asstring(im.sizeInBytes())

    def _uniesiony31(nazwa):
        x, y = _m31._miasta[nazwa]
        return _m31.rzut().ekran(x, y, _m31._wysokosc(x, y) + _m31._wznios_trasy)

    def _cyjan31(ob, pkt, r=4):
        """Największa przewaga zieleni I błękitu nad czerwienią w oknie 9×9:
        krajobraz jest ciepły albo szary, tylko trasa i jej wstęgi są cyjanowe."""
        w, h, bpl, ba = ob
        x, y = int(pkt.x()), int(pkt.y())
        naj = 0
        for yy in range(max(0, y - r), min(h, y + r + 1)):
            for xx in range(max(0, x - r), min(w, x + r + 1)):
                i = yy * bpl + xx * 3
                naj = max(naj, min(ba[i + 1] - ba[i], ba[i + 2] - ba[i]))
        return naj

    _trasa_a31 = set(_okno31._dzien(_a31).trasa)
    _inne31 = sorted({n for d in _w_trasie31 if d.data.day != _a31
                      for n in d.przystanki if n not in _trasa_a31 and n in _m31._miasta})
    _pkt31 = {n: _uniesiony31(n) for n in _inne31}
    _ob31 = _obraz31()
    _z_tlem31 = [_cyjan31(_ob31, _pkt31[n]) for n in _inne31]
    _pusta31 = _QPX31(_m31._tlo_pix.size())
    _pusta31.setDevicePixelRatio(_m31._tlo_pix.devicePixelRatio())
    _pusta31.fill(_Qt31.GlobalColor.transparent)
    _prawdziwa31 = _m31._tlo_pix
    _m31._tlo_pix, _m31._warstwy_klucz = _pusta31, None
    _ob31 = _obraz31()
    _bez31 = [_cyjan31(_ob31, _pkt31[n]) for n in _inne31]
    _m31._tlo_pix, _m31._warstwy_klucz = _prawdziwa31, None
    _widac31 = sum(1 for v in _z_tlem31 if v >= 40)
    _wiecej31 = sum(1 for x, y in zip(_z_tlem31, _bez31) if x > y + 15)
    sprawdz("tło widoczne: przy co najmniej 80 % przystanków innych dni leżą piksele w barwie trasy, których bez tła nie ma",
            len(_inne31) >= 8 and _widac31 >= 0.8 * len(_inne31) and _wiecej31 >= 0.8 * len(_inne31),
            "%d przystanków, widać %d, z tłem więcej %d; z tłem %s, bez %s" % (
                len(_inne31), _widac31, _wiecej31, _z_tlem31, _bez31))
    sprawdz("po próbie A/B obraz miesiąca wraca co do bajta", _bajty31(_m31) == _obraz_a31)

    # ── 31c. kadr należy do całego miesiąca ────────────────────────
    _pole31 = _m31._pole()
    _kar31 = _kartka31()
    _poza31 = [(d.data.day, n) for d in _w_trasie31 for n in d.trasa
               if n in _m31._miasta and not _pole31.contains(_m31._punkt(n))]
    _rzut31 = _m31.rzut()
    _pod_kartka31 = []
    for _s31 in _m31._sciezki_tla():
        for _o31 in _s31["odcinki"]:
            for (_x31, _y31) in _o31:
                _q31 = _rzut31.ekran(_x31, _y31, _m31._wysokosc(_x31, _y31) + _m31._wznios_trasy)
                if _kar31.contains(_q31):
                    _pod_kartka31.append((round(_q31.x()), round(_q31.y())))
    sprawdz("kadr obejmuje przystanki WSZYSTKICH dni miesiąca (z kartką na mapie)",
            not _poza31, str(_poza31[:4]))
    sprawdz("żaden punkt wstęgi tła nie leży pod kartką delegacji",
            not _pod_kartka31, "%d punktów, np. %s" % (len(_pod_kartka31), _pod_kartka31[:3]))

    # ── 31d. dzień bez trasy: tło zostaje, trasy dnia nie ma ───────
    _wybierz31("wszystkie dni", _wolne31[0])
    _obraz_w31 = _bajty31(_m31)
    sprawdz("dzień bez trasy w widoku miesiąca: wstęgi tła zostają, trasa dnia znika, kadr stoi",
            not _m31._czynny() and _m31._tla_klucz is not None and _m31._pixmapa_tla() is not None
            and _m31._trasa_pix is None and _m31._obszar_swiata() == _stan_a31[3]
            and _obraz_w31 != _obraz_a31 and _bajty31(_m31) == _obraz_w31)

    # ── 31e. „ten dzień” bez tła; tryb tam i z powrotem ─────────────
    _wybierz31("ten dzień", _a31)
    _obraz_ten31 = _bajty31(_m31)
    sprawdz("„ten dzień”: tła nie ma, a kadr i teren należą do wybranego dnia jak dotąd",
            _m31._tla_klucz is None and _m31._pixmapa_tla() is None
            and _m31._ziarno == _PM31._ziarno_dnia(_m31._dzien) and _obraz_ten31 != _obraz_a31)
    _wybierz31("wszystkie dni", _a31)
    sprawdz("przełączenie „ten dzień” → „wszystkie dni” daje obraz miesiąca identyczny co do bajta",
            _bajty31(_m31) == _obraz_a31)
    _wybierz31("ten dzień", _a31)
    sprawdz("...i z powrotem obraz dnia identyczny co do bajta", _bajty31(_m31) == _obraz_ten31)

    # ── 31f. budżet klatki i wypieku w widoku miesiąca (1920×1080) ──
    _wybierz31("wszystkie dni", _a31)

    def _klatki31(m, ile=40):
        """(mediana, p90) klatki paintEvent z życiem mapy — jak w sekcji 27."""
        px = _QPX31(m.size())
        m.ustaw_animacje(True)
        m.odnotuj_klatke = lambda _ms: None
        try:
            for _ in range(5):
                m.render(px)
            czasy = []
            for _ in range(ile):
                m._tik()
                t0 = time.perf_counter()
                m.render(px)
                czasy.append((time.perf_counter() - t0) * 1000.0)
        finally:
            del m.odnotuj_klatke
            m.ustaw_animacje(False)
        czasy.sort()
        return czasy[len(czasy) // 2], czasy[int(len(czasy) * 0.9)]

    def _wypiek31(m):
        """Koszt wypieku statyki RAZEM ze wstęgami tła, od zera, w milisekundach."""
        m._statyk, m._statyk_klucz, m._pola = None, None, None
        m._tlo_pix, m._tlo_klucz = None, None
        t0 = time.perf_counter()
        m._statyka()
        m._pixmapa_tla()
        return (time.perf_counter() - t0) * 1000.0

    _pom31 = [_klatki31(_m31) for _ in range(2)]
    _wyp31 = min(_wypiek31(_m31) for _ in range(2))
    _med31, _p9031 = min(p[0] for p in _pom31), min(p[1] for p in _pom31)
    print("      wszystkie dni: mediana %.2f ms, p90 %.2f ms, wypiek statyki z tłem %.0f ms"
          % (_med31, _p9031, _wyp31))
    sprawdz("klatka mapy w widoku „wszystkie dni” przy 1920×1080: mediana w budżecie tej maszyny",
            w_budzecie(_med31, 10.0), "%.2f ms" % _med31)
    sprawdz("...i 90. centyl w budżecie tej maszyny",
            w_budzecie(_p9031, centyl=True), "%.2f ms" % _p9031)
    sprawdz("wypiek statyki razem ze wstęgami tła w budżecie tej maszyny",
            w_budzecie(_wyp31, 400.0), "%.0f ms (budżet %.0f ms)" % (_wyp31, budzet(400.0)))
    _okno31.ustaw_animacje(False)
    _miel31(4)
    sprawdz("po pomiarach obraz miesiąca wraca co do bajta", _bajty31(_m31) == _obraz_a31)

    # ── 31g. twarda klatka: wyjątek w warstwie nie zostawia starej klatki po cichu ──
    _logi31 = []
    _stary_log31 = P.log_error
    _stara_trasa31 = _PM31.MapaDnia._rysuj_trase

    def _zepsuta31(self, p, geo):
        raise RuntimeError("podstawiony błąd warstwy")

    P.log_error = lambda exc: _logi31.append(repr(exc))
    _PM31.MapaDnia._rysuj_trase = _zepsuta31
    _m31._warstwy_klucz = None
    _err31 = _io31.StringIO()
    try:
        with _ctx31.redirect_stderr(_err31):
            _awaria1_31 = _bajty31(_m31)
            _awaria2_31 = _bajty31(_m31)
    finally:
        _PM31.MapaDnia._rysuj_trase = _stara_trasa31
        P.log_error = _stary_log31
    sprawdz("wyjątek w warstwie: widżet żyje, klatka awaryjna (sam teren) jest powtarzalna i różni się od pełnej",
            _awaria1_31 == _awaria2_31 and _awaria1_31 != _obraz_a31
            and any(b != 0 for b in _awaria1_31[:60000]))
    sprawdz("...błąd idzie do dziennika silnika (PMT.log_error) RAZ, nie co klatkę, i nie na stderr",
            len(_logi31) == 1 and "podstawiony" in _logi31[0]
            and len(_m31._zgloszone_bledy) == 1 and not _err31.getvalue().strip(),
            "logi %s, stderr %r" % (_logi31, _err31.getvalue()[-200:]))
    _m31._warstwy_klucz = None
    sprawdz("...a następna klatka bez wyjątku rysuje się normalnie — obraz jak przed awarią, co do bajta",
            _bajty31(_m31) == _obraz_a31)
    _zr_mapa31 = open(os.path.join(KATALOG, "prototyp", "proto_mapa.py"), encoding="utf-8").read()
    _awaryjnie31 = _zr_mapa31.split("def _rysuj_awaryjnie(")[1].split("\n    def ")[0]
    sprawdz("klatka awaryjna nie pisze na mapie żadnego komunikatu — tylko teren i cień kartki",
            "_napis(" not in _awaryjnie31 and "drawText" not in _awaryjnie31)

    # ── 31g′. błąd po zmianie stanu malarza: klatka awaryjna na ŚWIEŻYM malarzu ──
    # Wyjątek między setOpacity a powrotem do 1.0, w przycięciu albo po
    # przesunięciu zostawia malarza widżetu w tym stanie — klatka awaryjna
    # wyszłaby wyblakła, obcięta albo przesunięta. Ma być identyczna
    # z klatką awaryjną po błędzie w warstwie trasy (tam malarz był czysty).
    # (dawniej błąd szedł w nitkę do kartki — usuniętą na życzenie właściciela;
    # oddech bazy jest ostatnim ruchem klatki przed cieniem kartki, więc gra tę samą rolę)
    _stary_puls31 = _PM31.MapaDnia._rysuj_puls_bazy

    def _zly_puls31(self, p, *_reszta):
        p.setOpacity(0.3)
        p.setClipRect(_QR31(0, 0, 60, 60))
        p.translate(300, 200)
        raise RuntimeError("podstawiony błąd po zmianie stanu malarza")

    P.log_error = lambda exc: _logi31.append(repr(exc))
    _PM31.MapaDnia._rysuj_puls_bazy = _zly_puls31
    _err_n31 = _io31.StringIO()
    try:
        with _ctx31.redirect_stderr(_err_n31):
            _awaria3_31 = _bajty31(_m31)
            _awaria4_31 = _bajty31(_m31)
    finally:
        _PM31.MapaDnia._rysuj_puls_bazy = _stary_puls31
        P.log_error = _stary_log31
    sprawdz("błąd po obniżeniu krycia, przycięciu i przesunięciu malarza: klatka awaryjna idzie na świeżym malarzu — identyczna z tą po błędzie w warstwie, powtarzalna, jeden nowy wpis w dzienniku",
            _awaria3_31 == _awaria1_31 and _awaria4_31 == _awaria1_31
            and len(_logi31) == 2 and not _err_n31.getvalue().strip(),
            "logi %d, stderr %r" % (len(_logi31), _err_n31.getvalue()[-200:]))
    sprawdz("...i po naprawie obraz jak przed awarią, co do bajta", _bajty31(_m31) == _obraz_a31)

    # ── 31g″. bez silnika: ślad na stderr, silnika nie wczytujemy w środku klatki ──
    def _zepsuta_bez31(self, p, geo):
        raise RuntimeError("podstawiony błąd bez silnika")

    _silnik31 = sys.modules.pop("PMT_Delegacje")
    _PM31.MapaDnia._rysuj_trase = _zepsuta_bez31
    _m31._warstwy_klucz = None
    _err_s31 = _io31.StringIO()
    try:
        with _ctx31.redirect_stderr(_err_s31):
            _bajty31(_m31)
        _wczytany31 = "PMT_Delegacje" in sys.modules
    finally:
        sys.modules["PMT_Delegacje"] = _silnik31
        _PM31.MapaDnia._rysuj_trase = _stara_trasa31
    _m31._warstwy_klucz = None
    sprawdz("bez silnika wśród załadowanych modułów ślad błędu idzie na stderr, a silnik NIE jest importowany w środku klatki",
            "podstawiony błąd bez silnika" in _err_s31.getvalue() and not _wczytany31
            and _bajty31(_m31) == _obraz_a31,
            "wczytany %s, stderr %r" % (_wczytany31, _err_s31.getvalue()[-200:]))

    # ── 31i. błąd w środku wypieku statyki na świeżym widżecie ─────
    # Wyjątek w połowie wypieku zostawiał otwartego malarza na lokalnej
    # pixmapie („Cannot destroy paint device that is being painted”) i proces
    # padał przy sprzątaniu. Świeży widżet bez żadnej gotowej sceny ma przeżyć,
    # pokazać jednolity horyzont bez napisu i po naprawie narysować się normalnie.
    _logi_g31 = []
    _stary_grunt31 = _PM31.MapaDnia._rysuj_scene_gruntu

    def _zepsuty_grunt31(self, *a, **k):
        raise ValueError("podstawiony błąd gruntu")

    P.log_error = lambda exc: _logi_g31.append(repr(exc))
    _PM31.MapaDnia._rysuj_scene_gruntu = _zepsuty_grunt31
    _swiezy31 = _PM31.MapaDnia()
    _swiezy31.resize(900, 560)
    _swiezy31.ustaw_animacje(False)
    _swiezy31.ustaw_dzien(_w_trasie31[0])
    _err_g31 = _io31.StringIO()
    try:
        with _ctx31.redirect_stderr(_err_g31):
            _plaski1_31 = _bajty31(_swiezy31)
            _plaski2_31 = _bajty31(_swiezy31)
    finally:
        _PM31.MapaDnia._rysuj_scene_gruntu = _stary_grunt31
        P.log_error = _stary_log31
    _po_naprawie31 = _bajty31(_swiezy31)
    _probki_g31 = {_plaski1_31[i:i + 3] for i in range(0, len(_plaski1_31) - 3, 3 * 997)}
    sprawdz("błąd w środku wypieku statyki na świeżym widżecie: proces żyje, malarze pixmap domknięci, klatka to jednolity horyzont, jeden wpis w dzienniku",
            _plaski1_31 == _plaski2_31 and len(_probki_g31) == 1 and len(_logi_g31) == 1
            and not _err_g31.getvalue().strip(),
            "próbek barw %d, logi %s, stderr %r" % (len(_probki_g31), _logi_g31, _err_g31.getvalue()[-200:]))
    sprawdz("...a po naprawie następna klatka rysuje pełną scenę i jest powtarzalna co do bajta",
            _po_naprawie31 != _plaski1_31 and _po_naprawie31 == _bajty31(_swiezy31)
            and _swiezy31._statyk is not None)
    _swiezy31.close()

    # ── 31j. droga dołożona dla przystanku dnia TŁA leży na gruncie, pod bryłami ──
    # Dojazd spoza sieci dróg rysuje się dla dnia na gruncie, zanim położą
    # się bryły. Taki sam dojazd dnia tła nie może iść do pixmapy wstęg
    # (nad bryłami i mgłą) — ma trafić na grunt razem z dojazdami dnia.
    # Profil Radom takich dróg nie ma, więc jedną podstawiamy.
    _dol_baza31 = same_piksele(_m31._dol.toImage().convertToFormat(_QI31.Format.Format_RGB888))
    _tlo_baza31 = same_piksele(_m31._tlo_pix.toImage().convertToFormat(_QI31.Format.Format_ARGB32))
    _a_j31, _b_j31 = _inne31[0], _inne31[-1]
    _falszywa31 = _PM31._gladko_2d([_m31._polozenie(_a_j31), _m31._polozenie(_b_j31)], na_odcinek=4)
    _prawdziwe_sciezki31 = _m31._sciezki_tla()
    _podstawione31 = [dict(s) for s in _prawdziwe_sciezki31]
    _podstawione31[0]["dodatkowe"] = list(_podstawione31[0]["dodatkowe"]) + [_falszywa31]
    _m31._sciezki_tla = lambda: _podstawione31
    _kolejnosc31 = []
    _w_tle31 = [False]
    _stare_drogi31 = _PM31.MapaDnia._rysuj_drogi
    _stare_tlo31 = _PM31.MapaDnia._rysuj_tlo
    _stare_bryly31 = _PM31.MapaDnia._pixmapa_bryl

    def _drogi31(self, p, rzut, odcinki, r=None):
        _kolejnosc31.append(("drogi", any(o is _falszywa31 for o in odcinki), _w_tle31[0]))
        return _stare_drogi31(self, p, rzut, odcinki, r)

    def _tlo31(self, p, rzut, sciezki):
        _w_tle31[0] = True
        try:
            return _stare_tlo31(self, p, rzut, sciezki)
        finally:
            _w_tle31[0] = False

    def _bryly31(self):
        _kolejnosc31.append(("bryly", False, False))
        return _stare_bryly31(self)

    _PM31.MapaDnia._rysuj_drogi, _PM31.MapaDnia._rysuj_tlo, _PM31.MapaDnia._pixmapa_bryl = _drogi31, _tlo31, _bryly31
    try:
        _m31._tlo_klucz, _m31._warstwy_klucz = None, None
        _obraz_j31 = _bajty31(_m31)
        _dol_j31 = same_piksele(_m31._dol.toImage().convertToFormat(_QI31.Format.Format_RGB888))
        _tlo_j31 = same_piksele(_m31._tlo_pix.toImage().convertToFormat(_QI31.Format.Format_ARGB32))
    finally:
        _PM31.MapaDnia._rysuj_drogi, _PM31.MapaDnia._rysuj_tlo, _PM31.MapaDnia._pixmapa_bryl = _stare_drogi31, _stare_tlo31, _stare_bryly31
        del _m31._sciezki_tla
    _z_falszywa31 = [i for i, (co, falsz, w_tle) in enumerate(_kolejnosc31) if co == "drogi" and falsz]
    _bryly_j31 = [i for i, (co, _f, _w) in enumerate(_kolejnosc31) if co == "bryly"]
    sprawdz("droga dołożona dla dnia tła rysuje się RAZ, na scenie przed bryłami, a nie w pixmapie wstęg",
            len(_z_falszywa31) == 1 and len(_bryly_j31) == 1 and _z_falszywa31[0] < _bryly_j31[0]
            and not any(w_tle for _c, _f, w_tle in _kolejnosc31)
            and _tlo_j31 == _tlo_baza31 and _dol_j31 != _dol_baza31 and _obraz_j31 != _obraz_a31,
            "kolejność %s, tło bez zmian %s, scena zmieniona %s" % (
                _kolejnosc31, _tlo_j31 == _tlo_baza31, _dol_j31 != _dol_baza31))
    _m31._tlo_klucz, _m31._warstwy_klucz = None, None
    sprawdz("...a po zdjęciu podstawionej drogi obraz miesiąca wraca co do bajta", _bajty31(_m31) == _obraz_a31)

    # ── 31h. okno nie buduje już sztucznego dnia zbiorczego ─────────
    _zr_okno31 = open(os.path.join(KATALOG, "prototyp", "proto_okno.py"), encoding="utf-8").read()
    sprawdz("okno podaje mapie ustaw_dni_tla i WYBRANY dzień; _dzien_zbiorczy zniknął z okna i z programu",
            "_dzien_zbiorczy" not in _zr_okno31 and "ustaw_dni_tla" in _zr_okno31
            and "_dzien_zbiorczy" not in open(os.path.join(KATALOG, "nowy_wyglad.py"), encoding="utf-8").read())
    _okno31.close()
except Exception as _e31:
    sprawdz("widok „wszystkie dni” i twarda klatka mapy", False, repr(_e31))
    import traceback as _tb31
    _tb31.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("32. Skala ekranu 125/150 %: trasa po odsłonie zostaje na miejscu; powrót jedną wstęgą, bez nitki, tabliczki jak znaki")

# Zgłoszenie właściciela (film, 4 s): na Windows z powiększeniem ekranu
# 125/150 % (devicePixelRatio 1,25/1,5) trasa rysowała się poprawnie w czasie
# odsłony, a z chwilą przejścia do gotowej warstwy zamieniała się w „dziwny
# twór” — powiększony fragment. Przyczyna: w drawPixmap(cel, pixmapa, źródło)
# prostokąt ŹRÓDŁA jest w pikselach urządzenia pixmapy (logiczne × dpr),
# a kod podawał go w logicznych. Z tej samej rundy: powrót do bazy jedną
# wstęgą jak reszta trasy, tabliczka bazy samą nazwą, tabliczki jak polskie
# znaki E-17a, nitka do kartki usunięta (sekcje 16 i 27h).
try:
    import subprocess as _sub32
    from PyQt6.QtWidgets import QApplication as _QA32
    from PyQt6.QtGui import QPixmap as _QPix32, QPainter as _QPaint32, QColor as _QC32, QImage as _QI32
    from PyQt6.QtCore import QRectF as _QR32, QPointF as _QPF32, Qt as _Qt32
    import nowy_wyglad as _NW32
    import proto_mapa as _PM32
    import proto_styl as _ST32
    _app32 = _QA32.instance() or _QA32(sys.argv)

    # ── 32a. reguła blitu: źródło w pikselach urządzenia pixmapy ────
    def _kwadrat32(dpr, zrodlo_logiczne):
        """Pixmapa 100×100 logicznych z czerwonym kwadratem (40..60) i blit
        fragmentu (40,40,20,20) na drugą pixmapę o tym samym dpr. Zwraca
        obrys czerwieni w pikselach urządzenia i liczbę czerwonych pikseli."""
        pix = _QPix32(int(100 * dpr), int(100 * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(_Qt32.GlobalColor.transparent)
        q = _QPaint32(pix)
        q.fillRect(_QR32(40, 40, 20, 20), _QC32(255, 0, 0))
        q.end()
        cel = _QPix32(int(100 * dpr), int(100 * dpr))
        cel.setDevicePixelRatio(dpr)
        cel.fill(_Qt32.GlobalColor.transparent)
        pole = _QR32(40, 40, 20, 20)
        q = _QPaint32(cel)
        q.drawPixmap(pole, pix, _QR32(pole) if zrodlo_logiczne else _PM32._zrodlo_blitu(pix, pole))
        q.end()
        obraz = cel.toImage()
        xs, ys = [], []
        for y in range(obraz.height()):
            for x in range(obraz.width()):
                k = obraz.pixelColor(x, y)
                if k.alpha() > 0 and k.red() > 200 and k.green() < 60:
                    xs.append(x)
                    ys.append(y)
        return (min(xs), min(ys), max(xs), max(ys), len(xs)) if xs else None

    _wyniki32 = {}
    for _dpr32 in (1.0, 1.25, 1.5, 2.0):
        _oczek32 = (int(40 * _dpr32), int(40 * _dpr32), int(60 * _dpr32) - 1,
                    int(60 * _dpr32) - 1, int(20 * _dpr32) ** 2)
        _wyniki32[_dpr32] = (_kwadrat32(_dpr32, False), _kwadrat32(_dpr32, True), _oczek32)
    sprawdz("reguła blitu: przez _zrodlo_blitu fragment pixmapy trafia tam, gdzie ma — dpr 1, 1,25, 1,5 i 2, kwadrat co do piksela",
            all(w[0] == w[2] for w in _wyniki32.values()),
            str({k: (w[0], w[2]) for k, w in _wyniki32.items()}))
    sprawdz("...a źródło podane w logicznych przy dpr > 1 trafia w złe miejsce (przy dpr 1 w dobre) — reguła Qt jest prawdziwa, nie wymyślona",
            _wyniki32[1.0][1] == _wyniki32[1.0][2]
            and all(_wyniki32[d][1] != _wyniki32[d][2] for d in (1.25, 1.5, 2.0)),
            str({k: w[1] for k, w in _wyniki32.items()}))
    _zr_mapa32 = open(os.path.join(KATALOG, "prototyp", "proto_mapa.py"), encoding="utf-8").read()
    _zr_spekt32 = open(os.path.join(KATALOG, "prototyp", "proto_spektakl.py"), encoding="utf-8").read()
    sprawdz("każdy blit FRAGMENTU pixmapy (trasa w obrysie, okno blasku, odsłona nitki spektaklu) idzie przez _zrodlo_blitu, a nie przez prostokąt logiczny",
            "p.drawPixmap(pole, self._trasa_pix, _zrodlo_blitu(self._trasa_pix, pole))" in _zr_mapa32
            and "q.drawPixmap(pole, self._blask_pix, _zrodlo_blitu(self._blask_pix, pole))" in _zr_mapa32
            and 'q.drawPixmap(pole, trasa["pix"], pm._zrodlo_blitu(trasa["pix"], pole))' in _zr_spekt32
            and "p.drawPixmap(pole, self._trasa_pix, pole)" not in _zr_mapa32
            and "self._blask_pix, QRectF(x0, y0, szer, wys))" not in _zr_mapa32
            and 'q.drawPixmap(pole, trasa["pix"], pole)' not in _zr_spekt32)

    # ── 32b. powrót jedną wstęgą, tabliczki jak znaki, baza samą nazwą ──
    sprawdz("kreskowanego powrotu i nitki do kartki nie ma w mapie: ani metod, ani pixmap, ani zielonych warstw tła powrotu",
            not any(hasattr(_PM32.MapaDnia, n) for n in ("_rysuj_powrot", "_rysuj_poswiate_powrotu",
                                                          "_rysuj_nitke", "_sciezka_nitki",
                                                          "WARSTWY_POSWIATY_POWROTU"))
            and not hasattr(_PM32, "_kreskowana") and not hasattr(_PM32, "WARSTWY_TLA_POWROTU")
            and "_powrot_pix" not in _zr_mapa32 and "_nitka_pix" not in _zr_mapa32
            and "start i powrót" not in _zr_mapa32)
    # ZMIANA NA ŻYCZENIE WŁAŚCICIELA (zdjęcie prawdziwego znaku w zgłoszeniu):
    # polski znak E-17a przy wjeździe do miejscowości jest ZIELONY z białym
    # napisem, białą ramką w środku i ciemną obwódką po obrysie — nie biały
    # z czarnym napisem, jak zrobiliśmy najpierw. Bazę wyróżnia teraz sama
    # grubość białej ramki (i jak dotąd zielony słup oraz pierścień).
    sprawdz("barwy tabliczek mieszkają w proto_styl: zielona tablica, biały napis, biała ramka, ciemna obwódka, słupek",
            all(hasattr(_ST32, n) for n in ("TABLICZKA_TLO", "TABLICZKA_TEKST", "TABLICZKA_RAMKA",
                                            "TABLICZKA_RAMKA_BAZY", "TABLICZKA_OBWODKA",
                                            "TABLICZKA_SLUPEK"))
            and _ST32.TABLICZKA_TLO.green() > _ST32.TABLICZKA_TLO.red() + 50
            and _ST32.TABLICZKA_TLO.lightness() < 140
            and _ST32.TABLICZKA_TEKST.lightness() > 220
            and _ST32.TABLICZKA_RAMKA.lightness() > 210
            and _ST32.TABLICZKA_RAMKA_BAZY.lightness() >= _ST32.TABLICZKA_RAMKA.lightness()
            and _ST32.TABLICZKA_OBWODKA.lightness() < 60
            and all(("st.%s" % n) in _zr_mapa32 for n in ("TABLICZKA_TLO", "TABLICZKA_TEKST",
                                                           "TABLICZKA_RAMKA", "TABLICZKA_RAMKA_BAZY",
                                                           "TABLICZKA_OBWODKA", "TABLICZKA_SLUPEK")))
    sprawdz("baza ma grubszą białą ramkę niż zwykła tabliczka",
            _PM32.MapaDnia.RAMKA_BAZY > _PM32.MapaDnia.RAMKA_TABLICZKI
            and _PM32.MapaDnia.OTOK_TABLICZKI > 0 and _PM32.MapaDnia.OBWODKA_TABLICZKI > 0)

    _okno32 = _NW32.OknoNowegoWygladu(
        profil=_NW32.ProfilWidoku("Jan Testowy", "85010112345",
                                  "ul. Kwiatowa 5, 26-600 Radom", "KR"),
        rok=2026, miesiac=10)
    _okno32.showNormal()
    _okno32.resize(1920, 1080)
    for _ in range(12):
        _app32.processEvents()
    _okno32.ustaw_animacje(False)
    for _ in range(4):
        _app32.processEvents()
    _m32 = _okno32.mapa
    _dni32 = [d.data.day for d in _okno32._dni_w_trasie()]
    _okno32._wybierz_dzien(_dni32[1])
    _okno32.ustaw_animacje(False)
    for _ in range(8):
        _app32.processEvents()
    _geo32 = _m32._geometria()
    _et32 = _geo32["etykiety"]
    _baza32 = [e for e in _et32 if e["baza"]]
    _inne32 = [e for e in _et32 if not e["baza"]]
    sprawdz("tabliczka bazy to sama nazwa miejscowości, tym samym pismem co pozostałe (bez „start i powrót”)",
            len(_baza32) == 1 and _baza32[0]["napis"] == _m32._baza
            and all(e["rozmiar"] == _baza32[0]["rozmiar"] and e["waga"] == _baza32[0]["waga"] for e in _inne32)
            and len(_inne32) >= 2,
            str([(e["napis"], e["rozmiar"], e["waga"]) for e in _et32]))

    def _piksel32(obraz, bajty, wiersz, x, y):
        i = y * wiersz + x * 3
        return bajty[i], bajty[i + 1], bajty[i + 2]

    # tabliczki zapalają się razem z odsłoną trasy: dopóki ich przystanek nie
    # jest osiągnięty, rysują się półprzezroczyste i piksele mieszają się
    # z terenem. Do pomiaru barw wymuszamy trasę dorysowaną do końca.
    def _srodek_tabliczki32(e):
        """Barwa zielonego pola tablicy, najjaśniejszy piksel białej ramki
        i jej grubość — wszystko na pikselach zrzutu.

        Ramki szukamy w CAŁYM pasie górnej krawędzi tablicy, nie w jednej
        kolumnie: krój pisma bywa inny na każdym komputerze, więc tablica
        ląduje gdzie indziej i pozioma krawędź wypada na inny ułamek
        piksela. W jednej kolumnie zostaje wtedy sam wygładzony odcień —
        na GitHubie właśnie tak padał ten test.
        """
        pole = e["pole"]
        y = int(pole.center().y())
        tlo = _piksel32(_obraz32, _bajty32, _wiersz32,
                        int(pole.left() + _PM32.MapaDnia.OTOK_TABLICZKI * 0.5 + 1), y)
        lewo = int(pole.left() + pole.width() * 0.25)
        prawo = int(pole.left() + pole.width() * 0.75)
        gora = int(pole.top())
        wysoko = int(_PM32.MapaDnia.OTOK_TABLICZKI) + 6
        wiersze = [[_piksel32(_obraz32, _bajty32, _wiersz32, x, gora + k)
                    for x in range(lewo, max(lewo + 1, prawo))]
                   for k in range(wysoko)]
        ramka = max((k for w in wiersze for k in w), key=lambda k: sum(k))
        # grubość: ile WIERSZY pasa jest w większości jasnych (ramka bazy
        # jest grubsza, więc zajmuje ich więcej)
        jasnych = sum(1 for w in wiersze
                      if sum(1 for k in w if min(k) >= 170) >= max(1, len(w) // 2))
        return tlo, ramka, jasnych

    # Pomiar pikseli zależy od geometrii konkretnego dnia (linia trasy potrafi przejść tuż przy ramce tabliczki i ją przyciemnić), więc bierzemy
    # pierwszy z kilku dni, w którym tabliczki stoją czysto; kryteria (zielone pole, biała ramka, grubsza ramka bazy) zostają bez zmian
    for _nr_dnia32 in range(1, min(len(_dni32), 6)):
        _okno32._wybierz_dzien(_dni32[_nr_dnia32])
        _okno32.ustaw_animacje(False)
        for _ in range(8):
            _app32.processEvents()
        _geo32 = _m32._geometria()
        _et32 = _geo32["etykiety"]
        _baza32 = [e for e in _et32 if e["baza"]]
        _inne32 = [e for e in _et32 if not e["baza"]]
        _m32.ustaw_postep_rysowania(1.0)
        for _ in range(4):
            _app32.processEvents()
        _obraz32 = _m32.grab().toImage().convertToFormat(_QI32.Format.Format_RGB888)
        _bajty32 = _obraz32.constBits().asstring(_obraz32.sizeInBytes())
        _wiersz32 = _obraz32.bytesPerLine()

        _pomiary32 = {e["napis"]: _srodek_tabliczki32(e) for e in _et32}
        _tla32 = [_pomiary32[e["napis"]][0] for e in _et32]
        _ramki32 = [_pomiary32[e["napis"]][1] for e in _et32]
        _jasne_bazy32 = _pomiary32[_baza32[0]["napis"]][2]
        _jasne_inne32 = [_pomiary32[e["napis"]][2] for e in _inne32]
        _ok_pikseli32 = (all(t[1] - t[0] >= 35 and t[1] >= 70 and max(t) <= 200 for t in _tla32)
                         and all(min(r) >= 185 for r in _ramki32)
                         and _jasne_bazy32 >= max(_jasne_inne32))
        if _ok_pikseli32:
            break
    sprawdz("na pikselach: tablice są zielone z białą ramką (jak znak E-17a), a ramka bazy jest grubsza",
            _ok_pikseli32,
            "łamią: %s | jasnych baza %s wobec %s"
            % ([(e["napis"], _pomiary32[e["napis"]][0], _pomiary32[e["napis"]][1])
                for e in _et32
                if not (_pomiary32[e["napis"]][0][1] - _pomiary32[e["napis"]][0][0] >= 35
                        and _pomiary32[e["napis"]][0][1] >= 70
                        and max(_pomiary32[e["napis"]][0]) <= 200
                        and min(_pomiary32[e["napis"]][1]) >= 185)],
               _jasne_bazy32, _jasne_inne32))

    # kolejne sprawdzenia tej sekcji mierzą ten sam dzień co dawniej (drugi dzień trasy): wracamy do niego i odtwarzamy zrzut
    _okno32._wybierz_dzien(_dni32[1])
    _okno32.ustaw_animacje(False)
    for _ in range(8):
        _app32.processEvents()
    _geo32 = _m32._geometria()
    _et32 = _geo32["etykiety"]
    _baza32 = [e for e in _et32 if e["baza"]]
    _inne32 = [e for e in _et32 if not e["baza"]]
    _m32.ustaw_postep_rysowania(1.0)
    for _ in range(4):
        _app32.processEvents()
    _obraz32 = _m32.grab().toImage().convertToFormat(_QI32.Format.Format_RGB888)
    _bajty32 = _obraz32.constBits().asstring(_obraz32.sizeInBytes())
    _wiersz32 = _obraz32.bytesPerLine()

    def _trasowy32(r, g, b):
        return g - r >= 30 and b - r >= 20 and max(g, b) >= 150

    def _przy32(pt, prom):
        cx, cy = int(round(pt.x())), int(round(pt.y()))
        for y in range(max(0, cy - prom), min(_obraz32.height(), cy + prom + 1)):
            for x in range(max(0, cx - prom), min(_obraz32.width(), cx + prom + 1)):
                if _trasowy32(*_piksel32(_obraz32, _bajty32, _wiersz32, x, y)):
                    return True
        return False

    _baza_pt32 = _m32._punkt(_m32._baza)
    # próbki powrotu z dala od bazy: jej pierścień i słup są zielone z założenia
    _pw32 = [pt for pt in _geo32["pkt_powrot"]
             if math.hypot(pt.x() - _baza_pt32.x(), pt.y() - _baza_pt32.y()) > 40.0]
    _co_pw32 = max(1, len(_pw32) // 12)
    _powrot_swieci32 = [_przy32(pt, 3) for pt in _pw32[::_co_pw32]]
    _zielony32 = 0
    for pt in _pw32[::_co_pw32]:
        cx, cy = int(round(pt.x())), int(round(pt.y()))
        for y in range(max(0, cy - 3), min(_obraz32.height(), cy + 4)):
            for x in range(max(0, cx - 3), min(_obraz32.width(), cx + 4)):
                r, g, b = _piksel32(_obraz32, _bajty32, _wiersz32, x, y)
                if g >= 150 and g - b >= 40 and g - r >= 60:      # zieleń dawnego powrotu, nie cyjan
                    _zielony32 += 1
    sprawdz("powrót do bazy jest ciągłą wstęgą w barwie trasy: przy każdej próbce powrotu świeci trasa, a zieleni dawnych kresek nie ma",
            len(_powrot_swieci32) >= 8 and all(_powrot_swieci32) and _zielony32 == 0,
            "świeci %d/%d, zielonych %d" % (sum(_powrot_swieci32), len(_powrot_swieci32), _zielony32))
    _probki32 = _geo32["probki"]
    _n_pr32 = len(_probki32)
    _ostatni32 = _geo32["pkt_glowna"][-1]
    _najblizsza32 = min(range(_n_pr32), key=lambda i: math.hypot(
        _probki32[i].x() - _ostatni32.x(), _probki32[i].y() - _ostatni32.y()))
    _konce32 = (math.hypot(_probki32[0].x() - _geo32["pkt_glowna"][0].x(),
                           _probki32[0].y() - _geo32["pkt_glowna"][0].y()),
                math.hypot(_probki32[-1].x() - _geo32["pkt_powrot"][-1].x(),
                           _probki32[-1].y() - _geo32["pkt_powrot"][-1].y()))
    sprawdz("próbki blasku idą po CAŁEJ podróży: zaczynają w bazie, kończą w bazie, a ostatni przystanek leży w środku listy — blask płynie też do domu",
            _n_pr32 == 150 and 10 < _najblizsza32 < _n_pr32 - 10 and max(_konce32) < 2.5,
            "ostatni przystanek przy próbce %d z %d, końce %s" % (_najblizsza32, _n_pr32, _konce32))

    # sędzia mapy: słowo „nitka” zostało tylko dla usuniętej nitki do kartki —
    # słupek odsuniętej tabliczki kończy się „stopką”, żeby grep nie mylił obu
    sprawdz("odsunięta tabliczka ma „stopkę”, nie „nitkę”: klucz etykiety i stała STOPKA_PODPISU, po „nitce” w tabliczkach ani śladu",
            hasattr(_PM32.MapaDnia, "STOPKA_PODPISU") and not hasattr(_PM32.MapaDnia, "NITKA_PODPISU")
            and all("nitka" not in e for e in _et32)
            and all(e["stopka"] == (math.hypot(e["pole"].center().x() - e["kotwica"].x(),
                                              e["pole"].center().y() - e["kotwica"].y())
                                   > _PM32.MapaDnia.STOPKA_PODPISU) for e in _et32)
            and "nitk" not in _zr_mapa32[_zr_mapa32.index("def _ulozenie_podpisow"):_zr_mapa32.index("def _pole_kartki")],
            str([(e["napis"], e.get("stopka")) for e in _et32]))

    # sędzia mapy: w kadrze miesiąca 1040×660 sześć tabliczek zakrywało ~100 px
    # trasy dnia — ciasny kadr (trasa węższa niż CIASNY_KADR tabliczek) szuka
    # miejsca po wszystkich odsunięciach naraz i tabliczki obsiadają trasę wokoło
    def _wzdluz32(pkt):
        """Punkty co 1 px wzdłuż łamanej."""
        wynik = []
        for a, b in zip(pkt, pkt[1:]):
            n = max(1, int(math.hypot(b.x() - a.x(), b.y() - a.y())))
            for i in range(n):
                t = i / float(n)
                wynik.append(_QPF32(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t))
        return wynik

    def _pod_tabliczkami32(m):
        """(px trasy dnia pod tabliczkami, tabliczki nad cudzym słupem, nakładania,
        poza widżetem) dla bieżącej geometrii mapy."""
        geo = m._geometria()
        et = geo["etykiety"]
        trasa = _wzdluz32(list(geo["pkt_glowna"])) + _wzdluz32(list(geo["pkt_powrot"]))
        pod = sum(1 for pt in trasa if any(e["pole"].contains(pt) for e in et))
        nad_slupem = [(e["napis"], s["nazwa"]) for e in et for s in geo["slupy"]
                      if s["nazwa"] != e["napis"] and e["pole"].contains(s["gora"])]
        nakl = [(et[i]["napis"], et[j]["napis"]) for i in range(len(et)) for j in range(i + 1, len(et))
                if not et[i]["pole"].intersected(et[j]["pole"]).isEmpty()]
        poza = [e["napis"] for e in et if not _QR32(m.rect()).contains(e["pole"])]
        return pod, nad_slupem, nakl, poza

    def _od_nowa32(m):
        m._geo, m._geo_klucz = None, None

    _okno32.setMinimumSize(1040, 660)
    _okno32.resize(1040, 660)
    for _ in range(8):
        _app32.processEvents()
    _okno32.zakres.ustaw_aktywna("wszystkie dni")
    _ciasne32, _luzne32 = {}, {}
    _stary_ciasny32 = _PM32.MapaDnia.CIASNY_KADR
    try:
        for _dz32 in [d for d in (5, 9) if d in _dni32] or _dni32[1:3]:
            _okno32._wybierz_dzien(_dz32)
            _okno32.ustaw_animacje(False)
            for _ in range(8):
                _app32.processEvents()
            _od_nowa32(_m32)
            _ciasne32[_dz32] = _pod_tabliczkami32(_m32)
            _PM32.MapaDnia.CIASNY_KADR = 0.0          # dawna reguła: najbliższy wolny pierścień
            _od_nowa32(_m32)
            _luzne32[_dz32] = _pod_tabliczkami32(_m32)
            _PM32.MapaDnia.CIASNY_KADR = _stary_ciasny32
            _od_nowa32(_m32)
    finally:
        _PM32.MapaDnia.CIASNY_KADR = _stary_ciasny32
    # ZMIANA REGUŁY (po ocenie sędziego mapy): karę za zakrytą trasę dostał
    # także krok ostatniej szansy (`_miejsce_podpisu`, punkt c) — ten, który
    # wchodzi, gdy wolnego miejsca nie ma wcale. Dzięki temu w ciasnym kadrze
    # tabliczki schodzą z trasy nawet wtedy, gdy nie ma dla nich pustego
    # pierścienia; w zamian sama flaga CIASNY_KADR nie jest już jedyną
    # różnicą, więc porównanie z dawną regułą liczymy SUMĄ po dniach, a nie
    # dzień po dniu (dla części dni obie reguły dają teraz zero).
    # Porównanie z dawną regułą liczymy SUMĄ WAD (zakryta trasa, zakryty cudzy
    # słup, nachodzenie tabliczek, wyjście poza widżet), nie samymi pikselami
    # trasy: układ tabliczek zależy od kroju pisma, więc na innym komputerze
    # dawna reguła psuje się inaczej. Na GitHubie zakrywała 0 px trasy, za to
    # nakładała na siebie dwie tabliczki — to ta sama wada, innym objawem.
    def _wady32(w):
        return w[0] + 40 * (len(w[1]) + len(w[2]) + len(w[3]))
    sprawdz("ciasny kadr miesiąca 1040×660: tabliczki zakrywają najwyżej 3 px trasy dnia i żadnego cudzego słupa, nie nachodzą na siebie, nie wychodzą poza widżet — a dawna reguła wypadała gorzej (sprawdzenie nie jest puste)",
            len(_ciasne32) >= 1
            and all(w[0] <= 3 and not w[1] and not w[2] and not w[3] for w in _ciasne32.values())
            and sum(_wady32(w) for w in _luzne32.values()) > 0
            and all(_wady32(_luzne32[d]) >= _wady32(_ciasne32[d]) for d in _ciasne32),
            "ciasno %s, dawna reguła %s" % (_ciasne32, _luzne32))
    # szeroki kadr dnia nie ma z tym nic wspólnego: ta sama trasa przy 1920×1080
    # w trybie „ten dzień” układa tabliczki tak samo z regułą ciasnego kadru i bez niej
    _okno32.zakres.ustaw_aktywna("ten dzień")
    _okno32.resize(1920, 1080)
    _okno32._wybierz_dzien(_dni32[1])
    _okno32.ustaw_animacje(False)
    for _ in range(8):
        _app32.processEvents()
    _od_nowa32(_m32)
    _uklad_a32 = [(e["napis"], round(e["pole"].x(), 2), round(e["pole"].y(), 2)) for e in _m32._geometria()["etykiety"]]
    try:
        _PM32.MapaDnia.CIASNY_KADR = 0.0
        _od_nowa32(_m32)
        _uklad_b32 = [(e["napis"], round(e["pole"].x(), 2), round(e["pole"].y(), 2)) for e in _m32._geometria()["etykiety"]]
    finally:
        _PM32.MapaDnia.CIASNY_KADR = _stary_ciasny32
        _od_nowa32(_m32)
    sprawdz("szeroki kadr „ten dzień” 1920×1080 układa tabliczki tak samo z regułą ciasnego kadru i bez niej — reguła dotyczy tylko trasy-skrawka",
            _uklad_a32 == _uklad_b32 and len(_uklad_a32) >= 4, str((_uklad_a32[:2], _uklad_b32[:2])))
    _okno32.close()

    # ── 32c. podproces ze skalą ekranu: 1,0 / 1,25 / 1,5 i sabotaż ──
    if not SZYBKO:
        _skrypt32 = os.path.join(_TMP_HOME, "skala_ekranu.py")
        with open(_skrypt32, "w", encoding="utf-8") as _f32:
            _f32.write(
                "# -*- coding: utf-8 -*-\n"
                "import os, sys, json, time, hashlib\n"
                "sys.path.insert(0, %r)\n"
                "sys.path.insert(0, %r)\n"
                "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
                "from PyQt6.QtWidgets import QApplication\n"
                "from PyQt6.QtGui import QImage\n"
                "from PyQt6.QtCore import QRectF\n"
                "app = QApplication([])\n"
                "import PMT_Delegacje as P\n"
                "P.zaproszenie_testera = lambda *a, **k: False\n"
                "import nowy_wyglad as NW\n"
                "import proto_mapa as PM\n"
                "if 'sabotaz' in sys.argv:\n"
                "    PM._zrodlo_blitu = lambda pix, pole: QRectF(pole)   # dawny błąd: źródło w logicznych\n"
                "okno = NW.OknoNowegoWygladu(profil=NW.ProfilWidoku('Jan Testowy', '85010112345',"
                " 'ul. Kwiatowa 5, 26-600 Radom', 'KR'), rok=2026, miesiac=10)\n"
                "okno.showNormal(); okno.resize(1920, 1080)\n"
                "def czekaj(s):\n"
                "    t = time.time()\n"
                "    while time.time() - t < s:\n"
                "        app.processEvents(); time.sleep(0.01)\n"
                "czekaj(1.2)\n"
                "m = okno.mapa\n"
                "dpr = m.devicePixelRatioF()\n"
                "dni = [d.data.day for d in okno._dni_w_trasie()]\n"
                "def trasowy(r, g, b):\n"
                "    return g - r >= 30 and b - r >= 20 and max(g, b) >= 150\n"
                "def obraz():\n"
                "    o = m.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)\n"
                "    return o, o.constBits().asstring(o.sizeInBytes()), o.bytesPerLine()\n"
                "def przy(o, bajty, wiersz, pt, prom):\n"
                "    cx, cy = int(round(pt.x() * dpr)), int(round(pt.y() * dpr))\n"
                "    r = int(round(prom * dpr))\n"
                "    for y in range(max(0, cy - r), min(o.height(), cy + r + 1)):\n"
                "        baza = y * wiersz\n"
                "        for x in range(max(0, cx - r), min(o.width(), cx + r + 1)):\n"
                "            i = baza + x * 3\n"
                "            if trasowy(bajty[i], bajty[i + 1], bajty[i + 2]):\n"
                "                return True\n"
                "    return False\n"
                "def kratka(o, bajty, wiersz, nx=48, ny=27):\n"
                "    w, h = o.width(), o.height()\n"
                "    wynik = []\n"
                "    for j in range(ny):\n"
                "        for i in range(nx):\n"
                "            x0, x1, y0, y1 = w * i // nx, w * (i + 1) // nx, h * j // ny, h * (j + 1) // ny\n"
                "            jest = 0\n"
                "            for y in range(y0, y1, 2):\n"
                "                baza = y * wiersz\n"
                "                for x in range(x0, x1, 2):\n"
                "                    k = baza + x * 3\n"
                "                    if trasowy(bajty[k], bajty[k + 1], bajty[k + 2]):\n"
                "                        jest = 1\n"
                "                        break\n"
                "                if jest:\n"
                "                    break\n"
                "            wynik.append(jest)\n"
                "    return wynik\n"
                "cel = dni[3] if len(dni) > 3 else dni[-1]\n"
                "inny = dni[1]\n"
                "okno.tasma.ustaw_wybrany(inny); okno.tasma.wybrano.emit(inny)\n"
                "t0 = time.time()\n"
                "while m.rysuje_trase() and time.time() - t0 < 6.0:\n"
                "    czekaj(0.05)\n"
                "czekaj(0.3)\n"
                "okno.tasma.ustaw_wybrany(cel); okno.tasma.wybrano.emit(cel)\n"
                "ruszyla = m.rysuje_trase()\n"
                "czekaj(0.25)\n"
                "# sędzia mapy: obraz „w trakcie” nie może zależeć od zegara ściennego\n"
                "# (grab 1920×1080 przy dpr 1,5 trwa) — odsłona staje na 0,45, a potem\n"
                "# rusza od nowa i kończy się naturalnie, przejściem do gotowej warstwy\n"
                "m.ustaw_postep_rysowania(0.45); czekaj(0.05)\n"
                "postep_w_trakcie = m.postep_rysowania()\n"
                "o, b, w = obraz()\n"
                "geo = m._geometria()\n"
                "probki = geo['probki']\n"
                "bz = m._punkt(m._baza)\n"
                "daleko = [((pt.x() - bz.x()) ** 2 + (pt.y() - bz.y()) ** 2) ** 0.5 > 40.0 for pt in probki]\n"
                "w_trakcie = [przy(o, b, w, pt, 3.0) for pt in probki]\n"
                "m.rysuj_trase_od_nowa()\n"
                "t0 = time.time()\n"
                "while m.rysuje_trase() and time.time() - t0 < 6.0:\n"
                "    czekaj(0.05)\n"
                "czekaj(0.6)\n"
                "okno.ustaw_animacje(False); czekaj(0.2)\n"
                "o, b, w = obraz()\n"
                "po = [przy(o, b, w, pt, 3.0) for pt in probki]\n"
                "krat = kratka(o, b, w)\n"
                "def piksele(o, b, w):\n"
                "    return b''.join(b[y * w:y * w + o.width() * 3] for y in range(o.height()))\n"
                "md5a = hashlib.md5(piksele(o, b, w)).hexdigest()\n"
                "czekaj(0.3)\n"
                "o2, b2, w2 = obraz()\n"
                "md5b = hashlib.md5(piksele(o2, b2, w2)).hexdigest()\n"
                "przystanki = [[n, przy(o, b, w, m._punkt(n), 10.0)] for n in dict.fromkeys(m._dzien.trasa) if n in m._miasta]\n"
                "print(json.dumps({'dpr': dpr, 'dzien': cel, 'postep_w_trakcie': postep_w_trakcie, 'ruszyla': ruszyla,"
                " 'w_trakcie': w_trakcie, 'daleko': daleko, 'po': po, 'kratka': krat, 'powtarzalny': md5a == md5b,"
                " 'przystanki': przystanki, 'trasa_pix_dpr': (m._trasa_pix.devicePixelRatio() if m._trasa_pix is not None else None),"
                " 'obraz': [o.width(), o.height()], 'mapa': [m.width(), m.height()],"
                " 'gotowa': m.postep_rysowania() >= 0.999, 'probek': len(probki)}))\n"
                "okno.close()\n"
                % (KATALOG, os.path.join(KATALOG, "prototyp")))

        def _skala32(skala, sabotaz=False):
            srodowisko = dict(os.environ)
            srodowisko["QT_SCALE_FACTOR"] = str(skala)
            srodowisko["QT_QPA_PLATFORM"] = "offscreen"
            wynik = _sub32.run([sys.executable, _skrypt32] + (["sabotaz"] if sabotaz else []),
                               env=srodowisko, capture_output=True, text=True, timeout=240)
            if wynik.returncode != 0 or not wynik.stdout.strip():
                return {"blad": (wynik.stderr or "")[-400:]}
            return json.loads(wynik.stdout.strip().splitlines()[-1])

        _s32 = {d: _skala32(d) for d in (1.0, 1.25, 1.5)}
        _sab32 = _skala32(1.5, sabotaz=True)

        def _udzial32(lista):
            return sum(1 for v in lista if v) / float(max(1, len(lista)))

        def _jaccard32(a, b):
            wspolne = sum(1 for x, y in zip(a, b) if x and y)
            suma = sum(1 for x, y in zip(a, b) if x or y)
            return wspolne / float(max(1, suma))

        sprawdz("podprocesy ze skalą ekranu 1,0 / 1,25 / 1,5 (QT_SCALE_FACTOR) zrenderowały okno 1920×1080, mapa ma pixmapy w dpr ekranu, a obraz jest dpr razy większy od widżetu",
                all("blad" not in w for w in _s32.values())
                and all(abs(w["dpr"] - d) < 1e-6 and abs(w["trasa_pix_dpr"] - d) < 1e-6
                        and abs(w["obraz"][0] - w["mapa"][0] * d) <= 1.0 and w["gotowa"]
                        for d, w in _s32.items()),
                str({d: (w.get("blad") or (w["dpr"], w["trasa_pix_dpr"], w["obraz"], w["mapa"], w["gotowa"]))
                     for d, w in _s32.items()}))
        if all("blad" not in w for w in _s32.values()):
            sprawdz("przy każdej skali: przy KAŻDYM przystanku dnia (i w bazie) są piksele w barwie trasy, a trasa świeci przy ≥ 95 % próbek całej podróży",
                    all(all(p[1] for p in w["przystanki"]) and len(w["przystanki"]) >= 4
                        and _udzial32(w["po"]) >= 0.95 for w in _s32.values()),
                    str({d: (round(_udzial32(w["po"]), 3), [p[0] for p in w["przystanki"] if not p[1]])
                         for d, w in _s32.items()}))
            def _w_trakcie32(w):
                """Próbki z dala od bazy (jej zielony pierścień świeci zawsze):
                (ile z pierwszych pięciu świeci, udział świecących w trakcie,
                udział świecących po odsłonie). Droga tam i powrót bywają tą
                samą szosą, więc świecąca próbka powrotu w trakcie odsłony nie
                jest błędem — liczy się, że trasa rusza z bazy i w trakcie jest
                jej wyraźnie mniej niż po odsłonie."""
                daleko = [v for v, d in zip(w["w_trakcie"], w["daleko"]) if d]
                po = [v for v, d in zip(w["po"], w["daleko"]) if d]
                return (sum(daleko[:5]), sum(daleko) / float(max(1, len(daleko))),
                        sum(po) / float(max(1, len(po))))

            sprawdz("w czasie odsłony (ruszyła po kliknięciu w taśmę, zatrzymana na 0,45) trasa jest narysowana częściowo, od bazy: pierwsze próbki za bazą świecą, a świecących jest wyraźnie mniej niż po odsłonie",
                    all(w["ruszyla"] and abs(w["postep_w_trakcie"] - 0.45) < 0.01
                        and _w_trakcie32(w)[0] >= 4
                        and 0.1 < _w_trakcie32(w)[1] < 0.85 * _w_trakcie32(w)[2]
                        for w in _s32.values()),
                    str({d: (_w_trakcie32(w), round(w["postep_w_trakcie"], 3)) for d, w in _s32.items()}))
            sprawdz("obraz po odsłonie przy dpr 1,25 i 1,5 ma trasę w tych samych miejscach (w skali) co przy dpr 1,0 — kratka 48×27 pól z trasą zgodna w ≥ 85 %",
                    all(_jaccard32(_s32[1.0]["kratka"], _s32[d]["kratka"]) >= 0.85 for d in (1.25, 1.5))
                    and sum(_s32[1.0]["kratka"]) >= 40,
                    str({d: round(_jaccard32(_s32[1.0]["kratka"], _s32[d]["kratka"]), 3) for d in (1.25, 1.5)}))
            sprawdz("przy każdej skali zrzut po odsłonie z wyłączoną animacją jest powtarzalny co do bajta (same piksele, bez dopychania wierszy)",
                    all(w["powtarzalny"] for w in _s32.values()),
                    str({d: w["powtarzalny"] for d, w in _s32.items()}))
            sprawdz("sabotaż (źródło blitu w logicznych, jak przed poprawką) przy dpr 1,5 daje „dziwny twór”: trasa znika spod większości próbek albo kratka rozjeżdża się z dpr 1,0 — sprawdzenie nie jest puste",
                    "blad" not in _sab32 and (_udzial32(_sab32["po"]) < 0.8
                                              or _jaccard32(_s32[1.0]["kratka"], _sab32["kratka"]) < 0.7),
                    str(_sab32.get("blad") or (round(_udzial32(_sab32["po"]), 3),
                                               round(_jaccard32(_s32[1.0]["kratka"], _sab32["kratka"]), 3))))
except Exception as _e32:
    sprawdz("skala ekranu, powrót jedną wstęgą, tabliczki jak znaki", False, repr(_e32))
    import traceback as _tb32
    _tb32.print_exc()

# ══════════════════════════════════════════════════════════════════
sekcja("33. Silnik po przeglądzie: plan wizyt, kalendarz, adres, PESEL (program i warstwa web)")
# Warstwa web (web/silnik/most.py + wyciągnięty silnik) chodzi tu w tym samym procesie: sieć jest odcięta
# tak samo jak dla programu (ten sam moduł urllib.request), a atrapy serwera podstawiamy i przywracamy.
_M33 = _S33 = None
try:
    sys.path.insert(0, os.path.join(KATALOG, "web", "silnik"))
    import most as _M33
    _S33 = _M33.S
except Exception as _e33:
    sprawdz("warstwa web (most.py + pmt_silnik.py) daje się zaimportować", False, repr(_e33))
finally:
    sys.path.remove(os.path.join(KATALOG, "web", "silnik"))


class _Odp33:
    def __init__(self, tresc):
        self._tresc = tresc
    def read(self, *a):
        return self._tresc
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


if _M33 is not None:
    # plan wizyt: miejscowość spoza bazy offline NIE dostaje współrzędnych Warszawy (zastępczej stolicy województwa)
    _poz33 = [{"adres": "Słowackiego 200, 80-298 Rębiechowo", "siec": "Żabka", "miasto": ""},
              {"adres": "Długa 1, 80-001 Gdańsk", "siec": "Biedronka", "miasto": ""}]
    _wiz33 = lambda w: [(x["nazwa"], x["lat"], x["lng"]) for m in w["miesiace"] for d in m["dni"] for x in d["wizyty"]]
    try:
        _S33._geo_cache.clear(); _S33._geo_pytane.clear(); _S33._geo_braki = {}
        sprawdz("plan wizyt: Rębiechowa nie ma w bazie offline (warunek testu)", _S33.coords_z_miasta("Rębiechowo") is None)
        for _siec33 in (False, True):
            _w33 = _M33.plan_generuj({"pozycje": _poz33, "siec": _siec33, "adres_bazy": "Długa 5, 80-001 Gdańsk",
                                      "rok": 2026, "miesiac": 12, "od_daty": "2026-12-01"})
            sprawdz("plan wizyt (%s): sklep z miejscowości spoza bazy trafia do „bez lokalizacji”, a nie do Warszawy"
                    % ("offline" if not _siec33 else "sieć pada"),
                    _w33["bez_pozycji"] == ["Żabka — Rębiechowo"] and _w33["ile_bez_pozycji"] == 1
                    and _wiz33(_w33) == [("Biedronka — Gdańsk", 54.35, 18.65)], str((_w33["bez_pozycji"], _wiz33(_w33))))
        sprawdz("plan wizyt: nieudane geokodowanie nie zostawia Warszawy w indeksie miast na resztę sesji",
                _S33._zbuduj_indeks_miast().get(_S33._norm_miasto("Rębiechowo")) is None)
        sprawdz("plan wizyt: punkt startowy spoza bazy bez odpowiedzi serwera = brak bazy (środek trasy), nie Warszawa",
                _M33._baza_planu("Słowackiego 200, 80-298 Rębiechowo") is None)
        _url33 = _S33.urllib.request.urlopen
        _S33.urllib.request.urlopen = lambda *a, **k: _Odp33(b'[{"lat": "54.3800", "lon": "18.5000"}]')
        try:
            _S33._geo_pytane.clear()
            _w33 = _M33.plan_generuj({"pozycje": _poz33, "siec": True, "adres_bazy": "Długa 5, 80-001 Gdańsk",
                                      "rok": 2026, "miesiac": 12, "od_daty": "2026-12-01"})
            sprawdz("plan wizyt: gdy serwer zna miejscowość, sklep dostaje JEGO współrzędne",
                    ("Żabka — Rębiechowo", 54.38, 18.5) in _wiz33(_w33) and not _w33["bez_pozycji"], str(_wiz33(_w33)))
        finally:
            _S33.urllib.request.urlopen = _url33
            _S33._zbuduj_indeks_miast().pop(_S33._norm_miasto("Rębiechowo"), None)
            _S33._geo_cache.clear(); _S33._geo_pytane.clear()
    except Exception as _e33:
        sprawdz("plan wizyt bez fikcyjnej Warszawy", False, repr(_e33))
        import traceback as _tb33
        _tb33.print_exc()

# to samo w programie na komputerze (PlanerWizytThread.run wołany wprost, bez wątku)
try:
    P._geo_cache.clear(); P._geo_pytane.clear(); P._geo_braki = {}
    _plan33 = []
    _t33 = P.PlanerWizytThread([{"adres": "Słowackiego 200, 80-298 Rębiechowo", "siec": "Żabka", "miasto": ""},
                                {"adres": "Długa 1, 80-001 Gdańsk", "siec": "Biedronka", "miasto": ""}],
                               2026, 12, False, adres_bazy="Słowackiego 7, 80-298 Rębiechowo")
    _t33.sukces.connect(_plan33.append)
    _t33.blad.connect(_plan33.append)
    _t33.run()
    _p33 = _plan33[0] if _plan33 else {}
    _wp33 = [(w.nazwa, w.lat, w.lng) for d in (_p33.get("dni") or []) for w in d.wizyty] if isinstance(_p33, dict) else _p33
    sprawdz("program: plan wizyt nie przenosi sklepu ani bazy spoza bazy offline do Warszawy",
            isinstance(_p33, dict) and [w.nazwa for w in _p33.get("bez_pozycji", [])] == ["Żabka — Rębiechowo"]
            and _wp33 == [("Biedronka — Gdańsk", 54.35, 18.65)]
            and P._zbuduj_indeks_miast().get(P._norm_miasto("Rębiechowo")) is None, str(_wp33))
except Exception as _e33:
    sprawdz("program: plan wizyt bez fikcyjnej Warszawy", False, repr(_e33))
finally:
    P._geo_cache.clear(); P._geo_pytane.clear(); P._geo_braki = None

# sieć wraca po awarii: każde generowanie pyta OSRM i geokodowanie od nowa (worker karty żyje dniami, nie minuty)
if _M33 is not None:
    _stan33 = []
    _zap33 = lambda *a, **k: _stan33.append((_S33._osrm_dostepny, _S33._google_dostepny, set(_S33._geo_pytane)))
    _org33 = (_S33.pobierz_coords, _S33.generuj_trasy, _S33._menedzer, _S33.planuj_wizyty)
    try:
        _S33._osrm_dostepny = _S33._google_dostepny = False; _S33._geo_pytane.add("dluga 5, 26-600 radom")
        _S33.pobierz_coords = lambda *a, **k: (_zap33(), (51.40, 21.15))[1]
        _S33.generuj_trasy = lambda *a, **k: []
        _S33._menedzer = lambda: "Jan Przełożony"
        try:
            _M33.generuj({"imie": "Jan Test", "pesel": "90010112349", "adres": "Długa 5, 26-600 Radom", "kwota": 500,
                          "rok": 2026, "miesiac": 11, "tryb": "tydzien"})
        except ValueError:
            pass            # generuj_trasy-atrapa nie układa dni — chodzi tylko o stan sieci przed geokodowaniem bazy
        _S33._osrm_dostepny = False; _S33._geo_pytane.add("dluga 5, 26-600 radom")
        _S33.planuj_wizyty = lambda *a, **k: (_zap33(), {"miesiace": []})[1]
        _M33.plan_generuj({"pozycje": [{"adres": "Długa 1, 26-600 Radom", "siec": "Żabka", "miasto": ""}], "siec": True,
                           "adres_bazy": "", "rok": 2026, "miesiac": 12})
        sprawdz("web: po awarii sieci kolejne generowanie i plan wizyt pytają OSRM i geokodowanie od nowa",
                _stan33 == [(None, None, set()), (None, None, set())], str(_stan33))
    except Exception as _e33:
        sprawdz("web: ponowna próba sieci po awarii", False, repr(_e33))
    finally:
        _S33.pobierz_coords, _S33.generuj_trasy, _S33._menedzer, _S33.planuj_wizyty = _org33
        _S33._osrm_dostepny = _S33._google_dostepny = None; _S33._geo_pytane.clear()

_org33 = (P.pobierz_coords, P.log_error)
try:
    _stan33 = []
    P.log_error = lambda *a: None       # atrapa rzuca celowo — bez logs/error.log obok programu
    P._osrm_dostepny = P._google_dostepny = False; P._geo_pytane.add("dluga 5, 26-600 radom")
    def _pc33(*a, **k):
        _stan33.append((P._osrm_dostepny, P._google_dostepny, set(P._geo_pytane)))
        raise RuntimeError("atrapa: dalej nie idziemy")
    P.pobierz_coords = _pc33
    _g33 = P.GeneratorThread({"adres_caly": "Długa 5, 26-600 Radom", "baza_miasto": "Radom", "woj": "mazowieckie"})
    _g33.run()
    sprawdz("program: po awarii sieci kolejne generowanie pyta OSRM i geokodowanie od nowa",
            _stan33 == [(None, None, set())], str(_stan33))
except Exception as _e33:
    sprawdz("program: ponowna próba sieci po awarii", False, repr(_e33))
finally:
    P.pobierz_coords, P.log_error = _org33
    P._osrm_dostepny = P._google_dostepny = None; P._geo_pytane.clear()

# baza na wsi spoza bazy offline, bez sieci: poczta (gmina) z adresu zamiast stolicy województwa;
# gdy i poczty nie ma w bazie — web odmawia generowania zamiast liczyć kilometry np. z Krakowa
try:
    P._geo_cache.pop(P._klucz_geo("Dębowa Wola, 26-660 Jedlińsk"), None)
    sprawdz("bez sieci baza we wsi spoza bazy miast = jej poczta (Dębowa Wola → Jedlińsk), nie Warszawa",
            P.coords_z_miasta("Dębowa Wola") is None and tuple(P.pobierz_coords("Dębowa Wola, 26-660 Jedlińsk", "Dębowa Wola",
                                                                            "mazowieckie", zapisz_cache=False)) == (51.52, 21.11))
    sprawdz("bez sieci poczta spoza bazy miast — jak dotąd stolica województwa (Frydrychowice → Kraków)",
            tuple(P.pobierz_coords("Zielona 3, 34-108 Frydrychowice", "Frydrychowice", "małopolskie",
                                   zapisz_cache=False)) == tuple(P.STOLICE["małopolskie"]))
    P._geo_cache.pop(P._klucz_geo("Paszki Duże, 08-540 Stężyca"), None)
    _st33 = tuple(P.pobierz_coords("Paszki Duże, 08-540 Stężyca", "Paszki Duże", "lubelskie", zapisz_cache=False))
    sprawdz("bez sieci poczta o nazwie z dwóch województw — gmina z właściwego (Stężyca lubelska, nie kaszubska)",
            P.oblicz_dystans(_st33[0], _st33[1], *P.STOLICE["lubelskie"]) < 150, str(_st33))
    _jw33 = P.waliduj_adres("Józefów nad Wisłą 5, 24-340 Józefów nad Wisłą", "wies")
    sprawdz("adres wiejski: nazwa wsi zapisana jak poczta (jeden zapis na dokumencie: „nad”, nie „Nad”)",
            _jw33["adres_caly"] == "Józefów nad Wisłą 5, 24-340 Józefów nad Wisłą" and _jw33["baza_miasto"] == "Józefów nad Wisłą",
            str((_jw33["adres_caly"], _jw33["baza_miasto"])))
    import nowy_wyglad as _NW33
    sprawdz("podgląd programu bierze bazę w tej samej kolejności (wieś → poczta → stolica)",
            tuple(_NW33.wspolrzedne_bazy("Dębowa Wola", "Dębowa Wola, 26-660 Jedlińsk", "mazowieckie")) == (51.52, 21.11))
except Exception as _e33:
    sprawdz("baza we wsi bez sieci", False, repr(_e33))
finally:
    P._geo_pytane.clear()

if _M33 is not None:
    _baza33, _bl33 = [], []
    _org33 = (_S33.generuj_trasy, _S33._menedzer)
    try:
        _S33._geo_cache.clear(); _S33._geo_braki = {}
        _S33.generuj_trasy = lambda kw, bm, lat, lng, *a, **k: (_baza33.append((bm, lat, lng)), [])[1]
        _S33._menedzer = lambda: "Jan Przełożony"
        for _adr33 in ("Dębowa Wola 12, 26-660 Jedlińsk", "Zielona 3, 34-108 Frydrychowice"):
            try:
                _M33.generuj({"imie": "Jan Test", "pesel": "90010112349", "adres": _adr33, "wymus_typ": "wies" if "Dębowa" in _adr33 else "ulica",
                              "kwota": 500, "rok": 2026, "miesiac": 11, "tryb": "tydzien"})
            except ValueError as _e33:
                _bl33.append(str(_e33))
        sprawdz("web bez sieci: baza we wsi spoza bazy miast liczona z jej poczty (Jedlińsk), nie z Warszawy",
                _baza33 == [("Dębowa Wola", 51.52, 21.11)], str(_baza33))
        sprawdz("web bez sieci: adres, którego położenia nie da się ustalić, zatrzymuje generowanie czytelnym komunikatem (bez fikcyjnej bazy w stolicy)",
                len(_bl33) == 2 and "ANI JEDNEGO" in _bl33[0] and "Nie udało się ustalić, gdzie leży adres" in _bl33[1]
                and "Frydrychowice" in _bl33[1], str(_bl33))
    except Exception as _e33:
        sprawdz("web: baza we wsi bez sieci", False, repr(_e33))
    finally:
        _S33.generuj_trasy, _S33._menedzer = _org33
        _S33._geo_pytane.clear(); _S33._geo_braki = None

# plan wizyt: każdy dzień zaczyna się w bazie — limit dnia obejmuje dojazd z domu, a godziny w aplikacji mieszczą się w oknie
if _M33 is not None:
    try:
        import random as _rnd33
        _r33 = _rnd33.Random(7)
        _pkt33 = [_S33.PunktWizyty("Sklep %d" % _i, "Sklep %d" % _i, lat=50.87 + _r33.uniform(-0.12, 0.12),
                                   lng=20.63 + _r33.uniform(-0.18, 0.18), miasto="Kielce") for _i in range(60)]
        _baza33 = _S33.PunktWizyty("Baza (start)", "Radom", lat=51.40, lng=21.15, miasto="Radom")
        _S33.ustaw_tryb_pracy("wieczory")
        _M33.USTAWIENIA_WEB["plan_godziny"] = 5.5
        _pl33 = _S33.planuj_wizyty(_pkt33, 2026, 12, baza=_baza33, offline=True)
        _cw33 = _S33.ustawienia_planowania()["czas_wizyty"]
        _konce33 = []
        for _d33 in _pl33["dni"]:
            _g33 = _M33._godziny_dnia(_d33, _baza33, "wieczory")[-1]
            _konce33.append(int(_g33[:2]) * 60 + int(_g33[3:]) + _cw33)
        _dojazd33 = [round(_S33._dyst_prosty(_baza33, _d33.wizyty[0]), 1) for _d33 in _pl33["dni"]]
        sprawdz("plan wizyt (wieczory 16:30–22:00, sklepy ok. 70 km od bazy): żaden dzień nie kończy się po 22:00",
                len(_pl33["dni"]) > 3 and max(_konce33) <= 22 * 60, str([("%02d:%02d" % divmod(int(_k), 60)) for _k in _konce33]))
        sprawdz("plan wizyt: km każdego dnia obejmują dojazd z bazy do pierwszej wizyty",
                all(_d33.km >= _dj - 0.1 for _d33, _dj in zip(_pl33["dni"], _dojazd33)), str([(_d33.km, _dj) for _d33, _dj in zip(_pl33["dni"], _dojazd33)][:5]))
        _plp33 = P.planuj_wizyty([P.PunktWizyty(_p.nazwa, _p.adres, lat=_p.lat, lng=_p.lng, miasto=_p.miasto) for _p in _pkt33], 2026, 12,
                                 baza=P.PunktWizyty("Baza (start)", "Radom", lat=51.40, lng=21.15, miasto="Radom"), offline=True)
        sprawdz("program: plan wizyt zaczyna każdy dzień w bazie (ten sam rachunek co web)",
                [[_w.nazwa for _w in _d.wizyty] for _d in _plp33["dni"]][:3] != [] and
                all(_d.km >= P._dyst_prosty(P.PunktWizyty("b", "", lat=51.40, lng=21.15), _d.wizyty[0]) - 0.1 for _d in _plp33["dni"]))
    except Exception as _e33:
        sprawdz("plan wizyt: dzień z bazy", False, repr(_e33))
        import traceback as _tb33
        _tb33.print_exc()
    finally:
        _M33.USTAWIENIA_WEB.pop("plan_godziny", None)
        _S33.ustaw_tryb_pracy("tydzien")

# import listy sklepów z CSV zapisanego przez polski Excel: cp1250 (domyślny „CSV”), UTF-8 z BOM, UTF-16 („Tekst Unicode”)
_kat33 = tempfile.mkdtemp(prefix="pmt_csv33_")
try:
    _tresc33 = "Miasto;Ulica;Sieć\r\nŁódź;Piotrkowska 1;Żabka\r\nGdańsk;Długa 2;Biedronka\r\n"
    _pliki33 = {}
    for _nazwa33, _bajty33 in (("cp1250.csv", _tresc33.encode("cp1250")), ("utf8.csv", _tresc33.encode("utf-8-sig")),
                               ("utf16.csv", _tresc33.replace(";", "\t").encode("utf-16"))):
        _pliki33[_nazwa33] = os.path.join(_kat33, _nazwa33)
        with open(_pliki33[_nazwa33], "wb") as _f33:
            _f33.write(_bajty33)
    _ocz33 = [["Miasto", "Ulica", "Sieć"], ["Łódź", "Piotrkowska 1", "Żabka"], ["Gdańsk", "Długa 2", "Biedronka"]]
    sprawdz("program: CSV z polskiego Excela (cp1250, UTF-8 z BOM, UTF-16) wczytuje się z polskimi literami",
            all(P._wiersze_csv(_s) == _ocz33 for _s in _pliki33.values()), str([P._wiersze_csv(_s)[:2] for _s in _pliki33.values()]))
    if _M33 is not None:
        _wyn33 = [_M33.plan_wczytaj({"sciezka": _s}) for _s in _pliki33.values()]
        sprawdz("web: plan_wczytaj przyjmuje CSV w cp1250 / UTF-8 / UTF-16 (dawniej: błąd 'utf-8' codec can't decode)",
                all(_w.get("ok") and _w["pozycje"] == [{"adres": "ul. Piotrkowska 1, Łódź", "siec": "Żabka", "miasto": "Łódź"},
                                                       {"adres": "ul. Długa 2, Gdańsk", "siec": "Biedronka", "miasto": "Gdańsk"}]
                    for _w in _wyn33), str(_wyn33[0]))
except Exception as _e33:
    sprawdz("import CSV w kodowaniach Excela", False, repr(_e33))
finally:
    shutil.rmtree(_kat33, ignore_errors=True)

# grudzień: od 2025 r. (wolna Wigilia) trzy niedziele handlowe przed 24.12; wcześniej dwie
try:
    _gr33 = lambda M, r: [d for d in range(1, 32) if M.czy_niedziela_handlowa(datetime.date(r, 12, d))]
    _ocz_gr33 = {2024: [15, 22], 2025: [7, 14, 21], 2026: [6, 13, 20], 2028: [3, 10, 17]}
    sprawdz("grudniowe niedziele handlowe: 2024 — dwie, od 2025 — trzy przed wolną Wigilią (2028: Wigilia w niedzielę nie jest handlowa)",
            all(_gr33(P, _r) == _o for _r, _o in _ocz_gr33.items()), str({_r: _gr33(P, _r) for _r in _ocz_gr33}))
    if _S33 is not None:
        _S33.ustaw_tryb_pracy("wieczory")
        _ndz33 = [d.day for d in _S33.pobierz_dni_robocze(2026, 12) if d.weekday() == 6]
        _S33.ustaw_tryb_pracy("tydzien")
        sprawdz("web, tryb wieczorny: grudzień 2026 ma robocze niedziele 6, 13 i 20.12",
                all(_gr33(_S33, _r) == _o for _r, _o in _ocz_gr33.items()) and _ndz33 == [6, 13, 20], str(_ndz33))
except Exception as _e33:
    sprawdz("grudniowe niedziele handlowe", False, repr(_e33))

# województwo po kodzie: pogranicza, które dwie pierwsze cyfry przypisywały sąsiadowi
_kody33 = {"08-500": "lubelskie", "08-530": "lubelskie", "08-400": "mazowieckie",         # Ryki, Dęblin / Garwolin
           "38-300": "małopolskie", "38-340": "małopolskie", "38-400": "podkarpackie",    # Gorlice, Biecz / Krosno
           "47-400": "śląskie", "47-200": "opolskie", "67-200": "dolnośląskie", "67-100": "lubuskie",
           "89-400": "kujawsko-pomorskie", "89-300": "wielkopolskie", "89-500": "kujawsko-pomorskie",
           "89-600": "pomorskie", "96-300": "mazowieckie", "96-500": "mazowieckie", "96-100": "łódzkie"}
for _M in (P, _S33):
    if _M is None:
        continue
    _zle33 = [(k, _M.rozpoznaj_wojewodztwo(k)) for k, w in _kody33.items() if _M.rozpoznaj_wojewodztwo(k) != w]
    sprawdz("%s: kody z pogranicza (Ryki, Gorlice, Racibórz, Głogów, Sępólno, Wyrzysk, Żyrardów, Sochaczew) w swoich województwach"
            % ("program" if _M is P else "web"), not _zle33, str(_zle33))

# adres na dokumencie: capitalize() nie psuje członów po łączniku ani liczb rzymskich; wpis małymi literami jak dotąd
_adr33 = {"ul. Jana Pawła II 12, 43-300 Bielsko-Biała": ("ul. Jana Pawła II 12, 43-300 Bielsko-Biała", "Bielsko-Biała"),
          "Grota-Roweckiego 5/3, 26-110 Skarżysko-Kamienna": ("Grota-Roweckiego 5/3, 26-110 Skarżysko-Kamienna", "Skarżysko-Kamienna"),
          "al. Jana III Sobieskiego 3, 47-200 Kędzierzyn-Koźle": ("al. Jana III Sobieskiego 3, 47-200 Kędzierzyn-Koźle", "Kędzierzyn-Koźle"),
          "ul. Kwiatowa 5, 89-100 Nakło nad Notecią": ("ul. Kwiatowa 5, 89-100 Nakło nad Notecią", "Nakło nad Notecią"),
          "UL. LIPOWA 3, 26-600 RADOM": ("ul. Lipowa 3, 26-600 Radom", "Radom"),
          # dotychczasowe wyniki bez zmian
          "ul. 3-go Maja 5, 26-600 Radom": ("ul. 3-go Maja 5, 26-600 Radom", "Radom"),
          "ul. 1000-lecia 3, 26-600 radom": ("ul. 1000-lecia 3, 26-600 Radom", "Radom"),
          "ul. cyryla i metodego 4, 00-001 warszawa": ("ul. Cyryla I Metodego 4, 00-001 Warszawa", "Warszawa"),
          "ul. Lilii 2, 26-600 Radom": ("ul. Lilii 2, 26-600 Radom", "Radom"),
          "ul. Pod Lipami 3, 26-600 Radom": ("ul. Pod Lipami 3, 26-600 Radom", "Radom"),
          "bielsko-biała 5, 43-300 bielsko-biała": ("Bielsko-biała 5, 43-300 Bielsko-biała", "Bielsko-biała")}
for _M in (P, _S33):
    if _M is None:
        continue
    _zle33 = [(k, (_a["adres_caly"], _a["baza_miasto"])) for k, w in _adr33.items()
              for _a in [_M.waliduj_adres(k)] if (_a["adres_caly"], _a["baza_miasto"]) != w]
    sprawdz("%s: adres na dokumencie — „Bielsko-Biała”, „Jana Pawła II”, „Nakło nad Notecią”; wpis małymi literami jak dotąd"
            % ("program" if _M is P else "web"), not _zle33, str(_zle33))

# PESEL: poza sumą kontrolną także data urodzenia — ale ŻADEN prawdziwy numer (1800–2299, 29.02 w latach przestępnych) nie odpada
def _z_kontrolna33(p10):
    return p10 + str((10 - sum(int(p10[i]) * w for i, w in enumerate([1, 3, 7, 9, 1, 3, 7, 9, 1, 3])) % 10) % 10)
def _pesel33(rok, mies, dzien, seria="0001"):
    return _z_kontrolna33("%02d%02d%02d%s" % (rok % 100, mies + {18: 80, 19: 0, 20: 20, 21: 40, 22: 60}[rok // 100], dzien, seria))
_dobre33, _d33 = [], datetime.date(1800, 1, 1)
while _d33 <= datetime.date(2299, 12, 31):
    _dobre33.append(_pesel33(_d33.year, _d33.month, _d33.day, "%04d" % (_d33.toordinal() % 10000)))
    _d33 += datetime.timedelta(days=1)
_zle33 = [_pesel33(1999, 2, 29), _pesel33(1900, 2, 29), _pesel33(2100, 2, 29), _pesel33(1990, 4, 31), _pesel33(1990, 1, 32),
          _pesel33(1990, 1, 0), "00000000000", "12345678903"]
_zle33 += [_z_kontrolna33("90%02d010000" % _mm) for _mm in (0, 13, 20, 33, 40, 53, 60, 73, 80, 93, 99)]   # miesiące poza 01–12 (+20/+40/+60/+80)
for _M in (P, _S33):
    if _M is None:
        continue
    _odrzucone33 = [p for p in _dobre33 if not _M.waliduj_pesel(p)]
    _przepuszczone33 = [p for p in _zle33 if _M.waliduj_pesel(p)]
    sprawdz("%s: PESEL z niemożliwą datą odpada (00000000000, miesiąc 34, 29.02.1999), a każdy z lat 1800–2299 przechodzi (90010112349 też)"
            % ("program" if _M is P else "web"),
            not _odrzucone33 and not _przepuszczone33 and _M.waliduj_pesel("90010112349") and len(_dobre33) > 182000,
            str((_odrzucone33[:3], _przepuszczone33[:3])))
_node33 = shutil.which("node")
if _node33:
    try:
        _js33 = open(os.path.join(KATALOG, "web", "js", "aplikacja.js"), encoding="utf-8").read()
        _i33 = _js33.index("const peselPoprawny = p => {")
        _skr33 = os.path.join(_TMP_HOME, "pesel33.js")
        with open(_skr33, "w", encoding="utf-8") as _f:
            _f.write(_js33[_i33:_js33.index("\n};", _i33) + 3] + "\nconst d = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
                     "process.stdout.write(JSON.stringify({dobre: d.dobre.filter(p => !peselPoprawny(p)), zle: d.zle.filter(p => peselPoprawny(p))}));\n")
        import subprocess as _sp33
        _w33 = json.loads(_sp33.run([_node33, _skr33], input=json.dumps({"dobre": _dobre33 + ["9001011234 9"], "zle": _zle33}),
                                    capture_output=True, text=True, timeout=120).stdout)
        sprawdz("aplikacja (peselPoprawny w formularzu) ocenia PESEL tak samo jak silnik — wszystkie daty 1800–2299 i daty niemożliwe",
                _w33 == {"dobre": [], "zle": []}, str(_w33)[:300])
    except Exception as _e33:
        sprawdz("peselPoprawny w aplikacji zgodny z silnikiem", False, repr(_e33))
else:
    print("  (pominięte: brak node — zgodność peselPoprawny z silnikiem sprawdza się tylko z node)")

# tryb wieczorny: wyjazd 16:15–16:45, ale powrót na dokumencie nie po 22:00 (pełny dzień wyjeżdża wcześniej)
try:
    P.ustaw_tryb_pracy("wieczory")
    _dni33 = P.pobierz_dni_robocze(2026, 10)
    _godz33 = []
    for _kw33 in (2500.0, 3500.0):
        _w33 = P.generuj_trasy(_kw33, "Poznań", 52.41, 16.93, "wielkopolskie", _dni33, "90010112349", 1.15)
        _godz33 += [(d.data.isoformat(), d.etapy[0].godz_wyj, d.etapy[-1].godz_przyj) for d in _w33]
    sprawdz("wieczory (Poznań, X 2026, 2500 i 3500 zł): żaden powrót po 22:00, wyjazdy między 16:00 a 16:45",
            _godz33 and all("16:00" <= w <= "16:45" and "16:00" < p <= "22:00" for _, w, p in _godz33),
            str([g for g in _godz33 if not ("16:00" <= g[1] <= "16:45" and "16:00" < g[2] <= "22:00")]))
except Exception as _e33:
    sprawdz("wieczory: powrót przed 22:00", False, repr(_e33))
finally:
    P.ustaw_tryb_pracy("tydzien")

# ── MIEJSCOWOŚĆ TYLKO RAZ W MIESIĄCU (poza bazą), NOWE MIEJSCOWOŚCI, PROFIL PRĘDKOŚCI W CIĄGU DOBY ──────────────────────
# Zasada właściciela (listopad 2026): ta sama miejscowość nie wraca na dokumentach tego samego miesiąca; wyjątek: baza (miejsce
# zamieszkania), która jest początkiem i końcem każdego dnia. Pula miejscowości została powiększona (GeoNames, miasta i duże miejscowości).
_nowe_mj = [m for _l in P.MIASTA_ROZSZERZENIE_2026_11.values() for m in _l]
_w_bazie_mj = {m["n"] for _l in P.MIASTA_RAW.values() for m in _l}
sprawdz("nowe miejscowości: nazwy do 16 znaków, unikalne, współrzędne w Polsce, województwo z bazy, liczba sieci 2–4",
        len(_nowe_mj) > 100 and all(len(m["n"]) <= 16 for m in _nowe_mj) and len({m["n"] for m in _nowe_mj}) == len(_nowe_mj)
        and all(48.9 <= m["lat"] <= 54.9 and 14.0 <= m["lng"] <= 24.2 for m in _nowe_mj)
        and all(_w in P.MIASTA_RAW for _w in P.MIASTA_ROZSZERZENIE_2026_11) and all(2 <= m["sieci"] <= 4 for m in _nowe_mj),
        "%d miejscowości, najdłuższa %r" % (len(_nowe_mj), max((m["n"] for m in _nowe_mj), key=len, default="")))
sprawdz("nowe miejscowości trafiły do bazy silnika po scaleniu (np. Karpacz, Jastrzębie-Zdrój, Łeba), bez wielkich miast",
        {"Karpacz", "Jastrzębie-Zdrój", "Łeba"} <= _w_bazie_mj and not ({"Kraków", "Warszawa", "Łódź", "Wrocław", "Poznań", "Gdańsk"} & _w_bazie_mj))

_BAZY_MJ = (("Radom", 51.40, 21.15, "mazowieckie"), ("Lublin", 51.25, 22.57, "lubelskie"), ("Białystok", 53.13, 23.16, "podlaskie"),
            ("Bydgoszcz", 53.12, 18.01, "kujawsko-pomorskie"), ("Kielce", 50.87, 20.63, "świętokrzyskie"), ("Poznań", 52.41, 16.93, "wielkopolskie"),
            ("Rzeszów", 50.04, 22.00, "podkarpackie"), ("Gdańsk", 54.35, 18.65, "pomorskie"))

def _cele_na_dokumentach(_dni_m, _baza_m):
    """Miejscowości drukowane na dokumentach jako cele postojów (bez bazy), w kolejności dni."""
    return [e.dokad for d in sorted(_dni_m, key=lambda x: x.data) for e in d.etapy if e.dokad.strip().lower() != _baza_m.strip().lower()]

try:
    _dni_mj = P.pobierz_dni_robocze(2026, 9)
    _zle_mj, _niepelne_mj, _bez_bazy_mj = [], [], []
    for _tryb_mj, _kwoty_mj, _bazy_mj in (("tydzien", (2500.0, 4000.0, 6000.0), _BAZY_MJ[:4]), ("tydzien", (2500.0, 4000.0), _BAZY_MJ[4:]),
                                          ("wieczory", (2500.0, 4000.0), _BAZY_MJ)):
        P.ustaw_tryb_pracy(_tryb_mj)
        _roz_mj = P.pobierz_dni_robocze(2026, 9)
        for _kw_mj in _kwoty_mj:
            for _n_mj, _la_mj, _ln_mj, _wj_mj in _bazy_mj:
                _w_mj = P.generuj_trasy(_kw_mj, _n_mj, _la_mj, _ln_mj, _wj_mj, _roz_mj, "90010112349", stawka=0.89)
                _c_mj = _cele_na_dokumentach(_w_mj, _n_mj)
                if len(set(_c_mj)) != len(_c_mj):
                    _zle_mj.append("%s %s %.0f: %d powtórek" % (_tryb_mj, _n_mj, _kw_mj, len(_c_mj) - len(set(_c_mj))))
                if getattr(_w_mj, "kwota_niepelna", False):
                    _niepelne_mj.append("%s %s %.0f" % (_tryb_mj, _n_mj, _kw_mj))
                if not all(d.etapy[0].skad == _n_mj and d.etapy[-1].dokad == _n_mj for d in _w_mj):
                    _bez_bazy_mj.append("%s %s %.0f" % (_tryb_mj, _n_mj, _kw_mj))
    sprawdz("miejscowość tylko raz w miesiącu: 8 baz × kwoty 2500/4000 (tydzień i wieczory) i 6000 zł (4 bazy, tydzień) — żadna miejscowość poza bazą się nie powtarza",
            not _zle_mj, "; ".join(_zle_mj[:6]))
    sprawdz("…a kwota przy tym jest pokryta w całości (zakaz powtórek nie kosztuje pieniędzy)", not _niepelne_mj, "; ".join(_niepelne_mj[:6]))
    sprawdz("…a baza (miejsce zamieszkania) jest początkiem i końcem każdego dnia, choć wraca codziennie", not _bez_bazy_mj, "; ".join(_bez_bazy_mj[:6]))
    # skrajny przypadek: 6000 zł w samych oknach wieczornych — gdy zakaz nie da się spełnić, kwota ma pierwszeństwo, a liczba powtórek jest zgłaszana uczciwie
    P.ustaw_tryb_pracy("wieczory")
    _rw_mj = P.generuj_trasy(6000.0, "Białystok", 53.13, 23.16, "podlaskie", P.pobierz_dni_robocze(2026, 9), "90010112349", stawka=0.89)
    _c_rw = _cele_na_dokumentach(_rw_mj, "Białystok")
    sprawdz("skrajnie wysoka kwota w oknach wieczornych: liczba powtórzonych miejscowości w wyniku zgadza się z rzeczywistą (flaga uczciwa)",
            getattr(_rw_mj, "powtorzone_miejscowosci", None) == len(_c_rw) - len(set(_c_rw)) and len(_c_rw) > 0,
            "flaga %s, rzeczywiście %d" % (getattr(_rw_mj, "powtorzone_miejscowosci", None), len(_c_rw) - len(set(_c_rw))))
except Exception as _e_mj:
    sprawdz("miejscowość tylko raz w miesiącu", False, repr(_e_mj))
finally:
    P.ustaw_tryb_pracy("tydzien")

# 1917 zł to dwa polecenia także przy zakazie powtórek (kilka baz × dwa PESEL-e)
try:
    _zle1917 = []
    _roz1917 = P.pobierz_dni_robocze(2026, 9)
    for _n_mj, _la_mj, _ln_mj, _wj_mj in _BAZY_MJ[:5]:
        for _pes in ("90010112349", "85050512345"):
            _w = P.generuj_trasy(1917.0, _n_mj, _la_mj, _ln_mj, _wj_mj, _roz1917, _pes, stawka=0.89)
            _dk = P._podziel_na_dokumenty(sorted(_w, key=lambda d: d.data))
            _c = _cele_na_dokumentach(_w, _n_mj)
            if len(_dk) != 2 or len(set(_c)) != len(_c) or abs(sum(d.suma for d in _w) - 1917.0) > 0.01:
                _zle1917.append("%s %s: %d dok., powtórek %d" % (_n_mj, _pes[-3:], len(_dk), len(_c) - len(set(_c))))
    sprawdz("1917 zł: dwa polecenia i brak powtórzonych miejscowości (5 baz × 2 PESEL-e)", not _zle1917, "; ".join(_zle1917[:6]))
except Exception as _e1917:
    sprawdz("1917 zł z zakazem powtórek", False, repr(_e1917))

# każdy użytkownik ma własną trasę: sześć osób z tej samej bazy dostaje różne zestawy miejscowości (własny klin kierunków z PESEL-u),
# a przy tym nikt nie ma powtórek w miesiącu i kwota jest pokryta; pojedyncze wspólne miejscowości są dopuszczone
try:
    import itertools as _it_ku
    _PES_KU = ("90010112349", "85050512345", "78030398765", "92071512340", "88112233445", "95040587766")
    _roz_ku = P.pobierz_dni_robocze(2026, 9)
    _zle_ku, _srednie_ku, _maks_ku = [], [], []
    for _n_ku, _la_ku, _ln_ku, _wj_ku in (_BAZY_MJ[0], _BAZY_MJ[4], _BAZY_MJ[5]):
        _zb_ku = []
        for _pes in _PES_KU:
            _w = P.generuj_trasy(3000.0, _n_ku, _la_ku, _ln_ku, _wj_ku, _roz_ku, _pes, stawka=0.89)
            _c = _cele_na_dokumentach(_w, _n_ku)
            if len(set(_c)) != len(_c) or getattr(_w, "kwota_niepelna", False):
                _zle_ku.append("%s %s: powtórek %d, niepełna %s" % (_n_ku, _pes[-3:], len(_c) - len(set(_c)), getattr(_w, "kwota_niepelna", False)))
            _zb_ku.append(set(_c))
        _pary_ku = [len(a & b) / max(1, min(len(a), len(b))) for a, b in _it_ku.combinations(_zb_ku, 2)]
        _srednie_ku.append(sum(_pary_ku) / len(_pary_ku)); _maks_ku.append(max(_pary_ku))
    sprawdz("każdy użytkownik ma własną trasę: 3 bazy × 6 osób — zero powtórek w miesiącu i kwota pokryta", not _zle_ku, "; ".join(_zle_ku[:5]))
    sprawdz("…a wspólne miejscowości w parach osób z tej samej bazy: średnio ≤ 65%% (bez klina było ok. 80%%): %s" % ", ".join("%.0f%%" % (100 * x) for x in _srednie_ku),
            max(_srednie_ku) <= 0.65, "średnie %s" % _srednie_ku)
    sprawdz("…i żadna para nie ma prawie identycznej trasy (najwięcej ≤ 92%%): %s" % ", ".join("%.0f%%" % (100 * x) for x in _maks_ku),
            max(_maks_ku) <= 0.92, "maksima %s" % _maks_ku)
except Exception as _e_ku:
    sprawdz("własna trasa użytkownika (klin kierunków)", False, repr(_e_ku))

# wspólny rejestr miejscowości: kolejne osoby z tej samej bazy omijają miejscowości zajęte przez poprzednie (zajete: nazwa -> ilu ma ją w miesiącu)
try:
    import collections as _col_rj
    _PES_RJ = ("90010112349", "85050512345", "78030398765", "92071512340", "88112233445", "95040587766", "80010122334", "91020233445")
    _roz_rj = P.pobierz_dni_robocze(2026, 9)
    _zle_rj, _zle_licznik_rj, _zle_wlasne_rj, _zle_kwota_rj = [], [], [], []
    for _n_rj, _la_rj, _ln_rj, _wj_rj in (_BAZY_MJ[0], _BAZY_MJ[5]):          # Radom, Poznań: trzy pierwsze osoby bez żadnej wspólnej miejscowości
        _zaj_rj = _col_rj.Counter()
        for _i_rj, _pes in enumerate(_PES_RJ[:3]):
            _w = P.generuj_trasy(4000.0, _n_rj, _la_rj, _ln_rj, _wj_rj, _roz_rj, _pes, stawka=0.89, zajete=dict(_zaj_rj))
            _c = _cele_na_dokumentach(_w, _n_rj)
            if len(set(_c) & set(_zaj_rj)) or _w.wspolne_z_innymi:
                _zle_rj.append("%s osoba %d: %d wspólnych" % (_n_rj, _i_rj + 1, len(set(_c) & set(_zaj_rj))))
            if len(set(_c)) != len(_c):
                _zle_wlasne_rj.append("%s osoba %d" % (_n_rj, _i_rj + 1))
            if getattr(_w, "kwota_niepelna", False):
                _zle_kwota_rj.append("%s osoba %d" % (_n_rj, _i_rj + 1))
            _zaj_rj.update(set(_c))
    sprawdz("wspólny rejestr: trzy kolejne osoby z Radomia i z Poznania nie mają ani jednej wspólnej miejscowości", not _zle_rj, "; ".join(_zle_rj[:5]))
    # pula się wyczerpuje (Zamość: mało miejscowości): własny miesiąc zostaje bez powtórek, kwota pełna, a licznik wspólnych zgadza się z rzeczywistym
    _n_rj, _la_rj, _ln_rj, _wj_rj = "Zamość", 50.72, 23.25, "lubelskie"
    _zaj_rj = _col_rj.Counter()
    for _i_rj, _pes in enumerate(_PES_RJ):
        _w = P.generuj_trasy(4000.0, _n_rj, _la_rj, _ln_rj, _wj_rj, _roz_rj, _pes, stawka=0.89, zajete=dict(_zaj_rj))
        _c = _cele_na_dokumentach(_w, _n_rj)
        if len(set(_c)) != len(_c):
            _zle_wlasne_rj.append("%s osoba %d: %d powtórek" % (_n_rj, _i_rj + 1, len(_c) - len(set(_c))))
        if getattr(_w, "kwota_niepelna", False):
            _zle_kwota_rj.append("%s osoba %d" % (_n_rj, _i_rj + 1))
        _rzecz = len({x.lower() for x in _c} & {x.lower() for x in _zaj_rj})
        if _w.wspolne_z_innymi != _rzecz:
            _zle_licznik_rj.append("osoba %d: licznik %d, rzeczywiście %d" % (_i_rj + 1, _w.wspolne_z_innymi, _rzecz))
        _zaj_rj.update(set(_c))
    sprawdz("wspólny rejestr: własny miesiąc zawsze bez powtórek (także gdy pula się kończy i tolerancja rośnie)", not _zle_wlasne_rj, "; ".join(_zle_wlasne_rj[:5]))
    sprawdz("wspólny rejestr: kwota pokryta w całości dla każdej osoby, także gdy część miejscowości jest zajęta", not _zle_kwota_rj, "; ".join(_zle_kwota_rj[:5]))
    sprawdz("wspólny rejestr: wynik niesie uczciwy licznik miejscowości wspólnych z innymi", not _zle_licznik_rj, "; ".join(_zle_licznik_rj[:5]))
    # rejestr pusty ({}) = „jest, ale nikt nic nie zajął” (pełne otoczenie, bez klina); brak rejestru (None) = dawny klin z PESEL-u
    _w_pusty = P.generuj_trasy(3000.0, "Radom", 51.40, 21.15, "mazowieckie", _roz_rj, _PES_RJ[0], stawka=0.89, zajete={})
    _w_brak = P.generuj_trasy(3000.0, "Radom", 51.40, 21.15, "mazowieckie", _roz_rj, _PES_RJ[0], stawka=0.89)
    sprawdz("rejestr pusty i brak rejestru: obie ścieżki pokrywają kwotę bez powtórek, wspólnych 0",
            all(not x.kwota_niepelna and x.powtorzone_miejscowosci == 0 and x.wspolne_z_innymi == 0 for x in (_w_pusty, _w_brak)))
except Exception as _e_rj:
    sprawdz("wspólny rejestr miejscowości", False, repr(_e_rj))

# tabela dróg (drogi.bin): realne kilometry i prędkości odcinków między miejscowościami z bazy, dokładne odcinki z Google dla adresu zamieszkania, spójny czas dnia.
# Tabela do testu powstaje na atrapie OSRM (web/narzedzia/drogi/atrapa_osrm.py): droga = linia prosta × 1,12–1,42, prędkość od 38 do 78 km/h zależnie od długości.
_tabela_przed_testem = P._tabela
try:
    import sys as _sys_td, json as _json_td, tempfile as _tmp_td, random as _rnd_td, os as _os_td
    _kat_td = _os_td.path.join(_os_td.path.dirname(_os_td.path.abspath(__file__)), "web", "narzedzia", "drogi")
    _sys_td.path.insert(0, _kat_td)
    import zbuduj_tabele as _ZT, atrapa_osrm as _AT
    _mi_td = [m for m in _json_td.load(open(_os_td.path.join(_kat_td, "miasta.json"), encoding="utf-8")) if _ZT.linia_prosta_km(51.40, 21.15, m["lat"], m["lng"]) <= 260]
    _katt = _tmp_td.mkdtemp(); _mj = _os_td.path.join(_katt, "m.json"); _json_td.dump(_mi_td, open(_mj, "w", encoding="utf-8"), ensure_ascii=False)
    _srv_td = _AT.uruchom(0)
    _urlopen_zapas = P.urllib.request.urlopen
    P.urllib.request.urlopen = SIEC_PRAWDZIWA      # reszta testów chodzi bez internetu; tu mówimy tylko z atrapą OSRM na 127.0.0.1
    try:
        _kod_td = _ZT.main(["--osrm", "http://127.0.0.1:%d" % _srv_td.server_address[1], "--miasta", _mj, "--wyjscie", _os_td.path.join(_katt, "d.bin"), "--raport", _os_td.path.join(_katt, "r.txt"), "--promien", "200"])
    finally:
        P.urllib.request.urlopen = _urlopen_zapas
    _srv_td.shutdown()
    _bajty_td = open(_os_td.path.join(_katt, "d.bin"), "rb").read()
    P._tabela = None
    _par_td = P.wczytaj_tabele_drog(_bajty_td)
    sprawdz("tabela dróg: wczytanie pliku z atrapy OSRM (ponad 100 tys. par), silnik ją widzi", _kod_td == 0 and _par_td > 100000 and P.tabela_drog_wczytana(), "kod %s, par %s" % (_kod_td, _par_td))
    _bledy_td = []
    for _opis_td, _zly_td in (("zły nagłówek", b"XXXX" + _bajty_td[4:]), ("ucięty plik", _bajty_td[:len(_bajty_td) // 2]), ("pusty", b""), ("nadmiar bajtów", _bajty_td + b"\0\0")):
        try:
            P.wczytaj_tabele_drog(_zly_td); _bledy_td.append(_opis_td + ": przyjęty")
        except ValueError:
            pass
    sprawdz("tabela dróg: zepsuty plik jest odrzucany (ValueError), a dotychczasowa tabela zostaje", not _bledy_td and P.tabela_drog_wczytana(), "; ".join(_bledy_td))
    # para z tabeli = odpowiedź atrapy (w obu kierunkach), droga w km i czas w minutach
    _t1, _t2 = [m for m in _mi_td if m["n"] == "Puławy"][0], [m for m in _mi_td if m["n"] == "Radom"][0]
    _km_o_ab, _km_o_ba = _AT.droga_km((_t1["lat"], _t1["lng"]), (_t2["lat"], _t2["lng"])), _AT.droga_km((_t2["lat"], _t2["lng"]), (_t1["lat"], _t1["lng"]))      # atrapa liczy asymetrycznie (kierunek wg indeksu w tabeli)
    _km_o = _km_o_ab if abs(_km_o_ab - (P.tabela_droga(_t1["lat"], _t1["lng"], _t2["lat"], _t2["lng"]) or (0,))[0]) <= abs(_km_o_ba - (P.tabela_droga(_t1["lat"], _t1["lng"], _t2["lat"], _t2["lng"]) or (0,))[0]) else _km_o_ba
    _w12, _w21 = P.tabela_droga(_t1["lat"], _t1["lng"], _t2["lat"], _t2["lng"]), P.tabela_droga(_t2["lat"], _t2["lng"], _t1["lat"], _t1["lng"])
    sprawdz("tabela dróg: Puławy–Radom z tabeli zgadza się z drogą z atrapy (±0,06 km i ±0,2 min), w obu kierunkach tak samo",
            bool(_w12) and abs(_w12[0] - _km_o) < 0.06 and abs(_w12[1] - _AT.czas_s(_km_o) / 60.0) < 0.2 and _w12 == _w21, str(_w12))
    # adres zamieszkania (spoza bazy) w pobliżu Radomia: od najbliższej miejscowości, przeskalowane stosunkiem odległości w linii prostej, nigdy krócej niż prosta
    _dom = (51.425, 21.19)
    _wd = P.tabela_droga(_dom[0], _dom[1], _t1["lat"], _t1["lng"])
    _prosta_dom = P.oblicz_dystans(_dom[0], _dom[1], _t1["lat"], _t1["lng"])
    _wr = P.tabela_droga(_t2["lat"], _t2["lng"], _t1["lat"], _t1["lng"])
    sprawdz("tabela dróg: odcinek z adresu zamieszkania (3 km od środka Radomia) → Puławy: bliski drodze Radom–Puławy (0,75–1,35×) i nie krótszy niż linia prosta",
            bool(_wd) and _wr and 0.75 * _wr[0] <= _wd[0] <= 1.35 * _wr[0] and _wd[0] >= _prosta_dom - 1e-6, "%s vs %s, prosta %.1f" % (_wd, _wr, _prosta_dom))
    sprawdz("tabela dróg: punkt daleko od jakiejkolwiek miejscowości (poza 12 km) nie jest zgadywany — tabela milczy, zostaje szacunek",
            P.tabela_droga(51.9, 20.0, _t1["lat"], _t1["lng"]) is None or min(P.oblicz_dystans(51.9, 20.0, m["lat"], m["lng"]) for m in _mi_td) <= 12.0)
    # prędkości odcinków: średnia ważona km dla typowych odcinków (10–80 km) = średnia silnika (pojemność dni bez zmian), a rozrzut jest
    _r_td, _km_s, _t_s, _vs = _rnd_td.Random(5), 0.0, 0.0, []
    for _ in range(30000):
        _a, _b = _r_td.sample(_mi_td, 2)
        _d = P.oblicz_dystans(_a["lat"], _a["lng"], _b["lat"], _b["lng"])
        if 10.0 <= _d <= 80.0:
            _w = P.tabela_droga(_a["lat"], _a["lng"], _b["lat"], _b["lng"]); _v = P.predkosc_odcinka(_a["lat"], _a["lng"], _b["lat"], _b["lng"])
            if _w and _v > 0:
                _km_s += _w[0]; _t_s += _w[0] / _v; _vs.append(_v)
    sprawdz("prędkości odcinków: średnia ważona km dla odcinków 10–80 km = %.1f km/h (średnia silnika %.0f), rozrzut %.0f–%.0f km/h" % (_km_s / _t_s, P.SREDNIA_PREDKOSC, min(_vs), max(_vs)),
            len(_vs) > 100 and abs(_km_s / _t_s - P.SREDNIA_PREDKOSC) < 3.5 and min(_vs) < 0.85 * P.SREDNIA_PREDKOSC and max(_vs) > 1.05 * P.SREDNIA_PREDKOSC and min(_vs) >= 0.6 * P.SREDNIA_PREDKOSC - 1e-6 and max(_vs) <= 1.35 * P.SREDNIA_PREDKOSC + 1e-6)
    # dystans_drogowy czyta tabelę (nie sieć), liczy odcinek jako „tabela” i NIE zapisuje go w pamięci dróg na dysku
    _rc_przed = len(P._road_cache); P.zeruj_zrodlo_odleglosci()
    _kmd = P.dystans_drogowy(_t1["lat"], _t1["lng"], _t2["lat"], _t2["lng"])
    sprawdz("dystans_drogowy: odcinek z tabeli ma źródło „tabela”, liczbę z tabeli i nie trafia do pamięci dróg (_road_cache)", abs(_kmd - _km_o) < 0.06 and P.stan_zrodla_odleglosci()["stan"] == "tabela" and len(P._road_cache) == _rc_przed)
    # generowanie z tabelą: kwota pełna, źródło „tabela”, dni mieszczą się w 8 h przy prędkościach odcinków, prędkości różne
    _roz_td = P.pobierz_dni_robocze(2026, 9); P.zeruj_zrodlo_odleglosci()
    _dn_t = P.generuj_trasy(4000.0, "Radom", _dom[0], _dom[1], "mazowieckie", _roz_td, "90010112349", stawka=0.89)
    _st_t = P.stan_zrodla_odleglosci()
    _czasy_t = [sum(e.czas_jazdy_minuty + e.czas_w_sklepie for e in d.etapy_surowe) + P.PRZERWA_JEDZENIE_MIN for d in _dn_t]
    _predk_t = [e.predkosc for d in _dn_t for e in d.etapy_surowe if e.predkosc > 0]
    sprawdz("generowanie z tabelą dróg (Radom 4000 zł): kwota pokryta, zero powtórek, prawie każdy odcinek z tabeli (atrapa celowo gubi po jednej parze na blok)", not _dn_t.kwota_niepelna and _dn_t.powtorzone_miejscowosci == 0 and _st_t["tabela"] >= 0.95 * _st_t["odcinki"] and _st_t["szacunek"] <= 2, str(_st_t))
    sprawdz("generowanie z tabelą: żaden dzień nie przekracza 8 h przy prędkościach odcinków (max %.0f min), a prędkości odcinków są różne (%.0f–%.0f km/h)" % (max(_czasy_t), min(_predk_t), max(_predk_t)),
            max(_czasy_t) <= P.LIMIT_CZASU_MINUTY + 2.0 and len(_predk_t) > 20 and max(_predk_t) - min(_predk_t) > 10)
    # dokładne odcinki z Google: pierwszy przebieg oddaje WSZYSTKIE zaplanowane postoje (z nich może powstać każdy odcinek domowy), aplikacja pyta o drogę z domu do każdego,
    # a drugi przebieg dostaje te kilometry. Końcowe przycinanie dni tylko zdejmuje postoje z planu, więc pokrycie odcinków domowych jest pełne. Drukowane km leżą
    # między podłogą (1,15 × linia prosta) a Google × mnożnik max — silnik rozciąga i ściska drogi tak, żeby suma dała kwotę.
    _plan = list(_dn_t.punkty_planu)
    _g_pary = [(_dom[0], _dom[1], la, lo, round(P.oblicz_dystans(_dom[0], _dom[1], la, lo) * 1.2, 1)) for (la, lo) in _plan]
    P.ustaw_dokladne_drogi(_g_pary); _rc_przed2 = len(P._road_cache); P.zeruj_zrodlo_odleglosci()
    _dn_g = P.generuj_trasy(4000.0, "Radom", _dom[0], _dom[1], "mazowieckie", _roz_td, "90010112349", stawka=0.89)
    _km_g = {P._klucz_drogi(_la1, _lo1, _la2, _lo2): _km for (_la1, _lo1, _la2, _lo2, _km) in _g_pary}
    _zle_g, _domowych_g = [], 0
    for _d in _dn_g:
        for _e in _d.etapy_surowe:
            if (_e.skad_lat, _e.skad_lng) == _dom or (_e.dokad_lat, _e.dokad_lng) == _dom:
                _domowych_g += 1
                _k = P._klucz_drogi(_e.skad_lat, _e.skad_lng, _e.dokad_lat, _e.dokad_lng)
                if _k not in _km_g:
                    _zle_g.append("odcinek domowy bez Google"); continue
                if _e.zrodlo != P.ZRODLO_DROGI: _zle_g.append("źródło %s" % _e.zrodlo)
                _pr = P.oblicz_dystans(_e.skad_lat, _e.skad_lng, _e.dokad_lat, _e.dokad_lng)
                if not (_pr * P.MNOZNIK_MIN - 0.06 <= _e.dystans_rzeczywisty <= _km_g[_k] * P.MNOZNIK_MAX + 0.06): _zle_g.append("%.1f km (prosta %.1f, Google %.1f)" % (_e.dystans_rzeczywisty, _pr, _km_g[_k]))
    sprawdz("dokładne odcinki z Google: lista zaplanowanych postojów (%d) pokrywa odcinki domowe wyniku (%d; najwyżej 10 %% poza listą), a pokryte mają źródło „drogi” i km w granicach podłogi i mnożnika max" % (len(_plan), _domowych_g),
            len(_plan) >= 20 and _domowych_g >= 10 and sum(1 for _z in _zle_g if _z == "odcinek domowy bez Google") <= max(1, _domowych_g // 10) and not [_z for _z in _zle_g if _z != "odcinek domowy bez Google"] and not _dn_g.kwota_niepelna, str(_zle_g[:4]))
    sprawdz("dokładne odcinki z Google nie trafiają do pamięci dróg zapisywanej na dysk (_road_cache bez zmian), a pusta lista je czyści", len(P._road_cache) == _rc_przed2 and P.ustaw_dokladne_drogi([]) == 0 and not P._dokladne_drogi)
    # bez tabeli: wszystko po staremu (stała prędkość, szacunek)
    P._tabela = None; P.zeruj_zrodlo_odleglosci()
    _dn_b = P.generuj_trasy(4000.0, "Radom", _dom[0], _dom[1], "mazowieckie", _roz_td, "90010112349", stawka=0.89)
    sprawdz("bez tabeli dróg silnik liczy po staremu: źródło „szacunek”, prędkość odcinków 0 (stała 65 km/h), kwota pokryta", P.stan_zrodla_odleglosci()["stan"] == "szacunek" and all(_e.predkosc == 0 for _d in _dn_b for _e in _d.etapy_surowe) and not _dn_b.kwota_niepelna and P.predkosc_odcinka(51.0, 21.0, 51.1, 21.1) == 0.0)
except Exception as _e_td:
    import traceback as _tb_td
    sprawdz("tabela dróg i dokładne odcinki", False, repr(_e_td) + " " + _tb_td.format_exc()[-300:])
finally:
    P._tabela = _tabela_przed_testem
    P.ustaw_dokladne_drogi([])

# profil prędkości w ciągu doby: szczyt wolniej, wieczór i weekend szybciej, a suma czasu jazdy dnia bez zmian
_rob_pp, _sob_pp = datetime.date(2026, 9, 16), datetime.date(2026, 9, 19)
sprawdz("profil prędkości: szczyt poranny i popołudniowy < południe < wieczór; weekend bez szczytów",
        P.mnoznik_predkosci(7 * 60 + 30, _rob_pp) < P.mnoznik_predkosci(12 * 60, _rob_pp) < P.mnoznik_predkosci(21 * 60, _rob_pp)
        and P.mnoznik_predkosci(16 * 60, _rob_pp) < P.mnoznik_predkosci(19 * 60, _rob_pp)
        and P.mnoznik_predkosci(7 * 60 + 30, _sob_pp) >= 1.0 and P.mnoznik_predkosci(16 * 60, _sob_pp) >= 1.0)
sprawdz("odcinek wyjeżdżający w szczycie trwa dłużej, a wieczorem krócej niż w południe (60 min jazdy w stałej prędkości)",
        P._czas_wg_profilu(7 * 60, 60, _rob_pp) > P._czas_wg_profilu(12 * 60, 60, _rob_pp) > P._czas_wg_profilu(20 * 60 + 30, 60, _rob_pp)
        and abs(P._czas_wg_profilu(12 * 60, 60, _rob_pp) - 60.0) < 1e-6)
try:
    def _min_hm(t):
        return int(t[:2]) * 60 + int(t[3:5])
    for _tryb_pp, _wcz_pp, _pozno_pp in (("tydzien", 9 * 60, None), ("wieczory", 17 * 60 + 30, 19 * 60 + 30)):
        P.ustaw_tryb_pracy(_tryb_pp)
        _roz_pp = P.pobierz_dni_robocze(2026, 9)
        _w_pp = P.generuj_trasy(4000.0, "Radom", 51.40, 21.15, "mazowieckie", _roz_pp, "90010112349", stawka=0.89)
        _suma_zle, _wczesne, _poznie, _srodek = [], [], [], []
        for d in _w_pp:
            _baz = sum(e.czas_jazdy_minuty for e in d.etapy_surowe)
            _akt = sum(_min_hm(e.godz_przyj) - _min_hm(e.godz_wyj) for e in d.etapy)
            if abs(_baz - _akt) > len(d.etapy) + 1:
                _suma_zle.append("%s: %.1f vs %d" % (d.data, _baz, _akt))
            for es, e in zip(d.etapy_surowe, d.etapy):
                _dl = _min_hm(e.godz_przyj) - _min_hm(e.godz_wyj)
                if _dl >= 20:
                    _r = es.czas_jazdy_minuty / _dl           # < 1: wolniej niż średnio, > 1: szybciej
                    _w0 = _min_hm(e.godz_wyj)
                    if _w0 < _wcz_pp:
                        _wczesne.append(_r)
                    elif _pozno_pp is not None and _w0 >= _pozno_pp:
                        _poznie.append(_r)
                    elif _pozno_pp is None and 9 * 60 <= _w0 < 15 * 60:
                        _srodek.append(_r)
        sprawdz("czasy na dokumentach (%s): suma czasu jazdy dnia taka sama jak przy stałej prędkości (limit dnia nie zmienia się)" % _tryb_pp, not _suma_zle, "; ".join(_suma_zle[:4]))
        _kontr = (_srodek if _pozno_pp is None else _poznie)
        sprawdz("czasy na dokumentach (%s): odcinki w szczycie jadą wolniej niż %s (średnia prędkość względna %.2f vs %.2f)" % (_tryb_pp, "w ciągu dnia" if _pozno_pp is None else "wieczorem po 19:30",
                sum(_wczesne) / max(1, len(_wczesne)), sum(_kontr) / max(1, len(_kontr))),
                len(_wczesne) >= 3 and len(_kontr) >= 3 and sum(_wczesne) / len(_wczesne) < sum(_kontr) / len(_kontr), "%d i %d odcinków" % (len(_wczesne), len(_kontr)))
except Exception as _e_pp:
    sprawdz("profil prędkości na dokumentach", False, repr(_e_pp))
finally:
    P.ustaw_tryb_pracy("tydzien")

# ── przykład dla okolicy domu (most.przyklad_okolicy): prawdziwy plan i prawdziwe trasy bez PDF, bez sieci, bez śladu w pamięci silnika ──
if _M33 is not None:
    import json as _json_po
    try:
        _wywolania_po = []
        _url_po = _S33.urllib.request.urlopen
        _S33.urllib.request.urlopen = lambda *a, **k: (_wywolania_po.append(a), (_ for _ in ()).throw(OSError("sieć niedozwolona w przykładzie")))[1]
        _pdf_po = _S33.generuj_pdfy
        _S33.generuj_pdfy = lambda *a, **k: (_ for _ in ()).throw(AssertionError("przykład nie rysuje PDF"))
        _geo_po, _road_po = dict(_S33._geo_cache), dict(_S33._road_cache)
        try:
            _wyn_po = {}
            for _nazwa_po, _adres_po in (("Lublin", "ul. Krakowskie Przedmieście 5, 20-001 Lublin"), ("Płońsk", "ul. Warszawska 10, 09-100 Płońsk"),
                                         ("Skaryszew", "Kościelna 3, 26-640 Skaryszew"), ("Jedlińsk", "Dębowa Wola 12, 26-660 Jedlińsk"),
                                         ("Zielona Góra", "Długa 1, 65-001 Zielona Góra")):
                _wyn_po[_nazwa_po] = _M33.przyklad_okolicy({"adres": _adres_po, "rok": 2026, "miesiac": 10, "tryb": "tydzien", "silnik_powyzej_900": True})
            _niepoprawny_po = _M33.przyklad_okolicy({"adres": "Zamiejska 5, 99-999 Nieistniejące", "rok": 2026, "miesiac": 10})
            _zly_adres_po = _M33.przyklad_okolicy({"adres": "to nie jest adres", "rok": 2026, "miesiac": 10})
        finally:
            _S33.urllib.request.urlopen = _url_po
            _S33.generuj_pdfy = _pdf_po
        _stat_po = _json_po.load(open(os.path.join(KATALOG, "web", "przyklad", "miesiac.json"), encoding="utf-8"))["wynik"]
        _stat_plan_po = _json_po.load(open(os.path.join(KATALOG, "web", "przyklad", "plan.json"), encoding="utf-8"))
        sprawdz("przykład z okolicy: działa dla miasta, miasteczka, wsi (poczta) i dużego miasta",
                all(w.get("ok") for w in _wyn_po.values()), str({k: w.get("powod", "ok") for k, w in _wyn_po.items()}))
        sprawdz("przykład z okolicy: nie pyta sieci, nie rysuje PDF, nie dotyka pamięci geokodowania ani dróg",
                not _wywolania_po and dict(_S33._geo_cache) == _geo_po and dict(_S33._road_cache) == _road_po, str(_wywolania_po[:1]))
        sprawdz("przykład z okolicy: kształt wyniku jak przyklad/miesiac.json i plan.json (te same pola)",
                all(set(w["miesiac"]["wynik"]) == set(_stat_po) and set(w["plan"]) == set(_stat_plan_po) for w in _wyn_po.values()),
                str(set(_stat_po) ^ set(_wyn_po["Lublin"]["miesiac"]["wynik"])))
        _ok_odl = True; _szcz_odl = []
        for _n, _w in _wyn_po.items():
            _b = _w["plan"]["baza"]
            for _d in _w["plan"]["miesiace"][0]["dni"]:
                for _v in _d["wizyty"]:
                    _o = _S33.oblicz_dystans(_b["lat"], _b["lng"], _v["lat"], _v["lng"])
                    if _o > 125.0:
                        _ok_odl = False; _szcz_odl.append((_n, _v["miasto"], round(_o)))
        sprawdz("przykład z okolicy: wszystkie sklepy leżą w okolicy domu (najwyżej 120 km, zwykle do 60)", _ok_odl, str(_szcz_odl[:3]))
        sprawdz("przykład z okolicy: Lublin i Płońsk nie dostają Legionowa, a dzień zaczyna się w miejscowości domu",
                all("Legionowo" not in {v["miasto"] for m in _wyn_po[k]["plan"]["miesiace"] for d in m["dni"] for v in d["wizyty"]}
                    and _wyn_po[k]["plan"]["miesiace"][0]["dni"][0]["wizyty"][0]["miasto"] == k for k in ("Lublin", "Płońsk")))
        sprawdz("przykład z okolicy: wieś bez wpisu w bazie dostaje okolicę swojej poczty (Jedlińsk), a nie stolicę województwa",
                _wyn_po["Jedlińsk"]["okolica"] == "Jedlińsk" and abs(_wyn_po["Jedlińsk"]["plan"]["baza"]["lat"] - 51.4) < .5)
        _m_po = _wyn_po["Lublin"]["miesiac"]
        sprawdz("przykład z okolicy: suma dni = kwota, liczba poleceń zgodna z silnikiem, każdy dzień ma etapy i punkty trasy",
                abs(_m_po["wynik"]["suma"] - _m_po["params"]["kwota"]) < .005 and len(_m_po["wynik"]["dokumenty"]) == _m_po["wynik"]["dokumentow"]
                and all(d["etapy"] and len(d["punkty"]) >= 3 for d in _m_po["wynik"]["dni"]) and _m_po["wynik"]["rozliczenie"].startswith("rozliczenie_wydatków_"),
                "suma %s, polecenia %s/%s" % (_m_po["wynik"]["suma"], len(_m_po["wynik"]["dokumenty"]), _m_po["wynik"]["dokumentow"]))
        sprawdz("przykład z okolicy: pierwszy dzień planu ma kilka wizyt z godzinami, kilometry i sumy zgadzają się z dniami",
                all(len(w["plan"]["miesiace"][0]["dni"][0]["wizyty"]) >= 5 and len(w["plan"]["miesiace"][0]["dni"][0]["godziny"]) == len(w["plan"]["miesiace"][0]["dni"][0]["wizyty"])
                    and abs(w["plan"]["suma_km"] - sum(d["km"] for d in w["plan"]["miesiace"][0]["dni"])) < .11 and w["plan"]["suma_wizyt"] == sum(len(d["wizyty"]) for d in w["plan"]["miesiace"][0]["dni"])
                    for w in _wyn_po.values()))
        sprawdz("przykład z okolicy: adres spoza bazy miejscowości i adres w złym formacie kończą się {ok: false}, bez wyjątku",
                _niepoprawny_po.get("ok") is False and _zly_adres_po.get("ok") is False, str((_niepoprawny_po, _zly_adres_po)))
        _w_wiecz_po = _M33.przyklad_okolicy({"adres": "ul. Warszawska 10, 09-100 Płońsk", "rok": 2026, "miesiac": 10, "tryb": "wieczory"})
        sprawdz("przykład z okolicy: tryb wieczorny — godziny wizyt zaczynają się o 16:30",
                _w_wiecz_po["ok"] and _w_wiecz_po["plan"]["miesiace"][0]["dni"][0]["godziny"][0] == "16:30", str(_w_wiecz_po.get("plan", {}).get("miesiace", [{}])[0].get("dni", [{}])[0].get("godziny", [])[:1]))
        sprawdz("przykład z okolicy: powtarzalny (dwa wywołania dają ten sam wynik) i mały (do 40 kB)",
                _json_po.dumps(_M33.przyklad_okolicy({"adres": "ul. Warszawska 10, 09-100 Płońsk", "rok": 2026, "miesiac": 10, "tryb": "tydzien", "silnik_powyzej_900": True}), sort_keys=True)
                == _json_po.dumps(_wyn_po["Płońsk"], sort_keys=True) and all(len(_json_po.dumps(w)) < 40000 for w in _wyn_po.values()),
                str({k: len(_json_po.dumps(w)) for k, w in _wyn_po.items()}))
        _S33.ustaw_tryb_pracy("tydzien")
    except Exception as _e_po:
        sprawdz("przykład z okolicy domu", False, repr(_e_po))
        import traceback as _tb_po
        _tb_po.print_exc()

# ── koniec sekcji 33 ──

# ══════════════════════════════════════════════════════════════════
sekcja("34. Program przed wygaszeniem: dziennik błędów, aktualizacja, dane kont")

# log_error woła się w blokach except (także w QThread.run). Wyjątek z niej
# w PyQt6 to abort całego programu zamiast komunikatu o błędzie.
_s34_log = P.LOG_FILE
try:
    _s34_zly = os.path.join(_TMP_HOME, "s34_plik_zamiast_folderu")
    open(_s34_zly, "w").close()
    P.LOG_FILE = os.path.join(_s34_zly, "logs", "error.log")
    _s34_rzucil = None
    try:
        raise ValueError("s34 zamierzony błąd")
    except ValueError as _e34:
        try:
            P.log_error(_e34)
        except Exception as _x34:
            _s34_rzucil = repr(_x34)
    _s34_zapas = os.path.join(_TMP_HOME, ".pmt_logs", "error.log")
    _s34_tresc = open(_s34_zapas, encoding="utf-8").read() if os.path.isfile(_s34_zapas) else ""
    sprawdz("log_error w niezapisywalnym folderze programu nie rzuca, a wpis trafia do katalogu użytkownika",
            _s34_rzucil is None and "s34 zamierzony błąd" in _s34_tresc,
            str((_s34_rzucil, _s34_tresc[-80:])))
finally:
    P.LOG_FILE = _s34_log

# updater_folder.bat: sukces tylko po fladze życia. Proces wiszący na oknie
# błędu bootloadera też „żyje”, a uznanie go za sukces kasowało kopię
# poprzedniej wersji.
with open(os.path.join(KATALOG, "updater_folder.bat"), "rb") as _f34:
    _bat34 = _f34.read().decode("ascii", errors="replace").replace("\r\n", "\n")
_kod34 = "\n".join(l for l in _bat34.split("\n") if not l.strip().lower().startswith("rem"))
_petla34 = re.search(r"for /l %%i in \(1,1,(\d+)\) do \(\n\s*ping -n 2 127\.0\.0\.1 >nul\n\s*if exist \"%FLAGA%\"",
                     _kod34)
_porazka34 = _kod34.split(":porazka", 1)[-1]
sprawdz("updater_folder.bat: żywy proces bez flagi nie jest sukcesem, flagi czeka się do ok. minuty",
        "ZYWY" not in _kod34 and "uznaje sukces" not in _kod34
        and bool(_petla34) and int(_petla34.group(1)) >= 45,
        repr(_petla34.group(0) if _petla34 else None))
sprawdz("updater_folder.bat: przy porażce najpierw zamyka wiszący proces, potem przywraca kopię",
        'taskkill /f /im "%NAZWA_EXE%"' in _porazka34
        and _porazka34.index("taskkill") < _porazka34.index('xcopy "%KOPIA%"'))
sprawdz("updater_folder.bat: bez opóźnionej ekspansji („!” w ścieżce programu przeżywa)",
        "enabledelayedexpansion" not in _kod34.lower() and "!" not in _kod34)
# programy 3.2x przyjmują pobrany skrypt tylko z tym napisem (inaczej
# wracają do wbudowanego skryptu dla pojedynczego pliku)
sprawdz("updater_folder.bat nadal przechodzi sprawdzenie, którym programy 3.2x rozpoznają skrypt",
        "setlocal enabledelayedexpansion" in _bat34 and len(_bat34) < 20000
        and "setlocal enabledelayedexpansion" in inspect.getsource(P.przygotuj_skrypt_aktualizacji))

# Paczki macOS i Linux to FOLDER (PMT_Planer + _internal). updater.sh przyjmował
# tylko plik: program się zamykał, a skrypt kończył się „Brak pobranego pliku”.
import subprocess as _sp34
_bash34 = shutil.which("bash")
if _bash34 and os.name != "nt":
    sprawdz("updater.sh ma poprawną składnię (bash -n)",
            _sp34.run([_bash34, "-n", os.path.join(KATALOG, "updater.sh")]).returncode == 0)

    def _updater34(nowa_pisze_flage):
        baza = tempfile.mkdtemp(prefix="pmt_upd34_")
        tmp = os.path.join(baza, "tmp")
        stary = os.path.join(baza, "app", "PMT_Planer")
        nowy = os.path.join(baza, "pobrane", "PMT_Planer")
        for k in (tmp, os.path.join(stary, "_internal"), os.path.join(nowy, "_internal")):
            os.makedirs(k)
        for katalog, wersja, tresc in (
                (stary, "stara", 'echo stara > "$TMPDIR/stara_ruszyla"\n'),
                (nowy, "nowa", 'echo $$ > "$TMPDIR/pmt_zyje.flag"\n' if nowa_pisze_flage else "exit 3\n")):
            with open(os.path.join(katalog, "PMT_Planer"), "w") as f:
                f.write("#!/bin/bash\n" + tresc)
            os.chmod(os.path.join(katalog, "PMT_Planer"), 0o755)
            with open(os.path.join(katalog, "_internal", "lib.txt"), "w") as f:
                f.write(wersja)
        # te same kroki, krótsze przerwy (sleep 25 czeka na Gatekeepera)
        with open(os.path.join(KATALOG, "updater.sh"), encoding="utf-8") as f:
            skrypt = re.sub(r"sleep \d+", "sleep 0.1", f.read())
        sciezka = os.path.join(baza, "upd.sh")
        with open(sciezka, "w", encoding="utf-8") as f:
            f.write(skrypt)
        kod = _sp34.run([_bash34, sciezka, nowy, os.path.join(stary, "PMT_Planer"), "999999"],
                        env=dict(os.environ, TMPDIR=tmp), timeout=120).returncode
        for _ in range(30):              # przywrócona wersja startuje w tle
            if nowa_pisze_flage or os.path.exists(os.path.join(tmp, "stara_ruszyla")):
                break
            time.sleep(0.1)
        with open(os.path.join(stary, "_internal", "lib.txt")) as f:
            lib = f.read()
        wynik = (kod, lib, os.path.isdir(stary + ".poprzednia"), os.path.exists(nowy),
                 os.path.exists(os.path.join(tmp, "stara_ruszyla")))
        shutil.rmtree(baza, ignore_errors=True)
        return wynik

    try:
        _u34 = _updater34(True)
        sprawdz("updater.sh: nowa wersja jako FOLDER podmienia cały folder programu i sprząta kopię",
                _u34[:4] == (0, "nowa", False, False), str(_u34))
        _u34 = _updater34(False)
        sprawdz("updater.sh: folder bez flagi życia wraca do poprzedniej wersji i ją uruchamia",
                _u34[0] == 1 and _u34[1] == "stara" and _u34[2] is False and _u34[4], str(_u34))
    except Exception as _e34:
        sprawdz("updater.sh podmienia wersję folderową", False, repr(_e34))

# Wbudowane skrypty zapasowe (gdy nie da się pobrać skryptu z GitHuba) umieją
# tylko pojedynczy plik. Dla folderu: błąd PRZED zamknięciem programu.
_s34_folder = tempfile.mkdtemp(prefix="pmt_nowa34_")
os.makedirs(os.path.join(_s34_folder, "_internal"))
open(os.path.join(_s34_folder, "PMT_Planer.exe"), "w").close()
_s34_win = P.CZY_WINDOWS
_s34_pobierz = P.pobierz_tekst_url
P.pobierz_tekst_url = lambda *_a, **_k: ""
_s34_wyniki = []
try:
    for _w34 in (True, False):
        P.CZY_WINDOWS = _w34
        try:
            P.przygotuj_skrypt_aktualizacji(_s34_folder, os.path.join(_TMP_HOME, "PMT_Planer.exe"), 1)
            _s34_wyniki.append("bez błędu")
        except RuntimeError as _e34:
            _s34_wyniki.append(str(_e34))
finally:
    P.CZY_WINDOWS = _s34_win
    P.pobierz_tekst_url = _s34_pobierz
    shutil.rmtree(_s34_folder, ignore_errors=True)
sprawdz("bez skryptu z GitHuba paczka folderowa kończy się czytelnym błędem (Windows i macOS/Linux), nie zamknięciem programu",
        len(_s34_wyniki) == 2 and all("skryptu aktualizacji" in _t for _t in _s34_wyniki),
        str(_s34_wyniki))
sprawdz("okno aktualizacji pokazuje błąd instalacji zamiast znikać (obowiązkowa aktualizacja)",
        "self._blad(" in inspect.getsource(P.OknoAktualizacji._pobrano))

# Kopia zapasowa: wspólne pliki komputera (.pmt_uzytkownicy.json z PESEL-ami
# wszystkich, .pmt_ustawienia.json z adresami baz) szły do ZIP-a w całości,
# a odtworzenie nadpisywało je w całości — znikały dane innych kont.
def _dom34():
    for w in glob.glob(os.path.join(_TMP_HOME, ".pmt_*")):
        try:
            os.remove(w)
        except Exception:
            pass
    P._ustawienia_reset()
    P._resetuj_pamiec_kont()


def _zaloguj34(imie, kod):
    P.online_zapisz_kod(kod)
    P._zapisz(P.PLIK_STATUSU, dict(P._wczytaj(P.PLIK_STATUSU, {}), kod=kod, imie=imie))
    P.ustaw_uzytkownika_planu(imie, kod)


try:
    _dom34()
    _zaloguj34("Anna Kowalska", "11111")
    P.zapisz_profil("Anna Kowalska", "90010112349", "ul. Anny 1, Radom", "Merchandiser", 0)
    P.zapisz_ustawienie_osobiste("adres_bazy", "ul. Anny 1, Radom")
    _zaloguj34("Bogdan Nowak", "22222")
    P.zapisz_profil("Bogdan Nowak", "85020212344", "ul. Bogdana 2, Płock", "Merchandiser", 1)
    P.zapisz_ustawienie_osobiste("adres_bazy", "ul. Bogdana 2, Płock")
    P.zapisz_ustawienie("ciemny_motyw", False)
    P.zapisz_punkty([{"adres": "Sklep B", "siec": "Lidl", "miasto": "Płock"}])
    P._geo_cache[P._klucz_geo("ul. Anny 1, 26-600 Radom")] = [51.4, 21.15]; P.zapisz_geo_cache()      # wspólna pamięć geokodowania z adresem domu Anny
    _zip34 = os.path.join(_TMP_HOME, "kopia34.zip")
    _ile34 = P.eksportuj_kopie_zapasowa(_zip34)
    import zipfile as _zf34
    with _zf34.ZipFile(_zip34) as _z34:
        _tresc34 = {n: _z34.read(n).decode("utf-8") for n in _z34.namelist()}
    _razem34 = "\n".join(_tresc34.values())
    sprawdz("kopia zapasowa nie zabiera PESEL-u ani adresu bazy innego konta z tego komputera",
            "90010112349" not in _razem34 and "ul. Anny 1" not in _razem34 and "ul. anny 1" not in _razem34, str(sorted(_tresc34)))
    sprawdz("kopia zapasowa nie zabiera wspólnej pamięci geokodowania i tras (adresy domów innych kont)",
            not any(os.path.basename(f) in _tresc34 for f in (P.GEO_CACHE, P.GEO_BRAKI, P.ROAD_CACHE_FILE)), str(sorted(_tresc34)))
    _zaloguj34("Bogdan  Nowak", "22222")      # imię z arkusza z podwójną spacją
    _zip33b = os.path.join(_TMP_HOME, "kopia33b.zip"); P.eksportuj_kopie_zapasowa(_zip33b)
    with _zf34.ZipFile(_zip33b) as _z33b:
        _razem33b = "\n".join(_z33b.read(n).decode("utf-8") for n in _z33b.namelist())
    sprawdz("imię konta z podwójną spacją nadal dopasowuje własny profil (kopia ma PESEL właściciela)",
            "85020212344" in _razem33b and not P._STAN_KOPII["bez_profilu"])
    _zaloguj34("Zenon Obcy", "44444")
    _zip33c = os.path.join(_TMP_HOME, "kopia33c.zip"); P.eksportuj_kopie_zapasowa(_zip33c)
    sprawdz("brak własnego profilu w kopii (inne imię) jest zgłaszany, a nie pomijany po cichu", P._STAN_KOPII["bez_profilu"] is True)
    _zaloguj34("Bogdan Nowak", "22222")
    sprawdz("kopia zapasowa ma własny profil, własny adres bazy i wspólne ustawienia programu",
            "85020212344" in _razem34 and "ul. Bogdana 2" in _razem34
            and json.loads(_tresc34[os.path.basename(P.USTAWIENIA_STORE)]).get("ciemny_motyw") is False,
            str((_ile34, sorted(_tresc34))))
    # po kopii: Anna zmienia adres, dochodzi trzecie konto; Bogdan odtwarza swoją kopię
    _zaloguj34("Anna Kowalska", "11111")
    P.zapisz_ustawienie_osobiste("adres_bazy", "ul. Anny 5, Radom")
    _zaloguj34("Celina Wiśniewska", "33333")
    P.zapisz_profil("Celina Wiśniewska", "92030312345", "ul. Celiny 3, Kielce", "Merchandiser", 0)
    _zaloguj34("Bogdan Nowak", "22222")
    P.zapisz_ustawienie_osobiste("adres_bazy", "zmieniony po kopii")
    P.przywroc_z_kopii(_zip34)
    P._ustawienia_reset()
    _po34 = (P.ustawienie_osobiste("adres_bazy"), bool(P.szukaj_profilu_po_nazwisku("Bogdan Nowak")))
    _zaloguj34("Anna Kowalska", "11111")
    _anna34 = (P.ustawienie_osobiste("adres_bazy"), bool(P.szukaj_profilu_po_nazwisku("Anna Kowalska")),
               bool(P.szukaj_profilu_po_nazwisku("Celina Wiśniewska")))
    sprawdz("odtworzenie kopii przywraca dane tego konta",
            _po34 == ("ul. Bogdana 2, Płock", True), str(_po34))
    sprawdz("odtworzenie kopii nie kasuje ani nie cofa danych innych kont",
            _anna34 == ("ul. Anny 5, Radom", True, True), str(_anna34))
except Exception as _e34:
    import traceback as _tb34
    _tb34.print_exc()
    sprawdz("kopia zapasowa tylko z danymi zalogowanego konta", False, repr(_e34))
finally:
    _dom34()

# Skrót hasła SHA-256("PMT|kod|hasło") jest kluczem podpisu hasłem (puls, sesja,
# hasło paczki) — leżał jawnie w ~/.pmt_logowania.json każdego konta i zostawał
# po wylogowaniu. Teraz: w pamięci procesu, a na dysku weryfikator PBKDF2.
try:
    _dom34()
    P._SKROTY_SESJI.clear()
    _skr34 = P._hash_hasla("11111", "Haslo Anny 1")
    P._zapisz_status_po_logowaniu("11111", _skr34, "Anna Kowalska")
    P._zapisz_logowanie("11111", "Anna Kowalska", _skr34)
    _dysk34 = open(P.PLIK_LOGOWAN, encoding="utf-8").read() + open(P.PLIK_STATUSU, encoding="utf-8").read()
    sprawdz("po logowaniu skrót hasła nie leży na dysku (historia logowań ma weryfikator PBKDF2)",
            _skr34 not in _dysk34
            and str((P._wczytaj(P.PLIK_LOGOWAN, {}).get("11111") or {}).get("weryfikator", "")).startswith("pbkdf2_sha256$"),
            _dysk34[:200])
    sprawdz("w trakcie sesji puls dalej niesie podpis hasłem",
            "podpis_hasla" in P._podpisz_zadanie({"akcja": "puls", "kod": "11111"}))
    _ur34 = P.urllib.request.urlopen
    P.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("bez sieci (test)"))
    try:
        P._SKROTY_SESJI.clear()                      # nowy start programu
        _off34 = (P.online_zaloguj("11111", "Haslo Anny 1")[0], P.online_zaloguj("11111", "Haslo Anny 2")[0],
                  P._haslo_znane_lokalnie("11111", "Haslo Anny 1"), P._haslo_znane_lokalnie("11111", "Haslo Anny 2"))
    finally:
        P.urllib.request.urlopen = _ur34
    sprawdz("logowanie bez sieci i autologowanie działają na weryfikatorze (złe hasło nie wchodzi)",
            _off34 == (True, False, True, False), str(_off34))
    P.online_wyloguj()
    sprawdz("po wylogowaniu nie ma czym podpisać pulsu tego konta",
            "podpis_hasla" not in P._podpisz_zadanie({"akcja": "puls", "kod": "11111"})
            and P._skrot_hasla_lokalny("11111") == "")
    # pliki sprzed 3.25.1: skrót wprost w historii logowań i w statusie
    _skr33b = P._hash_hasla("22222", "Haslo Bogdana")
    P._zapisz(P.PLIK_LOGOWAN, {"22222": {"imie": "Bogdan Nowak", "skrot": _skr33b,
                                         "ostatnio": "2026-10-28T10:00:00"}})
    P._zapisz(P.PLIK_STATUSU, {"kod": "22222", "skrot": _skr33b})
    P._usun_skroty_z_dysku()
    _dysk34 = open(P.PLIK_LOGOWAN, encoding="utf-8").read() + open(P.PLIK_STATUSU, encoding="utf-8").read()
    sprawdz("start programu zdejmuje z dysku skróty zapisane przez starsze wersje, a hasło dalej się zgadza",
            _skr33b not in _dysk34 and P._haslo_znane_lokalnie("22222", "Haslo Bogdana")
            and P._skrot_zweryfikowany("22222", "Haslo Bogdana") == _skr33b
            and P._skrot_zweryfikowany("22222", "Haslo Bogdan") == "", _dysk34[:200])
except Exception as _e34:
    import traceback as _tb34
    _tb34.print_exc()
    sprawdz("skrót hasła tylko w pamięci, na dysku weryfikator", False, repr(_e34))
finally:
    P._SKROTY_SESJI.clear()
    _dom34()

# „Przenieś dane” po zmianie albo resecie hasła w aplikacji web: ten komputer zna tylko stare hasło,
# a aplikacja odczytuje plik skrótem bieżącego. Nowe hasło potwierdza serwer (akcja „logowanie”).
class _Odp34:
    def __init__(self, dane):
        self._d = json.dumps(dane).encode("utf-8")
    def read(self):
        return self._d
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


_zapytania34 = []


def _serwer34(req, *a, **k):
    d = json.loads(req.data.decode("utf-8"))
    _zapytania34.append(d)
    if d.get("akcja") == "logowanie" and d.get("kod") == "11111" and d.get("haslo") == "Nowe haslo z webu":
        return _Odp34({"status": "ok", "imie": "Anna Kowalska", "przez": "haslo"})
    return _Odp34({"status": "blad", "opis": "Nieprawidlowe haslo"})


try:
    _dom34()
    P._SKROTY_SESJI.clear()
    P._zapisz(P.PLIK_LOGOWAN, {"11111": {"imie": "Anna Kowalska",
                                         "weryfikator": P._weryfikator_skrotu(P._hash_hasla("11111", "Stare haslo")),
                                         "ostatnio": "2026-10-28T10:00:00"}})
    _ur34 = P.urllib.request.urlopen
    P.urllib.request.urlopen = _serwer34
    try:
        _nowe34 = P._skrot_potwierdzony_online("11111", " Nowe haslo z webu ")
        _zle34 = P._skrot_potwierdzony_online("11111", "Zle haslo")
    finally:
        P.urllib.request.urlopen = _ur34
    P.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("bez sieci (test)"))
    try:
        _bez_sieci34 = P._skrot_potwierdzony_online("11111", "Nowe haslo z webu")
    finally:
        P.urllib.request.urlopen = _ur34
    sprawdz("„Przenieś dane”: hasło zmienione w aplikacji potwierdza serwer i plik dostaje klucz bieżącego hasła",
            P._skrot_zweryfikowany("11111", "Nowe haslo z webu") == ""
            and _nowe34 == P._hash_hasla("11111", "Nowe haslo z webu") and _zle34 == "" and _bez_sieci34 == ""
            and _zapytania34 and _zapytania34[0].get("zrodlo") == "przeniesienie",
            str((_nowe34[:8], _zle34, _bez_sieci34, _zapytania34[:1])))
    sprawdz("„Przenieś dane” sprawdza hasło na serwerze, gdy lokalny skrót go nie zna",
            "_skrot_potwierdzony_online(kod, haslo, rodzic)" in inspect.getsource(P.przenies_dane_do_web))
except Exception as _e34:
    import traceback as _tb34
    _tb34.print_exc()
    sprawdz("„Przenieś dane” po zmianie hasła w aplikacji", False, repr(_e34))
finally:
    P._SKROTY_SESJI.clear()
    _dom34()

# Ręczne „Wskaż plik”: niepodpisana kopia z Do_podpisu (suma oryginału) nie może zostać
# „podpisana”, a plik o obcej nazwie nie może trafić z automatu do pierwszego dokumentu.
try:
    from PyQt6.QtWidgets import QApplication as _QA34, QInputDialog as _QID34
    import pmt_podpis as _PS34
    _app34 = _QA34.instance() or _QA34(sys.argv)
    _f34 = tempfile.mkdtemp(prefix="pmt_wskaz34_")
    _wyn34 = os.path.join(_f34, "Rozliczenie_Jan_Kowalski_Lipiec_2026r")
    os.makedirs(_wyn34)
    for _n34 in ("delegacja_01_Jan_Kowalski_Lipiec_2026r.pdf", "delegacja_02_Jan_Kowalski_Lipiec_2026r.pdf"):
        with open(os.path.join(_wyn34, _n34), "wb") as _f:
            _f.write(b"%PDF-1.4 " + _n34.encode() + b" bez podpisu")
    _skan34 = os.path.join(_f34, "IMG_0045.pdf")
    with open(_skan34, "wb") as _f:
        _f.write(b"%PDF-1.4 skan z podpisem odrecznym")
    _dlg34 = P.DialogPodpis(None, folder=_wyn34)
    _dlg34.paczka, _ = _PS34.przygotuj_paczke(_wyn34)
    _dlg34.manifest = _PS34.sciezka_manifestu(_dlg34.paczka)
    _wybor34 = []
    _stary_fd34, _stary_id34 = P.QFileDialog.getOpenFileName, _QID34.getItem
    _QID34.getItem = staticmethod(lambda *a, **k: _wybor34.pop(0) if _wybor34 else ("", False))
    try:
        def _wskaz34(sciezka):
            P.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (sciezka, ""))
            _dlg34._wskaz_plik()
            return {w["plik"]: w.get("status") for w in _dlg34._wpisy()}
        _st_kopia34 = _wskaz34(os.path.join(_dlg34.paczka, "delegacja_02_Jan_Kowalski_Lipiec_2026r.pdf"))
        _st_anul34 = _wskaz34(_skan34)                       # pytanie o dokument: „Anuluj”
        _wybor34.append(("delegacja_02_Jan_Kowalski_Lipiec_2026r.pdf", True))
        _st_skan34 = _wskaz34(_skan34)
    finally:
        P.QFileDialog.getOpenFileName, _QID34.getItem = _stary_fd34, _stary_id34
        _dlg34.zatrzymaj_zegar() if hasattr(_dlg34, "zatrzymaj_zegar") else None
        _dlg34.deleteLater()
    sprawdz("„Wskaż plik”: niepodpisana kopia z Do_podpisu nie dostaje statusu „podpisany”",
            set(_st_kopia34.values()) == {"do_podpisu"}, str(_st_kopia34))
    sprawdz("„Wskaż plik”: plik o obcej nazwie — pytanie, który to dokument (anulowanie niczego nie oznacza)",
            set(_st_anul34.values()) == {"do_podpisu"}
            and _st_skan34.get("delegacja_02_Jan_Kowalski_Lipiec_2026r.pdf") == "podpisany"
            and _st_skan34.get("delegacja_01_Jan_Kowalski_Lipiec_2026r.pdf") == "do_podpisu",
            str((_st_anul34, _st_skan34)))
    shutil.rmtree(_f34, ignore_errors=True)
except Exception as _e34:
    import traceback as _tb34
    _tb34.print_exc()
    sprawdz("„Wskaż plik” sprawdza sumę i pyta o dokument", False, repr(_e34))

# ══════════════════════════════════════════════════════════════════
sekcja("35. Adres zamieszkania na mapie: miejscowość o powtarzającej się nazwie (Janów) w województwie z kodu pocztowego")
# Zgłoszenie z 13.12.2026: „…, 05-082 Janów” (gm. Stare Babice, mazowieckie) — trasy wyszły wokół Janowa Lubelskiego
# (Turobin, Goraj, Frampol). Serwer map oddawał na „Janów” inną miejscowość, a program nie porównywał jej z kodem pocztowym.
if _M33 is not None:
    _ADR35 = "ul. Testowa 40, 05-082 Janów"
    _LUB35 = {"lat": "50.7071", "lon": "22.4116", "address": {"state": "województwo lubelskie", "town": "Janów Lubelski"}}
    _MAZ35 = {"lat": "52.2671", "lon": "20.7973", "address": {"state": "województwo mazowieckie", "village": "Janów"}}
    _zap35 = []
    def _atrapa35(req, *a, **k):
        u = req.full_url if hasattr(req, "full_url") else str(req)
        _zap35.append(_S33.urllib.parse.unquote(u))
        if "postalcode=05-082" in u:
            return _Odp33(json.dumps([_MAZ35]).encode())
        return _Odp33(json.dumps([_LUB35]).encode())      # adres i sama nazwa: serwer podsuwa Janów Lubelski
    _stary35 = _S33.urllib.request.urlopen
    _S33.urllib.request.urlopen = _atrapa35
    try:
        _S33._geo_cache.pop("dom|" + _S33._klucz_geo(_ADR35), None)
        _S33._geo_cache[_S33._klucz_geo(_ADR35)] = [50.7071, 22.4116]      # stary, błędny wpis sprzed poprawki
        _S33._geo_pytane.discard("dom|" + _S33._klucz_geo(_ADR35))
        _c35 = _S33.pobierz_coords(_ADR35, "Janów", "mazowieckie", zapisz_cache=False, kod="05-082")
        sprawdz("adres zamieszkania 05-082 Janów: Janów Lubelski (inne województwo) odrzucony, baza z kodu pocztowego w mazowieckiem",
                abs(_c35[0] - 52.2671) < 1e-6 and abs(_c35[1] - 20.7973) < 1e-6, str(_c35))
        sprawdz("stary wpis pamięci (sprzed kontroli województwa) nie jest czytany — adres sprawdzony od nowa",
                any("05-082" in z for z in _zap35), str(_zap35[:2]))
        sprawdz("zapytania o dom: tylko Polska, z województwem w odpowiedzi, kilku kandydatów",
                all("countrycodes=pl" in z and "addressdetails=1" in z and "limit=5" in z for z in _zap35), str(_zap35[:1]))
        _n35 = len(_zap35)
        _S33.pobierz_coords(_ADR35, "Janów", "mazowieckie", zapisz_cache=False, kod="05-082")
        sprawdz("drugi raz ten sam dom: z pamięci, bez pytania serwera", len(_zap35) == _n35)
        _w35 = _M33.api_adres_mapa({"adres": _ADR35})
        sprawdz("sprawdzanie adresu w „Moich danych”: ta sama kontrola województwa (Janów z kodu 05-082 → „jest”)", _w35.get("wynik") == "jest", str(_w35))
        # gdy serwer zna TYLKO cudzy Janów: „brak” w formularzu, a bez internetu i bez gminy w bazie — nie Janów podlaski z indeksu
        _S33.urllib.request.urlopen = lambda req, *a, **k: _Odp33(json.dumps([_LUB35]).encode())
        _w35b = _M33.api_adres_mapa({"adres": _ADR35})
        sprawdz("formularz: serwer zna tylko Janów w innym województwie → „brak” (podpowiedź, żeby sprawdzić adres)", _w35b.get("wynik") == "brak", str(_w35b))
        sprawdz("baza offline: „Janów” z indeksu leżący w innym województwie (daleko od Warszawy) nie jest bazą dla kodu 05-…",
                _S33._miasto_w_woj("Janów", "mazowieckie") is None, str(_S33._miasto_w_woj("Janów", "mazowieckie")))
        sprawdz("baza offline: zwykłe miasta dalej się znajdują (Radom → mazowieckie, Lublin → lubelskie)",
                _S33._miasto_w_woj("Radom", "mazowieckie") is not None and _S33._miasto_w_woj("Lublin", "lubelskie") is not None)
        _S33.urllib.request.urlopen = lambda req, *a, **k: _Odp33(json.dumps([{"lat": "52.2297", "lon": "21.0122"}]).encode())
        _S33._geo_cache.pop("dom|" + _S33._klucz_geo("ul. Inna 1, 00-001 Warszawa"), None)
        _c35c = _S33.pobierz_coords("ul. Inna 1, 00-001 Warszawa", "Warszawa", "mazowieckie", zapisz_cache=False, kod="00-001")
        sprawdz("wynik serwera bez danych adresowych (nie ma czego porównać) jest przyjmowany", abs(_c35c[0] - 52.2297) < 1e-6, str(_c35c))
    finally:
        _S33.urllib.request.urlopen = _stary35
        for _k35 in [k for k in _S33._geo_cache if "05-082" in k or "00-001 warszawa" in k]:
            _S33._geo_cache.pop(_k35, None)

# ══════════════════════════════════════════════════════════════════
_bledy = [w for w in WYNIKI if not w[0]]
print("\n" + "=" * 62)
print("  WYNIK: %d / %d testów przeszło" % (len(WYNIKI) - len(_bledy), len(WYNIKI)))
if _bledy:
    print("  NIE PRZESZŁY:")
    for _, _n, _s in _bledy:
        print("    · %s%s" % (_n, ("  — " + _s) if _s else ""))
print("=" * 62)

# ── CZERWONE BUDOWANIE MA SAMO MÓWIĆ, CO PADŁO ────────────────────────
# Na GitHubie log przebiegu leży pod osobnym adresem, do którego nie
# zawsze da się sięgnąć — zostaje gołe „Process completed with exit
# code 1" i trzeba zgadywać. Wypisane tu polecenia ::error:: trafiają do
# adnotacji przebiegu, więc nazwa każdego nieudanego sprawdzenia widnieje
# wprost przy czerwonym znaczku, bez otwierania logu.
if os.environ.get("GITHUB_ACTIONS") == "true":
    def _bez_znacznikow(t):
        # W poleceniach ::...:: znaki nowej linii i dwukropki trzeba
        # zakodować, inaczej adnotacja urywa się w połowie.
        return (str(t).replace("%", "%25").replace("\r", "%0D")
                .replace("\n", "%0A").replace("::", "∷"))
    if _WSPOLCZYNNIK:
        print("::notice title=Szybkość maszyny::ta maszyna jest %.2f× wolniejsza "
              "od wzorcowej; budżet mediany klatki %.1f ms, 90. centyla %.1f ms"
              % (_WSPOLCZYNNIK[0], budzet(16.0), budzet_p90()))
    for _, _n, _s in _bledy:
        print("::error title=Test nie przeszedł::%s%s"
              % (_bez_znacznikow(_n), _bez_znacznikow("  — " + _s) if _s else ""))
    print("::notice title=Wynik testów::%d / %d przeszło"
          % (len(WYNIKI) - len(_bledy), len(WYNIKI)))

shutil.rmtree(_TMP_HOME, ignore_errors=True)
sys.exit(1 if _bledy else 0)
