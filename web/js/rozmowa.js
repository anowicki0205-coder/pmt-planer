// DelegAI — interfejs: pływający przycisk, panel rozmowy przyczepiony do przycisku, bąbel powitalny i powolne pulsowanie.
// Silnik odpowiedzi to js/delegacyjai.js: czysta funkcja nad migawką danych z urządzenia (bez zewnętrznego modelu).
// Rozmowa żyje tylko w pamięci strony: nie trafia na dysk, a jej treść nigdzie nie jest wysyłana (znika po odświeżeniu albo po „Wyczyść”).
// Jedyny wyjątek to pytanie o pogodę: silnik zwraca wtedy „potrzebuje” (miejscowości z trasy), okno pobiera prognozę przez serwer aplikacji (k.prognoza) i dopiero z niej układa odpowiedź (opiszPogode).
// Odpowiedź może mieć przyciski akcji (np. „Otwórz podpisywanie”) — wykonuje je aplikacja, nie silnik.
import { odpowiedz, podpowiedzi, powitanie, opiszPogode } from './delegacyjai.js';

const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const MAX_WIADOMOSCI = 80, MAX_DLUGOSC = 200;
const KLUCZ_POZ = 'pmt-ui-ai-poz', KLUCZ_INTRO = 'pmt-ui-ai-intro', KLUCZ_UZYCIA = 'pmt-ui-ai-uzycia';
const INTRO_MAX = 3;      // powitanie pokazuje się najwyżej przy 3 uruchomieniach — i wcale, gdy ktoś już raz otworzył rozmowę
const PAMIEC = {      // zapis tylko na urządzeniu (try/catch: w trybie prywatnym może go nie być)
  daj: (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } },
  ustaw: (k, v) => { try { localStorage.setItem(k, String(v)); } catch (e) { /* bez zapisu */ } },
};

