// DelegacyjAI — okno rozmowy (interfejs). Silnik odpowiedzi to js/delegacyjai.js: czysta funkcja nad migawką danych z urządzenia (bez zewnętrznego modelu).
// Okno korzysta ze wspólnego arkusza aplikacji (fokus, Esc, tło, układ telefonu). Rozmowa żyje tylko w pamięci strony: nie trafia na dysk i nigdzie nie jest wysyłana
// (znika po odświeżeniu albo po „Wyczyść”). Odpowiedź może mieć przyciski akcji (np. „Otwórz podpisywanie”) — wykonuje je aplikacja, nie silnik.
import { odpowiedz, podpowiedzi, powitanie } from './delegacyjai.js';

const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const MAX_WIADOMOSCI = 80, MAX_DLUGOSC = 200;

export function zainstalujRozmowe(k) {
  const { $, doc, root, otworzArkusz, naglowekArkusza, zamknijArkusz, arkTresc, ik, kontekst, zamknijDymki } = k;
  const historia = [];      // { od:'bot'|'ja', tekst | html, akcje }
  let chipy = [];           // podpowiedzi pod rozmową: odświeżane po każdej odpowiedzi
  let zajeta = false;       // trwa „pisanie” odpowiedzi (tylko w trybie z życiem)

  const bot = r => ({ od: 'bot', html: r.html, akcje: r.akcje || [] });
  const dodajDoHistorii = m => { historia.push(m); if (historia.length > MAX_WIADOMOSCI) historia.splice(0, historia.length - MAX_WIADOMOSCI); };

  /* ---------------- akcje z przycisków pod odpowiedzią ---------------- */
  const AKCJE = {
    podpis: () => k.arkuszPodpis(),
    wyslij: () => k.arkuszWyslij(),
    dane: () => k.otworzMojeDane(false),
    instalacja: () => k.pomoc.otworzInstalacje(),
    uwaga: () => k.pomoc.otworzUwagi(),
    haslo: () => k.arkuszZmianyHasla(false),
    dzis: () => { zamknijArkusz(); k.ustawZakladke('dzis'); },
    dzien: arg => { zamknijArkusz(); k.wybierzDzien(Number(arg)); k.ustawZakladke('miesiac'); },
    motyw: () => { const nowy = k.motywTeraz() === 'light' ? 'dark' : 'light'; k.ustawMotyw(nowy, $('#motyw')); wypisz(bot({ html: `<p>Gotowe — teraz jest <b>${nowy === 'light' ? 'Dzień' : 'Noc'}</b>.</p>`, akcje: [] })); },
  };
  const wykonaj = (id, arg) => { const f = AKCJE[id]; if (f) f(arg); };

  /* ---------------- widok ---------------- */
  const babelek = m => {
    const w = doc.createElement('div'); w.className = `ai-w ${m.od === 'ja' ? 'ja' : 'bot'}`;
    if (m.od === 'ja') { w.innerHTML = '<div class="ai-b"><div class="ai-t"></div></div>'; w.querySelector('.ai-t').textContent = m.tekst; return w; }
    const przyciski = (m.akcje || []).map(a => `<button type="button" class="przycisk maly" data-ai-akcja="${esc(a.id)}"${a.arg != null ? ` data-arg="${esc(a.arg)}"` : ''}>${esc(a.t)}</button>`).join('');
    w.innerHTML = `<span class="ai-av" aria-hidden="true">${ik('i-rozmowa')}</span><div class="ai-b"><div class="ai-t">${m.html}</div>${przyciski ? `<div class="ai-akcje">${przyciski}</div>` : ''}</div>`;
    return w;
  };
  const log = () => $('#ai-log', arkTresc);
  const przewin = () => { const l = log(); if (l) l.scrollTop = l.scrollHeight; };
  const rysujChipy = () => { const c = $('#ai-chipy', arkTresc); if (c) c.innerHTML = chipy.map(t => `<button type="button" class="ai-chip" data-ai-chip>${esc(t)}</button>`).join(''); };
  /** Dopisuje wiadomość do historii i (jeśli okno jest otwarte) do widoku. */
  function wypisz(m) {
    dodajDoHistorii(m);
    const l = log(); if (l) { l.appendChild(babelek(m)); przewin(); }
    if (m.od === 'bot') { chipy = m.chipy || chipy; }
  }

  function zapytaj(tekst) {
    tekst = String(tekst || '').replace(/\s+/g, ' ').trim().slice(0, MAX_DLUGOSC);
    if (!tekst || zajeta) return;
    wypisz({ od: 'ja', tekst });
    let r;
    try { r = odpowiedz(tekst, kontekst()); }
    catch (e) { r = { html: '<p>Coś mi się pomyliło przy tym pytaniu — spróbuj inaczej albo napisz uwagę.</p>', chipy: [], akcje: [{ id: 'uwaga', t: 'Napisz uwagę' }] }; }
    const odpowiedzDoOkna = () => { const m = bot(r); m.chipy = r.chipy; wypisz(m); chipy = r.chipy && r.chipy.length ? r.chipy : chipy; rysujChipy(); };
    const zyje = root.classList.contains('zyje') && !matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!zyje) { odpowiedzDoOkna(); return; }
    zajeta = true;      // krótkie „pisze…”: tylko w trybie z życiem; w spokojnym odpowiedź jest od razu
    const l = log(), p = doc.createElement('div'); p.className = 'ai-w bot ai-pisze'; p.setAttribute('aria-hidden', 'true');
    p.innerHTML = `<span class="ai-av">${ik('i-rozmowa')}</span><div class="ai-b"><span class="ai-kropki"><i></i><i></i><i></i></span></div>`;
    if (l) { l.appendChild(p); przewin(); }
    setTimeout(() => { p.remove(); zajeta = false; odpowiedzDoOkna(); }, 420);
  }

  function otworz() {
    if (zamknijDymki) zamknijDymki(null);
    if (!historia.length) { const r = powitanie(kontekst()); const m = bot(r); m.chipy = r.chipy; dodajDoHistorii(m); chipy = r.chipy; }
    otworzArkusz(`${naglowekArkusza('DelegacyjAI')}
      <p class="ark-opis ai-pod">Odpowiadam na podstawie danych z tej aplikacji — działam na Twoim urządzeniu, a rozmowa nigdzie nie jest wysyłana.</p>
      <div class="ai">
        <div class="ai-log" id="ai-log" role="log" aria-live="polite" aria-relevant="additions" aria-label="Rozmowa z DelegacyjAI" tabindex="0"></div>
        <div class="ai-chipy" id="ai-chipy" role="group" aria-label="Podpowiedzi"></div>
        <form class="ai-form" id="ai-form" autocomplete="off"><input class="ai-in" id="ai-in" type="text" enterkeyhint="send" maxlength="${MAX_DLUGOSC}" placeholder="Zapytaj o limit, trasę, podpisy…" aria-label="Twoje pytanie" data-pierwsze><button class="przycisk glowny" type="submit">Wyślij</button></form>
        <button type="button" class="ai-czysc" id="ai-czysc">Wyczyść rozmowę</button>
      </div>`, null, { szeroki: false });
    const l = log(); for (const m of historia) l.appendChild(babelek(m));
    rysujChipy(); przewin();
    const f = $('#ai-form', arkTresc), w = $('#ai-in', arkTresc);
    f.addEventListener('submit', e => { e.preventDefault(); const t = w.value; w.value = ''; zapytaj(t); w.focus({ preventScroll: true }); });
    $('#ai-chipy', arkTresc).addEventListener('click', e => { const c = e.target.closest('[data-ai-chip]'); if (c) { zapytaj(c.textContent); w.focus({ preventScroll: true }); } });
    l.addEventListener('click', e => { const a = e.target.closest('[data-ai-akcja]'); if (a) wykonaj(a.dataset.aiAkcja, a.dataset.arg); });
    $('#ai-czysc', arkTresc).addEventListener('click', () => { historia.length = 0; zajeta = false; otworz(); });
  }

  /* ---------------- pływający przycisk: kliknięcie otwiera rozmowę, przeciągnięcie przesuwa go w dowolne miejsce ekranu ----------------
     Pozycja to ułamki zakresu ruchu (0…1), więc po zmianie rozmiaru okna przycisk zostaje w tym samym „miejscu” i zawsze w całości na ekranie; zapis tylko na urządzeniu (try/catch: w trybie prywatnym może go nie być). */
  const przycisk = $('#ai');
  if (przycisk) {
    const KLUCZ = 'pmt-ui-ai-poz', MARG = 8, PROG = 6, KROK = 24, PODNIES = 2 / 2.54 * 96;      // domyślna pozycja jest 2 cm (≈ 75,6 px CSS) wyżej niż sam róg — prośba właściciela
    const lim = (v, a, b) => Math.min(b, Math.max(a, v));
    let poz = null;
    try { const z = JSON.parse(localStorage.getItem(KLUCZ) || 'null'); if (z && isFinite(z.fx) && isFinite(z.fy)) poz = { fx: lim(z.fx, 0, 1), fy: lim(z.fy, 0, 1) }; } catch (e) { /* bez zapisu: pozycja domyślna */ }
    /* rozmiar 68 px ustala CSS (w tej aplikacji 1 rem to nie 16 px) */
    const zakres = () => { const w = przycisk.offsetWidth || 68, h = przycisk.offsetHeight || 68; return { w, h, x1: Math.max(MARG, innerWidth - w - MARG), y1: Math.max(MARG, innerHeight - h - MARG) }; };
    let x = 0, y = 0;
    const polozenie = (nx, ny) => { const r = zakres(); x = lim(nx, MARG, r.x1); y = lim(ny, MARG, r.y1); przycisk.style.left = x.toFixed(1) + 'px'; przycisk.style.top = y.toFixed(1) + 'px'; };
    const domyslna = () => {      // prawy dolny róg; na telefonie tuż nad paskiem zakładek (jeśli jest widoczny)
      const r = zakres(), nav = $('#zakladki'), podnies = innerHeight >= 700 ? PODNIES : 0;      // na niskich ekranach (np. 360×640) 2 cm zasłoniłoby przyciski („Plan”, strzałki kalendarza) — tam zostaje niżej
      let dol = r.y1 - 16 - podnies;
      if (nav && nav.offsetHeight) { const t = nav.getBoundingClientRect().top; if (t > innerHeight * 0.5 && t < innerHeight) dol = t - r.h - 12 - podnies; }
      return { x: r.x1 - 16, y: Math.min(r.y1, dol) };
    };
    const pokaz = () => { const r = zakres(); if (poz) polozenie(MARG + poz.fx * (r.x1 - MARG), MARG + poz.fy * (r.y1 - MARG)); else { const d = domyslna(); polozenie(d.x, d.y); } };
    const zapamietaj = () => { const r = zakres(); poz = { fx: r.x1 > MARG ? (x - MARG) / (r.x1 - MARG) : 1, fy: r.y1 > MARG ? (y - MARG) / (r.y1 - MARG) : 1 }; try { localStorage.setItem(KLUCZ, JSON.stringify(poz)); } catch (e) { /* bez zapisu */ } };
    pokaz(); addEventListener('resize', pokaz); setTimeout(pokaz, 1500); setTimeout(pokaz, 4500);      // układ (zwłaszcza pasek zakładek na telefonie) ustala się po wejściu aplikacji

    let chwyt = null, przeciagnietoO = -1e9;
    /* preventDefault na pointerdown (mysz) i dragstart/selectstart: bez tego Chromium potrafi zacząć natywne przeciąganie (pointercancel) i przycisk staje w pół drogi */
    przycisk.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse' && e.button !== 0) return; if (e.pointerType === 'mouse') e.preventDefault(); const b = przycisk.getBoundingClientRect(); chwyt = { id: e.pointerId, dx: e.clientX - (b.left + b.width / 2) + przycisk.offsetWidth / 2, dy: e.clientY - (b.top + b.height / 2) + przycisk.offsetHeight / 2, x0: e.clientX, y0: e.clientY, ruszyl: false };
      try { przycisk.setPointerCapture(e.pointerId); } catch (x) { /* bez przechwycenia */ }      // od razu: szybki ruch myszy potrafi w jednym kroku wyjść poza przycisk, zanim przeciąganie „złapie”
    });
    przycisk.addEventListener('pointermove', e => {
      if (!chwyt || e.pointerId !== chwyt.id) return;
      if (!chwyt.ruszyl) { if (Math.hypot(e.clientX - chwyt.x0, e.clientY - chwyt.y0) < PROG) return; chwyt.ruszyl = true; przycisk.classList.add('niesiony'); }
      polozenie(e.clientX - chwyt.dx, e.clientY - chwyt.dy);
    });
    const puszczony = e => { if (!chwyt || (e && e.pointerId !== chwyt.id)) return; const ruszyl = chwyt.ruszyl; chwyt = null; przycisk.classList.remove('niesiony'); if (ruszyl) { przeciagnietoO = performance.now(); zapamietaj(); } };
    przycisk.addEventListener('dragstart', e => e.preventDefault()); przycisk.addEventListener('selectstart', e => e.preventDefault());
    przycisk.addEventListener('pointerup', puszczony); przycisk.addEventListener('pointercancel', puszczony); przycisk.addEventListener('lostpointercapture', puszczony);
    przycisk.addEventListener('click', () => { if (performance.now() - przeciagnietoO < 400) return; otworz(); });      // po przeciągnięciu przeglądarka wysyła jeszcze „click” — nie ma otwierać rozmowy
    przycisk.addEventListener('keydown', e => {      // z klawiatury: Shift + strzałki przesuwają o 24 px
      const d = e.shiftKey && { ArrowLeft: [-KROK, 0], ArrowRight: [KROK, 0], ArrowUp: [0, -KROK], ArrowDown: [0, KROK] }[e.key]; if (!d) return;
      e.preventDefault(); polozenie(x + d[0], y + d[1]); zapamietaj();
    });
    const tlo = $('#arkusz-tlo');      // pod otwartym oknem (rozmowa, podpis, logowanie…) przycisk jest schowany
    if (tlo && typeof MutationObserver === 'function') { const f = () => przycisk.classList.toggle('schowany', tlo.classList.contains('otwarty')); new MutationObserver(f).observe(tlo, { attributes: true, attributeFilter: ['class'] }); f(); }

    /* ---------------- przycisk rośnie, gdy zbliża się kursor (jak ikony w doku) ----------------
       Świadomy wyjątek od spokojnego trybu (prośba właściciela): tylko mysz, tylko transform, jedna klatka na ruch, a przy „Ogranicz ruch” w systemie — wcale. */
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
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
  }
  return { otworz, zapytaj, historia: () => historia.slice() };
}
