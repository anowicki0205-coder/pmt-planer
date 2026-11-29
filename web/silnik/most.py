# -*- coding: utf-8 -*-
"""PMT Planer (web) — klej między interfejsem a silnikiem. Odpowiednik `_dane_do_generacji` (nowy_wyglad.py)
i `GeneratorThread.run` (PMT_Delegacje.py) bez Qt. Tu NIE MA rachunku: każdy rachunek to wywołanie funkcji silnika.
Wejście i wyjście: zwykłe słowniki (JSON)."""
import os, json, datetime, math, random
import pmt_silnik as S

# ustawienia z interfejsu nadpisują odczyt pliku ustawień programu (host dostarcza je zamiast okna ustawień)
USTAWIENIA_WEB = {}
_USTAWIENIE_ORYGINAL = S.ustawienie
S.ustawienie = lambda klucz, domyslne="": USTAWIENIA_WEB[klucz] if klucz in USTAWIENIA_WEB else _USTAWIENIE_ORYGINAL(klucz, domyslne)

# ---- „cel wyjazdu” na dokumencie ----
# Silnik (jak program na komputerze) drukuje tu stałą listę sieci — na każdym poleceniu tę samą. Interfejs web losuje dla KAŻDEGO polecenia osobny zestaw:
# zawsze Biedronka i Żabka oraz 3–4 sieci z listy właściciela (silnik/sieci_cel.txt), w kolejności alfabetycznej (po polsku). Losowanie jest powtarzalne
# (zależy od PESEL-u, miesiąca i numeru polecenia), więc ponowne wygenerowanie daje te same sieci. Silnika nie edytujemy (ma być wierną kopią programu),
# dlatego napis podmienia podklasa PDFReport z tej warstwy. Dane pokazowe ani plan wizyt nie mają na to wpływu.
_PREFIKS_CELU = "projekt: Biedronka, Dino"
_CELE_DOKUMENTOW = []
_ALFABET_PL = "aąbcćdeęfghijklłmnńoópqrsśtuvwxyzźż"
_SIECI_STALE = ("Biedronka", "Żabka")
_SIECI_DOMYSLNE = ("Biedronka", "Dino", "Eurocash", "Społem", "Stokrotka", "Żabka")     # stała lista programu — gdy brak pliku z listą


def _klucz_pl(tekst):
    return [(_ALFABET_PL.index(c) if c in _ALFABET_PL else 100 + ord(c)) for c in str(tekst).lower()]


def _wczytaj_liste_sieci():
    """Sieci z pliku sieci_cel.txt (jedna w wierszu, # = komentarz); bez pliku — dotychczasowa lista programu."""
    sciezka = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sieci_cel.txt")
    wynik, widziane = [], set()
    try:
        with open(sciezka, encoding="utf-8-sig") as f:
            for linia in f:
                n = " ".join(linia.replace("\xa0", " ").split())
                if n and not n.startswith("#") and n.lower() not in widziane:
                    widziane.add(n.lower()); wynik.append(n[:1].upper() + n[1:])
    except OSError:
        pass
    return wynik or list(_SIECI_DOMYSLNE)


def _wylosuj_sieci(pesel, rok, mies, nr):
    """Biedronka + Żabka + 3–4 losowe sieci z listy; alfabetycznie. Powtarzalne dla tych samych danych."""
    stale = {s.lower().replace("ż", "z") for s in _SIECI_STALE}
    reszta = [s for s in _wczytaj_liste_sieci() if s.lower().replace("ż", "z") not in stale]
    rng = random.Random("%s|%d|%d|%d" % (pesel, int(rok), int(mies), int(nr)))
    ile = min(len(reszta), rng.choice((3, 4)))
    return sorted(list(_SIECI_STALE) + rng.sample(reszta, ile), key=_klucz_pl)


_MIEJSCA = {}       # numer dokumentu → gdzie na stronach A4 (w mm) jest miejsce na podpis pracownika — z tego aplikacja sprawdza podpis odręczny na skanie


class _PDFReportWeb(S.PDFReport):
    licznik = 0          # numer kolejnego dokumentu w tym przebiegu (zerowany przed generuj_pdfy)

    def __init__(self):
        super().__init__()
        self._nr_dok = _PDFReportWeb.licznik
        _PDFReportWeb.licznik += 1
        _MIEJSCA[self._nr_dok] = {"strony": 1, "miejsca": [], "ostatni_y": 0.0}

    def _zapisz_miejsce(self, w, h, text):
        m = _MIEJSCA.get(self._nr_dok)
        if m is None:
            return
        m["strony"] = max(m["strony"], int(self.page_no()))
        m["ostatni_y"] = max(m["ostatni_y"], float(self.get_y()) + float(h or 0)) if self.page_no() == m["strony"] else m["ostatni_y"]
        if text == "podpis pracownika":
            # komórka z podpisem stoi tuż pod linią podpisu: x, y(linii), szerokość; miejsce na podpis jest nad linią
            m["miejsca"].append({"strona": int(self.page_no()), "x": round(float(self.get_x()), 2), "y": round(float(self.get_y()), 2), "w": round(float(w or 0), 2), "opis": text})

    def cell(self, w=None, h=None, text="", *a, **k):
        if isinstance(text, str):
            self._zapisz_miejsce(w, h, text)
        if isinstance(text, str) and text.startswith(_PREFIKS_CELU) and self._nr_dok < len(_CELE_DOKUMENTOW) and _CELE_DOKUMENTOW[self._nr_dok]:
            text = self._cel_do_rubryki(list(_CELE_DOKUMENTOW[self._nr_dok]), w or 95.0)
        return super().cell(w, h, text, *a, **k)

    def _cel_do_rubryki(self, sieci, szerokosc):
        """„projekt: A, B, C” dopasowane do szerokości rubryki: najpierw mniejsza czcionka, w ostateczności skrócona lista („… i inne”)."""
        limit = szerokosc - 2.0
        tekst = "projekt: " + ", ".join(sieci)
        rozm = 8.0
        while rozm > 5.5 and self.get_string_width(tekst) > limit:
            rozm -= 0.5
            self.set_font_size(rozm)
        while len(sieci) > 1 and self.get_string_width(tekst) > limit:
            sieci.pop()
            tekst = "projekt: " + ", ".join(sieci) + " i inne"
        return tekst


S.PDFReport = _PDFReportWeb

STAWKA_POWYZEJ_900 = 1.15
STAWKA_DO_900 = 0.89


