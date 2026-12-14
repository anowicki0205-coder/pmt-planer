// Zamiennik backendu Apps Script do testów: te same reguły co apps_script_POPRAWIONY_v2.gs (logowanie, puls, sesja, zmiana i reset hasła,
// podpis HMAC, limity prób resetu). Prawdziwego Google nie wołamy — test przechwytuje zapytania przeglądarki i odpowiada stąd.
const crypto = require('crypto');
const hash = (kod, haslo) => crypto.createHash('sha256').update(`PMT|${kod}|${haslo}`).digest('hex');
const dwa = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${dwa(d.getMonth() + 1)}-${dwa(d.getDate())}`;

class BackendMock {
  constructor(opcje = {}) {
    this.sekrety = opcje.sekrety || ['SEKRET-TESTOWY'];
    this.podpisObowiazkowy = !!opcje.podpisObowiazkowy;
    this.opoznienieMs = opcje.opoznienieMs || 0;
    this.martwy = false;                       // symulacja braku sieci / niedostępnego serwera
    this.uzytkownicy = opcje.uzytkownicy || {
      '12345': { imie: 'Jan Testowy', telefon: '600100200', hash: hash('12345', 'haslo123'), wazne_do: '2099-12-31' },
      '22222': { imie: 'Anna Nowa', telefon: '501502503', hash: '', wazne_do: '2099-12-31' },
      '33333': { imie: 'Ewa Wygasla', telefon: '700800900', hash: hash('33333', 'haslo123'), wazne_do: '2020-01-01' },
    };
    this.paczka = opcje.paczka || null;           // wysyłka dokumentów, ustawiana przez administratora w zakładce „Ustawienia” arkusza: { haslo, wazne_do, adres, format? }
    this.administratorzy = opcje.administratorzy || [];      // jak „Ustawienia” → administratorzy w .gs
    this.pobraniaHasla = 0;
    this.log = []; this.sesje = []; this.pulsy = []; this.proby = {};
  }
  podpisPoprawny(d) {
    const czas = Number(d.klucz_czas || 0); if (!czas || Math.abs(Date.now() / 1000 - czas) > 600) return false;
    const baza = `${d.kod || ''}|${d.akcja || ''}|${czas}`, podany = String(d.podpis || ''); if (!podany) return false;
    return this.sekrety.some(s => crypto.createHmac('sha256', s).update(baza).digest('hex') === podany);
  }
  /** Jak _podpisHaslaOk w .gs: HMAC kluczem = skrót hasła konta (kolumna „Haslo hash”); konto bez hasła nie ma klucza. */
  hasloOk(d, u) {
    const czas = Number(d.klucz_czas || 0); if (!u.hash || !czas || Math.abs(Date.now() / 1000 - czas) > 600) return false;
    return crypto.createHmac('sha256', u.hash).update(`${d.kod || ''}|${d.akcja || ''}|${czas}`).digest('hex') === String(d.podpis_hasla || '');
  }
  /** Jak hasloPaczki w .gs: tylko konto z podpisem swojego hasła i ważną sesją; hasło i termin ustawia administrator; po terminie hasła nie ma w odpowiedzi. */
  hasloPaczki(d) {
    const u = this.uzytkownicy[String(d.kod || '')];
    if (!u || !this.hasloOk(d, u)) { this.zapisz(String(d.kod || '?'), 'haslo_paczki_odmowa'); return { status: 'odmowa' }; }
    if (u.wazne_do < iso(new Date())) return { status: 'wygasla' };
    const p = this.paczka; if (!p || !String(p.haslo || '').trim() || !p.wazne_do || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(p.adres || '').trim())) return { status: 'brak' };
    if (p.wazne_do < iso(new Date())) return { status: 'wygaslo', wazne_do: p.wazne_do };
    this.pobraniaHasla++; this.zapisz(String(d.kod), 'haslo_paczki', `wazne do ${p.wazne_do}`);
    return Object.assign({ status: 'ok', haslo: String(p.haslo).trim(), wazne_do: p.wazne_do, adres: String(p.adres).trim() }, p.format ? { format: p.format } : {});      // format: szyfr paczki („klasyczny” albo „aes”) — brak pola = jak starszy skrypt
  }
  /** Jak obsluzMiejscowosci w .gs: podpis hasłem, jeden wpis na osobę i miesiąc (zapisz zastępuje, zwolnij usuwa), pobierz liczy cudze wpisy. */
  miejscowosci(d) {
    const kod = String(d.kod || ''), u = this.uzytkownicy[kod]; this.rejestr = this.rejestr || {};
    this.zapytaniaRejestru = (this.zapytaniaRejestru || []).concat([{ op: d.op, kod, miesiac: d.miesiac }]);
    if (!u || !this.hasloOk(d, u)) { this.zapisz(kod || '?', 'miejscowosci_odmowa'); return { status: 'odmowa' }; }
    if (u.wazne_do < iso(new Date())) return { status: 'wygasla' };
    if (this.rejestrBlad) return { status: 'blad', opis: 'Serwer zajety — sprobuj ponownie za chwile' };
    const m = String(d.miesiac || ''); if (!/^20\d\d(0[1-9]|1[0-2])$/.test(m)) return { status: 'blad', opis: 'Nieprawidlowy miesiac' };
    const klucz = `${m}|${kod}`;
    if (d.op === 'pobierz') { const zajete = {}; let osob = 0; for (const [k, lista] of Object.entries(this.rejestr)) { const [mm, kk] = k.split('|'); if (mm !== m || kk === kod) continue; osob++; for (const n of lista) zajete[n] = (zajete[n] || 0) + 1; } return { status: 'ok', zajete, osob }; }
    if (d.op === 'zwolnij') { delete this.rejestr[klucz]; return { status: 'ok' }; }
    if (d.op === 'zapisz') { if (!Array.isArray(d.miejscowosci) || d.miejscowosci.length > 250) return { status: 'blad', opis: 'Za duzo miejscowosci' }; this.rejestr[klucz] = [...new Set(d.miejscowosci.map(String))]; return { status: 'ok', zapisano: this.rejestr[klucz].length }; }
    return { status: 'blad', opis: 'Nieznana operacja' };
  }
  /** Jak obsluzZlozono w .gs: podpis hasłem, jeden wpis na osobę i miesiąc (zloz zastępuje i zwiększa „razy”, cofnij zmienia status); this.zlozone[„RRRRMM|kod”] = wpis; this.zapytaniaZlozono zbiera zgłoszenia. */
  zlozono(d) {
    const kod = String(d.kod || ''), u = this.uzytkownicy[kod]; this.zlozone = this.zlozone || {};
    this.zapytaniaZlozono = (this.zapytaniaZlozono || []).concat([{ op: d.op, kod, miesiac: d.miesiac, liczba: d.liczba, skrot: d.skrot, sposob: d.sposob, sposob_podpisu: d.sposob_podpisu, pola: Object.keys(d).sort().join(',') }]);
    if (!u || !this.hasloOk(d, u)) { this.zapisz(kod || '?', 'zlozono_odmowa'); return { status: 'odmowa' }; }
    if (u.wazne_do < iso(new Date())) return { status: 'wygasla' };
    if (this.zlozonoBlad) return { status: 'blad', opis: 'Serwer zajety — sprobuj ponownie za chwile' };
    if (this.zlozonoNieznana) return { status: 'blad', opis: 'Nieznana akcja' };      // starszy skrypt bez akcji „zlozono” (albo nowy wklejony bez „Wdróż → Nowa wersja”)
    const m = String(d.miesiac || ''); if (!/^20\d\d(0[1-9]|1[0-2])$/.test(m)) return { status: 'blad', opis: 'Nieprawidlowy miesiac' };
    const klucz = `${m}|${kod}`, w = this.zlozone[klucz];
    if (d.op === 'cofnij') { if (w) w.status = 'cofnieto'; return { status: 'ok' }; }
    if (d.op === 'zloz') {
      if (!(Number(d.liczba) >= 1 && Number(d.liczba) <= 60)) return { status: 'blad', opis: 'Nieprawidlowa liczba plikow' };
      if (!/^[0-9a-f]{64}$/.test(String(d.skrot || ''))) return { status: 'blad', opis: 'Nieprawidlowy skrot' };
      if (!['folder', 'poczta', 'outlook', 'pulpit', 'telefon', 'plik'].includes(d.sposob)) return { status: 'blad', opis: 'Nieprawidlowy sposob' };
      const razy = w ? w.razy + 1 : 1; this.zlozone[klucz] = { miesiac: m, kod, imie: u.imie, liczba: Number(d.liczba), skrot: d.skrot, sposob: d.sposob, razy, status: 'zlozono' }; return { status: 'ok', razy };
    }
    return { status: 'blad', opis: 'Nieznana operacja' };
  }
  /** Jak obsluzDroge w .gs: podpis hasłem, współrzędne w Polsce, do 60 par; droga = linia prosta × 1,2 (atrapa Google); this.zapytaniaDrog zbiera pary do sprawdzenia w teście. */
  droga(d) {
    const kod = String(d.kod || ''), u = this.uzytkownicy[kod];
    if (!u || !this.hasloOk(d, u)) { this.zapisz(kod || '?', 'droga_odmowa'); return { status: 'odmowa' }; }
    if (u.wazne_do < iso(new Date())) return { status: 'wygasla' };
    if (this.drogaBlad) return { status: 'blad', opis: 'Serwer zajety — sprobuj ponownie za chwile' };
    const pary = d.pary; if (!Array.isArray(pary) || pary.length < 1 || pary.length > 60) return { status: 'blad', opis: 'Nieprawidlowa liczba par' };
    const wPl = (la, lo) => typeof la === 'number' && typeof lo === 'number' && la >= 48.8 && la <= 55.2 && lo >= 13.9 && lo <= 24.4;
    if (pary.some(p => !Array.isArray(p) || p.length !== 4 || !wPl(p[0], p[1]) || !wPl(p[2], p[3]))) return { status: 'blad', opis: 'Nieprawidlowe wspolrzedne' };
    this.zapytaniaDrog = (this.zapytaniaDrog || []).concat(pary.map(p => ({ kod, para: p })));
    const prosta = p => { const r = Math.PI / 180; return 6371 * Math.hypot((p[3] - p[1]) * r * Math.cos((p[0] + p[2]) * r / 2), (p[2] - p[0]) * r); };
    if (this.drogaLimit) return { status: 'ok', wyniki: pary.map(() => null), limit: true };
    return { status: 'ok', wyniki: pary.map(p => { const km = prosta(p) * 1.2; return { km: Math.round(km * 10) / 10, min: Math.round(km) }; }), limit: false };
  }
  /** Jak obsluzPogode w .gs: podpis hasłem, punkty w Polsce, do 12; prognoza = przewidywalna atrapa na 10 dni od dziś (doba czasu lokalnego).
   *  this.pogodaNieznana = true udaje stary skrypt bez tej akcji („Nieznana akcja”), this.pogodaLimit — wyczerpany limit; this.zapytaniaPogody zbiera punkty. */
  pogoda(d) {
    if (this.pogodaNieznana) return { status: 'blad', opis: 'Nieznana akcja' };
    const kod = String(d.kod || ''), u = this.uzytkownicy[kod];
    if (!u || !this.hasloOk(d, u)) { this.zapisz(kod || '?', 'pogoda_odmowa'); return { status: 'odmowa' }; }
    if (u.wazne_do < iso(new Date())) return { status: 'wygasla' };
    const punkty = d.punkty; if (!Array.isArray(punkty) || punkty.length < 1 || punkty.length > 12) return { status: 'blad', opis: 'Nieprawidlowa liczba punktow' };
    const wPl = (la, lo) => typeof la === 'number' && typeof lo === 'number' && la >= 48.8 && la <= 55.2 && lo >= 13.9 && lo <= 24.4;
    if (punkty.some(p => !Array.isArray(p) || p.length !== 2 || !wPl(p[0], p[1]))) return { status: 'blad', opis: 'Nieprawidlowe wspolrzedne' };
    this.zapytaniaPogody = (this.zapytaniaPogody || []).concat(punkty.map(p => ({ kod, punkt: p })));
    this.polaPogody = (this.polaPogody || []).concat([Object.keys(d).sort().join(',')]);      // jakie pola przyszły w zapytaniu (test: żadnej treści pytania ani adresu)
    if (this.pogodaLimit) return { status: 'ok', punkty: punkty.map(() => null), limit: true, zrodlo: 'MET Norway' };
    const SYM = ['partlycloudy', 'lightsnow', 'cloudy', 'rain', 'fair', 'sleet', 'fog', 'clearsky', 'heavysnow', 'lightrain'];
    const dzis = this.dzisTestu ? new Date(this.dzisTestu) : new Date(); dzis.setHours(12, 0, 0, 0);      // dzisTestu: ta sama data, co w przeglądarce testowej (PMT_DZIEN), gdy różni się od daty maszyny
    return { status: 'ok', limit: false, zrodlo: 'MET Norway', punkty: punkty.map(p => ({ dni: Array.from({ length: 10 }, (_, i) => {
      const x = new Date(dzis); x.setDate(x.getDate() + i); const t = Math.round(3 - (p[0] - 50) * 2 - i % 4), sym = SYM[i % SYM.length];
      return { data: iso(x), tmin: t - 3, tmax: t + 2, opad: /snow|rain|sleet/.test(sym) ? 2.4 + i % 3 : 0, wiatr: i === 3 ? 14 : 4 + i % 3, symbol: sym };
    }) })) };
  }
  zapisz(kod, zdarzenie, szczegoly = '') { this.log.push({ kod, zdarzenie, szczegoly }); }
  /** Jak _json w .gs: każda odpowiedź niesie czas serwera. */
  obsluz(tekst) { const o = this.obsluzAkcje(tekst); if (o && typeof o === 'object') o.czas_serwera = Math.floor(Date.now() / 1000); return o; }
  obsluzAkcje(tekst) {
    let d; try { d = JSON.parse(tekst || '{}'); } catch (e) { return { status: 'blad', opis: String(e) }; }
    if (!this.podpisPoprawny(d)) {
      if (this.podpisObowiazkowy) return { status: 'blad', opis: 'odmowa' };
      this.zapisz(String(d.kod || '?'), 'podpis_zly', `akcja ${d.akcja}`);
    }
    switch (d.akcja) {
      case 'logowanie': return this.logowanie(d);
      case 'puls': return this.puls(d);
      case 'sesja': { const u = this.uzytkownicy[String(d.kod || '')]; if (u && this.hasloOk(d, u)) this.sesje.push(d); else this.sesjeOdrzucone = (this.sesjeOdrzucone || 0) + 1; return { status: 'ok' }; }
      case 'zmien_haslo': return this.zmienHaslo(d);
      case 'reset_hasla': return this.reset(d);
      case 'haslo_paczki': return this.hasloPaczki(d);
      case 'miejscowosci': return this.miejscowosci(d);
      case 'droga': return this.droga(d);
      case 'pogoda': return this.pogoda(d);
      case 'zlozono': return this.zlozono(d);
      default: return { status: 'blad', opis: 'Nieznana akcja' };
    }
  }
  logowanie(d) {
    const kod = String(d.kod || '').trim(); if (!/^\d{5}$/.test(kod)) return { status: 'blad', opis: 'Kod musi miec 5 cyfr' };
    const haslo = String(d.haslo || d.telefon || '').trim(); if (!haslo) return { status: 'blad', opis: 'Podaj haslo albo numer telefonu' };
    const tel = haslo.replace(/\D/g, ''), u = this.uzytkownicy[kod]; if (!u) return { status: 'blad', opis: 'Nie znaleziono takiego kodu' };
    const telBaza = (u.telefon || '').replace(/\D/g, '');
    const haslem = u.hash && hash(kod, haslo) === u.hash, telefonem = !u.hash && telBaza && tel.length >= 9 && telBaza.slice(-9) === tel.slice(-9);
    if (!haslem && !telefonem) {
      return { status: 'blad', opis: u.hash ? 'Nieprawidlowe haslo. Jesli go nie pamietasz, uzyj „Nie pamietam hasla” (numer telefonu z kartoteki sluzy do resetu hasla).' : 'Nieprawidlowy numer telefonu' };      // jak .gs: telefon na koncie z hasłem = ten sam komunikat co złe hasło
    }
    this.zapisz(kod, 'logowanie_' + (d.zrodlo || 'www'), haslem ? 'OK (haslo)' : 'OK (telefon)');
    return { status: 'ok', imie: u.imie, przez: haslem ? 'haslo' : 'telefon' };
  }
  puls(d) {
    const kod = String(d.kod || '').trim(); if (!/^\d{5}$/.test(kod)) return { status: 'zly_kod' };
    const u = this.uzytkownicy[kod]; if (!u) return { status: 'zly_kod' };
    const pelne = this.hasloOk(d, u);
    if (pelne) this.pulsy.push({ kod, uruchomienia: d.uruchomienia, dokumenty: d.dokumenty, minuty: d.minuty, system: d.system }); else this.pulsyBezHasla = (this.pulsyBezHasla || 0) + 1;
    const dzis = iso(new Date()), status = u.wazne_do && u.wazne_do >= dzis ? 'ok' : 'wygasla';
    return pelne ? { status, imie: u.imie, rejon: u.rejon || '', wazne_do: u.wazne_do || '', nieobecnosci: [], admin: status === 'ok' && this.administratorzy.includes(kod), pelne: true } : { status, imie: '', rejon: '', wazne_do: u.wazne_do || '', nieobecnosci: [], pelne: false };
  }
  zmienHaslo(d) {
    const kod = String(d.kod || '').trim(), stare = String(d.stare_haslo || '').trim(), nowe = String(d.nowe_haslo || '').trim();
    if (!stare) return { status: 'blad', opis: 'Podaj dotychczasowe haslo albo telefon' };
    if (nowe.length < 6) return { status: 'blad', opis: 'Nowe haslo: min. 6 znakow' };
    const u = this.uzytkownicy[kod]; if (!u) return { status: 'blad', opis: 'Nie znaleziono takiego kodu' };
    const telBaza = (u.telefon || '').replace(/\D/g, ''), st = stare.replace(/\D/g, '');
    const telPasuje = telBaza && st.length >= 9 && telBaza.slice(-9) === st.slice(-9);
    const haslem = u.hash && hash(kod, stare) === u.hash, telefonem = !u.hash && telPasuje;
    if (!haslem && !telefonem) { this.zapisz(kod, 'zmiana_hasla', 'ODRZUCONA'); return { status: 'blad', opis: u.hash ? 'Dotychczasowe haslo nie pasuje (jesli go nie pamietasz, uzyj „Nie pamietam hasla” w oknie logowania)' : 'Numer telefonu nie zgadza sie z kartoteka' }; }
    u.hash = hash(kod, nowe); this.zapisz(kod, 'zmiana_hasla', 'OK'); return { status: 'ok' };
  }
  reset(d) {
    const kod = String(d.kod || '').trim(), tel = String(d.telefon || '').replace(/\D/g, '');
    this.proby[kod] = (this.proby[kod] || 0) + 1;
    if (this.proby[kod] > 5) { this.zapisz(kod, 'reset_hasla', 'ODRZUCONA (za duzo prob)'); return { status: 'blad', opis: 'Za duzo prob resetu — sprobuj za godzine' }; }
    const u = this.uzytkownicy[kod]; if (!u) return { status: 'blad', opis: 'Nie znaleziono takiego kodu' };
    const telBaza = (u.telefon || '').replace(/\D/g, '');
    if (!telBaza) return { status: 'blad', opis: 'Konto nie ma telefonu w kartotece — zglos sie do administratora' };
    if (tel.length < 9 || telBaza.slice(-9) !== tel.slice(-9)) { this.zapisz(kod, 'reset_hasla', 'ODRZUCONA (zly telefon)'); return { status: 'blad', opis: 'Numer telefonu nie zgadza sie z kartoteka' }; }
    u.hash = ''; this.zapisz(kod, 'reset_hasla', 'OK'); return { status: 'ok', opis: 'Haslo skasowane.' };
  }
  /* podpięcie do strony Playwright */
  async podepnij(kontekst) {
    await kontekst.route(/^https:\/\/script\.google\.com\//, async r => {
      const q = r.request(), cors = { 'access-control-allow-origin': '*' };
      if (this.martwy) return r.abort('internetdisconnected');
      if (this.cors && q.method() === 'POST') return r.abort('failed');            // serwer osiągalny, ale odpowiedź zablokowana (CORS)
      if (this.opoznienieMs) await new Promise(ok => setTimeout(ok, this.opoznienieMs));
      if (q.method() !== 'POST') return r.fulfill({ status: 200, headers: cors, contentType: 'application/json', body: JSON.stringify({ status: 'ok', opis: 'PMT backend dziala (mock)' }) });
      return r.fulfill({ status: 200, headers: cors, contentType: 'application/json', body: JSON.stringify(this.obsluz(q.postData())) });
    });
  }
}
module.exports = { BackendMock, hash };
