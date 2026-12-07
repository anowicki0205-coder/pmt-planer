// Uruchamia PRAWDZIWY plik apps_script_POPRAWIONY_v2.gs w Node na atrapach usług Google (arkusz, cache, blokada, narzędzia) — żeby sprawdzać backend
// tym samym kodem, który wklejasz do Apps Script, a nie jego przepisaną kopią. Atrapa zapisuje komórki jak arkusz: tekst zaczynający się od = + - @
// zostałby w prawdziwym arkuszu formułą, więc atrapa zgłasza takie komórki (metoda formuly()).
const fs = require('fs'), path = require('path'), vm = require('vm'), crypto = require('crypto');
const SCIEZKA = path.resolve(__dirname, '../../apps_script_POPRAWIONY_v2.gs');
const czyFormula = v => typeof v === 'string' && /^[=+\-@]/.test(v);
// Arkusz trzyma wiodący apostrof jako znacznik „to tekst”, a nie część wartości: getValue(s) oddaje „=…” bez niego (zapisany z powrotem przez setValue(s) byłby formułą).
const odczyt = v => (typeof v === 'string' && v.charAt(0) === "'" ? v.slice(1) : v);

class Zakladka {
  constructor(nazwa) { this.nazwa = nazwa; this.w = []; this.formaty = {}; }
  getLastRow() { return this.w.length; }
  getMaxColumns() { return this.kolumny ?? 26; }      // jak Arkusz: nowa zakładka ma 26 kolumn; test może ustawić 9, by sprawdzić dopisywanie kolumny
  insertColumnsAfter(po, ile) { this.kolumny = (this.kolumny ?? 26) + ile; }
  appendRow(r) { this.w.push(r.slice()); }
  setFrozenRows() {}
  deleteRow(n) { this.w.splice(n - 1, 1); }
  clear() { this.w = []; }
  getDataRange() { const t = this; return { getValues: () => t.w.map(r => r.map(odczyt)) }; }
  getRange(r, c, nr = 1, nc = 1) {
    const t = this;
    const o = {
      getValues: () => { const o = []; for (let i = 0; i < nr; i++) { const x = []; for (let j = 0; j < nc; j++) x.push(odczyt((t.w[r - 1 + i] || [])[c - 1 + j] ?? '')); o.push(x); } return o; },
      getValue: () => odczyt((t.w[r - 1] || [])[c - 1] ?? ''),
      setValues: v => { v.forEach((rz, i) => rz.forEach((x, j) => { t.w[r - 1 + i] = t.w[r - 1 + i] || []; t.w[r - 1 + i][c - 1 + j] = x; })); },
      setValue: x => { t.w[r - 1] = t.w[r - 1] || []; t.w[r - 1][c - 1] = x; return o; },      // jak w Arkuszu: zwraca zakres (łączenie wywołań)
      setFontWeight() { return o; },
      setNumberFormat: f => { t.formaty[r + ',' + c] = f; return o; },
    };
    return o;
  }
}
const sha256hex = s => crypto.createHash('sha256').update(s, 'utf8').digest('hex');
const naBajty = buf => [...buf].map(b => (b > 127 ? b - 256 : b));      // Apps Script oddaje bajty ze znakiem