def stawka_dla(silnik_powyzej_900):
    """Jak w programie: silnik_idx 0 (≤ 900 cm³) → 0,89; inaczej 1,15 (PMT_Delegacje.py: stawka = 0.89 if idx == 0 else 1.15)."""
    return STAWKA_POWYZEJ_900 if silnik_powyzej_900 else STAWKA_DO_900


def dni_robocze(rok, miesiac, tryb, wolne=()):
    """dni_robocze_realne() z nowy_wyglad.py + odjęcie dni wolnych użytkownika."""
    S.ustaw_tryb_pracy("wieczory" if str(tryb).lower().startswith("wiecz") else "tydzien")
    return [d for d in S.pobierz_dni_robocze(int(rok), int(miesiac)) if d.day not in set(int(x) for x in wolne)]


def dla_ui_dni(rok, miesiac, tryb, wolne=()):
    ds = dni_robocze(rok, miesiac, tryb, wolne)
    return [d.isoformat() for d in ds]


def przygotuj(p):
    """Kontrola przed generowaniem — te same bramki co `_dane_do_generacji`. Zwraca {ok, powod, ...}."""
    imie = " ".join(str(p.get("imie", "")).split())
    pesel = "".join(str(p.get("pesel", "")).split())
    adres = str(p.get("adres", "")).strip()
    kwota = float(p.get("kwota") or 0)
    rok, mies = int(p["rok"]), int(p["miesiac"])
    stawka = stawka_dla(bool(p.get("silnik_powyzej_900", True)))
    limit_dnia = S.MAX_KWOTA_DNIA
    if not imie:
        return {"ok": False, "powod": "imię i nazwisko"}
    if not S.waliduj_pesel(pesel):
        return {"ok": False, "powod": "PESEL"}
    if not adres:
        return {"ok": False, "powod": "adres"}
    if kwota < S.MIN_KWOTA:
        return {"ok": False, "powod": "min. %s zł" % ("%d" % S.MIN_KWOTA)}
    try:
        adres_d = S.waliduj_adres(adres, p.get("wymus_typ"))
    except ValueError:
        return {"ok": False, "powod": "adres"}
    dni = dni_robocze(rok, mies, p.get("tryb", "tydzien"), p.get("wolne", ()))
    if not dni:
        return {"ok": False, "powod": "brak dni"}
    maks = S.maks_kwota_miesiaca(len(dni), stawka, limit_dnia=limit_dnia)
    if kwota > maks:
        return {"ok": False, "powod": "maks. %s zł" % ("%d" % maks), "maks": maks}
    if not S._menedzer():
        return {"ok": False, "powod": "brak menedzer.txt"}
    woj = S.rozpoznaj_wojewodztwo(adres_d["kod_pocztowy"])
    return {"ok": True, "powod": "", "stawka": stawka, "limit_dnia": limit_dnia, "maks": maks, "liczba_dni": len(dni),
            "woj": woj, "adres_caly": adres_d["adres_caly"], "adres_geo": adres_d.get("adres_geo", adres_d["adres_caly"]),
            "kod_pocztowy": adres_d["kod_pocztowy"], "baza_miasto": adres_d["baza_miasto"], "to_wies": bool(adres_d.get("to_wies")),
            "niejednoznaczne": bool(adres_d.get("niejednoznaczne")), "nazwa_do_pytania": adres_d.get("nazwa_do_pytania", "")}


def _dzien_json(d, stawka):
    """Dzień do interfejsu: etapy z kilometrami (kwota / stawka — tak liczy dokument) i punkty trasy (dla schematu)."""
    etapy = [{"skad": e.skad, "dokad": e.dokad, "wyjazd": e.godz_wyj, "przyjazd": e.godz_przyj,
              "kwota": round(float(e.kwota), 2), "km": round(float(e.kwota) / stawka, 1)} for e in d.etapy]
    surowe = list(getattr(d, "etapy_surowe", None) or [])
    punkty = []
    if surowe:
        punkty.append({"m": surowe[0].skad, "lat": float(surowe[0].skad_lat), "lng": float(surowe[0].skad_lng)})
        for e in surowe:
            punkty.append({"m": e.dokad, "lat": float(e.dokad_lat), "lng": float(e.dokad_lng)})
    return {"data": d.data.isoformat(), "suma": round(float(d.suma), 2), "km": round(sum(x["km"] for x in etapy), 1),
            "dokument": int(getattr(d, "dokument", 0) or 0), "etapy": etapy, "punkty": punkty}


def _odnow_siec():
    """Każde generowanie pyta sieć od nowa. Silnik po pierwszym błędzie (brak zasięgu, timeout, 429) wyłącza OSRM/Google
    i nie ponawia geokodowania adresu do końca procesu — w programie to minuty, a worker karty żyje dniami."""
    S._osrm_dostepny = None
    S._google_dostepny = None
    S._geo_pytane.clear()


def _wczytaj_tabele_drog():
    """Tabela dróg (drogi.bin obok silnika) — realne kilometry i prędkości odcinków zamiast „linia prosta × 1,28”. Brak pliku = silnik liczy po staremu."""
    try:
        return S.wczytaj_tabele_drog_z_pliku(os.path.join(os.path.dirname(os.path.abspath(__file__)), "drogi.bin"))
    except Exception:
        return 0


_PAR_W_TABELI = _wczytaj_tabele_drog()


def _dokladne_z_zapytania(g):
    """Dokładne drogi z Google (przez backend) dla odcinków z adresu zamieszkania: [[lat1, lng1, lat2, lng2, km], …] → silnik. Błędne wpisy są pomijane."""
    if not isinstance(g, (list, tuple)):
        return S.ustaw_dokladne_drogi([])
    return S.ustaw_dokladne_drogi([p for p in g if isinstance(p, (list, tuple)) and len(p) == 5])


def _zajete_z_rejestru(z):
    """Miejscowości zajęte w tym miesiącu przez INNYCH użytkowników (nazwa -> ilu) z wspólnego rejestru; None = rejestru nie ma (brak sieci, konta bez hasła w sesji) — wtedy silnik
    ułoży trasę po dawnemu (klin kierunków z PESEL-u). Pusty słownik znaczy: rejestr jest, ale nikt jeszcze nic nie zajął."""
    if not isinstance(z, dict):
        return None
    wynik = {}
    for k, v in z.items():
        try:
            n = int(v)
        except (TypeError, ValueError):
            continue
        if n > 0 and str(k).strip():
            wynik[str(k).strip()] = min(n, 99)
    return wynik


