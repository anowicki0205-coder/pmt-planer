// PMT Planer (web) — dźwięki: krótkie efekty (podkładu muzycznego już nie ma — usunięty 28.11 na prośbę właściciela: stale zużywał ok. 12 punktów procentowych rdzenia).
// WSZYSTKO jest wytwarzane w przeglądarce (Web Audio API): żadnych plików dźwiękowych, żadnych licencji, działa offline i nie dokłada nic do pobierania.
// Przeglądarki odtwarzają dźwięk dopiero po geście użytkownika (kliknięcie, klawisz), dlatego kontekst audio powstaje przy pierwszym takim geście.
//
// Dwie części:
//   1) czysta synteza — zbudujEfekt(), nutaPunktu(): przyjmują dowolny kontekst (także OfflineAudioContext), dzięki czemu testy renderują dźwięk do liczb i sprawdzają ciszę/przesterowanie;
//   2) sterowanie — obiekt „dzwiek”: ustawienia na urządzeniu (pmt-ui-dzwiek: efekty, domyślnie włączone; pmt-ui-glosnosc: głośność), przycisk głośnika w nagłówku i w menu konta. Kontekst audio powstaje przy pierwszym geście użytkownika (wcześniej przeglądarka blokuje dźwięk).
// Moduł nie robi nic przy samym imporcie (bezpieczny w teście w Node): wszystko startuje w dzwiek.init().

const mid = n => 440 * Math.pow(2, (n - 69) / 12);      // numer nuty MIDI → częstotliwość
const SZUM = new WeakMap();
function szumBufor(c) {
  let b = SZUM.get(c);
  if (!b) { const n = Math.floor(c.sampleRate * 1.2); b = c.createBuffer(1, n, c.sampleRate); const d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; SZUM.set(c, b); }
  return b;
}

/** Jeden ton: obwiednia (szybki narost, wykładniczy zanik), opcjonalny przesuw wysokości i filtr. */
function ton(c, wyj, { t, f, f2, d, g = .1, a = .005, typ = 'sine', filtr, vib }) {
  const o = c.createOscillator(), v = c.createGain();
  o.type = typ; o.frequency.setValueAtTime(f, t); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + d);
  if (vib) { const l = c.createOscillator(), lg = c.createGain(); l.frequency.value = vib.hz; lg.gain.value = vib.cent; l.connect(lg); lg.connect(o.detune); l.start(t); l.stop(t + d + .03); }      // delikatne vibrato (w centach)
  v.gain.setValueAtTime(0.0001, t); v.gain.exponentialRampToValueAtTime(g, t + a); v.gain.exponentialRampToValueAtTime(0.0001, t + d);
  o.connect(v); let out = v;
  if (filtr) { const bq = c.createBiquadFilter(); bq.type = filtr.typ || 'lowpass'; bq.frequency.setValueAtTime(filtr.f, t); if (filtr.f2) bq.frequency.exponentialRampToValueAtTime(filtr.f2, t + d); bq.Q.value = filtr.q || .7; v.connect(bq); out = bq; }
  out.connect(wyj); o.start(t); o.stop(t + d + .03);
}
/** Szum przepuszczony przez filtr (świst, uderzenie werbla, talerz). */
function szum(c, wyj, { t, d, g = .05, f = 2000, f2, q = 1, typ = 'bandpass', a = .004 }) {
  const s = c.createBufferSource(), bq = c.createBiquadFilter(), v = c.createGain();
  s.buffer = szumBufor(c); bq.type = typ; bq.frequency.setValueAtTime(f, t); if (f2) bq.frequency.exponentialRampToValueAtTime(f2, t + d); bq.Q.value = q;
  v.gain.setValueAtTime(0.0001, t); v.gain.exponentialRampToValueAtTime(g, t + a); v.gain.exponentialRampToValueAtTime(0.0001, t + d);
  s.connect(bq); bq.connect(v); v.connect(wyj); s.start(t, Math.random() * .1); s.stop(t + d + .03);
}
/** Dzwonek: dźwięk zasadniczy plus dwa nieharmoniczne alikwoty, które zanikają szybciej — jak szklane uderzenie. */
function dzwonek(c, wyj, t, n, { g = .08, d = .6 } = {}) {
  const f = mid(n);
  [[1, 1, 1], [2.756, .26, .5], [5.4, .09, .28]].forEach(([m, a, k]) => ton(c, wyj, { t, f: f * m, d: d * k + .05, g: g * a, a: .004 }));
}
const arpeg = (c, w, t, nuty, krok, g, d) => nuty.forEach((n, i) => dzwonek(c, w, t + i * krok, n, { g, d }));

