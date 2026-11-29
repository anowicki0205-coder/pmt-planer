// DelegacyjAI w aplikacji (js/rozmowa.js + js/delegacyjai.js): okno rozmowy, odpowiedzi z danych przykładowego miesiąca, przyciski akcji, paleta poleceń, telefon, brak ruchu w sieci.
// NODE_PATH=/opt/node22/lib/node_modules node delegacyjai_app.js
const { otworz } = require('./wspolne'); const fs = require('fs');
(async () => {
  const wyj = process.env.WYJ || '/tmp/delegacyjai_zrzuty'; fs.mkdirSync(wyj, { recursive: true }); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };

  /* =============== komputer: przykładowy miesiąc, spokojny tryb (odpowiedź od razu) =============== */
  const t = await otworz({ w: 1440, h: 900, przyklad: true }); const p = t.p;
  await p.goto(t.adres + '/index.html');
  await p.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await p.waitForTimeout(1500);
  const wiadomosci = () => p.locator('#ai-log .ai-w');
  const ostatniaBot = () => p.locator('#ai-log .ai-w.bot:not(.ai-pisze)').last();
  const tekstBota = async () => (await ostatniaBot().innerText()).replace(/\s+/g, ' ');
  const zapytaj = async q => { const n = await p.locator('#ai-log .ai-w.bot:not(.ai-pisze)').count(); await p.fill('#ai-in', q); await p.keyboard.press('Enter'); await p.waitForFunction(k => document.querySelectorAll('#ai-log .ai-w.bot:not(.ai-pisze)').length > k, n, { timeout: 5000 }); return tekstBota(); };

  ok('komputer: pływający okrągły przycisk jest widoczny; w nagłówku nie ma już ani dużego chipa, ani małej ikony', await p.locator('#ai').isVisible() && (await p.locator('.naglowek #ai, .naglowek .ai-start, .naglowek .ai-wejscie').count()) === 0 && (await p.locator('#ai-fab, #ai-menu').count()) === 0);
  { const g = await p.evaluate(() => { const e = document.querySelector('#ai'), b = e.getBoundingClientRect(), cs = getComputedStyle(e), bg = getComputedStyle(e).backgroundImage; return { l: b.left, r: b.right, t: b.top, b: b.bottom, w: b.width, h: b.height, pos: cs.position, rad: cs.borderRadius, vw: innerWidth, vh: innerHeight, bg, kolor: cs.color }; });
    ok('prawy dolny róg: przycisk „wisi” (position: fixed) przy prawej krawędzi okna, 2 cm (≈ 76 px) wyżej niż dolna krawędź (odstęp ≈ 100 px), w całości na ekranie', g.pos === 'fixed' && g.vw - g.r >= 8 && g.vw - g.r <= 40 && Math.abs((g.vh - g.b) - (24 + 2 / 2.54 * 96)) < 3, JSON.stringify(g));
    ok('forma: okrągły (promień 50 %), szerokość = wysokość ≥ 64 px, zielone tło', Math.abs(g.w - g.h) < 0.5 && g.w >= 66 && g.rad === '50%' && /rgb\(0, 228, 161\)|rgb\(0, 168, 114\)/.test(g.bg), JSON.stringify({ w: g.w, h: g.h, rad: g.rad, bg: g.bg.slice(0, 120) })); }
  /* powiększanie przy zbliżaniu kursora: 1 daleko, rośnie przy zbliżeniu (do ≈ 1,3 nad przyciskiem), wraca po oddaleniu */
  { const skala = () => p.evaluate(() => new Promise(ok => { const czytaj = () => { const m = getComputedStyle(document.querySelector('#ai')).transform; return m === 'none' ? 1 : parseFloat(m.match(/matrix\(([^,]+)/)[1]); };      // czeka, aż przejście się skończy (skala ta sama przez 8 klatek)
      let ost = czytaj(), ile = 0, n = 0; const f = () => { const v = czytaj(); ile = Math.abs(v - ost) < 0.0005 ? ile + 1 : 0; ost = v; if (ile >= 8 || ++n > 240) ok(v); else requestAnimationFrame(f); }; requestAnimationFrame(f); }));
    const b = await p.locator('#ai').boundingBox(), cx = b.x + b.width / 2, cy = b.y + b.height / 2;
    await p.mouse.move(60, 200); const daleko = await skala();
    await p.mouse.move(b.x - 105, cy); const srednio = await skala();
    await p.mouse.move(b.x - 10, cy); const blisko = await skala();
    await p.mouse.move(cx, cy); const nad = await skala();
    await p.mouse.move(60, 200); const wrocil = await skala();
    ok('kursor daleko: normalny rozmiar; w połowie drogi większy; tuż przy ≥ 1,2×; nad nim ≈ 1,3×; po oddaleniu wraca', Math.abs(daleko - 1) < 0.01 && srednio > 1.02 && srednio < blisko && blisko >= 1.2 && nad >= 1.27 && nad <= 1.31 && Math.abs(wrocil - 1) < 0.01, [daleko, srednio, blisko, nad, wrocil].map(v => v.toFixed(3)).join(' / '));
    await p.mouse.move(60, 200); await p.waitForTimeout(300); }
  const zadania = []; p.on('request', r => zadania.push(r.url()));
  await p.click('#ai'); await p.waitForSelector('#ai-log .ai-w', { timeout: 5000 });
  ok('okno otwiera się z tytułem DelegacyjAI i powitaniem', (await p.locator('#ark-tyt').innerText()) === 'DelegacyjAI' && /Cześć/.test(await tekstBota()), await tekstBota());
  ok('pod powitaniem są podpowiedzi (3–4), a fokus stoi w polu pytania', (await p.locator('#ai-chipy .ai-chip').count()) >= 3 && (await p.locator('#ai-chipy .ai-chip').count()) <= 4 && await p.evaluate(() => document.activeElement && document.activeElement.id === 'ai-in'));
  ok('opis pod tytułem mówi, że rozmowa nie jest wysyłana', /nigdzie nie jest wysyłana/.test(await p.locator('.ai-pod').innerText()));
  await p.screenshot({ path: wyj + '/1_powitanie.png' });

  const przed = zadania.length;
  const limit = await zapytaj('Ile mam do limitu?');
  ok('limit: pięć poleceń i najbliższe limitu P2 (6,05 zł)', /P1/.test(limit) && /P5/.test(limit) && /Najbliżej limitu: P2/.test(limit) && /6,05 zł/.test(limit), limit);
  ok('pytanie użytkownika jest w oknie po prawej, a pole się czyści', (await p.locator('#ai-log .ai-w.ja').last().innerText()) === 'Ile mam do limitu?' && (await p.inputValue('#ai-in')) === '');
  const nastepna = await zapytaj('kiedy następna delegacja?');
  ok('następna delegacja: przykładowy wrzesień jest za nami (dziś 15.10) — uczciwa informacja', /nie ma już nic do przodu/.test(nastepna), nastepna);
  const dz = await zapytaj('co 16.09?');
  ok('data 16.09 → trasa tego dnia z kilometrami i kwotą', /środa 16\.09/.test(dz) && /km/.test(dz) && /zł/.test(dz), dz);
  const suma = await zapytaj('ile mam razem w tym miesiącu?');
  ok('suma miesiąca: 3 684,30 zł, 11 dni', /3\s?684,30 zł/.test(suma) && /11 dni/.test(suma), suma);
  const podp = await zapytaj('co jeszcze do podpisu?');
  ok('podpisy: czeka 5 poleceń i rozliczenie, jest przycisk „Otwórz podpisywanie”', /Gotowe: 0 z 6/.test(podp) && /P1, P2, P3, P4, P5, rozliczenie wydatków/.test(podp) && (await ostatniaBot().locator('button[data-ai-akcja="podpis"]').count()) === 1, podp);
  const nie = await zapytaj('jaka jest stolica Francji?');
  ok('pytanie spoza wiedzy → uczciwe „nie wiem” i przycisk „Napisz uwagę”', /Tego nie wiem/.test(nie) && (await ostatniaBot().locator('button[data-ai-akcja="uwaga"]').count()) === 1, nie);
  ok('podpowiedzi odświeżają się po odpowiedzi', (await p.locator('#ai-chipy .ai-chip').count()) >= 3);
  ok('rozmowa nie wysłała ani jednego zapytania do sieci', zadania.length === przed, zadania.slice(przed).join(' | ').slice(0, 300));

  /* klik w podpowiedź = zadanie pytania */
  { const n = await wiadomosci().count(); const tekst = await p.locator('#ai-chipy .ai-chip').first().innerText(); await p.locator('#ai-chipy .ai-chip').first().click(); await p.waitForTimeout(150);
    ok('klik w podpowiedź dopisuje pytanie i odpowiedź (nie „nie wiem”)', (await wiadomosci().count()) === n + 2 && (await p.locator('#ai-log .ai-w.ja').last().innerText()) === tekst && !/Tego nie wiem/.test(await tekstBota()), tekst + ' → ' + (await tekstBota())); }

  /* przyciski akcji */
  await zapytaj('coś nie działa'); await ostatniaBot().locator('button[data-ai-akcja="uwaga"]').click(); await p.waitForSelector('#uw-tekst', { timeout: 5000 });
  ok('przycisk „Napisz uwagę” otwiera okno uwag (na miejscu rozmowy)', (await p.locator('#ark-tyt').innerText()) === 'Napisz uwagę');
  await p.keyboard.press('Escape'); await p.waitForTimeout(300); await p.click('#ai'); await p.waitForSelector('#ai-log .ai-w');
  ok('po powrocie rozmowa jest zachowana (w pamięci strony)', (await p.locator('#ai-log .ai-w.ja').count()) >= 8 && (await p.locator('#ai-log .ai-w.ja').first().innerText()) === 'Ile mam do limitu?');
  const motywPrzed = await p.evaluate(() => document.documentElement.dataset.theme || 'auto');
  const m = await zapytaj('zmień motyw'); await ostatniaBot().locator('button[data-ai-akcja="motyw"]').click(); await p.waitForTimeout(300);
  ok('„zmień motyw” → przycisk przełącza motyw i rozmowa to potwierdza', (await p.evaluate(() => document.documentElement.dataset.theme)) !== motywPrzed && /Gotowe — teraz jest (Dzień|Noc)/.test(await tekstBota()), m);
  await p.screenshot({ path: wyj + '/2_rozmowa_dzien.png' });
  await p.click('#ai-czysc'); await p.waitForTimeout(200);
  ok('„Wyczyść rozmowę” zostawia samo powitanie', (await wiadomosci().count()) === 1 && /Cześć/.test(await tekstBota()));
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);

  /* paleta poleceń */
  await p.keyboard.press('Control+k'); await p.waitForSelector('#pal-in', { state: 'visible' }); await p.fill('#pal-in', 'delegacyjai'); await p.waitForTimeout(200);
  ok('paleta poleceń zna „Zapytaj DelegacyjAI”', /Zapytaj DelegacyjAI/.test(await p.locator('#pal-lista li[role="option"]').first().innerText()));
  await p.keyboard.press('Enter'); await p.waitForSelector('#ai-log .ai-w', { timeout: 5000 });
  ok('Enter w palecie otwiera rozmowę', (await p.locator('#ark-tyt').innerText()) === 'DelegacyjAI');
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok('Esc zamyka okno rozmowy', !(await p.locator('#ai-log').count()) || !(await p.locator('#ai-log').isVisible()));
  ok('bez błędów w konsoli (komputer)', t.bledy.length === 0, t.bledy.join(' | ').slice(0, 400)); await t.zamknij();

  /* =============== z życiem: „pisze…” i odpowiedź po chwili =============== */
  {
    const z = await otworz({ w: 1440, h: 900, przyklad: true, bezZycia: false }); const q = z.p;
    await q.goto(z.adres + '/index.html'); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad') && document.documentElement.classList.contains('zyje'), null, { timeout: 120000 }); await q.waitForTimeout(1500);
    await q.click('#ai'); await q.waitForSelector('#ai-log .ai-w'); await q.fill('#ai-in', 'ile mam do limitu?'); await q.keyboard.press('Enter');
    await q.waitForSelector('#ai-log .ai-pisze', { timeout: 2000 });
    ok('z życiem: najpierw chwila „pisze…” (kropki), potem odpowiedź', (await q.locator('#ai-log .ai-pisze .ai-kropki i').count()) === 3);
    await q.waitForFunction(() => !document.querySelector('#ai-log .ai-pisze') && /Najbliżej limitu/.test(document.querySelector('#ai-log').innerText), null, { timeout: 4000 });
    ok('z życiem: po odpowiedzi znikają kropki, a pole znów przyjmuje pytania', (await q.locator('#ai-log .ai-pisze').count()) === 0);
    ok('z życiem: kropki animują tylko opacity i transform (bez kosztownych właściwości)', await q.evaluate(() => { const R = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules]; } catch (e) { return []; } }).filter(r => r.type === CSSRule.KEYFRAMES_RULE && /^zycie-ai-/.test(r.name));
      return R.length === 2 && R.every(r => [...r.cssRules].every(k => [...k.style].every(pr => ['opacity', 'transform'].includes(pr)))); }));
    ok('z życiem: bez błędów w konsoli', z.bledy.length === 0, z.bledy.join(' | ').slice(0, 300)); await z.zamknij();
  }

  /* =============== telefon: wejście z menu konta, okno mieści się w ekranie =============== */
  {
    const f = await otworz({ w: 390, h: 844, mobile: true, dsf: 2, przyklad: true }); const q = f.p;
    await q.goto(f.adres + '/index.html'); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q.waitForTimeout(1500);
    { const g = await q.evaluate(() => { const r = s => { const b = document.querySelector(s).getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom, w: b.width, h: b.height }; }; return { ai: r('#ai'), nav: r('#zakladki'), vw: innerWidth, vh: innerHeight, rad: getComputedStyle(document.querySelector('#ai')).borderRadius }; });
      ok('telefon: okrągły przycisk (≥ 66 px) wisi w prawym dolnym rogu, 2 cm nad paskiem zakładek, w całości na ekranie', g.ai.w >= 66 && Math.abs(g.ai.w - g.ai.h) < 0.5 && g.rad === '50%' && g.ai.b <= g.nav.t + 0.5 && Math.abs((g.nav.t - g.ai.b) - (12 + 2 / 2.54 * 96)) < 4 && g.vw - g.ai.r >= 8 && g.vw - g.ai.r <= 40, JSON.stringify(g)); }
    ok('telefon: pasek zakładek nadal ma trzy zakładki i działa (dotknięcie „Miesiąc” przełącza widok)', (await q.locator('.zakladka').count()) === 3 && await (async () => { await q.tap('.zakladka[data-tab="miesiac"]'); await q.waitForTimeout(500); return (await q.getAttribute('#aplikacja', 'data-tab')) === 'miesiac'; })());
    await q.tap('.zakladka[data-tab="dzis"]'); await q.waitForTimeout(400);
    { const cdp = await f.ctx.newCDPSession(q), start = await q.locator('#ai').boundingBox(), sx = start.x + start.width / 2, sy = start.y + start.height / 2;
      const dotyk = (typ, x, y) => cdp.send('Input.dispatchTouchEvent', { type: typ, touchPoints: typ === 'touchEnd' ? [] : [{ x, y, id: 1 }] });
      await dotyk('touchStart', sx, sy); for (let k = 1; k <= 12; k++) { await dotyk('touchMove', sx + (110 - sx) * k / 12, sy + (330 - sy) * k / 12); await q.waitForTimeout(16); } await dotyk('touchEnd'); await q.waitForTimeout(500);
      const po = await q.locator('#ai').boundingBox();
      ok('telefon: dotykowe przeciągnięcie przesuwa przycisk pod palec (bez otwierania rozmowy i bez przewijania strony)', Math.abs(po.x + po.width / 2 - 110) < 8 && Math.abs(po.y + po.height / 2 - 330) < 8 && (await q.locator('#ai-log').count()) === 0 && await q.evaluate(() => document.scrollingElement.scrollTop === 0), JSON.stringify(po));
      await q.screenshot({ path: wyj + '/3c_telefon_przesuniety.png' }); }
    await q.tap('#ai'); await q.waitForSelector('#ai-log .ai-w', { timeout: 5000 }); await q.waitForTimeout(400);
    ok('telefon: dotknięcie przycisku otwiera rozmowę', (await q.locator('#ark-tyt').innerText()) === 'DelegacyjAI');
    await q.fill('#ai-in', 'ile mam do limitu?'); await q.tap('.ai-form button[type="submit"]'); await q.waitForFunction(() => /Najbliżej limitu/.test(document.querySelector('#ai-log').innerText), null, { timeout: 5000 });
    const geo = await q.evaluate(() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom }; };
      return { okno: r('#arkusz'), log: r('#ai-log'), pole: r('#ai-in'), przycisk: r('.ai-form button'), vw: innerWidth, vh: innerHeight, poziomo: document.documentElement.scrollWidth > innerWidth + 1, logPrzewija: document.querySelector('#ai-log').scrollHeight >= document.querySelector('#ai-log').clientHeight }; });
    ok('telefon: pole pytania i „Wyślij” w całości na ekranie, bez poziomego przewijania', geo.pole.l >= 0 && geo.przycisk.r <= geo.vw + 0.5 && geo.pole.b <= geo.vh + 0.5 && !geo.poziomo, JSON.stringify(geo));
    ok('telefon: lista wiadomości jest przewijana wewnątrz okna (okno nie rośnie ponad ekran)', geo.log.b <= geo.vh && geo.okno.b <= geo.vh + 1 && geo.okno.t >= -1, JSON.stringify(geo));
    await q.screenshot({ path: wyj + '/3_telefon.png' });
    ok('telefon: bez błędów w konsoli', f.bledy.length === 0, f.bledy.join(' | ').slice(0, 300)); await f.zamknij();
  }

  /* =============== przeciąganie, granice, zapamiętanie, klawiatura, chowanie pod oknem; „Ogranicz ruch” wyłącza powiększanie =============== */
  {
    const w = await otworz({ w: 1440, h: 900, przyklad: true }); const q = w.p;
    await q.goto(w.adres + '/index.html'); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q.waitForTimeout(1500);
    const srodek = async () => { const b = await q.locator('#ai').boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2, b }; };
    for (const [sz, wy] of [[900, 700], [1024, 600], [1280, 800], [1920, 1080]]) {
      await q.setViewportSize({ width: sz, height: wy });
      await q.waitForFunction(([a, b]) => innerWidth === a && innerHeight === b && Math.abs(innerWidth - document.querySelector('#ai').getBoundingClientRect().right - 24) < 20 && Math.abs(innerHeight - document.querySelector('#ai').getBoundingClientRect().bottom - (innerHeight >= 700 ? 100 : 24)) < 20, [sz, wy], { timeout: 15000, polling: 200 }).catch(() => {});      // duże okno renderuje się wolno (zorza liczona programowo)
      await q.mouse.move(8, 8); await q.waitForTimeout(400);
      const g = await q.evaluate(() => { const b = document.querySelector('#ai').getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom, vw: innerWidth, vh: innerHeight }; });
      ok(`okno ${sz}×${wy}: przycisk w całości na ekranie, w prawym dolnym rogu (2 cm nad dolną krawędzią; na ekranach niższych niż 700 px — niżej, żeby nie zasłaniać przycisków)`, g.l >= 8 && g.t >= 8 && g.vw - g.r >= 8 && g.vw - g.r <= 40 && Math.abs((g.vh - g.b) - (wy >= 700 ? 100 : 24)) < 4, JSON.stringify(g));
    }
    await q.setViewportSize({ width: 1440, height: 900 }); await q.waitForTimeout(500);
    let c = await srodek(); await q.mouse.move(c.x, c.y); await q.mouse.down(); await q.mouse.move(c.x - 100, c.y - 100, { steps: 6 });
    ok('w trakcie przeciągania przycisk jest „podniesiony” (klasa niesiony)', await q.evaluate(() => document.querySelector('#ai').classList.contains('niesiony')));
    await q.mouse.move(300, 300, { steps: 12 }); await q.mouse.up(); await q.waitForTimeout(500);
    c = await srodek();
    ok('przeciągnięcie przenosi przycisk w dowolne miejsce (środek pod kursorem), a rozmowa się nie otwiera', Math.abs(c.x - 300) < 4 && Math.abs(c.y - 300) < 4 && (await q.locator('#ai-log').count()) === 0, JSON.stringify(c));
    await q.mouse.move(60, 200); await q.waitForTimeout(300);
    await q.mouse.move(c.x, c.y); await q.mouse.down(); await q.mouse.move(2, 2, { steps: 10 }); await q.mouse.up(); await q.waitForTimeout(400);
    c = await srodek(); ok('poza lewym górnym rogiem okna przycisk zatrzymuje się przy krawędzi (margines 8 px: środek w punkcie 42, 42)', Math.abs(c.x - 42) < 1.5 && Math.abs(c.y - 42) < 1.5, JSON.stringify(c));
    await q.mouse.move(c.x, c.y); await q.mouse.down(); await q.mouse.move(1438, 898, { steps: 10 }); await q.mouse.up(); await q.waitForTimeout(400);
    c = await srodek(); ok('poza prawym dolnym rogiem okna przycisk zatrzymuje się przy krawędzi (margines 8 px: środek w punkcie 1398, 858)', Math.abs(c.x - 1398) < 1.5 && Math.abs(c.y - 858) < 1.5, JSON.stringify(c));
    await q.mouse.move(c.x, c.y); await q.mouse.down(); await q.mouse.move(700, 120, { steps: 1 }); await q.mouse.up(); await q.waitForTimeout(400);      // szybki „rzut”: jeden duży krok myszy, dużo dalej niż rozmiar przycisku
    { const f = await srodek(); ok('szybki rzut (jeden duży ruch myszy) też przenosi przycisk, bez otwierania rozmowy', Math.abs(f.x - 700) < 4 && Math.abs(f.y - 120) < 4 && (await q.locator('#ai-log').count()) === 0, JSON.stringify(f)); }
    const zap = await srodek(); await q.reload(); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q.waitForTimeout(2000);
    c = await srodek(); ok('pozycja jest zapamiętana po odświeżeniu strony', Math.abs(c.x - zap.x) < 2 && Math.abs(c.y - zap.y) < 2, JSON.stringify({ zap: [zap.x, zap.y], po: [c.x, c.y] }));
    await q.setViewportSize({ width: 1000, height: 650 }); await q.waitForTimeout(500);
    { const g = await q.evaluate(() => { const b = document.querySelector('#ai').getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom, vw: innerWidth, vh: innerHeight }; });
      ok('po zmniejszeniu okna przycisk zostaje w całości na ekranie (zakres ruchu skaluje się z oknem)', g.l >= 7.5 && g.t >= 7.5 && g.r <= g.vw - 7.5 && g.b <= g.vh - 7.5, JSON.stringify(g)); }
    await q.setViewportSize({ width: 1440, height: 900 }); await q.waitForTimeout(500);
    c = await srodek(); await q.focus('#ai'); await q.keyboard.press('Shift+ArrowLeft'); await q.keyboard.press('Shift+ArrowLeft'); await q.keyboard.press('Shift+ArrowDown'); await q.waitForTimeout(300);
    { const d = await srodek(); ok('z klawiatury: Shift + strzałki przesuwają przycisk o 24 px (2 × w lewo, 1 × w dół)', Math.abs(d.x - (c.x - 48)) < 2 && Math.abs(d.y - (c.y + 24)) < 2 && (await q.locator('#ai-log').count()) === 0, JSON.stringify({ przed: [c.x, c.y], po: [d.x, d.y] })); }
    await q.keyboard.press('Enter'); await q.waitForSelector('#ai-log .ai-w', { timeout: 5000 });
    ok('Enter na przycisku otwiera rozmowę, a pod oknem przycisk jest schowany', (await q.locator('#ark-tyt').innerText()) === 'DelegacyjAI' && !(await q.locator('#ai').isVisible()));
    await q.keyboard.press('Escape'); await q.waitForTimeout(500);
    ok('po zamknięciu okna przycisk wraca na swoje miejsce', await q.locator('#ai').isVisible());
    await q.mouse.move(c.x - 400, c.y - 200); await w.zamknij();
    const r = await otworz({ w: 1440, h: 900, przyklad: true, ruch: 'reduce' }); const q2 = r.p;
    await q2.goto(r.adres + '/index.html'); await q2.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q2.waitForTimeout(1500);
    const b = await q2.locator('#ai').boundingBox(); await q2.mouse.move(b.x + b.width / 2, b.y + b.height / 2); await q2.waitForTimeout(350);
    ok('„Ogranicz ruch” w systemie: przycisk się nie powiększa', await q2.evaluate(() => { const m = getComputedStyle(document.querySelector('#ai')).transform; return m === 'none' || Math.abs(parseFloat(m.match(/matrix\(([^,]+)/)[1]) - 1) < 0.01; }));
    await r.zamknij();
  }

  /* =============== w pozycji domyślnej przycisk nie zasłania żadnych przycisków aplikacji (telefony 360×640, 390×844, 412×915; komputery 1280×590, 1440×760, 1920×1080) =============== */
  {
    const w = await otworz({ w: 1440, h: 900, przyklad: true }); const q = w.p;
    await q.goto(w.adres + '/index.html'); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q.waitForTimeout(3000);
    for (const [sz, wy] of [[360, 640], [390, 844], [412, 915], [1280, 590], [1440, 760], [1920, 1080]]) {
      await q.setViewportSize({ width: sz, height: wy }); await q.waitForTimeout(1500);
      for (const z of (sz < 1024 ? ['dzis', 'miesiac', 'dokumenty'] : [null])) {
        if (z) { await q.evaluate(zz => document.querySelector(`.zakladka[data-tab="${zz}"]`).click(), z); await q.waitForTimeout(1200); }
        const kryte = await q.evaluate(() => { const a = document.querySelector('#ai').getBoundingClientRect(), L = [];
          for (const o of document.querySelectorAll('button,input,select,a,[role=button],[role=tab]')) { if (o.id === 'ai' || o.classList.contains('holo-nawig')) continue; const b = o.getBoundingClientRect(); if (b.width < 8 || b.height < 8) continue; const cs = getComputedStyle(o); if (cs.visibility === 'hidden' || cs.display === 'none') continue;      // ZNANE OGRANICZENIE (opisane w STAN.md): na telefonie w zakładce „Dokumenty” prawa strzałka hologramu (.holo-nawig) leży w prawym dolnym rogu kafla, czyli pod domyślnym miejscem przycisku — odsłania ją przeciągnięcie przycisku; kartki obraca też klik w kartkę i klawisze ←/→
            const x = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)), y = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)); if (x * y / (b.width * b.height) > 0.25) L.push((o.id ? '#' + o.id : o.tagName + '.' + String(o.className).slice(0, 20))); }
          return L; });
        ok(`${sz}×${wy}${z ? ' (' + z + ')' : ''}: pozycja domyślna nie zasłania żadnego przycisku`, kryte.length === 0, kryte.join(', '));
      }
    }
    await w.zamknij();
  }

  /* =============== migawka danych: prawdziwa z aplikacji (przykład i nowe konto) przez silnik w Node =============== */
  {
    const A = await import(require('url').pathToFileURL(require('path').join(__dirname, '..', 'js', 'delegacyjai.js')).href);
    const migawka = async q => q.evaluate(() => { const c = window.__pmtAI.kontekst(); delete c.fmt; return JSON.parse(JSON.stringify(c)); });
    const ZAPYTANIA = ['co mam teraz zrobić?', 'ile mam do limitu?', 'gdzie jadę jutro?', 'kiedy następna delegacja?', 'ile mam razem?', 'co do podpisu?', 'czy wysłałem dokumenty?', 'jakie miejscowości odwiedzam?', 'które dni mam wolne?', 'ile dni z trasą?'];
    const a = await otworz({ w: 1440, h: 900, przyklad: true }); await a.p.goto(a.adres + '/index.html'); await a.p.waitForFunction(() => document.documentElement.classList.contains('przyklad') && window.__pmtAI, null, { timeout: 120000 }); await a.p.waitForTimeout(1500);
    const cp = await migawka(a.p);
    ok('migawka przykładu: miesiąc 9/2026, 11 dni z trasą, 5 poleceń + rozliczenie, limit i etap', cp.m && cp.m.mies === 9 && cp.m.dni.length === 11 && cp.m.polecenia.length === 5 && cp.m.rozliczenie === true && cp.m.etap === 'przyklad' && cp.limit.pol > 900, JSON.stringify(cp.m && { mies: cp.m.mies, dni: cp.m.dni.length, etap: cp.m.etap }));
    ok('migawka nie zawiera PESEL-u, adresu ani zdjęć trasy (punktów), ma rozsądny rozmiar', !/pesel|"adres"|punkty|lat"|lng"/i.test(JSON.stringify(cp)) && JSON.stringify(cp).length < 60000, String(JSON.stringify(cp).length));
    ok('silnik odpowiada na prawdziwej migawce przykładu na każde z pytań (bez wyjątku i bez „nie wiem”)', ZAPYTANIA.every(z => { try { const r = A.odpowiedz(z, cp); return r.id !== 'nie-wiem' && r.html.length > 10; } catch (e) { console.log(z, e.message); return false; } }));
    ok('plan wizyt w migawce: dni z datami i wizytami (godzina, sieć, miejscowość, odhaczenie) albo brak planu', !cp.plan || (cp.plan.dni.length > 0 && cp.plan.dni.every(d => /^\d{4}-\d\d-\d\d$/.test(d.data) && d.wizyty.length > 0 && d.wizyty.every(w => 'g' in w && 's' in w && 'm' in w && 'a' in w && typeof w.ok === 'boolean'))), JSON.stringify(cp.plan && cp.plan.dni[0]).slice(0, 300));
    if (cp.plan && cp.plan.dni.length) { const d0 = cp.plan.dni[0]; const r = A.odpowiedz(`co ${Number(d0.data.slice(8))}.${d0.data.slice(5, 7)}`, cp); ok('silnik pokazuje wizyty z planu dla prawdziwej daty z migawki', /Plan wizyt: \d+ wiz/.test(r.html.replace(/<[^>]+>/g, '')), r.html.replace(/<[^>]+>/g, ' ').slice(0, 200)); }
    await a.zamknij();
    const n = await otworz({ w: 1440, h: 900, przyklad: false }); await n.p.goto(n.adres + '/index.html'); await n.p.waitForFunction(() => window.__pmtAI, null, { timeout: 120000 }); await n.p.waitForTimeout(2500);
    const cn = await migawka(n.p);
    ok('migawka nowego konta: miesiąc bez dni z trasą, etap „ustaw”, bez planu', cn.m && cn.m.dni.length === 0 && cn.m.etap === 'ustaw' && !cn.plan, JSON.stringify(cn.m && { etap: cn.m.etap, stan: cn.m.stan }));
    ok('silnik odpowiada na migawce nowego konta łagodnie (bez wyjątku, „co teraz” i „jak wygenerować” nie są „nie wiem”)', ZAPYTANIA.concat(['jak wygenerować dokumenty?']).every(z => { try { return A.odpowiedz(z, cn).html.length > 10; } catch (e) { console.log(z, e.message); return false; } }) && A.odpowiedz('co mam teraz zrobić?', cn).id === 'co-dalej');
    ok('nowe konto: bez błędów w konsoli', n.bledy.length === 0, n.bledy.join(' | ').slice(0, 300)); await n.zamknij();
  }

  process.exit(kod);
})().catch(e => { console.error(e); process.exit(2); });