function zaladuj(opcje = {}) {
  const zak = new Map(), pamiec = new Map(), wlasciwosci = new Map();
  let zegar = opcje.start || Date.now();
  const stan = { zajety: false, zwolnien: 0 };
  // atrapa usługi Maps (Apps Script): droga = linia prosta × 1,25, czas 60 km/h; maps.wyjatek = true symuluje wyczerpany dzienny limit; maps.zwolnieniaPrzyWywolaniu — ile razy zwolniono blokadę w chwili zapytania
  const maps = { wywolania: 0, wyjatek: false, odpowiedz: null, zwolnieniaPrzyWywolaniu: [] };
  // atrapa UrlFetchApp dla prognozy MET Norway (akcja „pogoda”): seria jak w prawdziwym API (co 1 h przez 60 h, dalej co 6 h, 10 dni); met.odpowiedz(lat, lon) → { kod, tresc } zastępuje dane;
  // met.wyjatek = true symuluje wyczerpany limit UrlFetchApp; met.zapytania zbiera adresy i nagłówki, met.zwolnieniaPrzyWywolaniu — czy blokada była już zwolniona
  const met = { zapytania: [], wyjatek: false, odpowiedz: null, zwolnieniaPrzyWywolaniu: [] };
  const seriaMet = (lat, lon) => {
    const t0 = Math.floor(zegar / 3600000) * 3600000, ts = [];
    for (let h = 0; h <= 240; h += h < 60 ? 1 : 6) {
      const czas = t0 + h * 3600000, godz = new Date(czas).getUTCHours(), dzien = Math.floor(h / 24);
      const temp = Math.round((2 - (lat - 50) * 1.5 + 4 * Math.sin((godz - 8) / 24 * 2 * Math.PI) - dzien * 0.8) * 10) / 10, deszcz = dzien % 3 === 1 ? 0.4 : 0;
      const sym = dzien % 3 === 1 ? (temp <= 1 ? 'lightsnow' : 'lightrain') : dzien % 3 === 2 ? 'cloudy' : 'partlycloudy_day';
      const wpis = { time: new Date(czas).toISOString().replace('.000', ''), data: { instant: { details: { air_temperature: temp, wind_speed: 3 + (dzien % 4) * 2.4 } } } };
      if (h < 60) wpis.data.next_1_hours = { summary: { symbol_code: sym }, details: { precipitation_amount: deszcz } };
      wpis.data.next_6_hours = { summary: { symbol_code: sym }, details: { precipitation_amount: deszcz * 6 } };
      ts.push(wpis);
    }
    return { type: 'Feature', geometry: { type: 'Point', coordinates: [lon, lat] }, properties: { timeseries: ts } };
  };
  const odpowiedzMet = z => {
    met.zapytania.push(z); const u = new URL(z.url), lat = Number(u.searchParams.get('lat')), lon = Number(u.searchParams.get('lon'));
    const o = met.odpowiedz ? met.odpowiedz(lat, lon) : { kod: 200, tresc: JSON.stringify(seriaMet(lat, lon)) };
    return { getResponseCode: () => o.kod, getContentText: () => o.tresc };
  };
  const prosta = (a, b) => { const p = Math.PI / 180; return 6371 * Math.hypot((b[1] - a[1]) * p * Math.cos((a[0] + b[0]) * p / 2), (b[0] - a[0]) * p); };      // zajety: tryLock nie dostaje blokady (kolejka dłuższa niż 20 s)
  const arkusz = {
    getSheetByName: n => zak.get(n) || null,
    insertSheet: n => { const z = new Zakladka(n); zak.set(n, z); return z; },
  };
  const ctx = {
    console, Date: class extends Date { constructor(...a) { if (a.length) super(...a); else super(zegar); } static now() { return zegar; } },
    SpreadsheetApp: { getActiveSpreadsheet: () => arkusz },
    Maps: { DirectionFinder: { Mode: { DRIVING: 'DRIVING' } }, newDirectionFinder: () => { const f = {}; f.setOrigin = (la, lo) => { f.o = [la, lo]; return f; }; f.setDestination = (la, lo) => { f.d = [la, lo]; return f; }; f.setMode = () => f;
      f.getDirections = () => { maps.wywolania++; maps.zwolnieniaPrzyWywolaniu.push(stan.zwolnien); if (maps.wyjatek) throw new Error('Service invoked too many times for one day: route.'); if (maps.odpowiedz) return maps.odpowiedz(f.o, f.d);
        const km = prosta(f.o, f.d) * 1.25; return { status: 'OK', routes: [{ legs: [{ distance: { value: km * 1000 }, duration: { value: km / 60 * 3600 } }] }] }; }; return f; } },
    UrlFetchApp: {
      fetchAll: zap => { met.zwolnieniaPrzyWywolaniu.push(stan.zwolnien); if (met.wyjatek) throw new Error('Service invoked too many times for one day: urlfetch.'); return zap.map(odpowiedzMet); },
      fetch: (url, o = {}) => { if (met.wyjatek) throw new Error('Service invoked too many times for one day: urlfetch.'); return odpowiedzMet({ url, ...o }); },
    },
    Logger: { log: () => {} },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: s => ({ tresc: s, setMimeType() { return this; } }) },
    LockService: { getScriptLock: () => ({ tryLock: () => !stan.zajety, releaseLock() { stan.zwolnien++; } }) },
    CacheService: { getScriptCache: () => ({
      get: k => { const e = pamiec.get(k); if (!e) return null; if (e.do < zegar) { pamiec.delete(k); return null; } return e.v; },
      put: (k, v, ttl = 600) => { pamiec.set(k, { v: String(v), do: zegar + ttl * 1000 }); },
      remove: k => { pamiec.delete(k); },
      removeAll: ks => { ks.forEach(k => pamiec.delete(k)); },
    }) },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => wlasciwosci.has(k) ? wlasciwosci.get(k) : null, setProperty: (k, v) => wlasciwosci.set(k, String(v)) }) },
    Utilities: {
      DigestAlgorithm: { SHA_256: 'SHA_256' }, Charset: { UTF_8: 'UTF_8' },
      computeDigest: (alg, tekst) => naBajty(crypto.createHash('sha256').update(tekst, 'utf8').digest()),
      computeHmacSha256Signature: (tekst, klucz) => naBajty(crypto.createHmac('sha256', klucz).update(tekst, 'utf8').digest()),
      formatDate: (d, tz, wz) => { const x = new Date(d.getTime() + 2 * 3600000), p = n => String(n).padStart(2, '0'); return wz.replace('yyyy', x.getUTCFullYear()).replace('MM', p(x.getUTCMonth() + 1)).replace('dd', p(x.getUTCDate())).replace('HH', p(x.getUTCHours())).replace('mm', p(x.getUTCMinutes())); },
      getUuid: () => crypto.randomUUID(),
    },
  };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(SCIEZKA, 'utf8'), ctx, { filename: 'apps_script_POPRAWIONY_v2.gs' });
  const sekret = opcje.sekret || 'SEKRET-TESTOWY';
  vm.runInContext(`SEKRETY_PMT = [${JSON.stringify(sekret)}]; ` + (opcje.podpisObowiazkowy ? 'PODPIS_OBOWIAZKOWY = true;' : ''), ctx);
  if (opcje.ustaw) vm.runInContext(opcje.ustaw, ctx);
  vm.runInContext('inicjalizuj()', ctx);
  const uz = zak.get('Uzytkownicy');
  const dodajUzytkownika = (kod, imie, rejon, wazneDo, telefon, haslo) => {
    const w = new Array(14).fill(''); w[0] = kod; w[1] = imie; w[2] = rejon; w[3] = wazneDo ? new ctx.Date(wazneDo) : ''; w[12] = telefon || ''; w[13] = haslo ? sha256hex(`PMT|${kod}|${haslo}`) : '';
    uz.appendRow(w);
  };
  // haslo: klient podpisuje puls/sesję kluczem pochodnym od hasła (HMAC, klucz = skrót „PMT|kod|hasło”) — jak aplikacja web i program na komputerze
  const podpisz = (d, haslo, hashKlucza) => { const cz = Math.floor(zegar / 1000); const o = { ...d, klucz_czas: cz, wersja: d.wersja ?? '3.24.0' }; const baza = `${o.kod || ''}|${o.akcja || ''}|${cz}`; o.podpis = crypto.createHmac('sha256', sekret).update(baza, 'utf8').digest('hex');
    const klucz = hashKlucza || (haslo ? sha256hex(`PMT|${o.kod}|${haslo}`) : ''); if (klucz) o.podpis_hasla = crypto.createHmac('sha256', klucz).update(baza, 'utf8').digest('hex'); return o; };
  const post = (d, { bezPodpisu = false, haslo = '', hashKlucza = '' } = {}) => { const o = vm.runInContext('doPost', ctx)({ postData: { contents: typeof d === 'string' ? d : JSON.stringify(bezPodpisu ? d : podpisz(d, haslo, hashKlucza)) } }); return JSON.parse(o.tresc); };
  const formuly = () => { const wynik = []; zak.forEach((z, n) => z.w.forEach((r, i) => r.forEach((v, j) => { if (czyFormula(v)) wynik.push(`${n}!R${i + 1}C${j + 1}=${String(v).slice(0, 60)}`); }))); return wynik; };
  return { maps, met, seriaMet, ctx, zak, arkusz, pamiec, post, formuly, dodajUzytkownika, dalej: ms => { zegar += ms; }, blokada: stan, hash: (kod, haslo) => sha256hex(`PMT|${kod}|${haslo}`), uz, wywolaj: kod => vm.runInContext(kod, ctx), get: n => zak.get(n) };
}
module.exports = { zaladuj, SCIEZKA, czyFormula, istnieje: () => fs.existsSync(SCIEZKA) };
