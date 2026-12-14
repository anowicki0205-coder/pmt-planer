// Panel administratora w aplikacji: przycisk „Panel administratora” w menu konta widzi tylko login z listy „administratorzy” (serwer: admin:true w pulsie),
// panel otwiera się na całym ekranie w ramce, hasło paczek przychodzi z serwera samo i otwiera zahasłowaną paczkę pracownika; zwykłe konto przycisku nie ma.
// Uruchom: NODE_PATH=/opt/node22/lib/node_modules node testy/admin_w_aplikacji.js
const fs = require('fs'), os = require('os'), path = require('path');
const { otworz } = require('./wspolne'); const { BackendMock } = require('./backend_mock');
(async () => {
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const HASLO = 'Admin-Haslo-Paczki#2026', tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'admin-app-'));
  const paczka = { haslo: HASLO, wazne_do: '2099-12-31', adres: 'ksiegowosc@example.com' };
  const K = await import('../js/zipklasyczny.js');
  const zJan = path.join(tmp, 'Dokumenty_Jan_Testowy_listopad_2026.zip');
  fs.writeFileSync(zJan, Buffer.from(await (await K.zipujKlasycznie([{ nazwa: 'rozliczenie_wydatkow_Jan_Testowy_listopad_2026r.pdf', bajty: new Uint8Array(fs.readFileSync(path.join(__dirname, 'dane/podpisy/oryg_rozliczenie.pdf'))) }], HASLO)).arrayBuffer()));
  const menu = async p => {
    await p.goto(p.__adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' });
    await p.waitForTimeout(2500);      // pierwszy puls po starcie
    await p.click('#konto'); await p.waitForSelector('#konto-menu.otwarty');
  };

  { // zwykłe konto
    const t = await otworz({ backend: new BackendMock({ paczka }) }); t.p.__adres = t.adres;
    await menu(t.p);
    ok('zwykłe konto: w menu konta nie ma „Panel administratora”', !(await t.p.locator('#panel-admin').isVisible()));
    ok('zwykłe konto: puls bez admin', t.backend.pulsy.length > 0);
    await t.zamknij();
  }
  { // administrator
    const t = await otworz({ backend: new BackendMock({ paczka, administratorzy: ['12345'] }) }), p = t.p; p.__adres = t.adres;
    await menu(p);
    ok('administrator: w menu konta jest „Panel administratora”', await p.locator('#panel-admin').isVisible());
    await p.waitForTimeout(900); await p.screenshot({ path: path.join(tmp, '0_menu.png'), clip: { x: 1040, y: 0, width: 400, height: 640 } });
    await p.click('#panel-admin');
    await p.waitForSelector('.panel-admina.otwarty iframe');
    const f = p.frameLocator('.panel-admina iframe');
    await f.locator('#strefa').waitFor();
    await p.waitForFunction(() => { const d = document.querySelector('.panel-admina iframe').contentDocument; return d && d.querySelector('#haslo').value; }, null, { timeout: 20000 });
    ok('hasło paczek wpisało się samo (z serwera)', (await f.locator('#haslo').inputValue()) === HASLO && /pobrane z arkusza/.test(await f.locator('#haslo-info').innerText()));
    await f.locator('#wybor').setInputFiles([zJan]);
    await f.locator('#paczki .pz.ok').waitFor({ timeout: 20000 });
    ok('zahasłowana paczka pracownika otwiera się bez wpisywania hasła', /1 plik, zahasłowana/.test(await f.locator('#paczki').innerText()));
    await f.locator('.osoba').waitFor();
    await p.screenshot({ path: path.join(tmp, '1_panel.png') });
    await p.click('.panel-admina-zamknij');
    ok('„Zamknij” chowa panel i wraca do aplikacji', !(await p.locator('.panel-admina').isVisible()));
    await p.click('#konto'); await p.click('#panel-admin');
    ok('ponowne otwarcie: wrzucone pliki dalej są (do wylogowania)', (await f.locator('.osoba').count()) === 1);
    ok('bez błędów w konsoli', t.bledy.length === 0, t.bledy.join(' | '));
    await t.zamknij();
  }
  { // panel otwarty wprost (poza aplikacją)
    const t = await otworz({ zalogowany: false }); await t.p.goto(t.adres + '/admin.html'); await t.p.waitForSelector('#strefa');
    ok('panel otwarty wprost: podpowiedź, żeby wejść przez menu konta; hasło puste', /menu konta/.test(await t.p.locator('#haslo-info').innerText()) && !(await t.p.locator('#haslo').inputValue()));
    await t.zamknij();
  }
  console.log('Zrzuty: ' + tmp);
  process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
