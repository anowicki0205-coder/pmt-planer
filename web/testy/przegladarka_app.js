// Powiadomienie przy uruchomieniu „w pełni działa w Edge i Chrome”: bez obsługi folderów (symulacja Firefoksa/Safari) pokazuje się po wejściu do aplikacji, „Rozumiem” chowa je na stałe;
// z obsługą folderów (Edge, Chrome) i na telefonie go nie ma. NODE_PATH=/opt/node22/lib/node_modules node przegladarka_app.js
const { otworz } = require('./wspolne');
(async () => {
  let kod = 0; const ok = (o, w, s = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + o + (s ? ' — ' + s : '')); if (!w) kod = 1; };
  { // przeglądarka z folderami (Chromium testowe ma showDirectoryPicker)
    const t = await otworz({ w: 1440, h: 900, przegl: true, folder: true, pocztaDomyslna: null }), p = t.p; await p.goto(t.adres + '/index.html'); await p.waitForSelector('#aplikacja', { timeout: 120000 }); await p.waitForTimeout(6000);
    ok('przeglądarka z obsługą folderów (Edge, Chrome): powiadomienia nie ma', (await p.locator('#przegl-start').count()) === 0);
    await t.zamknij();
  }
  { // bez folderów (jak Firefox/Safari)
    const t = await otworz({ w: 1440, h: 900, przegl: true }), p = t.p; await p.context().addInitScript(() => { Object.defineProperty(window, 'showDirectoryPicker', { value: undefined, configurable: true, writable: true }); });
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#aplikacja', { timeout: 120000 }); await p.waitForTimeout(1500);
    await p.evaluate(() => document.querySelector('#arkusz-tlo').classList.remove('otwarty'));      // świeży profil: okno „Moje dane” czeka na wypełnienie — powiadomienie czeka, aż okno się zamknie
    await p.locator('#przegl-start').waitFor({ state: 'visible', timeout: 90000 }).catch(() => {});
    const widac = await p.locator('#przegl-start').isVisible();
    ok('bez obsługi folderów: po wejściu do aplikacji pokazuje się powiadomienie z „Edge”, „Chrome” i „w pełni”', widac && /Edge/.test(await p.locator('#przegl-start').innerText()) && /w pełni/.test(await p.locator('#przegl-start').innerText()));
    const g = await p.evaluate(() => { const r = document.querySelector('#przegl-start').getBoundingClientRect(); return { l: r.left, r: r.right, b: r.bottom, vw: innerWidth, vh: innerHeight }; });
    ok('powiadomienie mieści się w oknie (nie ucięte)', g.l >= 0 && g.r <= g.vw && g.b <= g.vh, JSON.stringify(g));
    await p.click('#przegl-start .przegl-ok'); await p.waitForTimeout(300);
    ok('„Rozumiem” chowa powiadomienie i zapamiętuje wybór', (await p.locator('#przegl-start').count()) === 0 && (await p.evaluate(() => localStorage.getItem('pmt-ui-przegl-start'))) === '1');
    await p.reload(); await p.waitForSelector('#aplikacja', { timeout: 120000 }); await p.waitForTimeout(5000);
    ok('po odświeżeniu zamknięte powiadomienie nie wraca', (await p.locator('#przegl-start').count()) === 0);
    console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 2))); if (t.bledy.length) kod = 1; await t.zamknij();
  }
  { // telefon
    const t = await otworz({ w: 390, h: 844, mobile: true, przegl: true }), p = t.p; await p.context().addInitScript(() => { Object.defineProperty(window, 'showDirectoryPicker', { value: undefined, configurable: true, writable: true }); });
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#aplikacja', { timeout: 120000 }); await p.waitForTimeout(6000);
    ok('telefon: powiadomienia nie ma (aplikacja działa tam inaczej)', (await p.locator('#przegl-start').count()) === 0);
    await t.zamknij();
  }
  console.log('KONIEC kod=' + kod); process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