def _miejscowosci_wyniku(wynik, baza_nazwa):
    """Różne miejscowości (poza bazą) z układu — to trafia do wspólnego rejestru."""
    baza, widziane, lista = str(baza_nazwa).strip().lower(), set(), []
    for dz in sorted(wynik, key=lambda d: d.data):
        for e in dz.etapy_surowe:
            n = str(e.dokad).strip()
            if n and n.lower() != baza and n.lower() not in widziane:
                widziane.add(n.lower()); lista.append(n)
    return lista


def trasy_domowe(p, postep=None):
    """PIERWSZY PRZEBIEG generowania (bez dokumentów): układa trasy dokładnie tak, jak zrobi to generuj, i oddaje odcinki „dom ↔ miejscowość”, których tabela dróg nie zna.
    Końcowe przycinanie dni tylko zdejmuje postoje z planu, więc każdy odcinek „dom ↔ miejscowość” z wyniku prowadzi do jednej z zaplanowanych miejscowości. Zwracamy je WSZYSTKIE
    (najpierw te z układu po przycięciu — najbardziej prawdopodobne); aplikacja pyta o nie Google (przez backend), a drugi przebieg (generuj z polem google) dostaje dokładne kilometry.
    Zwraca {ok, pary: [[lat_domu, lng_domu, lat_miejscowosci, lng_miejscowosci], …], pierwsze: ile z nich pochodzi z układu po przycięciu} — każda miejscowość raz."""
    pr = przygotuj(p)
    if not pr["ok"]:
        raise ValueError("Brak danych do generowania: " + pr["powod"])
    S.zeruj_zrodlo_odleglosci()
    _odnow_siec()
    baza_lat, baza_lng = S.pobierz_coords(pr["adres_geo"], pr["baza_miasto"], pr["woj"])
    rok, mies = int(p["rok"]), int(p["miesiac"])
    dni = dni_robocze(rok, mies, p.get("tryb", "tydzien"), p.get("wolne", ()))
    pesel = "".join(str(p["pesel"]).split())
    _dokladne_z_zapytania([])
    wynik = S.generuj_trasy(float(p["kwota"]), pr["baza_miasto"], baza_lat, baza_lng, pr["woj"], dni, pesel, pr["stawka"], postep, zajete=_zajete_z_rejestru(p.get("zajete")))
    domowe, widziane = [], set()
    pierwsze = 0
    for dz in wynik or []:
        for e in dz.etapy_surowe:
            if (e.skad_lat, e.skad_lng) == (baza_lat, baza_lng):
                m = (e.dokad_lat, e.dokad_lng)
            elif (e.dokad_lat, e.dokad_lng) == (baza_lat, baza_lng):
                m = (e.skad_lat, e.skad_lng)
            else:
                continue
            k = (round(m[0], 4), round(m[1], 4))
            if k not in widziane:
                widziane.add(k); domowe.append([round(baza_lat, 6), round(baza_lng, 6), round(m[0], 6), round(m[1], 6)])
    pierwsze = len(domowe)
    for (la, lo) in getattr(wynik, "punkty_planu", ()) or ():
        k = (round(la, 4), round(lo, 4))
        if k not in widziane and (la, lo) != (baza_lat, baza_lng):
            widziane.add(k); domowe.append([round(baza_lat, 6), round(baza_lng, 6), round(la, 6), round(lo, 6)])
    return {"ok": True, "pary": domowe, "pierwsze": pierwsze, "tabela": S.tabela_drog_wczytana()}


