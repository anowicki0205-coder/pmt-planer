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

  for (const id of ['#ai', '#ai-menu', '#ai-fab']) { const b = $(id); b && b.addEventListener('click', () => { if (id === '#ai-menu') { const d = b.closest('.dymek'); if (d) { d.classList.remove('otwarty'); $('#konto').setAttribute('aria-expanded', 'false'); } } otworz(); }); }

  /* ---------------- chip w nagłówku rośnie, gdy zbliża się do niego kursor (jak ikony w doku) ----------------
     Świadomy wyjątek od spokojnego trybu (prośba właściciela): tylko mysz, tylko transform, jedna klatka na ruch, a przy „Ogranicz ruch” w systemie — wcale. */
  const chip = $('#ai');
  if (chip && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const ZASIEG = 190, MAX = 1.45;
    let x = -1e4, y = -1e4, klatka = 0, skala = 1;
    const ustaw = s => { if (Math.abs(s - skala) < 0.004) return; skala = s; chip.style.setProperty('--ai-skala', s.toFixed(3)); };
    const licz = () => {
      klatka = 0; const w = chip.offsetWidth, h = chip.offsetHeight; if (!w) { ustaw(1); return; }      // schowany (telefon)
      const b = chip.getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2;      // środek się nie zmienia przy skalowaniu od środka; rozmiar bierzemy z układu (bez skali), żeby nie było sprzężenia
      const d = Math.hypot(Math.max(Math.abs(x - cx) - w / 2, 0), Math.max(Math.abs(y - cy) - h / 2, 0));
      const t = Math.max(0, 1 - d / ZASIEG); ustaw(1 + (MAX - 1) * t * t * (3 - 2 * t));
    };
    const zaplanuj = () => { if (!klatka) klatka = requestAnimationFrame(licz); };
    doc.addEventListener('pointermove', e => { if (e.pointerType !== 'mouse') return; x = e.clientX; y = e.clientY; zaplanuj(); }, { passive: true, capture: true });      // przechwytywanie: kafle, które zatrzymują zdarzenie, nie mogą zostawić przycisku powiększonego
    doc.documentElement.addEventListener('mouseleave', () => { x = y = -1e4; zaplanuj(); });
    addEventListener('blur', () => { x = y = -1e4; zaplanuj(); });
  }
  return { otworz, zapytaj, historia: () => historia.slice() };
}
