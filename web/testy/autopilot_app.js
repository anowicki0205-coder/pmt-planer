// PRZEWODNIK I AUTOPILOT (decyzje właściciela 14.12 i 28.12): program prowadzi krok po kroku przez cały proces — Ustaw → Generuj → Podpisz → Wyślij — z jak najmniejszą liczbą kliknięć.
//  1. Po zapisaniu Moich danych sam pyta o kwotę, potem o dni wolne; „Sprawdź, zanim wygeneruję” tylko za pierwszym razem albo gdy coś się zmieniło.
//  2. Po generowaniu okno „Dokumenty do podpisu” otwiera się samo i pyta o sposób podpisu — przy KAŻDYM uruchomieniu programu (poprzedni wybór tylko oznaczony „ostatnio”).
//  3. Po otwarciu gov.pl karta pokazuje wczytanie podpisanych plików; przy 6+ poleceniach widać „tura 1 z 2”.
//  4. Gdy wszystko podpisane, wiadomość przygotowuje się sama, ale status „wysłane” i zgłoszenie do administratora są dopiero po „Wiadomość wysłana”.
// Wymaga Pythona z pyhanko (PYTHON_PODPISY). NODE_PATH=/opt/node22/lib/node_modules node testy/autopilot_app.js
const { wpiszAdres, otworz } = require('./wspolne'); const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
(async () => {
  const PY = process.env.PYTHON_PODPISY || '/tmp/phvenv/bin/python', DANE = path.join(__dirname, 'dane');
  const t = await otworz({ w: 1440, h: 900, folder: true, pocztaDomyslna: null, widokPodpisu: null, autopilot: true }); const p = t.p; let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'autopilot-')), zrzuty = process.env.PMT_ZRZUTY;
  const zrzut = async n => { if (zrzuty) { fs.mkdirSync(zrzuty, { recursive: true }); await p.waitForTimeout(700); await p.screenshot({ path: path.join(zrzuty, n + '.png') }); } };
  t.backend.paczka = { haslo: 'Admin-Haslo-Paczki#2026', wazne_do: '2099-12-31', adres: 'odbiorca@example.com' };
  const tekst = s => p.locator(s).innerText();
  const stany = () => p.evaluate(() => [...document.querySelectorAll('.dok-k')].map(k => (k.className.match(/st-(\w+)/) || [])[1]));
  const py = (skrypt, ...args) => { const r = cp.spawnSync(PY, [path.join(DANE, skrypt), ...args], { encoding: 'utf8' }); if (r.status) { console.log(r.stdout, r.stderr); throw new Error(skrypt + ' nie powiódł się'); } return r.stdout; };
  const folderMiesiaca = () => p.evaluate(async () => { const k = await navigator.storage.getDirectory(), f = await (await k.getDirectoryHandle('pmt-folder-testowy')).getDirectoryHandle('delegacje'), w = {}; for await (const [n, u] of f.entries()) { if (u.kind !== 'directory') continue; for await (const [m, v] of u.entries()) { const b = new Uint8Array(await (await v.getFile()).arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); w[m] = btoa(s); } } return w; });
  const zapiszDoKorzenia = (nazwa, bajty) => p.evaluate(async ([nazwa, b64]) => { const k = await navigator.storage.getDirectory(), f = await (await k.getDirectoryHandle('pmt-folder-testowy')).getDirectoryHandle('delegacje'), w = await (await f.getFileHandle(nazwa, { create: true })).createWritable(); await w.write(Uint8Array.from(atob(b64), c => c.charCodeAt(0))); await w.close(); }, [nazwa, Buffer.from(bajty).toString('base64')]);
  const poGeneracji = () => p.waitForFunction(() => document.querySelector('#kA.po-gen'), null, { timeout: 240000, polling: 300 });

  await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
  await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
  await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await p.waitForTimeout(3000);

  /* ---------- 1. przewodnik: kwota → dni wolne → sprawdzenie → generowanie; potem okno podpisu samo ---------- */
  const krok = (s = p) => s.evaluate(() => (document.querySelector('.as-kroki li.teraz') || {}).textContent || '');
  await p.waitForSelector('#prz-kwota', { timeout: 20000 }).catch(() => {});
  ok('po zapisaniu Moich danych przewodnik otwiera się sam i pyta o kwotę (krok 1: Ustaw)', (await p.locator('#prz-kwota').count()) === 1 && (await krok()) === '1Ustaw', await krok());
  await zrzut('0_kwota');
  await p.click('#prz-dalej'); await p.waitForTimeout(800);
  ok('bez kwoty nie puszcza dalej i mówi, co wpisać', /Wpisz kwotę/.test(await tekst('#prz-blad')) && (await p.locator('#prz-kwota').count()) === 1);
  await p.fill('#prz-kwota', '99999'); await p.click('#prz-dalej'); await p.waitForTimeout(800);
  ok('za duża kwota: podaje maksimum i zostaje na tym kroku', /maksimum to/.test(await tekst('#prz-blad')));
  await p.fill('#prz-kwota', '5000'); await p.press('#prz-kwota', 'Enter'); await p.waitForSelector('.prz-kal', { timeout: 10000 });
  const dzien = await p.locator('[data-prz-dzien]').first().getAttribute('data-prz-dzien');
  await p.click(`[data-prz-dzien="${dzien}"]`); await p.waitForTimeout(700);
  ok('drugi ekran: dni wolne w kalendarzu — kliknięty dzień jest zaznaczony tu i na pulpicie', (await p.locator(`[data-prz-dzien="${dzien}"][aria-pressed="true"]`).count()) === 1 && new RegExp('wolne: ' + dzien + '\\.').test(await p.locator('#k1-op').textContent()));
  await zrzut('0_dni_wolne');
  await p.click(`[data-prz-dzien="${dzien}"]`); await p.waitForTimeout(500);
  await p.click('#prz-wstecz'); ok('„Wstecz” wraca do wpisanej kwoty', /5\s?000/.test(await p.inputValue('#prz-kwota')));
  await p.click('#prz-dalej'); await p.waitForSelector('.prz-kal'); await p.click('#prz-dalej'); await p.waitForSelector('#potwierdz-gen', { timeout: 60000 });
  ok('krok 2: Generuj — z tym samym paskiem', (await krok()) === '2Generuj', await krok()); await zrzut('0_sprawdz');
  await p.click('#potw-wstecz'); await p.waitForSelector('.prz-kal', { timeout: 10000 }); await p.click('#prz-dalej'); await p.waitForSelector('#potwierdz-gen', { timeout: 60000 });
  ok('pierwsze generowanie: jest „Sprawdź, zanim wygeneruję”', (await p.locator('#potwierdz-gen').count()) === 1);
  await p.click('#potwierdz-gen'); await poGeneracji();
  await p.waitForSelector('#asystent', { timeout: 20000 }).catch(() => {});
  ok('po generowaniu okno „Dokumenty do podpisu” otwiera się samo (bez klikania „Podpisz”)', (await p.locator('#asystent').count()) === 1);
  await zrzut('1_okno_samo');

  /* ---------- 2. folder, gov.pl, podpisane pliki pojawiają się w folderze ---------- */
  ok('pierwsza rzecz po generowaniu: ekran „Przygotuj folder „delegacje” na pulpicie” z rysunkiem okna, a nie sam opis', /Przygotuj folder „delegacje” na pulpicie/.test(await tekst('#asystent .as-tytul')) && await p.locator('#asystent .ry-okno').isVisible());
  await p.click('#asystent .as-akcja [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 40000 }); await p.click('#asystent [data-sposob="gov"]');
  await p.waitForSelector('#otworz-gov', { timeout: 20000 });
  ok('krok 3: Podpisz; widać „tura 1 z 2” (6 poleceń, gov.pl przyjmuje 5 naraz), a podgląd dokumentów i pomoc są zwinięte', (await krok()) === '3Podpisz' && /tura 1 z 2/.test(await tekst('.as-podkrok')) && !(await p.locator('#dok-siatka').isVisible()) && !(await p.locator('.as-folder-link').isVisible()));
  await zrzut('1_gov');
  const [govKarta] = await Promise.all([p.context().waitForEvent('page', { timeout: 15000 }).catch(() => null), p.click('#otworz-gov')]); if (govKarta) await govKarta.close(); await p.bringToFront(); await p.waitForTimeout(600);
  ok('po „Otwórz gov.pl” karta pokazuje następną rzecz: „Podpisane? Wczytaj pliki tutaj” (i „Otwórz gov.pl jeszcze raz”)', !!govKarta && /Wczytaj pliki tutaj/.test(await tekst('.as-tytul')) && (await p.locator('#otworz-gov-2').count()) === 1);
  await zrzut('1_po_gov');
  await p.click('.asyst-dok > summary'); await p.waitForTimeout(600); ok('„Dokumenty — podgląd” rozwija karty dokumentów', await p.locator('#dok-siatka').isVisible());
  const pliki = await folderMiesiaca(), roz = path.join(tmp, 'pdf'); fs.mkdirSync(roz);
  for (const [n, b] of Object.entries(pliki)) if (/^delegacja_/.test(n)) fs.writeFileSync(path.join(roz, n), Buffer.from(b, 'base64'));
  fs.writeFileSync(path.join(tmp, 'plan.json'), '{}'); py('podpisz_pliki.py', roz, path.join(tmp, 'e'), path.join(tmp, 'plan.json'));
  let pobrano = 0; p.on('download', () => pobrano++);
  for (const f of fs.readdirSync(path.join(tmp, 'e')).sort()) await zapiszDoKorzenia('gov_' + f, fs.readFileSync(path.join(tmp, 'e', f)));
  await p.waitForFunction(() => /Wiadomość gotowa w folderze/.test((document.querySelector('#podp-wyslij-stan') || {}).innerText || ''), null, { timeout: 150000, polling: 300 }).catch(async () => console.log('STAN:', JSON.stringify(await stany()), (await tekst('#asystent')).replace(/\n/g, ' | ').slice(0, 300)));
  ok('wszystkie podpisy sprawdzone → wiadomość z paczką przygotowała się SAMA w folderze „delegacje” (bez klikania „Wyślij”)', JSON.stringify(await stany()) === '["ok","ok","ok","ok","ok","ok","ok"]' && /Wiadomość gotowa — wyślij ją/.test(await tekst('#asystent .as-tytul')) && /kliknij dwukrotnie/.test(await tekst('#asystent')), JSON.stringify(await stany()));
  ok('wiadomość jest w podfolderze miesiąca, nic nie zostało pobrane', 'PMT_wiadomosc_do_wyslania.eml' in (await folderMiesiaca()) && pobrano === 0);
  const wyslane = () => p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wyslane === true), zgloszenia = () => Object.values(t.backend.zlozone || {}).filter(z => z.status === 'zlozono' && /^[0-9a-f]{64}$/.test(z.skrot)).length;
  await p.waitForTimeout(1500);
  ok('przygotowana to nie wysłana: miesiąc NIE ma statusu „wysłane” i administrator nie dostał zgłoszenia', !(await wyslane()) && zgloszenia() === 0, String(zgloszenia()));
  await zrzut('2_wiadomosc_sama');

  /* ---------- 2a. ponowne uruchomienie programu: wraca do tego samego kroku; dopiero potwierdzenie zamyka miesiąc ---------- */
  await p.evaluate(() => sessionStorage.removeItem('pmt-ui-sposob-podpisu')); await p.reload(); await p.waitForFunction(() => /Dokończ wysyłkę/.test((document.querySelector('#kropla-napis') || {}).textContent || ''), null, { timeout: 120000, polling: 300 }).catch(() => {});
  ok('po ponownym uruchomieniu główny przycisk mówi „Dokończ wysyłkę”', /Dokończ wysyłkę/.test(await p.locator('#kropla-napis').textContent()), await p.locator('#kropla-napis').textContent());
  await p.waitForTimeout(6000); await p.click('#podpisz'); await p.waitForSelector('[data-akcja="potwierdz-wyslanie"]', { timeout: 30000 }); await p.waitForTimeout(1500);
  await p.click('[data-akcja="potwierdz-wyslanie"]'); await p.waitForTimeout(2500);
  ok('„Wiadomość wysłana” zamyka miesiąc: status „wysłane”, jedno zgłoszenie do administratora ze skrótem paczki, wszystkie kroki zaliczone', (await wyslane()) && zgloszenia() === 1 && /Gotowe — dokumenty wysłane/.test(await tekst('#asystent .as-tytul')) && (await p.locator('.as-kroki li.zrobione').count()) === 4, zgloszenia() + ' ' + (await tekst('#asystent .as-tytul')));
  await zrzut('2_gotowe');
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });
  await p.click('#cofnij'); await p.waitForTimeout(800);
  await p.click('#podpisz'); await p.waitForSelector('#asystent [data-akcja="wyslij"]', { timeout: 30000 }); await p.waitForTimeout(4000);
  ok('po „Cofnij wysłanie” autopilot NIE przygotowuje wiadomości drugi raz — czeka przycisk „Wyślij”', (await p.locator('#asystent [data-akcja="wyslij"]').count()) === 1 && await p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wyslane !== true));
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });

  /* ---------- 3. następny miesiąc, te same dane: bez potwierdzenia ---------- */
  await p.click('#m-dalej'); await p.waitForTimeout(2500);
  await p.click('#podpisz'); await p.fill('#prz-kwota', '5400'); await p.click('#prz-dalej'); await p.waitForSelector('.prz-kal'); await p.click('#prz-dalej'); await p.waitForTimeout(1500);
  ok('następny miesiąc, dane bez zmian, kwota podobna: generuje od razu, bez „Sprawdź, zanim wygeneruję”', (await p.locator('#potwierdz-gen').count()) === 0);
  await poGeneracji(); await p.waitForSelector('#asystent', { timeout: 20000 }).catch(() => {});
  await p.waitForSelector('#asystent .as-wybor', { timeout: 40000 }).catch(() => {});
  ok('i znów okno podpisu otwiera się samo, i znów pyta o sposób podpisu; poprzedni (gov.pl) jest oznaczony „ostatnio”', (await p.locator('#asystent .as-wybor').count()) === 2 && /gov\.pl\s*ostatnio/.test(await tekst('#asystent .as-wybor >> nth=0')) && !/ostatnio/.test(await tekst('#asystent .as-wybor >> nth=1')));
  await p.waitForTimeout(6000);
  ok('podpisane pliki z poprzedniego miesiąca, leżące w folderze głównym „delegacje”, nie podpinają się do nowego miesiąca', JSON.stringify(await stany()) === '["czeka","czeka","czeka","czeka","czeka","czeka","ok"]' && !(await p.locator('#dok-siatka').isVisible()), JSON.stringify(await stany()));
  await zrzut('3_wybor_z_ostatnim');
  await p.click('#asystent [data-sposob="reczny"]'); await p.waitForTimeout(500);
  ok('można wybrać inaczej niż ostatnio: ścieżka odręczna', /Wydrukuj i podpisz odręcznie/.test(await tekst('#asystent .as-tytul')));
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });

  /* ---------- 4. kwota mocno inna (literówka) → potwierdzenie wraca ---------- */
  await p.click('#m-dalej'); await p.waitForTimeout(2500);
  await p.fill('#kwota-in', '8150'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  await p.click('#podpisz'); await p.waitForSelector('.prz-kal'); ok('kwota wpisana już na pulpicie: przewodnik zaczyna od razu od dni wolnych', (await p.locator('#prz-kwota').count()) === 0);
  await p.click('#prz-dalej'); await p.waitForSelector('#potwierdz-gen', { timeout: 60000 }).catch(() => {});
  ok('kwota o ponad połowę większa niż ostatnio (8 150 zamiast 5 400): „Sprawdź, zanim wygeneruję” wraca (ochrona przed literówką)', (await p.locator('#potwierdz-gen').count()) === 1);
  ok('bez błędów w konsoli', t.bledy.length === 0, JSON.stringify(t.bledy.slice(0, 3)));
  await t.zamknij();

  /* ---------- 5. przeglądarka bez folderów (Firefox, Safari): wybór „gov.pl” od razu pobiera dokumenty ---------- */
  {
    const t2 = await otworz({ w: 1440, h: 900, pocztaDomyslna: null, widokPodpisu: null, autopilot: true }), q = t2.p;
    await q.goto(t2.adres + '/index.html'); await q.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await q.fill('#d-imie', 'Jan Testowy'); await q.fill('#d-pesel', '90010112349'); await wpiszAdres(q, 'ul. Testowa 1, 00-001 Warszawa');
    await q.click('#zapisz-dane'); await q.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await q.waitForTimeout(3000);
    await q.waitForSelector('#prz-kwota', { timeout: 20000 }); await q.fill('#prz-kwota', '5000'); await q.click('#prz-dalej'); await q.waitForSelector('.prz-kal'); await q.click('#prz-dalej'); await q.waitForSelector('#potwierdz-gen', { timeout: 60000 }); await q.click('#potwierdz-gen');
    await q.waitForFunction(() => document.querySelector('#kA.po-gen'), null, { timeout: 240000, polling: 300 });
    await q.waitForSelector('#asystent [data-sposob="gov"]', { timeout: 20000 });
    const pob = [], sciezki = []; q.on('download', d => { pob.push(d.suggestedFilename()); sciezki.push(d); });
    await q.click('#asystent [data-sposob="gov"]');
    await q.waitForSelector('#otworz-gov', { timeout: 60000 }).catch(() => {}); await q.waitForTimeout(1500);
    ok('bez folderu: kliknięcie „Elektronicznie — gov.pl” od razu pobiera 7 dokumentów i pokazuje „Otwórz gov.pl” (bez osobnego „Pobierz dokumenty”)', pob.length === 7 && (await q.locator('#otworz-gov').count()) === 1, pob.join(', '));
    if (zrzuty) { await q.waitForTimeout(700); await q.screenshot({ path: path.join(zrzuty, '3_gov_od_razu.png') }); }
    /* widok „wszystkie kroki naraz”: potwierdzenie wysyłki też musi tam być — inaczej miesiąca nie dałoby się zamknąć */
    const r2 = path.join(tmp, 'pdf2'); fs.mkdirSync(r2); for (const d of sciezki) if (/^delegacja_/.test(d.suggestedFilename())) await d.saveAs(path.join(r2, d.suggestedFilename()));
    py('podpisz_pliki.py', r2, path.join(tmp, 'e2'), path.join(tmp, 'plan.json'));
    t2.backend.paczka = { haslo: 'Admin-Haslo-Paczki#2026', wazne_do: '2099-12-31', adres: 'odbiorca@example.com' };
    await q.click('details.asyst-inne > summary'); await q.click('details.asyst-inne [data-akcja="widok-podpisu"][data-w="klasyczny"]'); await q.waitForSelector('.kroki4', { timeout: 10000 });
    await q.locator('input[data-wgraj]').first().setInputFiles(fs.readdirSync(path.join(tmp, 'e2')).sort().map(f => path.join(tmp, 'e2', f)));
    await q.waitForSelector('[data-akcja="potwierdz-wyslanie"], [data-akcja="zapisz-eml"]', { timeout: 120000 }).catch(() => {});
    if (await q.locator('[data-akcja="zapisz-eml"]').count()) await q.click('[data-akcja="zapisz-eml"]');
    await q.waitForSelector('.k5 [data-akcja="potwierdz-wyslanie"]', { timeout: 20000 }).catch(() => {});
    const wys2 = () => q.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wyslane === true), przed = await wys2();
    await q.click('.k5 [data-akcja="potwierdz-wyslanie"]', { timeout: 5000 }).catch(() => {}); await q.waitForTimeout(1500);
    ok('widok „wszystkie kroki naraz”: po przygotowaniu wiadomości jest „Wiadomość wysłana” i dopiero ona zamyka miesiąc', !przed && await wys2(), JSON.stringify([przed, await wys2()]));
    ok('bez błędów w konsoli (bez folderu)', t2.bledy.length === 0, JSON.stringify(t2.bledy.slice(0, 3)));
    await t2.zamknij();
  }
  process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e.message); process.exit(2); });
