// DelegAI: pogoda na trasie w prawdziwej aplikacji (js/rozmowa.js + js/dostep.js prognozaPogody + akcja „pogoda” w atrapie backendu):
// zalogowany użytkownik z wygenerowanym miesiącem pyta o pogodę → okno pokazuje „pisze…”, pobiera prognozę przez serwer (tylko współrzędne miejscowości z trasy) i układa odpowiedź;
// stary skrypt na serwerze, limit i brak sieci dają uczciwe komunikaty; słońce i kalendarz działają bez sieci.
// NODE_PATH=/opt/node22/lib/node_modules node pogoda_app.js     (zrzuty: WYJ=/ścieżka, domyślnie /tmp/pogoda_zrzuty)
const { wpiszAdres, otworz, generuj } = require('./wspolne'); const { BackendMock } = require('./backend_mock'); const fs = require('fs');
(async () => {
  const wyj = process.env.WYJ || '/tmp/pogoda_zrzuty'; fs.mkdirSync(wyj, { recursive: true });
  const B = new BackendMock(); let kod = 0;
  B.dzisTestu = process.env.PMT_DZIEN || '2026-10-15T12:00:00';      // przeglądarka testowa ma sztuczną datę (wspolne.js: dzisTestow) — prognoza z atrapy liczy od tego samego dnia
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const t = await otworz({ w: 1280, h: 860, zalogowany: false, backend: B, dsf: 2 }); const p = t.p;
  await p.goto(t.adres + '/index.html'); await p.waitForSelector('#dz-form', { state: 'attached', timeout: 120000 }); await p.waitForTimeout(800);
  await p.fill('#dz-kod', '12345'); await p.fill('#dz-haslo', 'haslo123'); await p.keyboard.press('Enter');
  await p.waitForFunction(() => !document.querySelector('#aplikacja').classList.contains('zamknieta') && !document.querySelector('#ladowanie').classList.contains('widoczny'), null, { timeout: 180000, polling: 200 });
  await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
  await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 26-600 Radom');
  await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 30000 }); await p.waitForTimeout(3500);
  await p.click('#m-dalej'); await p.waitForTimeout(2500);      // aplikacja startuje od miesiąca rozliczeniowego (poprzedniego); prognoza dotyczy najbliższych dni, więc generujemy miesiąc bieżący
  await p.fill('#kwota-in', '2500'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  await generuj(p); await p.waitForTimeout(2500);

  const zapytaj = async (q, czekajNa = null) => {
    const n = await p.locator('#ai-log .ai-w.bot:not(.ai-pisze)').count();
    await p.fill('#ai-in', q); await p.keyboard.press('Enter');
    await p.waitForFunction(k => document.querySelectorAll('#ai-log .ai-w.bot:not(.ai-pisze)').length > k && !document.querySelector('#ai-log .ai-pisze'), n, { timeout: 60000 }); await p.waitForTimeout(250);
    return (await p.locator('#ai-log .ai-w.bot:not(.ai-pisze)').last().innerText()).replace(/\s+/g, ' ');
  };
  const migawka = () => p.evaluate(() => { const k = window.__pmtAI.kontekst(); return { dzis: k.dzis, dni: k.m.dni.map(d => ({ data: d.data, p: k.punktyDnia(d.data).length, m: k.punktyDnia(d.data).map(x => x.m), wDanych: 'punkty' in d })), dom: k.okolicaDomu() }; });
  const mg = await migawka();
  ok('DelegAI dostaje współrzędne miejscowości tylko na żądanie (funkcja, nie dane migawki) i okolicę domu zaokrągloną do 0,1°', mg.dni.length >= 5 && mg.dni.every(d => d.p >= 1 && !d.wDanych) && mg.dom && mg.dom.lat > 48 && mg.dom.lat < 55 && Math.abs(mg.dom.lat * 10 - Math.round(mg.dom.lat * 10)) < 1e-9, JSON.stringify(mg.dni[0]) + ' dom ' + JSON.stringify(mg.dom));
  const roznica = d => Math.round((new Date(d) - new Date(mg.dzis)) / 86400000);
  const pierwszy = mg.dni.find(d => d.data >= mg.dzis && roznica(d.data) <= 9) || null;
  ok('TEST SPRAWDZA PRAWDZIWY PRZEBIEG: wygenerowany miesiąc ma trasę w ciągu najbliższych 10 dni (dziś ' + mg.dzis + ')', !!pierwszy, JSON.stringify(mg.dni.map(d => d.data)));
  if (!pierwszy) { console.log('  przerwano: bez dnia z trasą w horyzoncie prognozy dalsze kontrole nic by nie sprawdzały'); await t.zamknij(); process.exit(1); }
  const dataTestu = pierwszy.data;
  await p.click('#ai'); await p.waitForSelector('#ai-okno.otwarte', { timeout: 10000 }); await p.waitForTimeout(500);
  const pyt = `jaka będzie pogoda ${Number(dataTestu.slice(8))}.${dataTestu.slice(5, 7)}`;

  /* 1. normalny przebieg */
  B.zapytaniaPogody = [];
  const o1 = await zapytaj(pyt);
  const zap = B.zapytaniaPogody || [];
  console.log('  odpowiedź:', o1.slice(0, 260));
  await p.locator('#ai-log').evaluate(e => { e.scrollTop = e.scrollHeight; }); await p.waitForTimeout(400); await p.screenshot({ path: wyj + '/1_pogoda_na_trasie.png' });
  const zakres = true;
  {
    ok('okno wysłało do serwera tylko miejscowości z trasy: kilka punktów w Polsce, w tym NIE ma adresu domowego (Radom 51.40, 21.15)', zap.length >= 1 && zap.length <= 6 && zap.every(z => z.kod === '12345' && z.punkt.length === 2) && !zap.some(z => Math.abs(z.punkt[0] - 51.4) < 0.03 && Math.abs(z.punkt[1] - 21.15) < 0.03), JSON.stringify(zap.map(z => z.punkt)));
    ok('współrzędne zaokrąglone do 0,01° (≈ 1 km)', zap.every(z => z.punkt.every(x => Math.abs(x * 100 - Math.round(x * 100)) < 1e-6)));
    ok('treść pytania i adres nie wyszły z urządzenia: zapytanie ma tylko pola techniczne (akcja, kod, punkty, podpisy, wersja)', (B.polaPogody || []).length >= 1 && B.polaPogody.every(x => x.split(',').every(k => ['akcja', 'kod', 'punkty', 'podpis', 'podpis_hasla', 'klucz_czas', 'wersja', 'klient'].includes(k))), JSON.stringify(B.polaPogody));
    ok('odpowiedź: prognoza z temperaturą, wiatrem i źródłem MET Norway', /prognoza dla \d+ miejscowości/.test(o1) && /°C/.test(o1) && /km\/h/.test(o1) && /MET Norway/.test(o1), o1.slice(0, 200));
  }
  { const dalej = await zapytaj('jaka będzie pogoda 28.12'), wczoraj = await zapytaj('jaka była pogoda wczoraj'); ok('dzień spoza horyzontu prognozy → uczciwa odpowiedź („za daleko” / „już minął”), bez zapytania do serwera', /za daleko/.test(dalej) && /już minął/.test(wczoraj) && (B.zapytaniaPogody || []).length === zap.length, dalej.slice(0, 80) + ' | ' + wczoraj.slice(0, 80)); }

  /* 2. kolejne pytanie o tę samą trasę — z pamięci strony: serwer nie dostaje nic nowego */
  if (zakres) { const n0 = (B.zapytaniaPogody || []).length; await zapytaj(pyt + ' na trasie'); ok('to samo pytanie ponownie: prognoza z pamięci strony (pół godziny), serwer nie dostaje nowego zapytania', (B.zapytaniaPogody || []).length === n0, `${n0} → ${(B.zapytaniaPogody || []).length}`); }

  /* 3. słońce i kalendarz: bez sieci, bez zapytania do serwera */
  const n1 = (B.zapytaniaPogody || []).length;
  const s1 = await zapytaj('o której zachodzi słońce'); const s2 = await zapytaj('Czy wrócę przed zmrokiem?'); const k1 = await zapytaj('kiedy najbliższe święto'); const k2 = await zapytaj('ile dni roboczych w grudniu');
  ok('słońce i kalendarz odpowiadają od razu, bez żadnego zapytania do serwera', /wschód słońca \d\d:\d\d, zachód \d\d:\d\d/.test(s1) && /wschód słońca/.test(s2) && /Najbliższe święto/.test(k1) && /dni robocz/.test(k2) && (B.zapytaniaPogody || []).length === n1, [s1, k1].map(x => x.slice(0, 90)).join(' | '));
  await p.screenshot({ path: wyj + '/2_slonce_i_kalendarz.png' });

  /* 4. stary skrypt na serwerze (bez akcji „pogoda”), limit, odmowa — uczciwe komunikaty; bez przeładowania strony (po nim trzeba by logować się od nowa) */
  const bezPamieci = () => p.evaluate(() => window.__pmtAI.zapomnijPogode());
  await bezPamieci(); B.pogodaNieznana = true;
  const o4 = await zapytaj(pyt);
  ok('stary skrypt bez akcji „pogoda” → „nie jest jeszcze włączona po stronie serwera” (zamiast udawanej prognozy)', /nie jest jeszcze włączona po stronie serwera/.test(o4), o4.slice(0, 160));
  await p.screenshot({ path: wyj + '/3_stary_skrypt.png' });
  await bezPamieci(); B.pogodaNieznana = false; B.pogodaLimit = true;
  const o5 = await zapytaj(pyt);
  ok('wyczerpany limit → „chwilowo niedostępna … spróbuj za kilka godzin”', /chwilowo niedostępna/.test(o5), o5.slice(0, 160));
  B.pogodaLimit = false; await bezPamieci();
  const o6 = await zapytaj(pyt);
  ok('po odblokowaniu serwera to samo pytanie znów daje prognozę (błąd poprzedniej próby nie zostaje w pamięci)', /prognoza dla \d+ miejscowości/.test(o6), o6.slice(0, 160));
  console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1;
  await t.zamknij(); process.exit(kod);
})().catch(e => { console.error(e); process.exit(2); });