def generuj(p, postep=None):
    """Odpowiednik GeneratorThread.run: współrzędne bazy → generuj_trasy → generuj_pdfy (do folderu w pamięci).
    Zwraca {ok, dni, folder, pliki, zrodlo, niepelna, ...}; błędy jako wyjątki (ValueError z tekstem dla człowieka)."""
    pr = przygotuj(p)
    if not pr["ok"]:
        raise ValueError("Brak danych do generowania: " + pr["powod"])
    cb = postep or (lambda t, v: None)
    rok, mies = int(p["rok"]), int(p["miesiac"])
    stawka = pr["stawka"]
    S.zeruj_zrodlo_odleglosci()
    _odnow_siec()
    cb("Pobieranie współrzędnych GPS...", 0.10)
    baza_lat, baza_lng = S.pobierz_coords(pr["adres_geo"], pr["baza_miasto"], pr["woj"])
    if S._klucz_geo(pr["adres_geo"]) not in S._geo_cache and not any(
            S._miasto_w_woj(n, pr["woj"]) for n in (pr["baza_miasto"], S._poczta_z_adresu(pr["adres_geo"])) if n):
        # silnik oddałby stolicę województwa: dokumenty z kilometrami liczonymi np. z Warszawy, bez słowa ostrzeżenia
        raise ValueError("Nie udało się ustalić, gdzie leży adres zamieszkania: serwer map nie odpowiada albo nie zna adresu, "
                         "a miejscowości %s nie ma w bazie offline. Połącz się z internetem i spróbuj ponownie "
                         "(sprawdź też pisownię adresu). Żaden dokument nie został utworzony." % pr["baza_miasto"])
    imie = " ".join(str(p["imie"]).split()); pesel = "".join(str(p["pesel"]).split())
    prac = S.DanePracownika(imie=imie, pesel=pesel, adres=pr["adres_caly"], stanowisko=p.get("stanowisko") or "KR",
                            kod_pocztowy=pr["kod_pocztowy"], baza_miasto=pr["baza_miasto"], baza_lat=baza_lat,
                            baza_lng=baza_lng, wojewodztwo=pr["woj"])
    cb("Generowanie tras...", 0.40)
    dni = dni_robocze(rok, mies, p.get("tryb", "tydzien"), p.get("wolne", ()))
    _dokladne_z_zapytania(p.get("google"))
    wynik = S.generuj_trasy(float(p["kwota"]), pr["baza_miasto"], baza_lat, baza_lng, pr["woj"], dni, pesel, stawka, cb, zajete=_zajete_z_rejestru(p.get("zajete")))
    zrodlo = S.stan_zrodla_odleglosci()
    if not wynik:
        raise ValueError("Nie udało się ułożyć ANI JEDNEGO dnia trasy. Najczęstsza przyczyna to adres zamieszkania, "
                         "którego nie da się odnaleźć na mapie — sprawdź ulicę, numer i kod pocztowy. "
                         "Żaden dokument nie został utworzony.")
    cb("Rysowanie dokumentów PDF...", 0.85)
    ms = S.MIESIACE_PL[mies - 1]
    folder = "/dokumenty/Rozliczenie_%s_%s_%dr" % (S.nazwa_do_pliku(prac.imie), ms, rok)
    global _CELE_DOKUMENTOW
    _PDFReportWeb.licznik = 0
    _MIEJSCA.clear()
    _CELE_DOKUMENTOW = [_wylosuj_sieci(pesel, rok, mies, nr) for nr, _ in enumerate(S._podziel_na_dokumenty(sorted(wynik, key=lambda d: d.data)), start=1)]
    S.generuj_pdfy(wynik, prac, mies, rok, folder, stawka, cb, zrodlo=zrodlo)
    pliki = sorted(f for f in os.listdir(folder) if f.lower().endswith(".pdf"))
    delegacje = [f for f in pliki if f.startswith("delegacja_")]
    dokumenty = []
    for nr, f in enumerate(delegacje, start=1):
        dd = [d for d in wynik if int(getattr(d, "dokument", 0) or 0) == nr]
        if dd:
            dokumenty.append({"nr": nr, "plik": f, "od": min(d.data.day for d in dd), "do": max(d.data.day for d in dd),
                              "kw": round(sum(float(d.suma) for d in dd), 2),
                              "sieci": list(_CELE_DOKUMENTOW[nr - 1]) if nr - 1 < len(_CELE_DOKUMENTOW) else []})
    rozl = [f for f in pliki if not f.startswith("delegacja_")]
    miejsca_podpisu = {}
    for idx, f in enumerate(delegacje + rozl):          # kolejność plików = kolejność tworzenia dokumentów (delegacje po numerach, na końcu rozliczenie)
        m = _MIEJSCA.get(idx)
        if m:
            miejsca_podpisu[f] = {"strony": m["strony"], "miejsca": m["miejsca"], "ostatni_y": round(m["ostatni_y"], 1)}
    try:
        przelozony = str(S._menedzer() or "")      # to samo nazwisko, które silnik wydrukował na dokumentach — interfejs pokazuje je w podglądzie dokumentu
    except Exception:
        przelozony = ""
    return {"ok": True, "miejsca_podpisu": miejsca_podpisu, "folder": folder, "pliki": pliki, "dokumenty": dokumenty, "rozliczenie": (rozl[0] if rozl else ""), "przelozony": przelozony,
            "dni": [_dzien_json(d, stawka) for d in wynik], "stawka": stawka,
            "suma": round(sum(d.suma for d in wynik), 2), "zrodlo": zrodlo,
            "niepelna": bool(getattr(wynik, "kwota_niepelna", False)),
            "za_mala": bool(getattr(wynik, "kwota_za_mala", False)),
            "wspolne": int(getattr(wynik, "wspolne_z_innymi", 0) or 0),      # ile miejscowości zajęli już inni użytkownicy w tym miesiącu (wspólny rejestr) — 0, gdy rejestru nie było albo starczyło miejscowości
            "miejscowosci": _miejscowosci_wyniku(wynik, pr["baza_miasto"]),      # do wspólnego rejestru: miejscowości z dokumentów tego miesiąca (bez bazy)
            "powtorzone": int(getattr(wynik, "powtorzone_miejscowosci", 0) or 0),      # ile razy miejscowość (poza bazą) wróciła w miesiącu — zwykle 0 (zasada: raz w miesiącu)
            "osiagnieta": float(getattr(wynik, "kwota_osiagnieta", 0.0) or 0.0),
            "docelowa": float(getattr(wynik, "kwota_docelowa", p["kwota"]) or 0.0),
            "dokumentow": S.ile_dokumentow(float(p["kwota"]))}


# ---- wejścia dla JavaScriptu (słownik → słownik) ----
def api_dni(p):
    return {"dni": dla_ui_dni(p["rok"], p["miesiac"], p.get("tryb", "tydzien"), p.get("wolne", ()))}


def api_stale(_p=None):
    """Stałe rachunku z silnika (do pokazania w interfejsie; interfejs niczego nie liczy sam)."""
    return {"limit_dnia": S.MAX_KWOTA_DNIA, "limit_dokumentu": S.MAX_KWOTA_DOKUMENTU, "min_kwota": S.MIN_KWOTA,
            "stawka_powyzej": STAWKA_POWYZEJ_900, "stawka_do": STAWKA_DO_900,
            "miesiace": list(S.MIESIACE_PL), "wersja_silnika": S.SYGNATURA_SILNIKA if hasattr(S, "SYGNATURA_SILNIKA") else ""}


def api_maks(p):
    ds = dni_robocze(p["rok"], p["miesiac"], p.get("tryb", "tydzien"), p.get("wolne", ()))
    st = stawka_dla(bool(p.get("silnik_powyzej_900", True)))
    return {"dni": len(ds), "maks": S.maks_kwota_miesiaca(len(ds), st, limit_dnia=S.MAX_KWOTA_DNIA), "stawka": st,
            "dokumentow": S.ile_dokumentow(float(p.get("kwota") or 0)) if p.get("kwota") else 0}


def api_adres(p):
    """Walidacja adresu silnikiem (waliduj_adres z programu)."""
    try:
        a = S.waliduj_adres(str(p.get("adres", "")).strip(), p.get("wymus_typ"))
    except ValueError as e:
        return {"ok": False, "blad": str(e)}
    return {"ok": True, "adres_caly": a["adres_caly"], "kod_pocztowy": a["kod_pocztowy"], "baza_miasto": a["baza_miasto"],
            "woj": S.rozpoznaj_wojewodztwo(a["kod_pocztowy"]), "to_wies": bool(a.get("to_wies")),
            "niejednoznaczne": bool(a.get("niejednoznaczne")), "nazwa_do_pytania": a.get("nazwa_do_pytania", "")}