/* ------------------------------ efekty ------------------------------ */
export const EFEKTY = {
  klik: (c, w, t) => { ton(c, w, { t, f: 2100, f2: 1500, d: .035, g: .03, a: .002, typ: 'triangle' }); return .06; },
  okno: (c, w, t) => { ton(c, w, { t, f: 420, f2: 840, d: .16, g: .05, a: .01 }); dzwonek(c, w, t + .07, 84, { g: .04, d: .3 }); return .45; },
  'okno-zam': (c, w, t) => { ton(c, w, { t, f: 760, f2: 380, d: .13, g: .045, a: .006 }); return .2; },
  motyw: (c, w, t) => { szum(c, w, { t, d: .3, g: .07, f: 500, f2: 3200, q: 1.4 }); dzwonek(c, w, t + .12, 88, { g: .035, d: .35 }); return .55; },
  ok: (c, w, t) => { dzwonek(c, w, t, 76, { g: .1, d: .55 }); dzwonek(c, w, t + .09, 83, { g: .09, d: .7 }); return .9; },      // E5 → H5: „sprawdzone”
  zle: (c, w, t) => { ton(c, w, { t, f: 233, f2: 175, d: .26, g: .1, a: .01, typ: 'triangle', filtr: { typ: 'lowpass', f: 900 } }); return .35; },
  wszystkie: (c, w, t) => { arpeg(c, w, t, [69, 72, 76, 81, 84, 88], .075, .08, .7); dzwonek(c, w, t + .5, 93, { g: .035, d: .9 }); return 1.5; },      // wszystkie dokumenty podpisane
  wyslano: (c, w, t) => { szum(c, w, { t, d: .26, g: .06, f: 700, f2: 4200, q: 1.2 }); dzwonek(c, w, t + .17, 79, { g: .09, d: .6 }); dzwonek(c, w, t + .28, 86, { g: .09, d: .85 }); return 1.2; },
  'gen-start': (c, w, t) => {
    ton(c, w, { t, f: 98, f2: 392, d: .55, g: .05, a: .04, typ: 'sawtooth', filtr: { typ: 'lowpass', f: 300, f2: 2600, q: 2 } });
    ton(c, w, { t, f: 49, f2: 196, d: .55, g: .09, a: .04 }); szum(c, w, { t: t + .1, d: .45, g: .025, f: 1500, f2: 7000, q: .8, typ: 'highpass' }); return .65;
  },
  'gen-koniec': (c, w, t) => { arpeg(c, w, t, [72, 76, 79, 84, 88, 91, 96], .09, .065, .8); [72, 79, 84].forEach(n => dzwonek(c, w, t + .75, n, { g: .045, d: 1.2 })); return 2.1; },
  odhacz: (c, w, t) => { ton(c, w, { t, f: 784, d: .15, g: .09, a: .003 }); ton(c, w, { t, f: 1568, d: .07, g: .03, a: .002 }); return .22; },
  'odhacz-wyl': (c, w, t) => { ton(c, w, { t, f: 523, f2: 392, d: .11, g: .05, a: .004, typ: 'triangle' }); return .16; }
};
/** Planuje efekt na kontekście c, w węźle wyj, od chwili t. Zwraca czas trwania w sekundach (0 = nieznany efekt). */
export function zbudujEfekt(c, wyj, nazwa, t) { const f = EFEKTY[nazwa]; return f ? f(c, wyj, t) : 0; }

/* ------------------------------ tor wyjściowy: pogłos, kompresor ------------------------------ */
/** Syntetyczna odpowiedź impulsowa małej sali (stereo, ok. 1,9 s): szum, który zanika wykładniczo i z czasem ciemnieje (powietrze tłumi wysokie tony). */
function odpowiedzImpulsowa(c, sek = 1.9) {
  const sr = c.sampleRate, n = Math.floor(sr * sek), b = c.createBuffer(2, n, sr), wstep = Math.floor(sr * .012);
  for (let ch = 0; ch < 2; ch++) {
    const d = b.getChannelData(ch); let lp = 0;
    for (let i = wstep; i < n; i++) { const t = (i - wstep) / sr, a = .22 + .78 * Math.exp(-t / .45); lp += a * ((Math.random() * 2 - 1) * Math.exp(-t / .42) - lp); d[i] = lp; }
  }
  return b;
}
/** Wspólny tor wyjściowy (używa go aplikacja i renderowanie próbek do testów oraz odsłuchu — dzięki temu brzmią tak samo):
 *  efekty (ef — bez pogłosu, efR — z pogłosem) → wzmocnienie 0,8 → kompresor → cel. */
