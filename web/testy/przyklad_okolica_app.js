// Przykład „względem zamieszkania”: kto podał adres, a nie ma własnego planu, widzi w kaflu Dziś przykład ułożony PRAWDZIWYM silnikiem dla okolicy swojego domu (nie dla Legionowa).
// Sprawdza: dwa adresy (Lublin, Płońsk) → miejscowości z ich okolicy i brak Legionowa; pierwsze uruchomienie bez adresu → dotychczasowy przykład; przykład niczego nie zapisuje w danych użytkownika
// (miesiące, plan, wizyty), nie dotyka rejestru miejscowości ani „kto złożył”, nie pyta sieci; „Nawiguj” w przykładzie nie otwiera Map; własny plan wypiera przykład;
// „Pokaż przykładowy miesiąc” dla kogoś z adresem pokazuje miesiąc z jego okolicy.
// NODE_PATH=/opt/node22/lib/node_modules node przyklad_okolica_app.js
const { wpiszAdres, otworz } = require('./wspolne'); const fs = require('fs');
const SCENARIUSZE = [      // miejscowości pierwszego dnia przykładu (ten sam kod silnika policzony poza przeglądarką; baza gmin jest stała, więc wynik jest powtarzalny)
  { nazwa: 'Lublin', adres: 'ul. Krakowskie Przedmieście 5, 20-001 Lublin', dom: 'Lublin', okolica: ['Głusk', 'Lublin', 'Mełgiew', 'Wólka', 'Świdnik'] },
  { nazwa: 'Płońsk', adres: 'ul. Warszawska 10, 09-100 Płońsk', dom: 'Płońsk', okolica: ['Joniec', 'Nowe Miasto', 'Ojrzeń', 'Płońsk', 'Sochocin', 'Załuski'] },
];
(async () => {
  const wyj = process.env.WYJ || '/tmp/przyklad_okolica_zrzuty'; fs.mkdirSync(wyj, { recursive: true });
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  for (const sc of SCENARIUSZE) {
    console.log('— ' + sc.nazwa + ' —');
    const t = await otworz({ w: 1440, h: 900, przyklad: true }); const p = t.p;
    let zewn = 0; await p.route(/nominatim|osrm|openstreetmap|googleapis/, r => { zewn++; r.abort(); });      // każde zapytanie do map liczymy (i odrzucamy, jak reszta testów)
    let nowe = 0; t.ctx.on('page', () => { nowe++; });      // „Nawiguj” otwiera Mapy w nowej karcie — przy przykładzie nie wolno
    const czekaj = (f, arg, ms = 90000) => p.waitForFunction(f, arg, { timeout: ms, polling: 250 });
    await p.goto(t.adres + '/index.html'); await czekaj(() => document.documentElement.classList.contains('przyklad'), null, 120000); await p.waitForTimeout(5000);
    /* ---- pierwsze uruchomienie, adresu nie ma: przykład jak dotąd (Legionowo), bez paska „okolice” ---- */
    ok('bez adresu: przykład z Legionowem jak dotąd', /Legionowo/.test(await p.locator('#przystanki').innerText()) && /Przykład/.test(await p.locator('#d-tyt').innerText()));
    ok('bez adresu: pasek „okolice” się nie pokazuje', !(await p.locator('#d-przyklad').isVisible()));
    /* ---- użytkownik podaje adres ---- */
    await p.click('#b-kwota-w'); await czekaj(() => !document.documentElement.classList.contains('przyklad') && /Do wygenerowania/.test(document.querySelector('#status').textContent)); await p.waitForTimeout(1200);
    await p.keyboard.type('3500'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
    await p.click('#podpisz'); await p.waitForSelector('#arkusz-tlo.otwarty #d-imie', { timeout: 30000 });
    await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, sc.adres);
    const rej0 = (t.backend.zapytaniaRejestru || []).length, zlo0 = (t.backend.zapytaniaZlozono || []).length, log0 = t.backend.log.length;
    const tZapis = Date.now(); await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 60000 }); await p.waitForTimeout(1500);
    const zewn0 = zewn;      // zapis adresu sprawdza go na mapie (to dawne, osobne zapytanie); od teraz liczymy tylko przykład
    ok('po zapisie bez planu: do chwili obliczeń nie ma błędu ani okna', !(await p.locator('#arkusz-tlo.otwarty').count()));
    await czekaj(() => { const b = document.querySelector('#d-przyklad'); return b && !b.hidden && document.querySelectorAll('#przystanki .przystanek').length >= 5; }, null, 120000); await p.waitForTimeout(1200);
    console.log(`  (informacyjnie: przykład z okolicy pojawił się ${((Date.now() - tZapis) / 1000).toFixed(1)} s po kliknięciu „Zapisz” — razem z zamknięciem okna, sprawdzeniem adresu i liczeniem w silniku)`);
    const tytul = (await p.locator('#d-tyt').innerText()).replace(/\n/g, ' '), pasek = await p.locator('#d-przyklad').innerText(), lista = await p.locator('#przystanki').innerText();
    ok('kafel Dziś nazywa się „Przykład”', /^Przykład/.test(tytul), tytul);
    ok('pasek mówi, dla jakiej okolicy i że sklepy są wymyślone', pasek.includes(sc.dom + ' i okolice') && /wymyślone/.test(pasek), pasek);
    const miasta = await p.$$eval('#przystanki .przystanek .p-nazwa span', els => els.map(e => e.textContent.replace(/^·\s*/, '').trim()));
    const obce = miasta.filter(m => !sc.okolica.includes(m));
    ok('wszystkie sklepy są w miejscowościach z okolicy domu', miasta.length >= 5 && !obce.length, `miejscowości: ${[...new Set(miasta)].join(', ')}` + (obce.length ? ` | spoza okolicy: ${[...new Set(obce)].join(', ')}` : ''));
    ok('lista nie zawiera Legionowa', !/Legionowo/.test(lista));
    ok('dzień zaczyna się w miejscowości domu', miasta[0] === sc.dom, miasta.slice(0, 4).join(', '));
    ok('są godziny wizyt i długość trasy (z planera)', /^\d\d:\d\d/.test(await p.locator('#przystanki .p-godz >> nth=0').innerText()) && /\d+ km/.test(await p.locator('#d-meta').innerText()), (await p.locator('#d-meta').innerText()).replace(/\n/g, ' '));
    await p.screenshot({ path: `${wyj}/${sc.nazwa}_pulpit.png` }); await p.locator('#kD').screenshot({ path: `${wyj}/${sc.nazwa}_kafel.png` });
    ok('przykład nie pytał map (zero zapytań do map po zapisie adresu)', zewn === zewn0, `${zewn - zewn0}`);
    ok('przykład nie dotknął rejestru miejscowości ani „kto złożył”', (t.backend.zapytaniaRejestru || []).length === rej0 && (t.backend.zapytaniaZlozono || []).length === zlo0, `rejestr ${(t.backend.zapytaniaRejestru || []).length - rej0}, złożono ${(t.backend.zapytaniaZlozono || []).length - zlo0}`);
    ok('przykład nie zostawił śladu w dzienniku (dziennik ma tylko dawne wpisy)', !t.backend.log.slice(log0).some(w => /miejscowosci|zlozono|generow/i.test(JSON.stringify(w))));
    const dane1 = await p.evaluate(() => window.__pmtDane.czytaj());
    ok('w danych użytkownika nie ma ani miesiąca, ani planu, ani wizyt z przykładu', !Object.keys(dane1.miesiace || {}).length && !dane1.plan && !Object.keys(dane1.wizyty || {}).length);
    ok('wynik przykładu czeka w magazynie konta (następne wejście jest natychmiastowe)', !!(dane1.ustawienia && dane1.ustawienia['przyklad-okolicy'] && dane1.ustawienia['przyklad-okolicy'].okolica === sc.dom), dane1.ustawienia && dane1.ustawienia['przyklad-okolicy'] ? dane1.ustawienia['przyklad-okolicy'].okolica : 'brak');
    ok('w zapisanym przykładzie nie ma PESEL-u ani imienia użytkownika', !/90010112349|Jan Testowy/.test(JSON.stringify(dane1.ustawienia['przyklad-okolicy'])));
    /* ---- żyje, ale bez skutków ---- */
    await p.click('#przystanki .p-znak >> nth=0', { force: true }); await czekaj(() => /^1\//.test(document.querySelector('#d-pier-t').textContent), null, 30000); await p.waitForTimeout(3500);
    ok('odhaczenie wizyty w przykładzie działa', /^1\//.test(await p.locator('#d-pier-t').innerText()));
    ok('odhaczenie nie trafiło do zapisanych danych', await p.evaluate(() => !Object.keys(window.__pmtDane.czytaj().wizyty || {}).length));
    await p.click('#nawiguj', { force: true }).catch(() => {}); await p.waitForTimeout(800);
    ok('„Nawiguj” w przykładzie nie otwiera Map (wymyślone adresy), tylko tłumaczy', nowe === 0 && /To przykład/.test(await p.locator('#toast-tekst').innerText()), await p.locator('#toast-tekst').innerText());
    /* ---- odświeżenie: przykład wraca z pamięci; kolejne wejście nie liczy od nowa ---- */
    const klucz1 = dane1.ustawienia['przyklad-okolicy'].klucz;
    await p.reload(); await czekaj(() => document.querySelectorAll('#przystanki .przystanek').length >= 5 && document.querySelector('#d-przyklad') && !document.querySelector('#d-przyklad').hidden, null, 120000);
    ok('po odświeżeniu przykład wraca', /Przykład/.test(await p.locator('#d-tyt').innerText()));
    await p.waitForTimeout(8000);
    ok('po odświeżeniu przykład się nie przelicza (ten sam wpis w magazynie)', await p.evaluate(k => window.__pmtDane.czytaj().ustawienia['przyklad-okolicy'].klucz === k, klucz1));
    /* ---- „Pokaż przykładowy miesiąc” dla kogoś z adresem: miesiąc z jego okolicy ---- */
    await p.click('#konto'); await p.waitForTimeout(500); await p.click('#pokaz-przyklad'); await czekaj(() => document.documentElement.classList.contains('przyklad'), null, 90000); await p.waitForTimeout(2500);
    const dniTekst = await p.locator('#dzien-tresc').innerText(), podroz = await p.$$eval('#dzien-tresc .podroz .pr', els => els.map(e => e.innerText.replace(/\s+/g, ' ')));
    const etap0 = await p.evaluate(() => window.__pmtDane.czytaj().ustawienia['przyklad-okolicy'].miesiac.wynik.dni[0].etapy[0]);
    ok('przykładowy miesiąc ma trasę dnia z okolicy domu (start w miejscowości domu), nie z Legionowa', !/Legionowo/.test(dniTekst + podroz.join(' ')) && podroz.length >= 4 && etap0.skad === sc.dom, `${etap0.skad} → ${etap0.dokad} | ` + podroz.join(' | ').slice(0, 140));
    ok('hero pokazuje kwotę przykładu i znacznik „Przykład”', /3\s?684,30/.test(await p.locator('#b-kwota-w').getAttribute('aria-label')) && (await p.locator('#status').innerText()).includes('Przykład'), await p.locator('#b-kwota-w').getAttribute('aria-label'));
    ok('w przykładowym miesiącu Dziś ma ten sam przykład z okolicy', (await p.locator('#d-przyklad').isVisible()) && (await p.locator('#d-przyklad').innerText()).includes(sc.dom + ' i okolice'));
    ok('kalendarz przykładu ma dni z trasami', (await p.locator('#siatka .dz.trasa').count()) >= 8, String(await p.locator('#siatka .dz.trasa').count()));
    await p.screenshot({ path: `${wyj}/${sc.nazwa}_przykladowy_miesiac.png` });
    await p.click('#podpisz'); await czekaj(() => !document.documentElement.classList.contains('przyklad') && /Do wygenerowania/.test(document.querySelector('#status').textContent), null, 90000); await p.waitForTimeout(1500);
    ok('powrót z przykładowego miesiąca nie zostawił danych przykładu w miesiącach ani planie', await p.evaluate(() => { const d = window.__pmtDane.czytaj(); return !Object.keys(d.miesiace || {}).length && !d.plan; }));
    /* ---- własny plan wypiera przykład ---- */
    /* dni planu muszą być nie wcześniejsze niż „dziś” testu (15.10.2026), inaczej kafel mówi „plan zakończony” */
    await p.evaluate(async () => { const pl = await (await fetch('przyklad/plan.json')).json(); pl.miesiace[0].rok = 2026; pl.miesiace[0].miesiac = 10; pl.miesiace[0].dni.forEach((dz, i) => { dz.data = '2026-10-' + String(16 + i); }); const d = window.__pmtDane.czytaj(); d.plan = { ...pl, pozycje: [{ adres: 'ul. Piłsudskiego 43a, Legionowo', siec: 'Carrefour', miasto: 'Legionowo' }], zapisano: new Date().toISOString() }; window.__pmtDane.zapisz(d); });
    await p.reload(); await czekaj(() => document.querySelectorAll('#przystanki .przystanek').length >= 5, null, 120000); await p.waitForTimeout(2500);
    ok('po wczytaniu własnego planu przykład znika (pasek ukryty, tytuł nie „Przykład”)', !(await p.locator('#d-przyklad').isVisible()) && !/^Przykład/.test(await p.locator('#d-tyt').innerText()), (await p.locator('#d-tyt').innerText()).replace(/\n/g, ' '));
    ok('własny plan nie jest nazywany przykładem, a „Nawiguj” działa jak zawsze', /Legionowo/.test(await p.locator('#przystanki').innerText()));
    console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 6))); if (t.bledy.length) kod = 1;
    await t.zamknij();
  }
  console.log(kod ? 'WYNIK: są błędy' : 'WYNIK: wszystko dobrze'); process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e.stack); process.exit(2); });
