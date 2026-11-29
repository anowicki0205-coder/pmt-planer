// PMT Planer (web) — hologram dokumentów (kafel „Dokumenty”). Zastępuje dawne probówki: każde polecenie i rozliczenie to kartka na obrotowym pierścieniu 3D.
// Kartka pokazuje okres, kwotę, zużycie limitu polecenia i miejsce na podpis; podpisana zmienia się na zieloną, a podłoga zapala łuk. Gdy wszystko jest podpisane, pierścień robi obrót,
// a po wysłaniu kartki zsuwają się w jedną paczkę, która odlatuje. Moduł niczego nie wie o aplikacji poza tym, co poda wywołujący (k): kontener, model miesiąca, otwarcie okna podpisu.
//
// Ruch: zmiany stanu (obrót pierścienia, kolor kartki, rysowanie podpisu) to przejścia CSS i działają zawsze; efekty zdarzeń i cząstki w tle (animacje) włącza wyłącznie `html.zyje`
// (css/holo.css), więc „Ogranicz ruch” i tryb spokojny wyłączają je razem z resztą aplikacji. Animowane są tylko transform i opacity.

const NS = 'http://www.w3.org/2000/svg';
const el = (tag, klasa, html) => { const e = document.createElement(tag); if (klasa) e.className = klasa; if (html != null) e.innerHTML = html; return e; };
const sv = (tag, klasa, atr = {}) => { const e = document.createElementNS(NS, tag); if (klasa) e.setAttribute('class', klasa); for (const n in atr) e.setAttribute(n, atr[n]); return e; };
const NAZWA_DOK = n => n === 1 ? 'dokument' : n < 5 ? 'dokumenty' : 'dokumentów';

/** Podpis odręczny: krzywa z pętlami (jak w piśmie ciągłym), deterministyczna — inna dla każdej kartki. */
function zawijas(ziarno) {
  const K = [3.6, 4.2, 3.2, 4.6, 3.9][ziarno % 5], F = [0.4, 1.7, 2.6, 0.9, 2.1][ziarno % 5], N = 90; let d = '';
  for (let n = 0; n <= N; n++) {
    const u = n / N, ogon = u > .8 ? Math.pow((1 - u) / .2, 1.5) : 1, nach = u < .22 ? 1 + 1.1 * Math.sin(u / .22 * Math.PI) : 1;
    const x = 6 + 106 * u + 6.5 * ogon * Math.sin(2 * Math.PI * K * u + F) * nach;
    const y = 19 - 11 * (1 - .35 * u) * ogon * nach * Math.cos(2 * Math.PI * K * u + F) - 5 * Math.sin(2 * Math.PI * 1.1 * u + F) * (1 - u);
    d += (n ? ' L' : 'M') + x.toFixed(1) + ' ' + Math.max(1.5, Math.min(32.5, y)).toFixed(1);
  }
  return d;
}

