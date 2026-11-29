// Hologram dokumentów (kafel „Dokumenty”, js/holo.js): kartki na obrotowym pierścieniu, limit, podpis, łuki na podłodze, komplet, wysłanie, pusty stan, lekkość animacji.
// NODE_PATH=/opt/node22/lib/node_modules node holo_app.js
const { otworz } = require('./wspolne'); const fs = require('fs');
(async () => {
  const wyj = process.env.WYJ || '/tmp/holo_zrzuty'; fs.mkdirSync(wyj, { recursive: true }); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };

  /* =============== pusty stan: bez danych kafel pokazuje pusty pierścień =============== */
  {
    const t = await otworz({ w: 1440, h: 900, przyklad: false }); const p = t.p;
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#fiolki .fiolka', { timeout: 120000 }); await p.waitForTimeout(1500);
    ok('pusty stan: pierścień pięciu pustych kartek', (await p.locator('#fiolki .fiolka.pustka').count()) === 5 && (await p.locator('#fiolki.holo.pusty').count()) === 1);
    ok('pusty stan: podpis wyjaśnia, że dokumenty pojawią się po wygenerowaniu', /Dokumenty pojawią się po wygenerowaniu/.test(await p.locator('#fiolki .holo-podpis').innerText()));
    ok('pusty stan: bez strzałek i bez licznika podpisów', !(await p.locator('#fiolki .holo-nawig').first().isVisible()) && (await p.locator('#podp-ile-z').innerText()) === '–');
    ok('pusty stan: kartki nie są dostępne dla czytnika ekranu', await p.evaluate(() => [...document.querySelectorAll('#fiolki .fiolka.pustka')].every(k => k.getAttribute('aria-hidden') === 'true')));
    ok('pusty stan: żadna kartka nie wychodzi poza okno ani nie wchodzi pod podpis (nic nie jest ucięte)', await p.evaluate(() => { const h = document.querySelector('#fiolki').getBoundingClientRect(), cap = document.querySelector('#fiolki .holo-podpis').getBoundingClientRect(); const k = [...document.querySelectorAll('#fiolki .fiolka')].map(x => x.getBoundingClientRect());
      return k.length === 5 && k.every(b => b.top >= h.top + 2 && b.left >= h.left && b.right <= h.right && b.bottom <= cap.top + 2); }));
    ok('pusty stan: kartki nie dziedziczą globalnej reguły .duch (przesunięcie translate −50 % i ukrywanie na telefonie)', await p.evaluate(() => [...document.querySelectorAll('#fiolki .fiolka')].every(k => getComputedStyle(k).translate === 'none' && getComputedStyle(k).display !== 'none')));
    ok('pusty stan: bez błędów w konsoli', t.bledy.length === 0, t.bledy.join(' | ').slice(0, 300)); await t.zamknij();
  }

  /* =============== przykład: pełny miesiąc, „życie” włączone =============== */
  const t = await otworz({ w: 1440, h: 900, przyklad: true, bezZycia: false }); const p = t.p;
  const czekaj = (f, arg, ms = 60000) => p.waitForFunction(f, arg, { timeout: ms, polling: 100 });
  await p.goto(t.adres + '/index.html'); await czekaj(() => document.documentElement.classList.contains('przyklad'), null, 120000); await p.waitForTimeout(3500);
  const kartek = await p.locator('#fiolki .fiolka').count();
  ok('hologram: kartka na każde polecenie i na rozliczenie', kartek === 6 && (await p.locator('#fiolki .fiolka.rozl').count()) === 1, String(kartek));
  ok('hologram: kartki mają okres, kwotę i zużycie limitu', await p.evaluate(() => { const k = document.querySelector('#fiolki .fiolka[data-dok="0"]').innerText; return /P1/.test(k) && /637,26/.test(k) && /65\s?%/.test(k) && /01–03\.09/.test(k); }), (await p.locator('#fiolki .fiolka[data-dok="0"]').innerText()).replace(/\n/g, ' | '));
  ok('hologram: rozliczenie pokazuje sumę i że nie wymaga podpisu', await p.evaluate(() => { const k = document.querySelector('#fiolki .fiolka.rozl').innerText; return /3\s?684,30/.test(k) && /nie wymaga/.test(k); }));
  ok('hologram: polecenia bliskie limitu (≥ 85 %) mają złoty pasek (P2 i P5)', (await p.locator('#fiolki .fiolka.blisko').count()) === 2 && (await p.locator('#fiolki .h-limit.wys').count()) === 2);
  ok('hologram: z przodu pierwsza kartka, napis „do podpisu”', (await p.locator('#fiolki .fiolka.front').getAttribute('data-dok')) === '0' && /P1 · do podpisu/.test(await p.locator('#fiolki .holo-podpis').innerText()), (await p.locator('#fiolki .holo-podpis').innerText()).replace(/\n/g, ' '));
  ok('hologram: tylko kartka z przodu jest w kolejności Tab', await p.evaluate(() => [...document.querySelectorAll('#fiolki .fiolka')].filter(k => k.tabIndex === 0).length === 1));
  ok('hologram: licznik w nagłówku „0 z 6”', (await p.locator('#podp-ile').innerText()) === '0' && (await p.locator('#podp-ile-z').innerText()) === '6' && (await p.locator('#dok-kolka i').count()) === 6);
  ok('hologram: łuk na podłodze na każdy dokument', (await p.locator('#fiolki .holo-pod .luk:not(.szer)').count()) === 6);
  await p.screenshot({ path: wyj + '/1_start.png' }); await p.locator('#kF').screenshot({ path: wyj + '/1_kafel.png' });

  /* ---- obracanie: strzałki i klawiatura ---- */
  const kat = () => p.evaluate(() => parseFloat(document.querySelector('#fiolki .holo-pierscien').style.getPropertyValue('--kat')) || 0);
  await p.click('#fiolki .holo-nawig.prawo'); await p.waitForTimeout(300);
  ok('strzałka „następny” obraca pierścień do drugiej kartki', (await p.locator('#fiolki .fiolka.front').getAttribute('data-dok')) === '1' && Math.abs((await kat()) + 60) < 0.01 && /P2 · do podpisu/.test(await p.locator('#fiolki .holo-podpis').innerText()), String(await kat()));
  await p.click('#fiolki .holo-nawig.lewo'); await p.click('#fiolki .holo-nawig.lewo'); await p.waitForTimeout(300);
  ok('strzałka „poprzedni” zawija na ostatnią kartkę (rozliczenie) najkrótszą drogą', (await p.locator('#fiolki .fiolka.front').getAttribute('data-dok')) === '5' && Math.abs((await kat()) - 60) < 0.01, String(await kat()));
  ok('rozliczenie z przodu: napis o przyjęciu po ostatnim poleceniu', /Rozliczenie wydatków/.test(await p.locator('#fiolki .holo-podpis').innerText()));
  await p.focus('#fiolki .fiolka.front'); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(250);
  ok('klawisz → z kartki obraca pierścień, a fokus idzie za kartką', (await p.locator('#fiolki .fiolka.front').getAttribute('data-dok')) === '0' && await p.evaluate(() => document.activeElement.classList.contains('front')));
  await p.dispatchEvent('#fiolki .fiolka[data-dok="2"]', 'click'); await p.waitForTimeout(500);      // kartki z tyłu pierścienia nie przyjmują kliknięć myszą (w tym miejscu leży kartka z przodu), więc zdarzenie idzie wprost na element
  { const fr = await p.locator('#fiolki .fiolka.front').getAttribute('data-dok'), toast = await p.locator('#toast-tekst').innerText(), ark = await p.locator('#arkusz-tlo.otwarty').count();
    ok('klik w kartkę w przykładzie obraca ją do przodu i odsyła do własnych danych (bez okna podpisu)', fr === '2' && /To przykład/.test(toast) && !ark, `front=${fr}, toast="${toast}", okno=${ark}`); }
  await p.click('#fiolki .holo-nawig.lewo'); await p.click('#fiolki .holo-nawig.lewo'); await p.waitForTimeout(300);

  /* ---- podpisanie: kartka z przodu, rysowanie podpisu, skan, zielony kolor, łuk na podłodze ---- */
  const hak = f => p.evaluate(f);
  await hak(() => { const h = window.__pmtHolo; h.M().podpisane[0] = true; h.odswiezPodpisy(); });
  await czekaj(() => document.querySelector('#fiolki .fiolka[data-dok="0"]').classList.contains('pisze'), null, 8000);
  ok('podpisanie: najpierw rysuje się podpis na kartce (jeszcze nie zielona)', !(await p.locator('#fiolki .fiolka[data-dok="0"]').evaluate(k => k.classList.contains('on'))));
  await p.screenshot({ path: wyj + '/2_pisze.png' }); await p.locator('#kF').screenshot({ path: wyj + '/2_kafel.png' });
  await czekaj(() => document.querySelector('#fiolki .fiolka[data-dok="0"]').classList.contains('on'), null, 12000);
  ok('podpisanie: kartka zmienia się na „podpisano”, a nagłówek liczy 1 z 6', await p.evaluate(() => /podpisano/i.test(document.querySelector('#fiolki .fiolka[data-dok="0"] .h-stt').textContent) && document.querySelector('#podp-ile').textContent === '1'));
  ok('podpisanie: zapala się łuk na podłodze i rośnie światło sceny', (await p.locator('#fiolki .holo-pod .luk.on:not(.szer)').count()) === 1 && await p.evaluate(() => parseFloat(document.querySelector('#fiolki').style.getPropertyValue('--lad')) > .2));
  await p.waitForTimeout(800);
  ok('po podpisie pierścień obraca się do następnej niepodpisanej kartki (P2)', (await p.locator('#fiolki .fiolka.front').getAttribute('data-dok')) === '1', await p.locator('#fiolki .holo-podpis').innerText());

  /* ---- komplet i wysłanie ---- */
  await hak(() => { const h = window.__pmtHolo, M = h.M(); for (let i = 1; i < 6; i++) M.podpisane[i] = true; h.odswiezPodpisy(); });
  await czekaj(() => document.querySelectorAll('#fiolki .fiolka.on').length === 6, null, 30000); await p.waitForTimeout(2200);
  ok('komplet: wszystkie kartki zielone, łuki zapalone, napis „Gotowe do wysyłki”', (await p.locator('#fiolki .holo-pod .luk.on:not(.szer)').count()) === 6 && /Gotowe do wysyłki/.test(await p.locator('#fiolki .holo-podpis').innerText()), (await p.locator('#fiolki .holo-podpis').innerText()).replace(/\n/g, ' '));
  await p.screenshot({ path: wyj + '/3_komplet.png' }); await p.locator('#kF').screenshot({ path: wyj + '/3_kafel.png' });
  await hak(() => { const h = window.__pmtHolo, M = h.M(); M.wyslane = true; M.wyslaneKiedy = new Date().toISOString(); h.odswiezPodpisy(); });
  await czekaj(() => document.querySelector('#fiolki .holo-paczka.widoczna'), null, 15000);
  ok('wysłanie: kartki składają się w paczkę „6 dokumentów”', /6/.test(await p.locator('#fiolki .holo-paczka b').innerText()));
  await p.locator('#kF').screenshot({ path: wyj + '/4_paczka.png' });
  await czekaj(() => document.querySelector('#fiolki.wyslano') && !document.querySelector('#fiolki .holo-paczka.leci'), null, 20000); await p.waitForTimeout(600);
  ok('wysłanie: po odlocie paczki pierścień wraca, a napis mówi „Wysłano”', /^Wysłano/.test(await p.locator('#fiolki .holo-podpis b').innerText()) && (await p.locator('#fiolki .fiolka.on').count()) === 6, await p.locator('#fiolki .holo-podpis').innerText());
  await p.locator('#kF').screenshot({ path: wyj + '/5_wyslano.png' });
  await hak(() => { const h = window.__pmtHolo, M = h.M(); M.wyslane = false; M.wyslaneKiedy = ''; h.odswiezPodpisy(); }); await p.waitForTimeout(600);
  ok('cofnięcie wysłania: napis wraca do „Gotowe do wysyłki”', /Gotowe do wysyłki/.test(await p.locator('#fiolki .holo-podpis').innerText()) && !(await p.locator('#fiolki.wyslano').count()));
  await hak(() => { const h = window.__pmtHolo, M = h.M(); for (let i = 0; i < 6; i++) M.podpisane[i] = false; h.odswiezPodpisy(); }); await p.waitForTimeout(500);
  ok('zdjęcie podpisów: kartki wracają do „do podpisu”, łuki gasną', (await p.locator('#fiolki .fiolka.on').count()) === 0 && (await p.locator('#fiolki .holo-pod .luk.on').count()) === 0 && (await p.locator('#podp-ile').innerText()) === '0');

  /* ---- lekkość: tylko transform i opacity, kilkanaście animacji w spoczynku ---- */
  await p.waitForTimeout(1500);
  const an = await p.evaluate(() => { const w = document.querySelector('#fiolki').getAnimations({ subtree: true }).filter(a => a.effect && a.effect.target); const wl = w.map(a => ({ nazwa: a.animationName || '', nieskonczona: a.effect.getComputedTiming().iterations === Infinity, wlasc: [...new Set(a.effect.getKeyframes().flatMap(k => Object.keys(k)).filter(n => !['offset', 'easing', 'composite', 'computedOffset'].includes(n)))] }));
    return { wszystkie: wl.length, nieskonczone: wl.filter(x => x.nieskonczona).length, zle: wl.filter(x => x.wlasc.some(n => n !== 'transform' && n !== 'opacity')).map(x => x.nazwa + ':' + x.wlasc.join(',')), obce: wl.filter(x => x.nazwa && !x.nazwa.startsWith('zycie-holo-')).map(x => x.nazwa) }; });
  ok('lekkość: animacje kafla ruszają wyłącznie transform i opacity', an.zle.length === 0, JSON.stringify(an.zle));
  ok('lekkość: w spoczynku najwyżej 20 ciągłych animacji w kaflu', an.nieskonczone <= 20, 'ciągłych: ' + an.nieskonczone + ', wszystkich: ' + an.wszystkie);
  ok('lekkość: animacje kafla mają nazwy zycie-holo-* (testy i tryb spokojny je rozpoznają)', an.obce.length === 0, JSON.stringify(an.obce));
  ok('hologram: bez błędów w konsoli', t.bledy.length === 0, t.bledy.join(' | ').slice(0, 400)); await t.zamknij();

  /* =============== tryb spokojny (bez „życia”): stany ustawiają się od razu, bez animacji zdarzeń =============== */
  {
    const t2 = await otworz({ w: 1440, h: 900, przyklad: true, bezZycia: true }); const q = t2.p;
    await q.goto(t2.adres + '/index.html'); await q.waitForFunction(() => document.documentElement.classList.contains('przyklad'), null, { timeout: 120000 }); await q.waitForTimeout(3000);
    await q.evaluate(() => { const h = window.__pmtHolo, M = h.M(); M.podpisane[0] = true; M.podpisane[1] = true; h.odswiezPodpisy(); }); await q.waitForTimeout(200);
    ok('tryb spokojny: podpisane kartki są od razu zielone (bez sekwencji animacji)', (await q.locator('#fiolki .fiolka.on').count()) === 2 && (await q.locator('#podp-ile').innerText()) === '2');
    ok('tryb spokojny: w kaflu nie działa żadna animacja', await q.evaluate(() => document.querySelector('#fiolki').getAnimations({ subtree: true }).filter(a => a instanceof CSSAnimation && a.playState === 'running').length === 0));
    ok('tryb spokojny: bez błędów w konsoli', t2.bledy.length === 0, t2.bledy.join(' | ').slice(0, 300)); await t2.zamknij();
  }
  console.log(kod ? 'WYNIK: BŁĘDY' : 'WYNIK: OK'); process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e.stack); process.exit(2); });
