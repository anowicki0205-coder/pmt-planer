// Chmurka nad oknem logowania (js/odswiezanie.js): zwykłe otwarcie (strona z pamięci service workera) → prośba „odśwież na twardo: Ctrl + F5 / Fn + Ctrl + F5”;
// twarde odświeżenie (Ctrl + F5 — tu: Page.reload z ignoreCache, tak jak robi to przeglądarka) i pierwsze wejście → „✓ najnowsza wersja”. Tylko komputer, tylko formularz logowania.
// NODE_PATH=/opt/node22/lib/node_modules node odswiezanie_app.js     (zrzuty: WYJ=/ścieżka, domyślnie /tmp/odswiezanie_zrzuty)
const { otworz } = require('./wspolne'); const { BackendMock } = require('./backend_mock'); const fs = require('fs');
(async () => {
  const wyj = process.env.WYJ || '/tmp/odswiezanie_zrzuty'; fs.mkdirSync(wyj, { recursive: true }); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const rada = (p, id = 'odsw-rada') => p.evaluate(id => { const e = document.querySelector('#' + id); if (!e) return null; const r = e.getBoundingClientRect(), a = document.querySelector('#arkusz').getBoundingClientRect(), k = document.querySelector('#dz-kod');
    const kr = k ? k.getBoundingClientRect() : null;
    return { stan: e.dataset.stan, strona: e.dataset.strona, tekst: e.innerText.replace(/\s+/g, ' '), schowana: e.classList.contains('schowana'), r: { t: r.top, b: r.bottom, l: r.left, p: r.right }, a: { t: a.top, b: a.bottom, l: a.left, p: a.right },
      naOknie: !(r.bottom <= a.top || r.top >= a.bottom || r.right <= a.left || r.left >= a.right), nachodzi: !!kr && !(r.bottom <= kr.top || r.top >= kr.bottom || r.right <= kr.left || r.left >= kr.right), vw: innerWidth, vh: innerHeight, ster: !!navigator.serviceWorker.controller, kier: e.dataset.kierunek }; }, id);
  const czekajLogowanie = p => p.waitForSelector('#dz-form', { timeout: 120000 }).then(() => p.waitForTimeout(1200));

  /* ---- komputer ---- */
  const B = new BackendMock();
  const t = await otworz({ w: 1440, h: 900, zalogowany: false, backend: B, dsf: 2 }); const p = t.p;
  await p.goto(t.adres + '/index.html'); await czekajLogowanie(p);
  const r0 = await rada(p);
  ok('pierwsze wejście (strona prosto z sieci, bez kopii w pamięci): zielone „✓ Najnowsza wersja”, bez prośby o Ctrl + F5', r0 && r0.stan === 'ok' && !r0.ster && /najnowszą wersję/i.test(r0.tekst) && !/Ctrl/.test(r0.tekst), JSON.stringify(r0));
  /* service worker (kopia aplikacji w pamięci przeglądarki) rejestruje się po zalogowaniu — powracający użytkownik ma go już przy następnym otwarciu; nowa karta = nowe logowanie */
  const zalogujINowaKarta = async (tt, pp) => {
    await pp.fill('#dz-kod', '12345'); await pp.fill('#dz-haslo', 'haslo123'); await pp.keyboard.press('Enter');
    await pp.waitForFunction(() => !document.querySelector('#arkusz-tlo').classList.contains('dostep'), null, { timeout: 120000 });
    await pp.waitForFunction(() => !!navigator.serviceWorker.controller, null, { timeout: 60000 }); await pp.waitForTimeout(500);
    const np = await tt.ctx.newPage(); np.setDefaultTimeout(180000);
    np.on('pageerror', e => tt.bledy.push('PAGEERR ' + e.message)); np.on('console', m => { if (m.type() === 'error') tt.bledy.push('KONSOLA ' + m.text().slice(0, 200)); });
    await np.goto(tt.adres + '/index.html'); await czekajLogowanie(np); return np;
  };
  const p1 = p; const p2 = await zalogujINowaKarta(t, p1); await p1.close();
  await (async p => {
  const r1 = await rada(p);
  ok('zwykłe otwarcie (strona z pamięci przeglądarki — mogła być stara): prośba „Zanim się zalogujesz … odśwież na twardo: Fn + Ctrl + F5” (laptop na pierwszym miejscu), a „Ctrl + F5” jako wariant bez Fn', r1 && r1.ster && r1.stan === 'prosba' && /Zanim się zalogujesz/i.test(r1.tekst) && /DelegAI/.test(r1.tekst) && /naciśnij Fn \+ Ctrl \+ F5/.test(r1.tekst) && /bez Fn: Ctrl \+ F5/.test(r1.tekst), JSON.stringify(r1 && r1.tekst));
  ok('chmurka stoi NAD oknem logowania (ogonek w dół), wyśrodkowana nad nim, w całości na ekranie i nie zasłania pól', r1.kier === 'nad' && r1.r.b <= r1.a.t - 6 && Math.abs((r1.r.l + r1.r.p) / 2 - (r1.a.l + r1.a.p) / 2) < 4 && r1.r.t >= 0 && r1.r.l >= 0 && r1.r.p <= r1.vw && !r1.nachodzi, JSON.stringify({ r: r1.r, a: r1.a }));
  await p.screenshot({ path: wyj + '/1_prosba_ctrl_f5.png' });
  /* twarde odświeżenie: przeglądarka pomija kopię w pamięci (service worker) — tak działa Ctrl + F5 */
  const cdp = await p.context().newCDPSession(p);
  await Promise.all([p.waitForNavigation({ timeout: 60000 }), cdp.send('Page.reload', { ignoreCache: true })]); await czekajLogowanie(p);
  const r2 = await rada(p);
  ok('po twardym odświeżeniu (Ctrl + F5) strona to rozpoznaje: zielone „✓ Najnowsza wersja … Możesz się logować”', r2 && !r2.ster && r2.stan === 'ok' && /Możesz się logować/.test(r2.tekst) && /DelegAI/.test(r2.tekst), JSON.stringify(r2));
  await p.screenshot({ path: wyj + '/2_po_ctrl_f5.png' });
  { const pu = await rada(p, 'odsw-pulpit'), x = pu ? pu.tekst : '';
    ok('instrukcja instalacji to OSOBNE okno, od razu widoczne (bez klikania): „Chcesz mieć program na pulpicie?”, ikona „Zainstaluj” w pasku adresu → Zainstaluj, skrót na pulpicie', !!pu && !pu.schowana && /Chcesz mieć program na pulpicie/.test(x) && /Zainstaluj/.test(x) && /pulpicie/.test(x), x.slice(0, 200));
    const r1b = await rada(p);
    ok('okno z instrukcją stoi z boku okna logowania (komputer), a okno o odświeżeniu nad nim; żadne nie nachodzi na okno logowania ani na drugie', pu && !pu.naOknie && !r1b.naOknie && ['prawo', 'lewo'].includes(pu.kier) && r1b.kier === 'nad' && (pu.r.b <= r1b.r.t || pu.r.t >= r1b.r.b || pu.r.p <= r1b.r.l || pu.r.l >= r1b.r.p), JSON.stringify({ pu: pu && pu.r, r: r1b.r, a: r1b.a }));
    await p.screenshot({ path: wyj + '/3_instalacja.png' });
    await p.click('#odsw-pulpit .ai-wita-x'); await p.waitForTimeout(200);
    ok('✕ w oknie instrukcji chowa tylko je — okno o twardym odświeżeniu zostaje', (await rada(p, 'odsw-pulpit')) === null && !!(await rada(p)));
    await p.screenshot({ path: wyj + '/4_tylko_odswiezenie.png' }); }
  /* ✕ chowa do następnego otwarcia; zwykłe otwarcie znów prosi */
  await p.click('#odsw-rada .ai-wita-x'); await p.waitForTimeout(200);
  ok('✕ w oknie o odświeżeniu chowa je (na tę wizytę)', (await rada(p)) === null);
  await p.reload(); await czekajLogowanie(p);
  ok('przy następnym zwykłym otwarciu oba okna wracają (każde logowanie zaczyna się od przypomnienia)', ((await rada(p)) || {}).stan === 'prosba' && !!(await rada(p, 'odsw-pulpit')));
  /* okno rośnie (komunikat pod polami) — chmurka idzie za oknem */
  await p.evaluate(() => { const i = document.querySelector('#dz-info'); i.textContent = 'Długi komunikat '.repeat(30); }); await p.waitForTimeout(400);
  { const r = await rada(p); ok('gdy okno logowania urośnie (np. długi komunikat), bąbel idzie za oknem (nad nim, pod nim albo obok), a gdy miejsca brak — chowa się; nigdy nie nachodzi na okno', r && (r.schowana || !r.naOknie), JSON.stringify({ schowana: r && r.schowana, r: r && r.r, a: r && r.a })); }
  await p.evaluate(() => { document.querySelector('#dz-info').textContent = ''; }); await p.waitForTimeout(500);
  { const r = await rada(p); ok('po zniknięciu komunikatu okno maleje, a chmurka wraca nad nie (nie zostaje schowana na stałe)', r && !r.schowana && r.kier === 'nad' && r.r.b <= r.a.t - 6, JSON.stringify({ schowana: r && r.schowana, r: r && r.r, a: r && r.a })); }
  /* tylko formularz logowania: „Nie pamiętam hasła” — bez chmurki */
  await p.click('#dz-reset'); await p.waitForSelector('#dr-form', { timeout: 10000 }); await p.waitForTimeout(300);
  ok('na ekranie resetu hasła chmurki nie ma (tylko przy logowaniu)', (await rada(p)) === null);
  await p.reload(); await czekajLogowanie(p);
  /* po zalogowaniu znika */
  await p.fill('#dz-kod', '12345'); await p.fill('#dz-haslo', 'haslo123'); await p.keyboard.press('Enter');
  await p.waitForFunction(() => !document.querySelector('#arkusz-tlo').classList.contains('dostep'), null, { timeout: 120000 }); await p.waitForTimeout(800);
  ok('po zalogowaniu chmurki już nie ma', (await rada(p)) === null);
  })(p2);
  console.log('  błędy konsoli (komputer):', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1;
  await t.zamknij();

  /* ---- niskie okno: nie ma miejsca ani nad, ani pod oknem logowania → chmurka się chowa (nie zasłania logowania) ---- */
  { const n = await otworz({ w: 1280, h: 560, zalogowany: false, backend: new BackendMock() }); await n.p.goto(n.adres + '/index.html'); await czekajLogowanie(n.p);
    const r = await rada(n.p); ok('bardzo niskie okno przeglądarki: chmurka nie zasłania logowania (schowana albo obok)', !r || r.schowana || !r.naOknie, JSON.stringify(r)); await n.zamknij(); }
  /* ---- Mac: Cmd + Shift + R ---- */
  { const m = await otworz({ w: 1440, h: 900, zalogowany: false, backend: new BackendMock() });
    await m.ctx.addInitScript(() => { Object.defineProperty(Navigator.prototype, 'platform', { get: () => 'MacIntel', configurable: true }); Object.defineProperty(Navigator.prototype, 'userAgentData', { get: () => undefined, configurable: true }); });
    await m.p.goto(m.adres + '/index.html'); await czekajLogowanie(m.p); const mp = await zalogujINowaKarta(m, m.p);
    const r = await rada(mp); ok('Mac: prośba podaje Cmd + Shift + R (bez Ctrl + F5 i bez Fn)', r && r.stan === 'prosba' && /Cmd \+ Shift \+ R/.test(r.tekst) && !/F5/.test(r.tekst), JSON.stringify(r && r.tekst)); await m.zamknij(); }
  /* ---- telefon: nie ma Ctrl + F5 — chmurki nie ma (aktualizacja przychodzi sama) ---- */
  { const f = await otworz({ w: 390, h: 844, mobile: true, zalogowany: false, backend: new BackendMock() }); await f.p.goto(f.adres + '/index.html'); await czekajLogowanie(f.p);
    ok('telefon: bez chmurki o Ctrl + F5', (await rada(f.p)) === null); await f.zamknij(); }
  process.exit(kod);
})().catch(e => { console.error(e); process.exit(2); });