/** k: { kontener, M: () => model miesiąca | null, fmt, dwa, limit: () => liczba, otworz: (i) => void, okno: () => czy okno nad pulpitem jest otwarte, ik: (id) => svg } */
export function zainstalujHolo(k) {
  const box = k.kontener, root = document.documentElement;
  let epoka = 0, kat = 0, front = 0, krok = 60, razem = 0, stan = null, pracuje = Promise.resolve(), wKolejce = 0;
  let pierscien = null, kartki = [], luki = [], fala = null, paczka = null, napisEl = null;

  const zyje = () => root.classList.contains('zyje') && !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  const czekaj = ms => new Promise(ok => setTimeout(ok, zyje() ? ms : 0));
  const data = iso => { const d = new Date(iso); return isNaN(d) ? '' : `${k.dwa(d.getDate())}.${k.dwa(d.getMonth() + 1)}`; };

  /* ----- wspólny szkielet sceny (tło, podłoga, pierścień, podpis) ----- */
  function szkielet(liczba) {
    box.textContent = ''; kartki = []; luki = []; stan = null; razem = liczba; krok = 360 / liczba;
    const rf = Math.min(1.15, Math.max(.93, 1.08 * .5 / Math.tan(Math.PI / liczba)));
    box.style.setProperty('--krok', krok + 'deg'); box.style.setProperty('--rf', rf.toFixed(3)); box.style.setProperty('--lad', '.15');
    const niebo = el('div', 'holo-niebo'); let r = 7; const f = () => { r = (r * 9301 + 49297) % 233280; return r / 233280; };
    for (let i = 0; i < 44; i++) { const s = el('i', i % 8 === 0 ? 'm' : ''); s.style.left = (f() * 100).toFixed(1) + '%'; s.style.top = (f() * 66).toFixed(1) + '%'; s.style.opacity = (.25 + f() * .5).toFixed(2); if (i % 8 === 0) s.style.animationDelay = (-f() * 3).toFixed(2) + 's'; niebo.appendChild(s); }
    const moty = el('div', 'holo-moty'); for (let i = 0; i < 12; i++) { const m = el('i'); m.style.left = (14 + f() * 72).toFixed(1) + '%'; m.style.top = (58 + f() * 14).toFixed(1) + 'cqh'; m.style.setProperty('--t', (6 + f() * 5).toFixed(1)); m.style.setProperty('--d', (f() * 9).toFixed(1)); moty.appendChild(m); }
    const pod = sv('svg', 'holo-pod', { viewBox: '0 0 200 60', preserveAspectRatio: 'none', 'aria-hidden': 'true' });
    pod.appendChild(sv('ellipse', '', { cx: 100, cy: 30, rx: 98, ry: 28 }));
    for (let i = 0; i < liczba; i++) {
      const a1 = (-150 + i * krok + krok * .08) * Math.PI / 180, a2 = (-150 + (i + 1) * krok - krok * .08) * Math.PI / 180;
      const d = `M${(100 + 98 * Math.cos(a1)).toFixed(2)} ${(30 + 28 * Math.sin(a1)).toFixed(2)} A98 28 0 0 1 ${(100 + 98 * Math.cos(a2)).toFixed(2)} ${(30 + 28 * Math.sin(a2)).toFixed(2)}`;
      const szer = sv('path', 'luk szer', { d }), cienki = sv('path', 'luk', { d }); pod.append(szer, cienki); luki.push([szer, cienki]);
    }
    fala = el('div', 'holo-fala'); fala.setAttribute('aria-hidden', 'true');
    pierscien = el('div', 'holo-pierscien');
    const scena = el('div', 'holo-scena'), kolysz = el('div', 'holo-kolysz'); kolysz.appendChild(pierscien); scena.appendChild(kolysz);
    paczka = el('div', 'holo-paczka', '<i class="s1"></i><i class="s2"></i><div class="pl"><b></b><small>dokumentów</small></div><div class="slad"></div>'); paczka.setAttribute('aria-hidden', 'true');
    napisEl = el('p', 'holo-podpis', '<b>&nbsp;</b><span>&nbsp;</span>'); napisEl.setAttribute('aria-live', 'polite');
    const wstecz = el('button', 'holo-nawig lewo', '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M7.5 2.5 L4 6 L7.5 9.5"/></svg>'), dalej = el('button', 'holo-nawig prawo', '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4.5 2.5 L8 6 L4.5 9.5"/></svg>');
    wstecz.type = dalej.type = 'button'; wstecz.dataset.k = '-1'; dalej.dataset.k = '1'; wstecz.setAttribute('aria-label', 'Poprzedni dokument'); dalej.setAttribute('aria-label', 'Następny dokument');
    box.append(niebo, el('div', 'holo-poswiata'), el('div', 'holo-podloga', '<div></div>'), moty, pod, fala, scena, paczka, wstecz, dalej, napisEl);
  }
  const napisz = (b, s) => { if (!napisEl) return; napisEl.children[0].textContent = b || ' '; napisEl.children[1].textContent = s || ' '; };
  const pierwszyNiepodpisany = pod => { const i = pod.indexOf(false); return i < 0 ? 0 : i; };

  /* ----- zawartość kartek ----- */
  function kartaPolecenia(p, i, M, lim) {
    const u = p.kw / lim, pr = Math.round(u * 100), okres = `${k.dwa(p.od)}–${k.dwa(p.do)}.${k.dwa(M.mies)}`, sciezka = zawijas(i + 1);
    const c = el('div', 'fiolka' + (u >= .85 ? ' blisko' : ''));
    c.dataset.pol = String(p.nr); c.dataset.dok = String(i); c.style.setProperty('--i', String(i)); c.style.setProperty('--l', Math.min(1, u).toFixed(4));
    c.setAttribute('role', 'button'); c.tabIndex = -1;
    c.setAttribute('aria-label', `Polecenie ${p.nr}, ${okres}: ${k.fmt(p.kw)} zł, ${pr} % limitu ${k.fmt(lim)} zł, niepodpisane`);
    c.innerHTML = `<div class="h-gora"><b class="h-id">P${p.nr}</b><span class="h-okres">${okres}</span></div>` +
      `<div class="h-kwota num">${k.fmt(p.kw)}<small>zł</small></div>` +
      `<div class="h-limit${u >= .85 ? ' wys' : ''}"><div class="tor"><i></i></div><span>limit polecenia<b>${pr}&nbsp;%</b></span></div>` +
      `<div class="h-podpis"><span>podpis</span><svg viewBox="0 0 120 34" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><path class="gl" pathLength="1" d="${sciezka}"/><path class="pi" pathLength="1" d="${sciezka}"/></svg></div>` +
      `<div class="h-st"><i>${k.ik('i-ok')}</i><span class="h-stt">do podpisu</span></div><div class="h-skan"></div><div class="h-blysk"></div>`;
    return c;
  }
  function kartaRozliczenia(i, n, M) {
    const c = el('div', 'fiolka rozl'); c.dataset.dok = String(i); c.style.setProperty('--i', String(i)); c.setAttribute('role', 'button'); c.tabIndex = -1;
    c.setAttribute('aria-label', `Rozliczenie: ${k.fmt(M.suma)} zł, ${n} ${n === 1 ? 'polecenie' : n < 5 ? 'polecenia' : 'poleceń'}, niepodpisane`);
    c.innerHTML = `<div class="h-gora"><b class="h-id">Rozl.</b><span class="h-okres">wydatki</span></div>` +
      `<div class="h-kwota num">${k.fmt(M.suma)}<small>zł</small></div>` +
      `<div class="h-limit"><span>${n} ${n === 1 ? 'polecenie' : n < 5 ? 'polecenia' : 'poleceń'}<b>suma</b></span></div>` +
      `<div class="h-rozl">nie wymaga<br>podpisu</div>` +
      `<div class="h-st"><i>${k.ik('i-ok')}</i><span class="h-stt">czeka</span></div><div class="h-skan"></div><div class="h-blysk"></div>`;
    return c;
  }

  /** Buduje kafel od nowa (zmiana miesiąca, wygenerowanie, przykład). Pusty stan: pierścień pustych kartek. */
  function buduj() {
    epoka++; pracuje = Promise.resolve(); wKolejce = 0;
    const M = k.M();
    if (!M || M.stan !== 'gotowe') {
      szkielet(5); box.classList.add('pusty'); box.classList.remove('wyslano');
      for (let i = 0; i < 5; i++) { const c = el('div', 'fiolka pustka', '<div class="h-gora"><b class="h-id">&nbsp;</b></div><div class="h-kwota">&nbsp;</div><div class="h-limit"><div class="tor"><i></i></div></div><div class="h-podpis"></div>'); c.style.setProperty('--i', String(i)); c.setAttribute('aria-hidden', 'true'); pierscien.appendChild(c); }
      kat = 0; front = 0; pierscien.style.setProperty('--kat', '0deg');
      napisz('Dokumenty pojawią się po wygenerowaniu', 'Każde polecenie wyjazdu ma limit; zobaczysz, jak bardzo je wykorzystano.');
      return;
    }
    box.classList.remove('pusty');
    const n = M.polecenia.length, lim = k.limit();
    szkielet(n + 1);
    M.polecenia.forEach((p, i) => { const c = kartaPolecenia(p, i, M, lim); pierscien.appendChild(c); kartki.push(c); });
    const r = kartaRozliczenia(n, n, M); pierscien.appendChild(r); kartki.push(r);
    paczka.querySelector('b').textContent = String(n + 1);
    const pod = kartki.map((_, i) => !!M.podpisane[i]);
    front = pierwszyNiepodpisany(pod); kat = -front * krok; pierscien.style.transition = 'none'; pierscien.style.setProperty('--kat', kat + 'deg'); void pierscien.offsetWidth; pierscien.style.transition = '';
    stan = { pod: pod.slice(), wysl: !!M.wyslane }; ustawNatychmiast(pod, !!M.wyslane);
    if (zyje()) { pierscien.classList.add('sklada'); requestAnimationFrame(() => requestAnimationFrame(() => pierscien.classList.remove('sklada'))); }      // kartki wyłaniają się ze środka
  }

  /* ----- stan kartek ----- */
  function ustawKarte(i, ok) {
    const c = kartki[i]; if (!c) return; const rozl = c.classList.contains('rozl');
    c.classList.toggle('on', ok); c.classList.toggle('pisze', ok && !rozl); c.classList.toggle('podp-ok', ok);
    c.querySelector('.h-stt').textContent = rozl ? (ok ? 'przyjęto' : 'czeka') : (ok ? 'podpisano' : 'do podpisu');
    if (luki[i]) { luki[i][0].classList.toggle('on', ok); luki[i][1].classList.toggle('on', ok); }
    const a = c.getAttribute('aria-label') || ''; c.setAttribute('aria-label', a.replace(/, (niepodpisane|podpisane|przyjęte)$/, '') + (ok ? (rozl ? ', przyjęte' : ', podpisane') : ', niepodpisane'));
  }
  const ladunek = () => box.style.setProperty('--lad', (Math.min(1, .15 + .85 * (kartki.filter(c => c.classList.contains('on')).length / Math.max(1, kartki.length)))).toFixed(3));
  function ustawNatychmiast(pod, wysl) {
    pod.forEach((p, i) => ustawKarte(i, p)); ladunek(); box.classList.toggle('wyslano', wysl);
    idz(pierwszyNiepodpisany(pod), true); napis();
  }
  function napis() {
    const M = k.M(); if (!M || !kartki.length) return;
    const zielone = kartki.map(c => c.classList.contains('on')), wszystkie = zielone.every(Boolean), c = kartki[front], rozl = c && c.classList.contains('rozl');
    if (box.classList.contains('wyslano')) napisz('Wysłano' + (M.wyslaneKiedy ? ' ' + data(M.wyslaneKiedy) : ''), `${razem} ${NAZWA_DOK(razem)}`);
    else if (wszystkie) napisz('Gotowe do wysyłki', `${razem} ${NAZWA_DOK(razem)} · wyślij w kroku 4`);
    else if (rozl) napisz('Rozliczenie wydatków', zielone[front] ? 'przyjęte' : 'przyjmę po ostatnim poleceniu');
    else napisz(`P${M.polecenia[front].nr} · ${zielone[front] ? 'podpisane' : 'do podpisu'}`, zielone[front] ? 'kliknij, aby zobaczyć' : 'kliknij, aby podpisać');
  }

  /* ----- obrót pierścienia ----- */
  function idz(i, natychmiast) {
    if (!kartki.length) return;
    i = ((i % razem) + razem) % razem; const cel = -i * krok;
    let d = (((cel - kat) % 360) + 540) % 360 - 180; if (Math.abs(d) < 1e-6) d = 0; kat += d; front = i;
    if (natychmiast) { pierscien.style.transition = 'none'; pierscien.style.setProperty('--kat', kat + 'deg'); void pierscien.offsetWidth; pierscien.style.transition = ''; }
    else pierscien.style.setProperty('--kat', kat + 'deg');
    kartki.forEach((c, j) => { c.tabIndex = j === i ? 0 : -1; c.classList.toggle('front', j === i); });
    napis();
  }

  /* ----- efekty zdarzeń (tylko html.zyje) ----- */
  const odpal = (e, klasa) => { if (!e) return; e.classList.remove(klasa); void e.offsetWidth; e.classList.add(klasa); };
  const falaStart = duza => { if (!fala) return; fala.classList.toggle('duza', !!duza); odpal(fala, 'go'); };
  async function pulpit(e) { for (let n = 0; n < 240 && e === epoka && (k.okno() || document.hidden); n++) await new Promise(ok => setTimeout(ok, 250)); }

  async function pokazPodpis(i, e, tempo) {
    await pulpit(e); if (e !== epoka) return;
    const c = kartki[i], rozl = c.classList.contains('rozl'), t = ms => czekaj(ms * tempo);
    idz(i); await t(900); if (e !== epoka) return;
    if (!rozl) { c.classList.add('pisze'); await t(1000); if (e !== epoka) return; }
    odpal(c.querySelector('.h-skan'), 'go'); await t(500); if (e !== epoka) return;
    ustawKarte(i, true); falaStart(false); ladunek(); napis(); await t(450);
  }
  async function zamkniecie(e) {
    napisz('Gotowe do wysyłki', `${razem} ${NAZWA_DOK(razem)} w jednej paczce`);
    pierscien.classList.add('szybko'); kat -= 360; pierscien.style.setProperty('--kat', kat + 'deg');
    kartki.forEach((c, i) => { const b = c.querySelector('.h-blysk'); b.style.setProperty('--d', (i * 110) + 'ms'); odpal(b, 'go'); });
    falaStart(true); await czekaj(1800); pierscien.classList.remove('szybko'); if (e === epoka) napis();
  }
  async function wysylka(e) {
    await pulpit(e); if (e !== epoka) return;
    napisz('Pakuję…', `${razem} ${NAZWA_DOK(razem)} → jedna paczka`); pierscien.classList.add('sklada'); await czekaj(850); if (e !== epoka) return;
    paczka.classList.add('widoczna'); await czekaj(500); if (e !== epoka) return;
    napisz('Wysyłam…', ''); paczka.classList.add('leci'); falaStart(true); await czekaj(1150); if (e !== epoka) return;
    paczka.className = 'holo-paczka'; box.classList.add('wyslano'); pierscien.classList.remove('sklada'); napis();
  }

  /** Porównuje stan modelu z tym, co kafel już pokazuje, i animuje różnicę (nowe podpisy, komplet, wysłanie); bez „życia” ustawia stan od razu. */
  function synchronizuj() {
    const M = k.M(); if (!M || M.stan !== 'gotowe' || !kartki.length) return;
    const pod = kartki.map((_, i) => !!M.podpisane[i]), wysl = !!M.wyslane;
    if (!stan) { stan = { pod: pod.slice(), wysl }; ustawNatychmiast(pod, wysl); return; }
    const nowe = pod.map((p, i) => p && !stan.pod[i] ? i : -1).filter(i => i >= 0), cofniete = pod.map((p, i) => !p && stan.pod[i] ? i : -1).filter(i => i >= 0);
    const wyslano = wysl && !stan.wysl, komplet = pod.every(Boolean) && nowe.length > 0;
    stan = { pod: pod.slice(), wysl };
    if (!nowe.length && !cofniete.length && !wyslano && wysl === box.classList.contains('wyslano')) { napis(); return; }
    if (!zyje() || (!nowe.length && !wyslano)) { ustawNatychmiast(pod, wysl); return; }
    cofniete.forEach(i => ustawKarte(i, false));
    const e = epoka; wKolejce += nowe.length;
    if (!wysl) box.classList.remove('wyslano');
    pracuje = pracuje.then(async () => {
      for (const i of nowe) { if (e !== epoka) return; await pokazPodpis(i, e, wKolejce > 2 ? .35 : 1); wKolejce = Math.max(0, wKolejce - 1); }
      if (e !== epoka) return;
      if (komplet) await zamkniecie(e);
      if (wyslano) await wysylka(e);
      if (e === epoka) { ustawNatychmiast(stan.pod, stan.wysl); }
    }).catch(() => { if (e === epoka) ustawNatychmiast(stan.pod, stan.wysl); });
  }

  /* ----- obsługa kliknięć i klawiatury ----- */
  box.addEventListener('click', ev => {
    const n = ev.target.closest('.holo-nawig'); if (n) { idz(front + Number(n.dataset.k)); return; }
    const c = ev.target.closest('.fiolka[data-dok]'); if (!c || c.classList.contains('pustka')) return;
    const i = Number(c.dataset.dok); idz(i); k.otworz(i);
  });
  box.addEventListener('keydown', ev => {
    const c = ev.target.closest && ev.target.closest('.fiolka[data-dok]');
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') { ev.preventDefault(); idz(front + (ev.key === 'ArrowRight' ? 1 : -1)); const f = kartki[front]; f && f.focus({ preventScroll: true }); }
    else if (c && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); const i = Number(c.dataset.dok); idz(i); k.otworz(i); }
  });

  return { buduj, synchronizuj, idz, front: () => front, kartki: () => kartki };
}
