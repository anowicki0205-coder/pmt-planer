// Pokaz generowania z etapami: pasek jest ciągły przez cały czas (układ tras → drogi z domu → kwoty i godziny → dokumenty), etykiety mówią, co się dzieje („Sprawdzam drogi z domu (12 z 60)…”),
// lista etapów pod tytułem rośnie (trwający świeci, ukończone mają ptaszek), a gdy Google nie odpowiada, generowanie i tak się kończy (etap „Drogi” po prostu przechodzi dalej).
// Wcześniej pierwszy przebieg silnika i odpytywanie Google nie zgłaszały postępu: pokaz stał na ok. 6 % — na wolniejszym komputerze i z prawdziwym Google to kilkanaście sekund bez ruchu.
// NODE_PATH=/opt/node22/lib/node_modules node testy/generowanie_etapy_app.js   (pokaz działa tylko z „życiem”, więc test je włącza: bezZycia:false)
const { wpiszAdres, otworz, generuj } = require('./wspolne'); const { BackendMock } = require('./backend_mock');
(async () => {
  const B = new BackendMock(); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const wejdz = async (t) => {
    const p = t.p; await p.goto(t.adres + '/index.html'); await p.waitForSelector('#dz-form', { state: 'attached', timeout: 120000 }); await p.waitForTimeout(800);
    await p.fill('#dz-kod', '12345'); await p.fill('#dz-haslo', 'haslo123'); await p.keyboard.press('Enter');
    await p.waitForFunction(() => !document.querySelector('#aplikacja').classList.contains('zamknieta') && !document.querySelector('#ladowanie').classList.contains('widoczny'), null, { timeout: 180000, polling: 200 });
    await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 26-600 Radom');
    await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 30000 }); await p.waitForTimeout(3500);
    await p.fill('#kwota-in', '3000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  };
  const nagrywaj = p => p.evaluate(() => {      // zapisuje KAŻDĄ zmianę stanu pokazu (etykieta, procent, klasy etapów) — MutationObserver, więc nic nie ginie między próbkami
    window.__pokaz = []; const stan = () => { const f = document.querySelector('#gen-scena .gen-faza'); if (!f) return null; return { f: f.textContent, k: Number((document.querySelector('#licz-k') || {}).textContent || 0), p: Number((document.querySelector('#gen-scena .gen-proc').textContent || '0').replace('%', '')), e: [...document.querySelectorAll('#gen-scena .gen-etapy li')].map(l => l.className || '-'), n: [...document.querySelectorAll('#gen-scena .gen-etapy li')].map(l => l.textContent.replace('✓ ', '')) }; };
    new MutationObserver(() => { const s = stan(); if (!s) return; const l = window.__pokaz[window.__pokaz.length - 1]; if (!l || l.f !== s.f || l.k !== s.k || l.p !== s.p || l.e.join() !== s.e.join()) window.__pokaz.push({ ...s, t: Math.round(performance.now()) }); }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['class'] });
  });
  const analiza = (pokaz) => {
    const etykiety = pokaz.map(x => x.f), procenty = pokaz.map(x => x.p), numerEtapu = pokaz.map(x => x.e.indexOf('teraz'));
    const idx = re => etykiety.findIndex(x => re.test(x));
    return { etykiety, procenty, numerEtapu, iUklad: idx(/Układam trasy z domu/), iDrogi: idx(/Sprawdzam drogi z domu \(\d+ z \d+\)/), iGoto: etykiety.lastIndexOf('Gotowe') };
  };

  // --- 1. normalny przebieg: Google odpowiada ---
  const t1 = await otworz({ w: 1280, h: 800, zalogowany: false, backend: B, bezZycia: false }); const p1 = t1.p;
  await wejdz(t1); await nagrywaj(p1); await generuj(p1);
  const pokaz1 = await p1.evaluate(() => window.__pokaz), a1 = analiza(pokaz1);
  ok('pokaz pojawił się i zapisał się jego przebieg (kilka zmian stanu)', pokaz1.length >= 6, String(pokaz1.length));
  ok('etapy pod tytułem: Trasy · Drogi · Kwoty i godziny · Dokumenty (w tej kolejności)', JSON.stringify(pokaz1[0] && pokaz1[0].n) === JSON.stringify(['Trasy', 'Drogi', 'Kwoty i godziny', 'Dokumenty']), JSON.stringify(pokaz1[0] && pokaz1[0].n));
  ok('etykiety idą kolejno: „Układam trasy z domu…” → „Sprawdzam drogi z domu (n z m)…” → etykiety silnika (nie stoimy na jednym napisie przez całe liczenie dróg)', a1.iUklad >= 0 && a1.iDrogi > a1.iUklad && a1.iGoto > a1.iDrogi, JSON.stringify([a1.iUklad, a1.iDrogi, a1.iGoto, a1.etykiety.slice(0, 8)]));
  const liczniki = a1.etykiety.map(x => (x.match(/\((\d+) z (\d+)\)/) || [])).filter(m => m.length).map(m => [Number(m[1]), Number(m[2])]);
  ok('licznik dróg rośnie od 0 do „wszystkie z wszystkich” i nigdy nie przekracza sumy', liczniki.length >= 2 && liczniki.every(([n, m], i) => n <= m && (i === 0 || n >= liczniki[i - 1][0])) && liczniki[liczniki.length - 1][0] === liczniki[liczniki.length - 1][1], JSON.stringify(liczniki));
  ok('pasek procentów tylko rośnie (silnik w drugim przebiegu zgłasza niższe wartości niż pierwszy — pokaz ich nie cofa)', a1.procenty.every((x, i) => i === 0 || x >= a1.procenty[i - 1]) && a1.procenty[a1.procenty.length - 1] === 100, JSON.stringify(a1.procenty));
  ok('trwający etap tylko idzie do przodu (0 → 1 → 2 → 3), a po „Gotowe” wszystkie etapy mają ptaszek', a1.numerEtapu.filter(x => x >= 0).every((x, i, t) => i === 0 || x >= t[i - 1]) && Math.max(...a1.numerEtapu) === 3 && pokaz1[pokaz1.length - 1].e.every(c => c === 'ok'), JSON.stringify([a1.numerEtapu, pokaz1[pokaz1.length - 1].e]));
  const wDrogach = pokaz1.filter(x => /Sprawdzam drogi z domu/.test(x.f)), wUkladzie = pokaz1.filter(x => /Układam trasy z domu/.test(x.f));
  ok('postęp (licznik na przycisku, bez wygładzania pokazu) w czasie liczenia dróg mieści się w przedziale etapu 20–32 %, a przy układaniu tras w 4–20 % — nie stoi na ok. 6 % jak dawniej', wDrogach.length >= 2 && wDrogach.every(x => x.k >= 20 && x.k <= 32) && wUkladzie.length >= 2 && wUkladzie.every(x => x.k >= 4 && x.k <= 20) && wDrogach[wDrogach.length - 1].k === 32, JSON.stringify([wUkladzie.map(x => x.k), wDrogach.map(x => x.k)]));
  ok('generowanie się udało: są dokumenty', (await p1.locator('#status').innerText()).includes('Wygenerowane'));

  // --- 2. Google nie odpowiada (błąd serwera): etapy przechodzą dalej, dokumenty powstają ---
  B.drogaBlad = true;
  await p1.click('#od-nowa'); await p1.waitForSelector('#od-nowa-tak', { timeout: 30000 }); await p1.click('#od-nowa-tak'); await p1.waitForTimeout(2500);
  await p1.fill('#kwota-in', '2500'); await p1.press('#kwota-in', 'Enter'); await p1.waitForTimeout(1200);
  await nagrywaj(p1); await generuj(p1);
  const pokaz2 = await p1.evaluate(() => window.__pokaz), a2 = analiza(pokaz2);
  ok('bez odpowiedzi Google: etap „Drogi” się nie zawiesza — pasek rośnie do 100 %, ostatni stan to „Gotowe” z kompletem ptaszków', a2.procenty[a2.procenty.length - 1] === 100 && a2.procenty.every((x, i) => i === 0 || x >= a2.procenty[i - 1]) && pokaz2[pokaz2.length - 1].e.every(c => c === 'ok') && (await p1.locator('#status').innerText()).includes('Wygenerowane'), JSON.stringify(a2.procenty.slice(-6)));
  B.drogaBlad = false;
  ok('bez błędów w konsoli', t1.bledy.filter(x => !/ERR_INTERNET_DISCONNECTED/.test(x)).length === 0, JSON.stringify(t1.bledy.slice(0, 3)));
  await t1.zamknij(); process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