export function zbudujTor(c, cel) {
  const master = c.createGain(); master.gain.value = .8;
  const k = c.createDynamicsCompressor(); k.threshold.value = -20; k.knee.value = 12; k.ratio.value = 4; k.attack.value = .004; k.release.value = .2;
  const lim = c.createDynamicsCompressor(); lim.threshold.value = -3; lim.knee.value = 0; lim.ratio.value = 20; lim.attack.value = .002; lim.release.value = .09;      // zabezpieczenie przed przesterowaniem (limiter)
  master.connect(k); k.connect(lim); lim.connect(cel);
  const ef = c.createGain(); ef.connect(master);
  const conv = c.createConvolver(); conv.buffer = odpowiedzImpulsowa(c); const pogWyj = c.createGain(); pogWyj.gain.value = 3; conv.connect(pogWyj); pogWyj.connect(master);      // splot z odpowiedzią impulsową jest znormalizowany, więc sam z siebie wychodzi bardzo cicho — stąd duże wzmocnienie powrotu
  const efR = c.createGain(); efR.connect(master); const efWysylka = c.createGain(); efWysylka.gain.value = 1; efR.connect(efWysylka); efWysylka.connect(conv);
  return { master, ef, efR };
}
const Z_POGLOSEM = new Set(['okno', 'okno-zam', 'motyw', 'ok', 'wszystkie', 'wyslano', 'gen-start', 'gen-koniec', 'punkt']);      // dzwonki i „ruchy okien”; klik, odhaczenie i błąd zostają suche
/** Do której magistrali tora trafia efekt: z pogłosem (dzwonki, okna) albo suchej (klik, odhaczenie, błąd). */
export const magistralaEfektu = (tor, nazwa) => (Z_POGLOSEM.has(nazwa) ? tor.efR : tor.ef);

/* ------------------------------ nuty punktów trasy (pokaz generowania) ------------------------------ */
const Am = { baz: 45, ton: [57, 60, 64] };      // z tonów akordu Am zbudowana jest „drabinka” nut kolejnych punktów trasy
export const ODSTEP_PUNKTOW = 60 / 96 / 2;      // s: minimalny odstęp między nutami kolejnych punktów (dawna ósemka przy 96 BPM, 0,3125 s) — kilka punktów zgłoszonych naraz brzmi jak arpeggio
export const PUNKTOW_TRASY = 7;      // tyle kropek zapala się w pokazie generowania (js/widowisko.js)
/** Dźwięk jednego punktu trasy podczas generowania: dzwonek z tonów akordu Am. Kolejne punkty brzmią wyżej (linia wznosi się przez trzy oktawy akordu), ostatni — jasno i najdłużej.
 *  Zwraca czas trwania w sekundach. */
export function nutaPunktu(c, wyj, t, i, ak = Am) {
  const tony = [0, 1, 2].map(k => ak.ton[k] + 12).concat([0, 1, 2].map(k => ak.ton[k] + 24), [ak.ton[0] + 36]);
  const n = tony[Math.max(0, Math.min(i, tony.length - 1))], ostatni = i >= tony.length - 1;
  dzwonek(c, wyj, t, n, { g: ostatni ? .085 : .07, d: ostatni ? .95 : .5 });
  ton(c, wyj, { t, f: mid(n - 12), d: .09, g: .018, a: .003, typ: 'triangle' });      // miękki „stuk” oktawę niżej: nuta ma wyraźny atak także na małych głośnikach
  return ostatni ? 1.1 : .6;
}
/* ------------------------------ sterowanie ------------------------------ */
const KLUCZ_EFEKTY = 'pmt-ui-dzwiek', KLUCZ_GLOSNOSC = 'pmt-ui-glosnosc', STARE_KLUCZE_MUZYKI = ['pmt-ui-muzyka', 'pmt-ui-muzyka-info'];      // klucze po usuniętym podkładzie: czyszczone przy starcie
const GLOSNOSC_DOMYSLNA = 70, GLOSNOSC_MAX = 100;      // suwak 0–100%; 70% = poziom wzorcowy (wzmocnienie 0,8), 100% to ok. +3 dB (limiter pilnuje przesterowania)
const BEZ_KLIKU = '.p-znak,[data-zamknij],.ark-zam,#motyw,[data-motyw],#dzwiek,[data-dzwiek]';      // te elementy mają własny dźwięk albo działają cicho
const KLIKALNE = 'button,[role="button"],a.przycisk,label.przycisk,[data-akcja]';
const ODSTEP_MS = { klik: 45, okno: 120, 'okno-zam': 120, odhacz: 60, 'odhacz-wyl': 60, ok: 220, zle: 220 };      // ten sam efekt nie częściej niż co tyle ms (kilka naraz brzmi jak szum)
const odczyt = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
const zapis = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* bez pamięci przeglądarki ustawienie obowiązuje do zamknięcia karty */ } };

