// DelegAI — wiedza liczona NA URZĄDZENIU, bez internetu: polskie święta i dni robocze, wschód i zachód słońca, opisy pogody po polsku.
// Czyste funkcje (bez DOM-u i bez sieci) — testy/wiedza_test.js porównuje święta z listą silnika w Pythonie (silnik/pmt_silnik.py: swieta_w_roku),
// a godziny słońca ze znanymi wartościami dla Warszawy. Prognozę pogody (jedyny temat, który wymaga sieci) pobiera okno rozmowy przez skrypt Apps Script.

const dwa = n => String(n).padStart(2, '0');
const isoOd = d => `${d.getUTCFullYear()}-${dwa(d.getUTCMonth() + 1)}-${dwa(d.getUTCDate())}`;
const utc = iso => { const [y, m, d] = iso.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
const plusDni = (d, n) => new Date(d.getTime() + n * 86400000);

/** Data Wielkanocy (algorytm gaussowski — ten sam co w silniku). */
export function wielkanoc(rok) {
  const a = rok % 19, b = Math.floor(rok / 100), c = rok % 100, d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
  const mies = Math.floor((h + l - 7 * m + 114) / 31), dzien = ((h + l - 7 * m + 114) % 31) + 1;
  return new Date(Date.UTC(rok, mies - 1, dzien));
}

export const ROK_WIGILII_WOLNEJ = 2025;      // od 2025 r. 24 grudnia jest dniem wolnym od pracy

/** Dni ustawowo wolne od pracy w roku: Map 'RRRR-MM-DD' → nazwa święta (jak silnik: także Wielkanoc i Zielone Świątki, które i tak są w niedzielę). */
export function swietaPL(rok) {
  const w = wielkanoc(rok), M = new Map(), dodaj = (d, n) => M.set(isoOd(d), n), st = (m, d, n) => dodaj(new Date(Date.UTC(rok, m - 1, d)), n);
  st(1, 1, 'Nowy Rok'); st(1, 6, 'Trzech Króli'); dodaj(w, 'Wielkanoc'); dodaj(plusDni(w, 1), 'Poniedziałek Wielkanocny');
  st(5, 1, 'Święto Pracy'); st(5, 3, 'Święto Konstytucji 3 Maja'); dodaj(plusDni(w, 49), 'Zielone Świątki'); dodaj(plusDni(w, 60), 'Boże Ciało');
  st(8, 15, 'Wniebowzięcie NMP'); st(11, 1, 'Wszystkich Świętych'); st(11, 11, 'Narodowe Święto Niepodległości');
  if (rok >= ROK_WIGILII_WOLNEJ) st(12, 24, 'Wigilia Bożego Narodzenia');
  st(12, 25, 'Boże Narodzenie'); st(12, 26, 'Drugi dzień Bożego Narodzenia');
  return M;
}
export const swietoDnia = iso => swietaPL(Number(iso.slice(0, 4))).get(iso) || '';
/** 0 = poniedziałek … 6 = niedziela. */
export const dzienTygodnia = iso => (utc(iso).getUTCDay() + 6) % 7;
/** Dzień roboczy = poniedziałek–piątek, który nie jest świętem (sobota nie jest świętem, ale też nie jest roboczą). */
export const czyRoboczy = iso => dzienTygodnia(iso) < 5 && !swietoDnia(iso);
/** Dni robocze miesiąca (poniedziałek–piątek bez świąt). */
export function roboczeMiesiaca(rok, mies) {
  let n = 0; for (let d = utc(`${rok}-${dwa(mies)}-01`); d.getUTCMonth() === mies - 1; d = plusDni(d, 1)) if (czyRoboczy(isoOd(d))) n++;
  return n;
}
/** Najbliższe święto od podanego dnia (włącznie), także w przyszłym roku: { iso, nazwa, dni } albo null. */
export function najblizszeSwieto(iso) {
  const rok = Number(iso.slice(0, 4)), L = [...swietaPL(rok), ...swietaPL(rok + 1)].sort((a, b) => a[0].localeCompare(b[0])).find(([d]) => d >= iso);
  return L ? { iso: L[0], nazwa: L[1], dni: Math.round((utc(L[0]) - utc(iso)) / 86400000) } : null;
}
export const roznicaDni = (od, doo) => Math.round((utc(doo) - utc(od)) / 86400000);

/** Wschód i zachód słońca (algorytm NOAA, dokładność ok. 1–2 min) w czasie polskim: { wschod:'HH:MM', zachod:'HH:MM', minW, minZ } albo null (dzień/noc polarna — w Polsce nie zachodzi). */
export function slonce(iso, lat, lng) {
  const d0 = utc(iso), dzienRoku = Math.round((d0 - Date.UTC(d0.getUTCFullYear(), 0, 0)) / 86400000), g = 2 * Math.PI / 365 * (dzienRoku - 1), rad = Math.PI / 180;
  const rownanie = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const dekl = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
  const cosH = Math.cos(90.833 * rad) / (Math.cos(lat * rad) * Math.cos(dekl)) - Math.tan(lat * rad) * Math.tan(dekl);
  if (!(cosH >= -1 && cosH <= 1)) return null;
  const H = Math.acos(cosH) / rad, naCzas = minUtc => {
    const t = new Date(d0.getTime() + minUtc * 60000), cz = new Intl.DateTimeFormat('pl-PL', { timeZone: 'Europe/Warsaw', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(t);
    const [h, m] = cz.split(':').map(Number); return { tekst: `${dwa(h)}:${dwa(m)}`, min: h * 60 + m };
  };
  const w = naCzas(720 - 4 * (lng + H) - rownanie), z = naCzas(720 - 4 * (lng - H) - rownanie);
  return { wschod: w.tekst, zachod: z.tekst, minW: w.min, minZ: z.min };
}
export const naMinuty = hhmm => { const m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || '')); return m ? Number(m[1]) * 60 + Number(m[2]) : null; };

/* ---------------------------- pogoda: opisy po polsku ---------------------------- */
const OPISY = [
  [/thunder/, 'burza'], [/heavysnow/, 'intensywny śnieg'], [/lightsnow/, 'lekki śnieg'], [/snow/, 'śnieg'], [/heavysleet/, 'intensywny deszcz ze śniegiem'], [/lightsleet/, 'lekki deszcz ze śniegiem'],
  [/sleet/, 'deszcz ze śniegiem'], [/heavyrain/, 'ulewny deszcz'], [/lightrain/, 'lekki deszcz'], [/rain/, 'deszcz'], [/fog/, 'mgła'], [/clearsky/, 'bezchmurnie'], [/fair/, 'pogodnie'], [/partlycloudy/, 'częściowe zachmurzenie'], [/cloudy/, 'pochmurno'],
];
export function opisSymbolu(symbol) {
  const s = String(symbol || '').toLowerCase().replace(/(_day|_night|_polartwilight)$/, '');
  const trafiony = OPISY.find(([r]) => r.test(s)); return trafiony ? trafiony[1] : '';
}
const MS_NA_KMH = 3.6;
/** Ostrzeżenia na jazdę z prognozy doby { tmin, tmax, opad, wiatr, symbol } — ostrożnie sformułowane („możliwa”, „uważaj”), bo to prognoza, nie pewność. */
export function ostrzezenia(d) {
  const L = [], sym = String(d.symbol || ''), sniegi = /snow|sleet/.test(sym);
  if (/thunder/.test(sym)) L.push('burza — jedź ostrożnie i unikaj postoju pod drzewami');
  if (sniegi || (d.tmin <= 1 && d.opad >= 0.2)) L.push(d.tmin <= 0 ? 'możliwa gołoledź lub śnieg na drodze — zwolnij i zostaw większy odstęp' : 'przy takiej temperaturze mokra droga może być śliska rano');
  else if (d.tmin <= -8) L.push('duży mróz — sprawdź płyn do spryskiwaczy i akumulator');
  else if (d.tmin <= 0) L.push('rano możliwy przymrozek, droga może być śliska');
  if (d.opad >= 10) L.push('obfity opad — dolicz czas na jazdę');
  if (d.wiatr * MS_NA_KMH >= 50) L.push(`silny wiatr (do ok. ${Math.round(d.wiatr * MS_NA_KMH)} km/h) — uważaj na podmuchy`);
  if (/fog/.test(sym)) L.push('możliwa mgła — jedź wolniej, włącz światła przeciwmgielne');
  return L;
}