export function zainstalujRozmowe(k) {
  const { $, doc, root, ik, kontekst, zamknijDymki } = k;
  const przycisk = $('#ai');
  if (!przycisk) return { otworz() {}, zamknij() {}, przelacz() {}, zapytaj() {}, historia: () => [], czyOtwarte: () => false };
  const historia = [];      // { od:'bot'|'ja', tekst | html, akcje }
  let chipy = [];           // podpowiedzi pod rozmową: odświeżane po każdej odpowiedzi
  let zajeta = false;       // trwa „pisanie” odpowiedzi (tylko w trybie z życiem)
  let otwarte = false;
  let x = 0, y = 0;         // lewy górny róg przycisku (px okna); rozmiar 68 px ustala CSS
  const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const zyje = () => root.classList.contains('zyje') && !reducedMotion();

  const bot = r => ({ od: 'bot', html: r.html, akcje: r.akcje || [] });
  const dodajDoHistorii = m => { historia.push(m); if (historia.length > MAX_WIADOMOSCI) historia.splice(0, historia.length - MAX_WIADOMOSCI); };

  /* ---------------- panel rozmowy: stoi PRZY przyciskiem, po tej samej stronie ekranu (nie jest wyśrodkowanym oknem) ---------------- */
  const okno = doc.createElement('section');
  okno.id = 'ai-okno'; okno.className = 'ai-okno szklo dym'; okno.hidden = true;
  okno.setAttribute('role', 'dialog'); okno.setAttribute('aria-modal', 'false'); okno.setAttribute('aria-labelledby', 'ai-tytul');
  okno.innerHTML = `<div class="pod" aria-hidden="true"></div><div class="w">
    <div class="ai-gora"><h2 id="ai-tytul">DelegAI</h2><button type="button" class="ai-zamknij" id="ai-zamknij" aria-label="Zamknij rozmowę">${ik('i-zamknij')}</button></div>
    <p class="ai-pod">Odpowiadam na podstawie danych z tej aplikacji, kalendarza i prognozy — rozmowa zostaje na Twoim urządzeniu (po prognozę wysyłam tylko miejscowości z trasy).</p>
    <div class="ai-log" id="ai-log" role="log" aria-live="polite" aria-relevant="additions" aria-label="Rozmowa z DelegAI" tabindex="0"></div>
    <div class="ai-chipy" id="ai-chipy" role="group" aria-label="Podpowiedzi"></div>
    <form class="ai-form" id="ai-form" autocomplete="off"><input class="ai-in" id="ai-in" type="text" enterkeyhint="send" maxlength="${MAX_DLUGOSC}" placeholder="Zapytaj o limit, trasę, podpisy…" aria-label="Twoje pytanie"><button class="przycisk glowny" type="submit">Wyślij</button></form>
    <button type="button" class="ai-czysc" id="ai-czysc">Wyczyść rozmowę</button></div>`;
  doc.body.appendChild(okno);
  przycisk.setAttribute('aria-haspopup', 'dialog'); przycisk.setAttribute('aria-controls', 'ai-okno'); przycisk.setAttribute('aria-expanded', 'false');
  const wejscie = $('#ai-in', okno), log = $('#ai-log', okno);

  /** Gdzie postawić element o danym rozmiarze obok przycisku: po tej samej stronie ekranu co przycisk, nad nim (gdy jest miejsce) albo pod nim. */
  function obokPrzycisku(w, h, minWys = 0) {
    const vw = innerWidth, vh = innerHeight, M = 8, OD = 12, GORA = 72, bw = przycisk.offsetWidth || 68, bh = przycisk.offsetHeight || 68;      // GORA: miejsce na nagłówek (wyszukiwarka, dzwonek, konto) — panel nad przyciskiem go nie zasłania
    const nad = y - OD - GORA, pod = vh - (y + bh) - OD - M;
    let wys = h, nadPrzyciskiem;
    if (nad >= Math.min(h, 360) || nad >= pod) { wys = Math.max(minWys, Math.min(h, nad)); nadPrzyciskiem = true; }
    else { wys = Math.max(minWys, Math.min(h, pod)); nadPrzyciskiem = false; }
    let gora = nadPrzyciskiem ? y - OD - wys : y + bh + OD; gora = Math.max(M, Math.min(gora, vh - wys - M));
    const prawa = x + bw / 2 > vw / 2;
    let lewo = prawa ? x + bw - w : x; lewo = Math.max(M, Math.min(lewo, vw - w - M));
    return { lewo, gora, wys, prawa, nad: nadPrzyciskiem, ox: x + bw / 2 - lewo };
  }
  function ustawOkno() {
    if (!otwarte) return;
    const w = Math.min(400, innerWidth - 16), p = obokPrzycisku(w, Math.min(540, Math.round(innerHeight * 0.74)), 280);
    Object.assign(okno.style, { width: w + 'px', height: p.wys + 'px', left: p.lewo + 'px', top: p.gora + 'px' });
    okno.dataset.strona = p.prawa ? 'prawa' : 'lewa'; okno.dataset.kierunek = p.nad ? 'nad' : 'pod';
    okno.style.setProperty('--ai-ox', p.ox + 'px'); okno.style.setProperty('--ai-oy', p.nad ? p.wys + 'px' : '0px');
  }

  /* ---------------- akcje z przycisków pod odpowiedzią ---------------- */
  const AKCJE = {
    podpis: () => k.arkuszPodpis(),
    wyslij: () => k.arkuszWyslij(),
    dane: () => k.otworzMojeDane(false),
    instalacja: () => k.pomoc.otworzInstalacje(),
    uwaga: () => k.pomoc.otworzUwagi(),
    haslo: () => k.arkuszZmianyHasla(false),
    dzis: () => { k.ustawZakladke('dzis'); },
    dzien: arg => { k.wybierzDzien(Number(arg)); k.ustawZakladke('miesiac'); },
    motyw: () => { const nowy = k.motywTeraz() === 'light' ? 'dark' : 'light'; k.ustawMotyw(nowy, $('#motyw')); wypisz(bot({ html: `<p>Gotowe — teraz jest <b>${nowy === 'light' ? 'Dzień' : 'Noc'}</b>.</p>`, akcje: [] })); },
  };
  const wykonaj = (id, arg) => { const f = AKCJE[id]; if (f) f(arg); };

  /* ---------------- widok rozmowy ---------------- */
  const babelek = m => {
    const w = doc.createElement('div'); w.className = `ai-w ${m.od === 'ja' ? 'ja' : 'bot'}`;
    if (m.od === 'ja') { w.innerHTML = '<div class="ai-b"><div class="ai-t"></div></div>'; w.querySelector('.ai-t').textContent = m.tekst; return w; }
    const przyciski = (m.akcje || []).map(a => `<button type="button" class="przycisk maly" data-ai-akcja="${esc(a.id)}"${a.arg != null ? ` data-arg="${esc(a.arg)}"` : ''}>${esc(a.t)}</button>`).join('');
    w.innerHTML = `<span class="ai-av" aria-hidden="true">${ik('i-rozmowa')}</span><div class="ai-b"><div class="ai-t">${m.html}</div>${przyciski ? `<div class="ai-akcje">${przyciski}</div>` : ''}</div>`;
    return w;
  };
  const przewin = () => { log.scrollTop = log.scrollHeight; };
  const rysujChipy = () => { $('#ai-chipy', okno).innerHTML = chipy.map(t => `<button type="button" class="ai-chip" data-ai-chip>${esc(t)}</button>`).join(''); };
  const rysujHistorie = () => { log.innerHTML = ''; for (const m of historia) log.appendChild(babelek(m)); rysujChipy(); przewin(); };
  /** Dopisuje wiadomość do historii i (jeśli panel jest otwarty) do widoku. */
  function wypisz(m) {
    dodajDoHistorii(m);
    if (otwarte) { log.appendChild(babelek(m)); przewin(); }
    if (m.od === 'bot') chipy = m.chipy || chipy;
  }
  const powitajWOknie = () => { const r = powitanie(kontekst()); const m = bot(r); m.chipy = r.chipy; dodajDoHistorii(m); chipy = r.chipy; };

  function zapytaj(tekst) {
    tekst = String(tekst || '').replace(/\s+/g, ' ').trim().slice(0, MAX_DLUGOSC);
    if (!tekst || zajeta) return;
    wypisz({ od: 'ja', tekst });
    let r;
    try { r = odpowiedz(tekst, kontekst()); }
    catch (e) { r = { html: '<p>Coś mi się pomyliło przy tym pytaniu — spróbuj inaczej albo napisz uwagę.</p>', chipy: [], akcje: [{ id: 'uwaga', t: 'Napisz uwagę' }] }; }
    const odpowiedzDoOkna = () => { const m = bot(r); m.chipy = r.chipy; wypisz(m); chipy = r.chipy && r.chipy.length ? r.chipy : chipy; if (otwarte) rysujChipy(); };
    if (r.potrzebuje && r.potrzebuje.rodzaj === 'pogoda' && typeof k.prognoza === 'function') {      // pytanie o pogodę: prognoza przychodzi z serwera, więc odpowiedź powstaje chwilę później
      const zad = r.potrzebuje; zajeta = true;
      const p = doc.createElement('div'); p.className = 'ai-w bot ai-pisze'; p.setAttribute('aria-hidden', 'true');
      p.innerHTML = `<span class="ai-av">${ik('i-rozmowa')}</span><div class="ai-b"><span class="ai-kropki"><i></i><i></i><i></i></span></div>`;
      if (otwarte) { log.appendChild(p); przewin(); }
      const limitCzasu = new Promise(res => setTimeout(() => res({ ok: false, powod: 'siec' }), 30000));
      Promise.race([Promise.resolve().then(() => k.prognoza(zad.punkty)), limitCzasu]).catch(() => ({ ok: false, powod: 'siec' }))
        .then(odp => { try { r = opiszPogode(kontekst(), zad, odp); } catch (e) { r = { html: '<p>Coś mi się pomyliło przy prognozie — spróbuj jeszcze raz za chwilę.</p>', chipy: [], akcje: [] }; } })
        .finally(() => { p.remove(); zajeta = false; odpowiedzDoOkna(); });
      return;
    }
    if (!zyje()) { odpowiedzDoOkna(); return; }
    zajeta = true;      // krótkie „pisze…”: tylko w trybie z życiem; w spokojnym odpowiedź jest od razu
    const p = doc.createElement('div'); p.className = 'ai-w bot ai-pisze'; p.setAttribute('aria-hidden', 'true');
    p.innerHTML = `<span class="ai-av">${ik('i-rozmowa')}</span><div class="ai-b"><span class="ai-kropki"><i></i><i></i><i></i></span></div>`;
    if (otwarte) { log.appendChild(p); przewin(); }
    setTimeout(() => { p.remove(); zajeta = false; odpowiedzDoOkna(); }, 420);
  }

  function otworz() {
    if (otwarte) { ustawOkno(); wejscie.focus({ preventScroll: true }); return; }
    ukryjWita(); if (zamknijDymki) zamknijDymki(null);
    PAMIEC.ustaw(KLUCZ_UZYCIA, Number(PAMIEC.daj(KLUCZ_UZYCIA, '0')) + 1);
    if (!historia.length) powitajWOknie();
    otwarte = true; okno.hidden = false; okno.classList.add('otwarte'); przycisk.setAttribute('aria-expanded', 'true');
    rysujHistorie(); ustawOkno();
    if (!matchMedia('(pointer: coarse)').matches) wejscie.focus({ preventScroll: true });      // na telefonie nie wyskakuje od razu klawiatura
  }
  function zamknij(przywrocFokus = true) {
    if (!otwarte) return;
    const bylFokus = okno.contains(doc.activeElement);
    otwarte = false; okno.hidden = true; okno.classList.remove('otwarte'); przycisk.setAttribute('aria-expanded', 'false');
    if (przywrocFokus && bylFokus) przycisk.focus({ preventScroll: true });
  }
  const przelacz = () => (otwarte ? zamknij() : otworz());

  $('#ai-form', okno).addEventListener('submit', e => { e.preventDefault(); const t = wejscie.value; wejscie.value = ''; zapytaj(t); wejscie.focus({ preventScroll: true }); });
  $('#ai-chipy', okno).addEventListener('click', e => { const c = e.target.closest('[data-ai-chip]'); if (c) { zapytaj(c.textContent); wejscie.focus({ preventScroll: true }); } });
  log.addEventListener('click', e => { const a = e.target.closest('[data-ai-akcja]'); if (a) wykonaj(a.dataset.aiAkcja, a.dataset.arg); });
  $('#ai-czysc', okno).addEventListener('click', () => { historia.length = 0; zajeta = false; powitajWOknie(); rysujHistorie(); wejscie.focus({ preventScroll: true }); });
  $('#ai-zamknij', okno).addEventListener('click', () => zamknij());
  okno.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); zamknij(); } });

  /* ---------------- pływający przycisk: kliknięcie otwiera/zamyka rozmowę, przeciągnięcie przesuwa go w dowolne miejsce ekranu ----------------
     Pozycja to ułamki zakresu ruchu (0…1), więc po zmianie rozmiaru okna przycisk zostaje w tym samym „miejscu” i zawsze w całości na ekranie. */
  const MARG = 8, PROG = 6, KROK = 24;
  const UL_Y = 0.675, WYS_MIN = 700;      // domyślnie po prawej, środkiem na ok. 2/3 wysokości (miejsce wskazane przez właściciela); na niskich ekranach niżej
  const lim = (v, a, b) => Math.min(b, Math.max(a, v));
  let poz = null;
  try { const z = JSON.parse(PAMIEC.daj(KLUCZ_POZ, 'null')); if (z && isFinite(z.fx) && isFinite(z.fy)) poz = { fx: lim(z.fx, 0, 1), fy: lim(z.fy, 0, 1) }; } catch (e) { /* bez zapisu: pozycja domyślna */ }
  /* rozmiar 68 px ustala CSS (w tej aplikacji 1 rem to nie 16 px) */
  const zakres = () => { const w = przycisk.offsetWidth || 68, h = przycisk.offsetHeight || 68; return { w, h, x1: Math.max(MARG, innerWidth - w - MARG), y1: Math.max(MARG, innerHeight - h - MARG) }; };
  const polozenie = (nx, ny) => {
    const r = zakres(); x = lim(nx, MARG, r.x1); y = lim(ny, MARG, r.y1);
    przycisk.style.left = x.toFixed(1) + 'px'; przycisk.style.top = y.toFixed(1) + 'px';
    ustawOkno(); ustawWita();
  };
  const domyslna = () => {
    const r = zakres(), nav = $('#zakladki');
    if (innerHeight >= WYS_MIN) return { x: r.x1 - 16, y: Math.min(r.y1, Math.max(MARG, UL_Y * innerHeight - r.h / 2)) };
    let dol = r.y1 - 16;      // niski ekran (np. 360×640): wyżej zasłaniałoby przyciski („Plan”, strzałki kalendarza) — zostaje nisko, nad paskiem zakładek
    if (nav && nav.offsetHeight) { const t = nav.getBoundingClientRect().top; if (t > innerHeight * 0.5 && t < innerHeight) dol = t - r.h - 12; }
    return { x: r.x1 - 16, y: Math.min(r.y1, dol) };
  };
  const pokaz = () => { const r = zakres(); if (poz) polozenie(MARG + poz.fx * (r.x1 - MARG), MARG + poz.fy * (r.y1 - MARG)); else { const d = domyslna(); polozenie(d.x, d.y); } };
  const zapamietaj = () => { const r = zakres(); poz = { fx: r.x1 > MARG ? (x - MARG) / (r.x1 - MARG) : 1, fy: r.y1 > MARG ? (y - MARG) / (r.y1 - MARG) : 1 }; PAMIEC.ustaw(KLUCZ_POZ, JSON.stringify(poz)); };

  let chwyt = null, przeciagnietoO = -1e9;
  /* preventDefault na pointerdown (mysz) i dragstart/selectstart: bez tego Chromium potrafi zacząć natywne przeciąganie (pointercancel) i przycisk staje w pół drogi */
  przycisk.addEventListener('pointerdown', e => {
    if (e.pointerType === 'mouse' && e.button !== 0) return; if (e.pointerType === 'mouse') e.preventDefault();
    const b = przycisk.getBoundingClientRect();
    chwyt = { id: e.pointerId, dx: e.clientX - (b.left + b.width / 2) + przycisk.offsetWidth / 2, dy: e.clientY - (b.top + b.height / 2) + przycisk.offsetHeight / 2, x0: e.clientX, y0: e.clientY, ruszyl: false };
    try { przycisk.setPointerCapture(e.pointerId); } catch (err) { /* bez przechwycenia */ }      // od razu: szybki ruch myszy potrafi w jednym kroku wyjść poza przycisk, zanim przeciąganie „złapie”
  });
  przycisk.addEventListener('pointermove', e => {
    if (!chwyt || e.pointerId !== chwyt.id) return;
    if (!chwyt.ruszyl) { if (Math.hypot(e.clientX - chwyt.x0, e.clientY - chwyt.y0) < PROG) return; chwyt.ruszyl = true; przycisk.classList.add('niesiony'); ukryjWita(); }
    polozenie(e.clientX - chwyt.dx, e.clientY - chwyt.dy);
  });
  const puszczony = e => { if (!chwyt || (e && e.pointerId !== chwyt.id)) return; const ruszyl = chwyt.ruszyl; chwyt = null; przycisk.classList.remove('niesiony'); if (ruszyl) { przeciagnietoO = performance.now(); zapamietaj(); } };
  przycisk.addEventListener('dragstart', e => e.preventDefault()); przycisk.addEventListener('selectstart', e => e.preventDefault());
  przycisk.addEventListener('pointerup', puszczony); przycisk.addEventListener('pointercancel', puszczony); przycisk.addEventListener('lostpointercapture', puszczony);
  przycisk.addEventListener('click', () => { if (performance.now() - przeciagnietoO < 400) return; przelacz(); });      // po przeciągnięciu przeglądarka wysyła jeszcze „click” — nie ma otwierać rozmowy
  przycisk.addEventListener('keydown', e => {      // z klawiatury: Shift + strzałki przesuwają o 24 px
    const d = e.shiftKey && { ArrowLeft: [-KROK, 0], ArrowRight: [KROK, 0], ArrowUp: [0, -KROK], ArrowDown: [0, KROK] }[e.key]; if (!d) return;
    e.preventDefault(); polozenie(x + d[0], y + d[1]); zapamietaj();
  });
  const tlo = $('#arkusz-tlo');      // pod otwartym oknem (podpis, logowanie, moje dane…) przycisk i panel są schowane; po jego zamknięciu wracają
  if (tlo && typeof MutationObserver === 'function') { const f = () => { const s = tlo.classList.contains('otwarty'); przycisk.classList.toggle('schowany', s); okno.classList.toggle('schowany', s); if (s) ukryjWita(); }; new MutationObserver(f).observe(tlo, { attributes: true, attributeFilter: ['class'] }); f(); }

  /* ---------------- powolne pulsowanie (przyciąga wzrok) ----------------
     Sam ruch robi CSS (css/rozmowa.css, tylko pod html.zyje i bez „Ogranicz ruch”, tylko transform/opacity/scale); tu tylko znaczniki:
     .puls — pulsuj; data-lekko — słaba grafika (render programowy): bez pulsowania. Kto już korzystał z rozmowy ≥ 3 razy, widzi pulsowanie tylko przez pierwsze 25 s po uruchomieniu. */
  przycisk.classList.add('puls');
  if (typeof k.lekko === 'function' && k.lekko()) przycisk.dataset.lekko = '1';
  if (Number(PAMIEC.daj(KLUCZ_UZYCIA, '0')) >= 3) setTimeout(() => przycisk.classList.remove('puls'), 25000);

  /* ---------------- przedstawienie się po uruchomieniu ----------------
     Bąbel obok przycisku (po tej samej stronie ekranu): „Cześć, jestem DelegAI…”. Pojawia się, gdy aplikacja skończy wchodzić i nic jej nie zasłania (okno, wycieczka, paleta),
     najwyżej przy 3 uruchomieniach i wcale, gdy ktoś już otworzył rozmowę. Znika sam po ~18 s (nie znika, póki kursor jest nad nim). */
  const T = (window.__testy && window.__aiIntro) || {};      // tylko testy: skrócone czasy
  const wita = doc.createElement('div');
  wita.id = 'ai-wita'; wita.className = 'ai-wita szklo dym'; wita.hidden = true; wita.setAttribute('role', 'status');
  wita.innerHTML = `<div class="pod" aria-hidden="true"></div><i class="ai-ogon" aria-hidden="true"></i><div class="w"><button type="button" class="ai-wita-x" id="ai-wita-x" aria-label="Zamknij powitanie">${ik('i-zamknij')}</button>
    <p class="ai-wita-t" id="ai-wita-t"></p><p class="ai-wita-o">Podpowiem, ile zostało do limitu, gdzie jedziesz i co czeka na podpis. Kliknij mnie i zapytaj.</p>
    <div class="ai-akcje"><button type="button" class="przycisk maly glowny" id="ai-wita-ok">Zapytaj</button><button type="button" class="przycisk maly" id="ai-wita-pozniej">Później</button></div></div>`;
  doc.body.appendChild(wita);
  let witaCzas = 0;
  function ustawWita() {
    if (wita.hidden) return;
    const w = Math.min(290, innerWidth - 16), p = obokPrzycisku(w, wita.offsetHeight || 150);
    Object.assign(wita.style, { width: w + 'px', left: p.lewo + 'px', top: p.gora + 'px' });
    wita.dataset.strona = p.prawa ? 'prawa' : 'lewa'; wita.dataset.kierunek = p.nad ? 'nad' : 'pod';
    wita.style.setProperty('--ai-ox', p.ox + 'px');
  }
  function ukryjWita() { clearTimeout(witaCzas); if (!wita.hidden) wita.hidden = true; }
  function pokazWita() {
    if (otwarte || przycisk.classList.contains('schowany')) return;
    const imie = String((kontekst().imie || '')).split(' ')[0];
    $('#ai-wita-t', wita).innerHTML = `Cześć${imie ? ', ' + esc(imie) : ''}! Jestem <b>DelegAI</b>.`;
    wita.hidden = false; ustawWita(); wita.classList.remove('wchodzi'); void wita.offsetWidth; wita.classList.add('wchodzi');
    PAMIEC.ustaw(KLUCZ_INTRO, Number(PAMIEC.daj(KLUCZ_INTRO, '0')) + 1);
    clearTimeout(witaCzas); witaCzas = setTimeout(ukryjWita, T.czas || 18000);
  }
  $('#ai-wita-x', wita).addEventListener('click', ukryjWita); $('#ai-wita-pozniej', wita).addEventListener('click', ukryjWita);
  $('#ai-wita-ok', wita).addEventListener('click', () => otworz());
  wita.addEventListener('pointerenter', () => clearTimeout(witaCzas));
  wita.addEventListener('pointerleave', () => { if (!wita.hidden) { clearTimeout(witaCzas); witaCzas = setTimeout(ukryjWita, T.po || 6000); } });
  wita.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); ukryjWita(); przycisk.focus({ preventScroll: true }); } });
  if (Number(PAMIEC.daj(KLUCZ_UZYCIA, '0')) === 0 && Number(PAMIEC.daj(KLUCZ_INTRO, '0')) < INTRO_MAX) {
    const t0 = Date.now(), app = $('#aplikacja');
    const wolne = () => {
      const tourOtw = doc.querySelector('.wyc'), pal = doc.querySelector('.paleta-tlo');
      return !doc.hidden && app && !/\b(wejscie|czeka|zamknieta)\b/.test(app.className) && !(tlo && tlo.classList.contains('otwarty')) && !otwarte
        && !(tourOtw && !tourOtw.hidden) && !(pal && !pal.hidden);
    };
    const probuj = () => {
      if (Date.now() - t0 > (T.limit || 90000)) return;      // aplikacja cały czas czymś zajęta: przy tym uruchomieniu nie przedstawiam się
      if (!wolne()) { setTimeout(probuj, 700); return; }
      setTimeout(() => { if (wolne()) pokazWita(); else probuj(); }, T.zwloka ?? 1800);      // chwila spokoju po wejściu, żeby bąbel nie zlał się z animacją startu
    };
    setTimeout(probuj, T.start ?? 1500);
  }

  /* ---------------- przycisk rośnie, gdy zbliża się kursor (jak ikony w doku) ----------------
     Świadomy wyjątek od spokojnego trybu (prośba właściciela): tylko mysz, tylko transform, jedna klatka na ruch, a przy „Ogranicz ruch” w systemie — wcale. */
  if (!reducedMotion()) {
    const ZASIEG = 170, MAX = 1.3;
    let mx = -1e4, my = -1e4, klatka = 0, skala = 1;
    const ustaw = v => { if (Math.abs(v - skala) < 0.004) return; skala = v; przycisk.style.setProperty('--ai-skala', v.toFixed(3)); };
    const licz = () => {
      klatka = 0; const w = przycisk.offsetWidth, h = przycisk.offsetHeight; if (!w) { ustaw(1); return; }
      const b = przycisk.getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2;      // środek się nie zmienia przy skalowaniu od środka; rozmiar bierzemy z układu (bez skali), żeby nie było sprzężenia
      const d = Math.hypot(Math.max(Math.abs(mx - cx) - w / 2, 0), Math.max(Math.abs(my - cy) - h / 2, 0));
      const t = Math.max(0, 1 - d / ZASIEG); ustaw(1 + (MAX - 1) * t * t * (3 - 2 * t));
    };
    const zaplanuj = () => { if (!klatka) klatka = requestAnimationFrame(licz); };
    doc.addEventListener('pointermove', e => { if (e.pointerType !== 'mouse') return; mx = e.clientX; my = e.clientY; zaplanuj(); }, { passive: true, capture: true });      // przechwytywanie: kafle, które zatrzymują zdarzenie, nie mogą zostawić przycisku powiększonego
    doc.documentElement.addEventListener('mouseleave', () => { mx = my = -1e4; zaplanuj(); });
    addEventListener('blur', () => { mx = my = -1e4; zaplanuj(); });
  }

  /* pozycja startowa dopiero teraz: polozenie() dotyka też bąbla powitalnego, który jest tworzony wyżej */
  pokaz(); przycisk.classList.add('gotowy'); addEventListener('resize', pokaz); setTimeout(pokaz, 1500); setTimeout(pokaz, 4500);      // układ (zwłaszcza pasek zakładek na telefonie) ustala się po wejściu aplikacji

  return { otworz, zamknij, przelacz, zapytaj, historia: () => historia.slice(), czyOtwarte: () => otwarte };
}