function utworz() {
  let doc = null, c = null, tor = null, ostatniPunkt = 0, init = false;
  let efektyWl = odczyt(KLUCZ_EFEKTY) !== '0';      // domyślnie włączone: wyłącza ten, kto je sam wyłączył
  let glosnosc = (() => { const v = Number(odczyt(KLUCZ_GLOSNOSC)); return odczyt(KLUCZ_GLOSNOSC) !== null && Number.isFinite(v) ? Math.max(0, Math.min(GLOSNOSC_MAX, Math.round(v))) : GLOSNOSC_DOMYSLNA; })();
  const wzmocnienieGlowne = () => .8 * glosnosc / GLOSNOSC_DOMYSLNA;
  const log = [], licznik = {}, ostatnio = {}, sluchacze = [];
  const AC = typeof window !== 'undefined' ? (window.AudioContext || window.webkitAudioContext) : null;
  const powiadom = () => sluchacze.forEach(f => { try { f(); } catch (e) { /* słuchacz nie psuje dźwięku */ } });

  function kontekst(zGestu) {
    if (!AC) return null;
    if (!c) {
      if (!zGestu) return null;      // bez gestu użytkownika przeglądarka i tak nie pozwoli grać (i wypisze ostrzeżenie w konsoli)
      try { c = new AC({ latencyHint: 'interactive' }); } catch (e) { return null; }
      tor = zbudujTor(c, c.destination); tor.master.gain.value = wzmocnienieGlowne();
    }
    if (c.state === 'suspended') { try { c.resume().catch(() => {}); } catch (e) { /* kontekst zamknięty */ } }
    return c;
  }
  function efekt(nazwa, opcje = {}) {
    if (!efektyWl && !opcje.wymus) return false;
    log.push(nazwa); if (log.length > 80) log.shift(); licznik[nazwa] = (licznik[nazwa] || 0) + 1;
    if (!c || c.state !== 'running' || (doc && doc.hidden)) return false;
    const teraz = Date.now(), min = ODSTEP_MS[nazwa] || 0; if (min && ostatnio[nazwa] && teraz - ostatnio[nazwa] < min) return false; ostatnio[nazwa] = teraz;
    try { const t = c.currentTime + .005, dl = zbudujEfekt(c, magistralaEfektu(tor, nazwa), nazwa, t); return dl > 0; } catch (e) { return false; }
  }
  /** Punkt trasy w pokazie generowania (i-ty z n): nuta z akordu Am, grana od razu. Każda kolejna nuta jest co najmniej o ODSTEP_PUNKTOW (0,3125 s) po poprzedniej — kilka punktów zgłoszonych naraz
   *  brzmi jak arpeggio. Zwraca, za ile MILISEKUND nuta zabrzmi (kropka na ekranie ma zapalić się dokładnie wtedy), albo −1, gdy nic nie zagra (efekty wyłączone, kontekst nieczynny, karta w tle). */
  function punkt(i, n = PUNKTOW_TRASY) {
    if (!efektyWl) return -1;
    log.push('punkt'); if (log.length > 80) log.shift(); licznik.punkt = (licznik.punkt || 0) + 1;
    if (!c || c.state !== 'running' || (doc && doc.hidden)) return -1;
    try {
      let t = c.currentTime + .02;
      if (t < ostatniPunkt + ODSTEP_PUNKTOW - 1e-6) t = ostatniPunkt + ODSTEP_PUNKTOW;
      ostatniPunkt = t;
      const stopien = n > 1 ? Math.round(i * (PUNKTOW_TRASY - 1) / (n - 1)) : 0;      // przy innej liczbie punktów niż 7 drabinka dźwięków rozciąga się równo
      if (nutaPunktu(c, magistralaEfektu(tor, 'punkt'), t, stopien) <= 0) return -1;
      return Math.max(0, Math.round((t - c.currentTime) * 1000));
    } catch (e) { return -1; }
  }
  function odswiezPrzyciski() {
    if (!doc) return;
    doc.querySelectorAll('#dzwiek,[data-dzwiek="efekty"]').forEach(b => { b.setAttribute('aria-pressed', String(efektyWl)); });
    const g = doc.querySelector('#dzwiek use'); if (g) g.setAttribute('href', efektyWl ? '#i-glosnik' : '#i-glosnik-wyl');
    const e = doc.querySelector('#dzwiek'); if (e) e.setAttribute('aria-label', efektyWl ? 'Dźwięki: włączone — kliknij, żeby wyciszyć' : 'Dźwięki: wyciszone — kliknij, żeby włączyć');
    doc.querySelectorAll('#glosnosc').forEach(r => { if (Number(r.value) !== glosnosc) r.value = String(glosnosc); const o = r.parentElement && r.parentElement.querySelector('output'); if (o) o.textContent = glosnosc + '%'; });
  }
  function ustawGlosnosc(v, zapisz = true) {
    glosnosc = Math.max(0, Math.min(GLOSNOSC_MAX, Math.round(Number(v) || 0))); if (zapisz) zapis(KLUCZ_GLOSNOSC, String(glosnosc));
    if (tor && c) tor.master.gain.setTargetAtTime(wzmocnienieGlowne(), c.currentTime, .03);
    odswiezPrzyciski(); powiadom();
  }
  function ustawEfekty(w, zGestu = true) {
    efektyWl = !!w; zapis(KLUCZ_EFEKTY, efektyWl ? '1' : '0');
    if (efektyWl && zGestu) { kontekst(true); efekt('klik', { wymus: true }); }
    odswiezPrzyciski(); powiadom();
  }
  /** Pierwszy prawdziwy gest użytkownika: powstaje kontekst audio (wcześniej przeglądarka by go zablokowała). */
  function odblokuj(e) { if (e.isTrusted) kontekst(true); }
  function podepnij(d) {
    doc = d;
    ['pointerdown', 'keydown', 'touchend'].forEach(z => doc.addEventListener(z, odblokuj, { capture: true, passive: true }));
    doc.addEventListener('click', e => {
      if (!e.isTrusted || !efektyWl) return;
      const el = e.target && e.target.closest ? e.target.closest(KLIKALNE) : null;
      if (!el || el.disabled || el.getAttribute('aria-disabled') === 'true' || el.matches(BEZ_KLIKU)) return;
      efekt('klik');
    }, true);
    const sw = (sel, f) => doc.querySelectorAll(sel).forEach(b => b.addEventListener('click', e => { if (e.isTrusted) f(); }));
    sw('#dzwiek,[data-dzwiek="efekty"]', () => ustawEfekty(!efektyWl));
    doc.querySelectorAll('#glosnosc').forEach(r => { r.addEventListener('input', () => { ustawGlosnosc(r.value, false); }); r.addEventListener('change', () => { ustawGlosnosc(r.value); kontekst(true); efekt('ok', { wymus: true }); }); });      // przy puszczeniu suwaka krótki dźwięk próbny
    doc.addEventListener('visibilitychange', () => {
      if (!c) return;
      if (doc.hidden) { try { c.suspend().catch(() => {}); } catch (e) { /* kontekst zamknięty */ } }      // karta w tle nie gra i nie zjada baterii
      else if (efektyWl) { try { c.resume().catch(() => {}); } catch (e) { /* kontekst zamknięty */ } }
    });
    odswiezPrzyciski();
  }
  return {
    init(d) { if (init || !d) return; init = true; STARE_KLUCZE_MUZYKI.forEach(k => { try { localStorage.removeItem(k); } catch (e) { /* pamięć zablokowana: nic do sprzątania */ } }); podepnij(d); },
    efekt, punkt, ustawEfekty, ustawGlosnosc, odswiezPrzyciski, glosnosc: () => glosnosc, wzmocnienie: () => (tor ? tor.master.gain.value : null),
    efektyWl: () => efektyWl, stan: () => (c ? c.state : 'brak'),
    naZmiane: f => sluchacze.push(f), log, licznik,      // dziennik ostatnich efektów i liczniki od początku (dla testów)
    ostatniPunktCzas: () => ostatniPunkt      // tylko do testów
  };
}
export const dzwiek = utworz();
if (globalThis.__testy) globalThis.__pmtDzwiek = dzwiek;      // tylko dla testów (strona z ustawionym window.__testy)