def api_adres_mapa(p):
    """Czy adres da się znaleźć na mapie (OpenStreetMap — tymi samymi zapytaniami co przy generowaniu tras). Ma wychwycić literówki w ulicy, zanim silnik po cichu weźmie za bazę trasy środek miejscowości.
    -> { ok, wynik: 'jest' (serwer zna adres) | 'brak' (serwer odpowiedział, że nie zna) | 'siec' (bez odpowiedzi — nie wiadomo) }.
    BEZ SKUTKÓW UBOCZNYCH: nie dotyka pamięci geokodowania silnika (ani w pamięci, ani na dysku) — inaczej chwilowy brak sieci albo literówka „zatruwałyby” późniejsze generowanie (silnik uznałby adres za już pytany)."""
    try:
        a = S.waliduj_adres(str(p.get("adres", "")).strip(), p.get("wymus_typ"))
    except ValueError as e:
        return {"ok": False, "blad": str(e)}
    import urllib.parse, urllib.request
    odpowiedz = False
    for zapytanie in S._warianty_geo(a["adres_geo"], a["baza_miasto"]):
        try:
            q = urllib.parse.quote(f"{zapytanie}, Polska", safe="")
            req = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1", headers={"User-Agent": "PMT/112"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                dane = json.loads(resp.read())
            odpowiedz = True
            if dane:
                return {"ok": True, "wynik": "jest"}
        except Exception:
            continue
    return {"ok": True, "wynik": "brak" if odpowiedz else "siec"}


# ================= PLAN WIZYT (odpowiednik PlanerWizytThread i _wczytaj_pozycje_z_pliku) =================
import re as _re


def _wiersze_z_pliku(sciezka):
    """Jak `_wczytaj_pozycje_z_pliku`: CSV (separator z próbki) albo XLSX (openpyxl, pierwszy arkusz)."""
    wiersze = []
    if sciezka.lower().endswith(".csv"):
        wiersze = S._wiersze_csv(sciezka)
    else:
        from openpyxl import load_workbook
        wb = load_workbook(sciezka, read_only=True, data_only=True)
        ws = wb.active
        for w in ws.iter_rows(values_only=True):
            wiersze.append(list(w))
        wb.close()
    return wiersze


def plan_wczytaj(p):
    """Lista sklepów z pliku → {ok, pozycje:[{adres,siec,miasto}], kolumny:[role], blad}."""
    try:
        wiersze = _wiersze_z_pliku(p["sciezka"])
    except Exception as e:
        return {"ok": False, "blad": "Nie udało się wczytać pliku: %s" % e}
    wiersze = [w for w in wiersze if any(str(c or "").strip() for c in w)]
    if not wiersze:
        return {"ok": False, "blad": "Plik nie zawiera danych."}
    mapa = S._dopasuj_kolumny(wiersze[0])
    if mapa:
        dane = wiersze[1:]
    else:
        mapa = {"miasto": 0}
        dane = wiersze
    pozycje = []
    for w in dane:
        adres, siec = S._wiersz_na_adres(w, mapa)
        if adres:
            i_m = mapa.get("miasto")
            miasto = str(w[i_m] if (i_m is not None and i_m < len(w) and w[i_m] is not None) else "").strip()
            pozycje.append({"adres": adres, "siec": siec, "miasto": miasto})
    if not pozycje:
        return {"ok": False, "blad": "Nie rozpoznałem kolumn z lokalizacjami. Upewnij się, że plik ma nagłówki (np. Miasto, Ulica)."}
    return {"ok": True, "pozycje": pozycje, "kolumny": sorted(mapa.keys())}


def _z_serwera(adres, miasto, zapisz_cache=True):
    """pobierz_coords bez zastępstwa: para tylko wtedy, gdy serwer naprawdę zna adres (wpis w pamięci geokodowania).
    Po nieudanym zapytaniu silnik oddaje stolicę województwa — dla planu wizyt to fikcyjny punkt (Warszawa), lepiej „bez lokalizacji”."""
    try:
        S.pobierz_coords(adres, miasto, "mazowieckie", zapisz_cache=zapisz_cache)
    except Exception:
        pass
    c = S._geo_cache.get(S._klucz_geo(adres))
    return (float(c[0]), float(c[1])) if c else None


def _baza_planu(adres_bazy):
    """Punkt startowy dnia (jak w PlanerWizytThread.run): cache dokładnego adresu → miasto z bazy offline → sieć."""
    if not adres_bazy:
        return None
    miasto_b = adres_bazy.split(",")[-1].strip() if "," in adres_bazy else adres_bazy
    miasto_b = _re.sub(r"^\d{2}-\d{3}\s*", "", miasto_b).strip()
    lat_b = lng_b = None
    klucz_b = S._klucz_geo(adres_bazy)
    if klucz_b in S._geo_cache:
        lat_b, lng_b = tuple(S._geo_cache[klucz_b])
    else:
        c = S.coords_z_miasta(miasto_b) or _z_serwera(adres_bazy, miasto_b or adres_bazy)
        if c:
            lat_b, lng_b = c
    if lat_b is None:
        return None
    return S.PunktWizyty("Baza (start)", adres_bazy, lat=lat_b, lng=lng_b, miasto=miasto_b)


