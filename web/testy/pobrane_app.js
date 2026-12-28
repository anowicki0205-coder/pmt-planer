// „Wczytaj podpisane pliki z „Pobrane”” (Chrome/Edge z folderem): jedno kliknięcie otwiera okno wyboru plików OD RAZU w folderze „Pobrane” (showOpenFilePicker, startIn: 'downloads'),
// wskazane pliki trafiają do zwykłego przyjmowania (odsiewanie niepasujących), anulowanie nic nie psuje, a przy błędzie API otwiera się zwykłe okno wyboru. Natywnego okna nie da się obsłużyć — test podstawia atrapę.
// NODE_PATH=/opt/node22/lib/node_modules node pobrane_app.js
const { wpiszAdres, otworz, generuj } = require('./wspolne');
(async () => {
  let kod = 0; const ok = (o, w, s = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + o + (s ? ' — ' + s : '')); if (!w) kod = 1; };
  const t = await otworz({ w: 1440, h: 900, folder: true, widokPodpisu: 'asystent', pocztaDomyslna: null }), p = t.p;
  await p.context().addInitScript(() => {
    window.__otwarcia = []; window.__tryb = 'pliki';
    window.showOpenFilePicker = async opcje => {
      window.__otwarcia.push(JSON.stringify({ id: opcje.id, startIn: opcje.startIn, multiple: opcje.multiple, typy: Object.keys((opcje.types || [{ accept: {} }])[0].accept) }));
      if (window.__tryb === 'anuluj') throw new DOMException('użytkownik anulował', 'AbortError');
      if (window.__tryb === 'blad') throw new DOMException('folder zablokowany', 'SecurityError');
      return [{ getFile: async () => new File(['to nie jest dokument'], 'notatka_z_pobranych.txt', { type: 'text/plain' }) }];
    };
  });
  await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
  await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
  await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await p.waitForTimeout(3000);
  await p.fill('#kwota-in', '5000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  await generuj(p); await p.waitForTimeout(3000);
  await p.click('#podpisz'); await p.waitForSelector('#asystent [data-akcja="folder-wskaz"]', { timeout: 30000 });
  await p.click('#asystent .as-akcja [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 40000 }); await p.click('#asystent [data-sposob="gov"]');
  await p.waitForSelector('a#otworz-gov', { timeout: 40000 }); await p.click('#asystent [data-akcja="mam-podpisane"]'); await p.waitForTimeout(1200);
  const przycisk = p.locator('#asystent .as-akcja [data-akcja="wybierz-pliki"]');
  ok('w trybie z folderem ekran „Podpisane? Wczytaj pliki tutaj” ma jeden duży przycisk „Wczytaj podpisane pliki”, z podpowiedzią (folder Pobrane, Ctrl+A → Otwórz)', (await przycisk.count()) === 1 && /Wczytaj podpisane pliki/.test(await przycisk.innerText()) && /Pobrane[\s\S]*Ctrl\+A/.test(await p.locator('#asystent .as-karta').innerText()));
  ok('podpowiedź „Po podpisaniu” opisuje i ten przycisk, i jednorazowe ustawienie folderu pobierania (z ostrzeżeniem o skutku)', /Po podpisaniu/.test(await p.locator('#kk-pobrane-rada').innerText()) && /Bez żadnego klikania/.test(await p.locator('#kk-pobrane-rada').innerText()) && /wszystkie pobierane pliki/.test(await p.locator('#kk-pobrane-rada').innerText()));
  await przycisk.click(); await p.waitForTimeout(1200);
  const op = await p.evaluate(() => window.__otwarcia.map(x => JSON.parse(x)));
  ok('kliknięcie otwiera okno wyboru OD RAZU w „Pobrane” (startIn: downloads), z wielokrotnym wyborem i typami PDF/ZIP/XML/obrazy', op.length === 1 && op[0].startIn === 'downloads' && op[0].multiple === true && op[0].id === 'pmt-podpisane' && ['application/pdf', 'application/zip', 'image/*'].every(x => op[0].typy.includes(x)), JSON.stringify(op));
  ok('wskazany plik trafia do zwykłego przyjmowania: niepasujący („notatka_z_pobranych.txt”) jest odrzucony z wyjaśnieniem, nic się nie psuje', /notatka_z_pobranych\.txt/.test(await p.locator('#arkusz-tresc').innerText()) && /nie jest obsługiwany/.test(await p.locator('#arkusz-tresc').innerText()));
  await p.evaluate(() => { window.__tryb = 'anuluj'; });
  await przycisk.click().catch(() => {}); await p.waitForTimeout(500);
  let chooser = false; p.once('filechooser', () => { chooser = true; });
  await p.waitForTimeout(500);
  ok('anulowanie okna wyboru nic nie robi (żadnego zwykłego okna, żadnego komunikatu o błędzie)', (await p.evaluate(() => window.__otwarcia.length)) === 2 && !chooser && !/Nie udało się/.test(await p.locator('#arkusz-tresc').innerText()));
  await p.evaluate(() => { window.__tryb = 'blad'; });
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 8000 }).catch(() => null), przycisk.click()]);
  ok('gdy okno z „Pobrane” się nie uda (błąd API), otwiera się zwykłe okno wyboru plików', !!fc);
  console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1;
  await t.zamknij(); console.log('KONIEC kod=' + kod); process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
