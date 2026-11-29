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

  ok('przycisk w nagłówku jest widoczny (komputer), a wejście z menu konta ukryte', await p.locator('#ai').isVisible() && !(await p.locator('#ai-menu').isVisible()));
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
    ok('telefon: ikona w nagłówku schowana (jak lupa), wejście jest w menu konta', !(await q.locator('#ai').isVisible()));
    await q.tap('#konto'); await q.waitForTimeout(400);
    ok('telefon: menu konta ma „Zapytaj DelegacyjAI”', await q.locator('#ai-menu').isVisible());
    await q.tap('#ai-menu'); await q.waitForSelector('#ai-log .ai-w', { timeout: 5000 }); await q.waitForTimeout(400);
    await q.fill('#ai-in', 'ile mam do limitu?'); await q.tap('.ai-form button[type="submit"]'); await q.waitForFunction(() => /Najbliżej limitu/.test(document.querySelector('#ai-log').innerText), null, { timeout: 5000 });
    const geo = await q.evaluate(() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom }; };
      return { okno: r('#arkusz'), log: r('#ai-log'), pole: r('#ai-in'), przycisk: r('.ai-form button'), vw: innerWidth, vh: innerHeight, poziomo: document.documentElement.scrollWidth > innerWidth + 1, logPrzewija: document.querySelector('#ai-log').scrollHeight >= document.querySelector('#ai-log').clientHeight }; });
    ok('telefon: pole pytania i „Wyślij” w całości na ekranie, bez poziomego przewijania', geo.pole.l >= 0 && geo.przycisk.r <= geo.vw + 0.5 && geo.pole.b <= geo.vh + 0.5 && !geo.poziomo, JSON.stringify(geo));
    ok('telefon: lista wiadomości jest przewijana wewnątrz okna (okno nie rośnie ponad ekran)', geo.log.b <= geo.vh && geo.okno.b <= geo.vh + 1 && geo.okno.t >= -1, JSON.stringify(geo));
    await q.screenshot({ path: wyj + '/3_telefon.png' });
    ok('telefon: bez błędów w konsoli', f.bledy.length === 0, f.bledy.join(' | ').slice(0, 300)); await f.zamknij();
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