def _godziny_dnia(dzien, baza, tryb):
    """Szacowane godziny dojazdu do kolejnych sklepów: start dnia + przejazdy (km linii × krętość / prędkość) + czas wizyt z ustawień planowania."""
    ust = S.ustawienia_planowania()
    t = (16 * 60 + 30) if tryb == "wieczory" else 8 * 60
    poprz = baza
    wyj = []
    for w in dzien.wizyty:
        if poprz is not None:
            t += S._czas_przejazdu_min(S._dyst_prosty(poprz, w), ust["predkosc"])
        wyj.append("%02d:%02d" % (int(t // 60) % 24, int(t % 60)))
        t += ust["czas_wizyty"]
        poprz = w
    return wyj


def _plan_json(plan, baza, tryb):
    miesiace = []
    for m in plan.get("miesiace", []):
        dni = []
        for d in m["dni"]:
            dni.append({"data": d.data.isoformat(), "km": round(float(d.km), 1), "minuty": round(float(d.minuty)),
                        "godziny": _godziny_dnia(d, baza, tryb),
                        "wizyty": [{"nazwa": w.nazwa, "adres": w.adres, "siec": w.siec, "lat": w.lat, "lng": w.lng, "miasto": w.miasto}
                                   for w in d.wizyty]})
        miesiace.append({"rok": m["rok"], "miesiac": m["miesiac"], "suma_km": round(float(m.get("suma_km", 0)), 1),
                         "suma_wizyt": m.get("suma_wizyt", 0), "dni": dni})
    return {"miesiace": miesiace, "suma_km": round(float(plan.get("suma_km", 0)), 1), "suma_wizyt": plan.get("suma_wizyt", 0),
            "bez_pozycji": [w.nazwa for w in plan.get("bez_pozycji", [])][:50], "ile_bez_pozycji": len(plan.get("bez_pozycji", [])),
            "nierozplanowane": [w.nazwa for w in plan.get("nierozplanowane", [])][:50],
            "baza": ({"adres": baza.adres, "lat": baza.lat, "lng": baza.lng, "miasto": baza.miasto} if baza else None),
            "cykliczny": bool(plan.get("cykliczny")), "tryb": tryb}


def plan_generuj(p, postep=None):
    """Odpowiednik PlanerWizytThread.run: współrzędne z bazy miast → dogeokodowanie nowych miejscowości (raz na miasto)
    → baza → planuj_wizyty / planuj_cyklicznie. Zwraca plan jako słownik (patrz _plan_json)."""
    cb = postep or (lambda t, v: None)
    _odnow_siec()
    pozycje = p["pozycje"]; n = len(pozycje)
    punkty = []
    for i, poz in enumerate(pozycje):
        adres = poz.get("adres", ""); siec = poz.get("siec", ""); miasto = poz.get("miasto", "")
        if not miasto:
            miasto = adres.split(",")[-1].strip() if "," in adres else adres
            miasto = _re.sub(r"^\d{2}-\d{3}\s*", "", miasto).strip()
        coords = S.coords_z_miasta(miasto)
        klucz = S._klucz_geo(adres)
        if klucz in S._geo_cache:
            lat, lng = tuple(S._geo_cache[klucz])
        elif coords:
            lat, lng = coords
        else:
            lat = lng = None
        etykieta = "%s — %s" % (siec, miasto) if (siec and miasto) else (siec or miasto or adres)
        punkty.append(S.PunktWizyty(etykieta, adres, siec=siec, lat=lat, lng=lng, miasto=miasto))
        if i % 200 == 0:
            cb("Lokalizowanie z bazy miast (%d/%d)..." % (i + 1, n), (i + 1) / max(n, 1) * 0.5)
    offline = not bool(p.get("siec", True))
    braki = {}
    for pt in punkty:
        if pt.lat is None and pt.miasto:
            braki.setdefault(S._norm_miasto(pt.miasto), []).append(pt)
    if braki:
        lista = list(braki.items())
        for j, (mnorm, pm) in enumerate(lista):
            cb("Nowe miejscowości (%d/%d)..." % (j + 1, len(lista)), 0.5 + (j + 1) / max(len(lista), 1) * 0.3)
            nazwa = pm[0].miasto
            if offline:         # bez sieci tylko to, co serwer podał wcześniej
                c = S._geo_cache.get(S._klucz_geo(nazwa))
                c = (float(c[0]), float(c[1])) if c else None
            else:
                c = _z_serwera(nazwa, nazwa, zapisz_cache=False)
            if c:
                S._zbuduj_indeks_miast()[mnorm] = c
                for pt in pm:
                    pt.lat, pt.lng = c
        S.zapisz_geo_cache()
    adres_bazy = str(p.get("adres_bazy") or "").strip()
    cb("Lokalizowanie punktu startowego...", 0.82)
    baza = _baza_planu(adres_bazy)
    cb("Układanie tras...", 0.85)
    rok, mies = int(p["rok"]), int(p["miesiac"])
    S.ustaw_tryb_pracy("wieczory" if str(p.get("tryb", "")).startswith("wiecz") else "tydzien")
    # ustawienia planowania dostarcza interfejs (w programie: okno „Ustawienia planowania"): dzień wieczorny to okno 16:30–22:00 = 5,5 h
    USTAWIENIA_WEB["plan_godziny"] = 5.5 if str(p.get("tryb", "")).startswith("wiecz") else 8.0
    od_daty = datetime.date.fromisoformat(p["od_daty"]) if p.get("od_daty") else None
    if p.get("cykliczny"):
        plan = S.planuj_cyklicznie(punkty, rok, mies, cykl_domyslny=int(p.get("cykl_domyslny") or 4),
                                   cykle_sieci=p.get("cykle_sieci") or {}, cykle_sieci_duze={}, cykle_punktow={},
                                   miesiecy=int(p.get("horyzont") or 3), baza=baza, offline=offline, od_daty=od_daty)
    else:
        plan = S.planuj_wizyty(punkty, rok, mies, baza=baza, offline=offline, od_daty=od_daty)
    plan["cykliczny"] = bool(p.get("cykliczny"))
    cb("Gotowe!", 1.0)
    return _plan_json(plan, baza, p.get("tryb", "tydzien"))


def plan_z_programu(p):
    """Plan wizyt z programu na komputerze (przeniesienie danych) → ten sam słownik co plan_generuj. Dni i wizyty są gotowe (ułożył je program);
    liczymy tylko to, czego plik nie niesie: sumy, punkt startowy i szacowane godziny kolejnych wizyt (jak przy własnym planie).
    Wejście: {miesiace:[{dni:[{data, km, minuty, wizyty:[{nazwa, adres, siec, miasto, lat, lng}]}]}], cykliczny, adres_bazy, tryb}."""
    tryb = "wieczory" if str(p.get("tryb", "")).startswith("wiecz") else "tydzien"
    miesiace = []
    for m in p.get("miesiace") or []:
        dni = []
        for d in m.get("dni") or []:
            try:
                dz = S.DzienPlanu(datetime.date.fromisoformat(str(d["data"])))
            except (KeyError, ValueError):
                continue
            dz.km = float(d.get("km") or 0); dz.minuty = float(d.get("minuty") or 0)
            for w in d.get("wizyty") or []:
                if w.get("adres"):
                    dz.wizyty.append(S.PunktWizyty(w.get("nazwa") or w["adres"], w["adres"], siec=w.get("siec") or "",
                                                   lat=w.get("lat"), lng=w.get("lng"), miasto=w.get("miasto") or ""))
            if dz.wizyty:
                dni.append(dz)
        if dni:
            miesiace.append({"rok": dni[0].data.year, "miesiac": dni[0].data.month, "dni": dni,
                             "suma_km": sum(x.km for x in dni), "suma_wizyt": sum(len(x.wizyty) for x in dni)})
    if not miesiace:
        return {"ok": False, "blad": "Plan z programu nie zawiera ani jednej wizyty."}
    plan = {"miesiace": miesiace, "suma_km": sum(m["suma_km"] for m in miesiace), "suma_wizyt": sum(m["suma_wizyt"] for m in miesiace),
            "cykliczny": bool(p.get("cykliczny"))}
    USTAWIENIA_WEB["plan_godziny"] = 5.5 if tryb == "wieczory" else 8.0
    w = _plan_json(plan, _baza_planu(str(p.get("adres_bazy") or "").strip()), tryb)
    w["ok"] = True
    return w


# ================= PRZYKŁAD DLA OKOLICY DOMU =================
# Użytkownik, który podał adres, a nie ma jeszcze planu, widzi w kaflu „Dziś” (i w „Pokaż przykładowy miesiąc”) przykład ułożony dla JEGO okolicy: prawdziwe miejscowości z bazy offline,
# wymyślone sklepy (sieci i adresy przykładowe), godziny i kilometry z prawdziwego planera i prawdziwych tras (tabela dróg). Nic stąd nie wchodzi w liczenie delegacji:
# funkcja NIE pyta sieci (na czas wywołania wyłączamy ją w warstwie hosta), NIE dotyka pamięci geokodowania ani pamięci dróg, NIE rysuje PDF i NIE zapisuje niczego na dysk.
PRZYKLAD_KWOTA = 3684.30
PRZYKLAD_PESEL = "90010112349"          # stały, poprawny PESEL pokazowy: przykład jest taki sam dla każdego, kto mieszka w tej miejscowości (i nie zdradza niczyjego klina kierunków)
PRZYKLAD_PROMIEN_KM = 60.0
_SIECI_PRZYKLADU = ("Dino", "Żabka", "Biedronka", "Carrefour", "Hebe", "Rossmann", "Stokrotka", "Kakadu Zoo", "Netto", "Auchan")
_ULICE_PRZYKLADU = ("Piłsudskiego", "Kościuszki", "Mickiewicza", "Sienkiewicza", "Warszawska", "Lubelska", "Rynek", "Szkolna", "Ogrodowa", "3 Maja", "Kolejowa", "Polna", "Słowackiego", "Konopnickiej")


class _BezSieci:
    """Na czas przykładu wyłącza sieć w warstwie hosta (urlopen rzuca od razu) i przywraca poprzedni stan — także po błędzie."""
    def __enter__(self):
        try:
            import boot as _boot
            self._boot, self._stan = _boot, _boot.SIEC_WLACZONA
            _boot.SIEC_WLACZONA = False
        except ImportError:                 # testy na komputerze (bez warstwy hosta): sieć jest wtedy po prostu wyłączona w ustawieniach testu
            self._boot = None
        return self

    def __exit__(self, *a):
        if self._boot is not None:
            self._boot.SIEC_WLACZONA = self._stan
        return False


def _baza_przykladu(adres_d, woj):
    """Współrzędne domu BEZ sieci: miejscowość z bazy offline, potem poczta z adresu (jak `_wspolrzedne_zastepcze`), ale bez stolicy województwa — wtedy None."""
    for nazwa in (adres_d["baza_miasto"], S._poczta_z_adresu(adres_d["adres_geo"])):
        try:
            z = S._miasto_w_woj(nazwa, woj) if nazwa else None
        except Exception:
            z = None
        if z:
            return float(z[0]), float(z[1]), str(nazwa)
    return None


def _miejscowosci_wokol(lat, lng, promien):
    """Miejscowości z bazy offline w promieniu (najbliższe pierwsze): (km, nazwa, liczba_sklepow, duze). Tylko te, których współrzędne z indeksu naprawdę leżą w promieniu
    (kilka nazw gmin powtarza się w dwóch województwach, a indeks trzyma jedną parę na nazwę — plan użyłby wtedy punktu setki kilometrów stąd)."""
    wynik, widziane = {}, set()
    for lista in S.MIASTA_RAW.values():
        for m in lista:
            k = S._norm_miasto(m["n"])
            if not k or k in widziane:
                continue
            widziane.add(k)
            wynik[k] = [m["n"], 1 + min(3, int(m.get("sieci") or 1)), False]
    for n in S.MIASTA_DUZE:
        k = S._norm_miasto(n)
        wynik[k] = [_re.sub(r"(^|[ -])(\w)", lambda m: m.group(1) + m.group(2).upper(), n), 7, True]      # klucze dużych miast są małymi literami: „zielona góra” → „Zielona Góra”
    lista = []
    for k, (n, ile, duze) in wynik.items():
        if "." in n:            # skróty z bazy gmin („Nowogród Bobrz.”, „Zielona Góra ok.”) wyglądałyby w przykładzie na literówki
            continue
        c = S.coords_z_miasta(n)
        if not c:
            continue
        d = S.oblicz_dystans(lat, lng, c[0], c[1])
        if d <= promien:
            lista.append((round(d, 2), n, ile, duze))
    lista.sort()
    bez_dubli, fold = [], set()
    for m in lista:             # ta sama nazwa raz z ogonkami, raz bez („Kożuchów” / „Kozuchów”): zostaje bliższa
        f = _re.sub(r"\s+", " ", m[1].lower().replace("ł", "l")).strip()
        f = "".join(ch for ch in __import__("unicodedata").normalize("NFD", f) if not __import__("unicodedata").combining(ch))
        if f not in fold:
            fold.add(f); bez_dubli.append(m)
    return bez_dubli


def _pozycje_przykladu(miejscowosci, baza_nazwa):
    """Wymyślone sklepy: sieci i ulice z krótkich list, w każdej miejscowości inny, powtarzalny układ. Dom ma najwięcej sklepów (jak w przykładzie z Legionowem)."""
    pozycje, baza_k = [], S._norm_miasto(baza_nazwa)
    for _d, nazwa, ile, duze in miejscowosci:
        if S._norm_miasto(nazwa) == baza_k:
            ile = 8
        rng = random.Random("przyklad|" + S._norm_miasto(nazwa))
        sieci = list(_SIECI_PRZYKLADU); rng.shuffle(sieci)
        ulice = list(_ULICE_PRZYKLADU); rng.shuffle(ulice)
        for j in range(ile):
            pozycje.append({"adres": "ul. %s %d, %s" % (ulice[j % len(ulice)], 1 + (j * 7 + rng.randrange(9)) % 60 + j, nazwa),
                            "siec": sieci[j % len(sieci)], "miasto": nazwa})
    return pozycje


def przyklad_okolicy(p, postep=None):
    """Przykładowy plan wizyt i przykładowy miesiąc dla okolicy adresu domowego → {ok, okolica, miesiac:{rok,mies,params,wynik}, plan} (kształt przyklad/miesiac.json i plan.json).
    Wejście: {adres, rok, miesiac, tryb, silnik_powyzej_900, kwota?}. Błąd (adres nie do rozpoznania, brak miejscowości w bazie offline) → {ok: False, powod}, nigdy wyjątek do interfejsu."""
    try:
        with _BezSieci():
            return _przyklad_okolicy(p)
    except Exception as e:
        return {"ok": False, "powod": "wyjątek: %s" % (str(e).splitlines() or [""])[-1]}


def _przyklad_okolicy(p):
    rok, mies = int(p["rok"]), int(p["miesiac"])
    tryb = "wieczory" if str(p.get("tryb", "")).startswith("wiecz") else "tydzien"
    try:
        adres_d = S.waliduj_adres(str(p.get("adres", "")).strip(), p.get("wymus_typ"))
    except ValueError:
        return {"ok": False, "powod": "adres"}
    woj = S.rozpoznaj_wojewodztwo(adres_d["kod_pocztowy"])
    baza = _baza_przykladu(adres_d, woj)
    if baza is None:
        return {"ok": False, "powod": "dom poza bazą miejscowości"}
    b_lat, b_lng, b_nazwa = baza
    miejscowosci = _miejscowosci_wokol(b_lat, b_lng, PRZYKLAD_PROMIEN_KM)
    if len(miejscowosci) < 4:
        miejscowosci = _miejscowosci_wokol(b_lat, b_lng, 2 * PRZYKLAD_PROMIEN_KM)
    miejscowosci = [m for m in miejscowosci if m[0] <= 2 * PRZYKLAD_PROMIEN_KM][:14]
    if not miejscowosci:
        return {"ok": False, "powod": "brak miejscowości w okolicy"}
    # ---- plan wizyt (kafel „Dziś”): prawdziwy planer na wymyślonych sklepach ----
    S.ustaw_tryb_pracy(tryb)
    USTAWIENIA_WEB["plan_godziny"] = 5.5 if tryb == "wieczory" else 8.0
    pozycje = _pozycje_przykladu(miejscowosci, b_nazwa)
    punkty = []
    for poz in pozycje:
        c = S.coords_z_miasta(poz["miasto"])
        punkty.append(S.PunktWizyty("%s — %s" % (poz["siec"], poz["miasto"]), poz["adres"], siec=poz["siec"], lat=c[0], lng=c[1], miasto=poz["miasto"]))
    pb = S.PunktWizyty("Baza (start)", adres_d["adres_caly"], lat=b_lat, lng=b_lng, miasto=b_nazwa)
    plan_s = S.planuj_wizyty(punkty, rok, mies, baza=pb, offline=True)
    plan = _plan_json(plan_s, pb, tryb)
    if not plan["miesiace"] or not plan["miesiace"][0]["dni"]:
        return {"ok": False, "powod": "brak dni planu"}
    m0 = plan["miesiace"][0]; dni = m0["dni"][:4]
    km = round(sum(d["km"] for d in dni), 1); wiz = sum(len(d["wizyty"]) for d in dni)
    plan_pokaz = {"miesiace": [{**m0, "dni": dni, "suma_km": km, "suma_wizyt": wiz}], "suma_km": km, "suma_wizyt": wiz, "bez_pozycji": [],
                  "nierozplanowane": [], "baza": plan["baza"], "cykliczny": False, "tryb": tryb, "pozycje": []}
    # ---- przykładowy miesiąc (kafle kwoty, kalendarza, dnia, dokumentów): prawdziwe trasy, ale BEZ dokumentów PDF ----
    stawka = stawka_dla(bool(p.get("silnik_powyzej_900", True)))
    dni_rob = dni_robocze(rok, mies, tryb, ())
    if not dni_rob:
        return {"ok": False, "powod": "brak dni"}
    maks = S.maks_kwota_miesiaca(len(dni_rob), stawka, limit_dnia=S.MAX_KWOTA_DNIA)
    kwota = float(p.get("kwota") or PRZYKLAD_KWOTA)
    if kwota > 0.8 * maks:
        kwota = round(0.7 * maks, 2)
    if kwota < S.MIN_KWOTA:
        return {"ok": False, "powod": "kwota"}
    S.zeruj_zrodlo_odleglosci()
    _dokladne_z_zapytania([])
    wynik = S.generuj_trasy(kwota, b_nazwa, b_lat, b_lng, woj, dni_rob, PRZYKLAD_PESEL, stawka, None, zajete=None)
    if not wynik:
        return {"ok": False, "powod": "brak tras"}
    zrodlo = S.stan_zrodla_odleglosci()
    posortowane = sorted(wynik, key=lambda d: d.data)
    docs = S._podziel_na_dokumenty(posortowane)
    ms = S.MIESIACE_PL[mies - 1]; plik = "Anna_Przykładowa_%s_%dr" % (ms, rok)
    dokumenty = []
    for nr, dd in enumerate(docs, start=1):
        dokumenty.append({"nr": nr, "plik": "delegacja_%02d_%s.pdf" % (nr, plik), "od": min(d.data.day for d in dd), "do": max(d.data.day for d in dd),
                          "kw": round(sum(float(d.suma) for d in dd), 2), "sieci": _wylosuj_sieci(PRZYKLAD_PESEL, rok, mies, nr)})
    rozl = "rozliczenie_wydatków_%s.pdf" % plik
    wyn = {"ok": True, "folder": "/dokumenty/Rozliczenie_%s" % plik, "pliki": [d["plik"] for d in dokumenty] + [rozl], "dokumenty": dokumenty, "rozliczenie": rozl,
           "dni": [_dzien_json(d, stawka) for d in wynik], "stawka": stawka, "suma": round(sum(d.suma for d in wynik), 2), "zrodlo": zrodlo,
           "niepelna": bool(getattr(wynik, "kwota_niepelna", False)), "za_mala": bool(getattr(wynik, "kwota_za_mala", False)),
           "osiagnieta": float(getattr(wynik, "kwota_osiagnieta", 0.0) or 0.0), "docelowa": float(getattr(wynik, "kwota_docelowa", kwota) or 0.0),
           "dokumentow": S.ile_dokumentow(kwota)}
    return {"ok": True, "okolica": b_nazwa, "miesiac": {"rok": rok, "mies": mies, "params": {"kwota": kwota, "tryb": tryb, "silnik_powyzej_900": bool(p.get("silnik_powyzej_900", True)), "wolne": []}, "wynik": wyn},
            "plan": plan_pokaz}
