// FOLDER „delegacje” POD KONTROLĄ (uwagi właściciela 28.12): program przy każdym otwarciu okna sprawdza, czy folder jest na miejscu i czy leżą w nim dokumenty; gdy coś zniknęło, mówi o tym i naprawia.
//  1. zniknął jeden oryginał → zapisany ponownie, karta o tym mówi;  2. zniknął cały folder → ekran „Przygotuj folder” z wyjaśnieniem, ponowne wskazanie tworzy wszystko od nowa;
//  3. „Pracuj bez folderu” i powrót;  4. „Zmień folder” z zamkniętym oknem wyboru niczego nie psuje;  5. ponowne generowanie: stare nietknięte dokumenty znikają z folderu, stare podpisane się nie wczytują.
// NODE_PATH=/opt/node22/lib/node_modules node testy/folder_sprawdzanie_app.js
const { wpiszAdres, otworz } = require('./wspolne'); const fs = require('fs'), path = require('path');
(async () => {
  const t = await otworz({ w: 1440, h: 900, folder: true, pocztaDomyslna: null, widokPodpisu: null, autopilot: true }), p = t.p; let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const zrzuty = process.env.PMT_ZRZUTY, zrzut = async n => { if (zrzuty) { fs.mkdirSync(zrzuty, { recursive: true }); await p.waitForTimeout(700); await p.screenshot({ path: path.join(zrzuty, 'folder_' + n + '.png') }); } };
  const tekst = s => p.locator(s).innerText(), tytul = () => tekst('#asystent .as-tytul');
  const pliki = () => p.evaluate(async () => { const w = {}; try { const f = await (await (await navigator.storage.getDirectory()).getDirectoryHandle('pmt-folder-testowy')).getDirectoryHandle('delegacje'); for await (const [n, u] of f.entries()) if (u.kind === 'directory') { w[n] = []; for await (const m of u.keys()) w[n].push(m); w[n].sort(); } } catch (e) { return null; } return w; });
  const zKorzenia = fn => p.evaluate(`navigator.storage.getDirectory().then(${fn.toString()})`);
  const zamknij = async () => { await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 }); await p.waitForTimeout(400); };
  const odNowa = async () => { await zamknij(); await p.evaluate(() => sessionStorage.removeItem('pmt-ui-sposob-podpisu')); await p.reload(); await p.waitForFunction(() => /\S/.test((document.querySelector('#kropla-napis') || {}).textContent || '') && document.querySelector('#kA.po-gen'), null, { timeout: 120000, polling: 300 }); await p.waitForTimeout(5000); };

  await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
  await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
  await p.click('#zapisz-dane'); await p.waitForSelector('#prz-kwota', { timeout: 30000 }); await p.fill('#prz-kwota', '5000'); await p.click('#prz-dalej'); await p.waitForSelector('.prz-kal'); await p.click('#prz-dalej');
  await p.waitForSelector('#potwierdz-gen', { timeout: 60000 }); await p.click('#potwierdz-gen'); await p.waitForSelector('#asystent .as-akcja [data-akcja="folder-wskaz"]', { timeout: 240000 });
  await p.click('#asystent .as-akcja [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 60000 }); await p.waitForTimeout(1500);
  const f0 = await pliki(), pod = Object.keys(f0)[0]; ok('na start: 7 dokumentów w podfolderze miesiąca', f0[pod].length === 7, JSON.stringify(f0[pod]));

  /* 1. brakuje jednego oryginału */
  await zKorzenia(async k => { const f = await (await k.getDirectoryHandle('pmt-folder-testowy')).getDirectoryHandle('delegacje'); for await (const [, u] of f.entries()) if (u.kind === 'directory') { const x = []; for await (const n of u.keys()) x.push(n); await u.removeEntry(x.sort()[0]); } });
  ok('(przygotowanie) usunięty jeden dokument', (await pliki())[pod].length === 6);
  await odNowa(); await p.click('#podpisz'); await p.waitForSelector('#as-folder-ok', { timeout: 30000 }); await p.waitForTimeout(800);
  ok('po ponownym uruchomieniu program sam sprawdza folder: brakujący dokument zapisany jeszcze raz i karta o tym mówi — bez wskazywania folderu', JSON.stringify(await pliki()) === JSON.stringify(f0) && /na miejscu/.test(await tekst('#as-folder-ok')) && /brakowało/.test(await tekst('#as-folder-ok')) && /Jak chcesz podpisać/.test(await tytul()), await tekst('#as-folder-ok'));
  await zamknij(); await p.click('#podpisz'); await p.waitForSelector('#as-folder-ok', { timeout: 30000 });
  ok('gdy wszystko jest w porządku: „Folder … jest na miejscu — sprawdziłem, dokumenty czekają”', /jest na miejscu/.test(await tekst('#as-folder-ok')) && /sprawdziłem, dokumenty czekają w „wrzesień 2026”/.test(await tekst('#as-folder-ok')), await tekst('#as-folder-ok'));
  await zrzut('na_miejscu');

  /* 4. „Zmień folder” i rezygnacja */
  await p.evaluate(() => { window.__dp = window.showDirectoryPicker; window.showDirectoryPicker = async () => { throw new DOMException('anulowano', 'AbortError'); }; });
  await p.click('#as-folder-ok [data-akcja="folder-zmien"]'); await p.waitForTimeout(800);
  ok('„Zmień folder” i zamknięcie okna bez wyboru: nic się nie zmienia, folder dalej działa', /Jak chcesz podpisać/.test(await tytul()) && (await p.locator('#as-folder-ok').count()) === 1 && !(await p.locator('#asystent .as-blad').count()));
  await p.evaluate(() => { window.showDirectoryPicker = window.__dp; });

  /* 2. zniknął cały folder */
  await zamknij(); await zKorzenia(async k => k.removeEntry('pmt-folder-testowy', { recursive: true }));
  await p.click('#podpisz'); await p.waitForSelector('#asystent .as-akcja [data-akcja="folder-wskaz"]', { timeout: 30000 });
  ok('usunięty folder: zamiast udawać, że dokumenty czekają, program mówi, że go nie widzi, i prowadzi przez założenie od nowa', /Przygotuj folder „delegacje” na pulpicie/.test(await tytul()) && /Nie widzę już folderu/.test(await tekst('#asystent .as-blad')) && await p.locator('.ry-okno').isVisible(), await tekst('#asystent .as-blad'));
  await zrzut('zniknal');
  await p.click('#asystent .as-akcja [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 60000 }); await p.waitForTimeout(1500);
  ok('ponowne wskazanie: folder i wszystkie 7 dokumentów są z powrotem', JSON.stringify(await pliki()) === JSON.stringify(f0), JSON.stringify(await pliki()));

  /* 3. praca bez folderu i powrót */
  await zamknij(); await zKorzenia(async k => k.removeEntry('pmt-folder-testowy', { recursive: true })); await p.click('#podpisz'); await p.waitForSelector('#asystent [data-akcja="bez-folderu"]', { timeout: 30000 });
  await p.click('#asystent [data-akcja="bez-folderu"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 20000 });
  ok('„Pracuj bez folderu”: karta idzie dalej (wybór sposobu), mówi, że pliki trafią do „Pobrane”, i pozwala wrócić do folderu', /Pracujesz bez folderu/.test(await tekst('#asystent')) && (await p.locator('#asystent [data-akcja="z-folderem"]').count()) === 1);
  const pob = []; p.on('download', d => pob.push(d.suggestedFilename())); await p.click('#asystent [data-sposob="gov"]'); await p.waitForSelector('a#otworz-gov', { timeout: 60000 }); await p.waitForTimeout(2500);
  ok('bez folderu wybór gov.pl pobiera dokumenty do „Pobrane” i od razu pokazuje „Otwórz gov.pl”', pob.length === 7 && /Pobrane/.test(await tekst('#asystent .as-lista')), pob.length + '');
  await p.click('#asystent [data-akcja="wstecz"]'); await p.click('#asystent [data-akcja="z-folderem"]'); await p.waitForSelector('#asystent .as-akcja [data-akcja="folder-wskaz"]', { timeout: 20000 }); await p.click('#asystent .as-akcja [data-akcja="folder-wskaz"]'); await p.waitForSelector('#as-folder-ok', { timeout: 60000 }); await p.waitForTimeout(1500);
  ok('„Wolę folder” wraca do pracy z folderem: 7 dokumentów zapisanych', JSON.stringify(await pliki()) === JSON.stringify(f0));

  /* 5. ponowne generowanie z inną kwotą */
  await zKorzenia(async k => { const f = await (await k.getDirectoryHandle('pmt-folder-testowy')).getDirectoryHandle('delegacje'); for await (const [, u] of f.entries()) if (u.kind === 'directory') { const w = await (await u.getFileHandle('moje_notatki.txt', { create: true })).createWritable(); await w.write('x'); await w.close(); } });
  await zamknij(); for (let i = 0; i < 8 && !(await p.locator('#od-nowa-tak').count()); i++) { await p.click('#od-nowa', { force: true }); await p.waitForTimeout(1500); }
  await p.click('#od-nowa-tak'); await p.waitForTimeout(3000); await p.fill('#kwota-in', '2600'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200); if (!(await p.locator('.prz-kal').count())) await p.click('#podpisz');
  await p.waitForSelector('.prz-kal', { timeout: 20000 }); await p.click('#prz-dalej'); await p.waitForSelector('#potwierdz-gen, #as-folder-ok', { timeout: 240000 }); if (await p.locator('#potwierdz-gen').count()) await p.click('#potwierdz-gen');
  await p.waitForSelector('#as-folder-ok', { timeout: 240000 }); await p.waitForTimeout(2500);
  const f5 = (await pliki())[pod], ile = await p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wynik ? document.querySelectorAll('.dok-k').length : -1);
  ok('po ponownym generowaniu (mniejsza kwota) w folderze są TYLKO aktualne dokumenty: stare, nietknięte pliki aplikacji zniknęły, a cudzy plik („moje_notatki.txt”) został', f5.length === ile + 1 && f5.includes('moje_notatki.txt') && ile < 7, `${ile} dokumentów; ` + JSON.stringify(f5));
  ok('bez błędów w konsoli', t.bledy.length === 0, JSON.stringify(t.bledy.slice(0, 3)));
  await t.zamknij(); console.log(kod ? 'WYNIK: są błędy' : 'WYNIK: wszystko dobrze'); process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e.message); process.exit(2); });
