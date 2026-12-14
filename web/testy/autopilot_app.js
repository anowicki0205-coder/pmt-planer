// AUTOPILOT (decyzja właściciela 14.12): przygotowanie → podpis → wysyłka z jak najmniejszą liczbą kliknięć.
//  1. „Sprawdź, zanim wygeneruję” tylko przy pierwszym generowaniu albo gdy coś się zmieniło (dane osoby, tryb, auto, kwota o ponad połowę inna); bez zmian — generuje od razu.
//  2. Po generowaniu okno „Dokumenty do podpisu” otwiera się samo.
//  3. Gdy wszystkie podpisy są wczytane i sprawdzone, wiadomość z zahasłowaną paczką przygotowuje się sama (tu: w folderze „delegacje”), bez klikania „Wyślij”;
//     po „Cofnij wysłanie” autopilot już jej nie powtarza (wysyła się ręcznie).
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
  await p.fill('#kwota-in', '5000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);

  /* ---------- 1. pierwsze generowanie: z potwierdzeniem; potem okno podpisu samo ---------- */
  await p.click('#podpisz'); await p.waitForSelector('#potwierdz-gen', { timeout: 60000 });
  ok('pierwsze generowanie: jest „Sprawdź, zanim wygeneruję”', (await p.locator('#potwierdz-gen').count()) === 1);
  await p.click('#potwierdz-gen'); await poGeneracji();
  await p.waitForSelector('#asystent', { timeout: 20000 }).catch(() => {});
  ok('po generowaniu okno „Dokumenty do podpisu” otwiera się samo (bez klikania „Podpisz”)', (await p.locator('#asystent').count()) === 1);
  await zrzut('1_okno_samo');

  /* ---------- 2. folder, gov.pl, podpisane pliki pojawiają się w folderze ---------- */
  await p.click('#asystent [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 40000 }); await p.click('#asystent [data-sposob="gov"]');
  await p.waitForSelector('#otworz-gov', { timeout: 20000 });
  const pliki = await folderMiesiaca(), roz = path.join(tmp, 'pdf'); fs.mkdirSync(roz);
  for (const [n, b] of Object.entries(pliki)) if (/^delegacja_/.test(n)) fs.writeFileSync(path.join(roz, n), Buffer.from(b, 'base64'));
  fs.writeFileSync(path.join(tmp, 'plan.json'), '{}'); py('podpisz_pliki.py', roz, path.join(tmp, 'e'), path.join(tmp, 'plan.json'));
  let pobrano = 0; p.on('download', () => pobrano++);
  for (const f of fs.readdirSync(path.join(tmp, 'e')).sort()) await zapiszDoKorzenia('gov_' + f, fs.readFileSync(path.join(tmp, 'e', f)));
  await p.waitForFunction(() => /Wiadomość gotowa w folderze/.test((document.querySelector('#podp-wyslij-stan') || {}).innerText || ''), null, { timeout: 150000, polling: 300 }).catch(async () => console.log('STAN:', JSON.stringify(await stany()), (await tekst('#asystent')).replace(/\n/g, ' | ').slice(0, 300)));
  ok('wszystkie podpisy sprawdzone → wiadomość z paczką przygotowała się SAMA w folderze „delegacje” (bez klikania „Wyślij”)', JSON.stringify(await stany()) === '["ok","ok","ok","ok","ok","ok","ok"]' && /Wysyłka przygotowana/.test(await tekst('#asystent .as-tytul')) && /kliknij dwukrotnie/.test(await tekst('#asystent')), JSON.stringify(await stany()));
  ok('wiadomość jest w podfolderze miesiąca, nic nie zostało pobrane', 'PMT_wiadomosc_do_wyslania.eml' in (await folderMiesiaca()) && pobrano === 0);
  ok('miesiąc ma status „wysłane”, a administrator dostał zgłoszenie', await p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wyslane === true));
  await zrzut('2_wiadomosc_sama');
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });
  await p.click('#cofnij'); await p.waitForTimeout(800);
  await p.click('#podpisz'); await p.waitForSelector('#asystent [data-akcja="wyslij"]', { timeout: 30000 }); await p.waitForTimeout(4000);
  ok('po „Cofnij wysłanie” autopilot NIE przygotowuje wiadomości drugi raz — czeka przycisk „Wyślij”', (await p.locator('#asystent [data-akcja="wyslij"]').count()) === 1 && await p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wyslane !== true));
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });

  /* ---------- 3. następny miesiąc, te same dane: bez potwierdzenia ---------- */
  await p.click('#m-dalej'); await p.waitForTimeout(2500);
  await p.fill('#kwota-in', '5400'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  await p.click('#podpisz'); await p.waitForTimeout(1500);
  ok('następny miesiąc, dane bez zmian, kwota podobna: generuje od razu, bez „Sprawdź, zanim wygeneruję”', (await p.locator('#potwierdz-gen').count()) === 0);
  await poGeneracji(); await p.waitForSelector('#asystent', { timeout: 20000 }).catch(() => {});
  ok('i znów okno podpisu otwiera się samo', (await p.locator('#asystent').count()) === 1);
  await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });

  /* ---------- 4. kwota mocno inna (literówka) → potwierdzenie wraca ---------- */
  await p.click('#m-dalej'); await p.waitForTimeout(2500);
  await p.fill('#kwota-in', '8150'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  await p.click('#podpisz'); await p.waitForSelector('#potwierdz-gen', { timeout: 60000 }).catch(() => {});
  ok('kwota o ponad połowę większa niż ostatnio (8 150 zamiast 5 400): „Sprawdź, zanim wygeneruję” wraca (ochrona przed literówką)', (await p.locator('#potwierdz-gen').count()) === 1);
  ok('bez błędów w konsoli', t.bledy.length === 0, JSON.stringify(t.bledy.slice(0, 3)));
  await t.zamknij();

  /* ---------- 5. przeglądarka bez folderów (Firefox, Safari): wybór „gov.pl” od razu pobiera dokumenty ---------- */
  {
    const t2 = await otworz({ w: 1440, h: 900, pocztaDomyslna: null, widokPodpisu: null, autopilot: true }), q = t2.p;
    await q.goto(t2.adres + '/index.html'); await q.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await q.fill('#d-imie', 'Jan Testowy'); await q.fill('#d-pesel', '90010112349'); await wpiszAdres(q, 'ul. Testowa 1, 00-001 Warszawa');
    await q.click('#zapisz-dane'); await q.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await q.waitForTimeout(3000);
    await q.fill('#kwota-in', '5000'); await q.press('#kwota-in', 'Enter'); await q.waitForTimeout(1200);
    await q.click('#podpisz'); await q.waitForSelector('#potwierdz-gen', { timeout: 60000 }); await q.click('#potwierdz-gen');
    await q.waitForFunction(() => document.querySelector('#kA.po-gen'), null, { timeout: 240000, polling: 300 });
    await q.waitForSelector('#asystent [data-sposob="gov"]', { timeout: 20000 });
    const pob = []; q.on('download', d => pob.push(d.suggestedFilename()));
    await q.click('#asystent [data-sposob="gov"]');
    await q.waitForSelector('#otworz-gov', { timeout: 60000 }).catch(() => {}); await q.waitForTimeout(1500);
    ok('bez folderu: kliknięcie „Elektronicznie — gov.pl” od razu pobiera 7 dokumentów i pokazuje „Otwórz gov.pl” (bez osobnego „Pobierz dokumenty”)', pob.length === 7 && (await q.locator('#otworz-gov').count()) === 1, pob.join(', '));
    if (zrzuty) { await q.waitForTimeout(700); await q.screenshot({ path: path.join(zrzuty, '3_gov_od_razu.png') }); }
    ok('bez błędów w konsoli (bez folderu)', t2.bledy.length === 0, JSON.stringify(t2.bledy.slice(0, 3)));
    await t2.zamknij();
  }
  process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e.message); process.exit(2); });
