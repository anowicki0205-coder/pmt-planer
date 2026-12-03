// Widowisko generowania (js/widowisko.js): punkty GPS → trasa → stos → wachlarz dokumentów z prawdziwymi kwotami.
// Część 1: sam moduł sterowany z testu (fazy, dopełzanie postępu, wachlarz, pominięcie kliknięciem i Esc — kliknięcie nie trafia w pulpit, sprzątanie).
// Część 2: prawdziwe generowanie z „życiem” — pokaz pojawia się, przechodzi wszystkie fazy, pokazuje kwoty z silnika i znika; pulpit działa normalnie.
// Część 3: przy „Ogranicz ruch” w systemie pokazu nie ma wcale. (Domyślnie testy mają „życie” wyłączone — wtedy też go nie ma; sprawdzają to pozostałe testy przeglądarkowe.)
// NODE_PATH=/opt/node22/lib/node_modules node widowisko_app.js
const { wpiszAdres, otworz, generuj } = require('./wspolne');
(async () => {
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const bezSp = s => String(s).replace(/\s/g, '');
  const dane = async p => {
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
    await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await p.waitForTimeout(3000);
    await p.fill('#kwota-in', '5000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
  };
  let t = await otworz({ w: 1440, h: 900, bezZycia: false }); let p = t.p;
  await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });

  /* ---- część 1: sam moduł ---- */
  const w1 = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'); window.__w = widowisko({ fmt: x => x.toFixed(2) }); window.__klik = 0; document.body.addEventListener('click', () => { window.__klik++; });
    const stan = () => { const s = document.querySelector('#gen-scena'); return s && { klasy: s.className, on: s.querySelectorAll('.gen-punkty circle.on').length, kropek: s.querySelectorAll('.gen-punkty circle').length, off: Number(s.querySelector('.gen-sciezka').style.strokeDashoffset), faza: s.querySelector('.gen-faza').textContent, proc: s.querySelector('.gen-proc').textContent, nakladka: getComputedStyle(s).pointerEvents }; };
    const czekaj = ms => new Promise(r => setTimeout(r, ms)); const o = {};
    window.__w.start(); o.start = stan();
    window.__w.postep('Pobieranie współrzędnych GPS...', 0.10); await czekaj(1600); o.gps = stan();
    window.__w.postep('Generowanie tras...', 0.40); await czekaj(3000); o.trasa = stan();      // kropki zapalają się po jednej (co ~330 ms bez dźwięku), więc wszystkie siedem dopiero po ok. 2,3 s
    window.__w.postep('Rysowanie dokumentów PDF...', 0.85); await czekaj(900); o.druk = stan();
    return o;
  });
  ok('start: scena jest na stronie, faza „GPS”, 7 punktów, żaden jeszcze nie świeci, napis „Start…”, 0%; nie blokuje kliknięć pod spodem (pointer-events: none)', w1.start.klasy.includes('faza-gps') && w1.start.kropek === 7 && w1.start.on === 0 && w1.start.faza === 'Start…' && w1.start.proc === '0%' && w1.start.nakladka === 'none', JSON.stringify(w1.start));
  ok('krok silnika „GPS 10 %”: tekst z silnika (kropki zamiast trzech kropek), postęp sam dopełza do progu następnego kroku, ale go nie przekracza (<40 %)', w1.gps.faza === 'Pobieranie współrzędnych GPS…' && w1.gps.on >= 1 && w1.gps.on <= 7 && parseInt(w1.gps.proc) > 10 && parseInt(w1.gps.proc) < 40, `${w1.gps.on}/7, ${w1.gps.proc}`);
  ok('krok „trasy 40 %”: faza trasy, ścieżka zaczyna się rysować (0 < dashoffset < 1), a świeci tylko tyle kropek, ile linia zdążyła minąć (nie wszystkie siedem)', w1.trasa.klasy.includes('faza-trasa') && !w1.trasa.klasy.includes('faza-gps') && w1.trasa.on >= 2 && w1.trasa.on <= 6 && w1.trasa.off < 1 && w1.trasa.off > 0, JSON.stringify(w1.trasa));
  ok('krok „PDF 85 %”: faza druku (stos kartek), ścieżka prawie cała, postęp poniżej 100 % aż do wyniku', w1.druk.klasy.includes('faza-druk') && w1.druk.off < 0.2 && parseInt(w1.druk.proc) >= 85 && parseInt(w1.druk.proc) < 100, JSON.stringify(w1.druk));
  const wynik1 = p.evaluate(() => window.__w.zakoncz({ polecenia: [{ nr: 1, kw: 805.7 }, { nr: 2, kw: 798.95 }], suma: 1604.65 }).then(() => 'koniec'));
  await p.waitForTimeout(500);
  const kaf = await p.evaluate(() => { const s = document.querySelector('#gen-scena'); return s && { klasy: s.className, znaki: [...s.querySelectorAll('.gen-kafel b')].map(x => x.textContent), faza: s.querySelector('.gen-faza').textContent, proc: s.querySelector('.gen-proc').textContent }; });
  ok('wynik: faza „wynik”, wachlarz z 3 kafli (P1, P2, R), „Gotowe”, 100%', kaf && kaf.klasy.includes('faza-wynik') && kaf.znaki.join() === 'P1,P2,R' && kaf.faza === 'Gotowe' && kaf.proc === '100%', JSON.stringify(kaf));
  await p.waitForTimeout(1100);
  const kw = await p.evaluate(() => { const s = document.querySelector('#gen-scena'); return s && { kwoty: [...s.querySelectorAll('.gen-kafel .num')].map(x => x.textContent), razem: s.querySelector('.gen-razem').textContent }; });
  ok('kwoty na kaflach i suma „Razem” liczą się w górę do prawdziwych wartości (805.70, 798.95, 1604.65; „2 polecenia i rozliczenie”)', kw && kw.kwoty.join() === '805.70,798.95,1604.65' && kw.razem === 'Razem 1604.65 zł · 2 polecenia i rozliczenie', JSON.stringify(kw));
  ok('pokaz kończy się sam, scena znika ze strony, a obietnica się rozwiązuje', (await wynik1) === 'koniec' && (await p.locator('#gen-scena').count()) === 0);
  /* ---- kropka zapala się dopiero, gdy linia do niej DOCHODZI (zdjęcie właściciela 3.12: przy 37 % linia była za 3. kropką, a kropki 4–7 już świeciły) ---- */
  const lin = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'), czekaj = ms => new Promise(r => setTimeout(r, ms)), zle = [], pr = [];
    const w = widowisko({ naPunkt: () => -1 }); w.start();
    const probka = nazwa => { const s = document.querySelector('#gen-scena'); if (!s) return; const f = 1 - Number(s.querySelector('.gen-sciezka').style.strokeDashoffset), on = s.querySelectorAll('.gen-punkty circle.on').length, minelo = Math.floor(f * 6 + 1e-6) + 1; if (on > minelo) zle.push({ nazwa, f: +f.toFixed(3), on, minelo }); return { f: +f.toFixed(3), on }; };
    const zegar = setInterval(() => probka('petla'), 40);
    w.postep('GPS', 0.10); await czekaj(1200); pr.push(probka('10%'));
    w.postep('Trasy', 0.40); await czekaj(1500); pr.push(probka('40%'));
    w.postep('Drogi', 0.62); await czekaj(2500); pr.push(probka('62%'));
    w.postep('PDF', 0.85); await czekaj(2600); pr.push(probka('85%'));
    clearInterval(zegar); w.przerwij(); return { zle, pr };
  });
  ok('kropka NIGDY nie świeci przed linią: przez cały przebieg (próbka co 40 ms) liczba świecących kropek ≤ liczba kropek, które linia już minęła (i-ta leży na i/6 ścieżki)', lin.zle.length === 0, JSON.stringify(lin.zle.slice(0, 3)));
  ok('kropki dopasowują się do linii: im dalej linia, tym więcej kropek świeci (po 10 % niewiele, po 62 % mniej więcej połowa, po 85 % wszystkie siedem)', lin.pr[0].on >= 1 && lin.pr[0].on <= 3 && lin.pr[2].on >= 3 && lin.pr[2].on <= 6 && lin.pr[2].on > lin.pr[0].on && lin.pr[3].on === 7, JSON.stringify(lin.pr));
  await p.mouse.click(40, 40); await p.waitForTimeout(100);
  const klikPo = await p.evaluate(() => window.__klik);
  ok('po pokazie kliknięcia działają normalnie (nasłuch pominięcia zdjęty)', klikPo === 1, String(klikPo));

  /* pominięcie kliknięciem: pokaz kończy się od razu, a kliknięcie NIE trafia w pulpit */
  const skok = async (jak) => {
    await p.evaluate(() => { window.__klik = 0; window.__w = null; window.__tk = 0; const znacznik = () => { window.__tk = window.__tk || performance.now(); }; document.addEventListener('click', znacznik, true); document.addEventListener('keydown', znacznik, true); window.__znacznik = znacznik;
      return import('/js/widowisko.js').then(({ widowisko }) => { window.__w = widowisko({ fmt: x => x.toFixed(2) }); window.__w.start(); window.__w.postep('Rysowanie dokumentów PDF...', 0.85); window.__t0 = performance.now(); window.__sk = window.__w.zakoncz({ polecenia: [{ nr: 1, kw: 100 }], suma: 100 }).then(() => ({ po: performance.now() - window.__tk, kiedy: window.__tk - window.__t0 })); }); });
    await p.waitForTimeout(450);
    if (jak === 'klik') await p.mouse.click(300, 500); else await p.keyboard.press('Escape');
    const r = await p.evaluate(() => window.__sk); await p.waitForTimeout(100);
    await p.evaluate(() => { document.removeEventListener('click', window.__znacznik, true); document.removeEventListener('keydown', window.__znacznik, true); });
    return { ...r, klik: await p.evaluate(() => window.__klik), scena: await p.locator('#gen-scena').count() };
  };
  const sk1 = await skok('klik');
  ok('kliknięcie w czasie pokazu wyników pomija go (kończy się w < 400 ms od kliknięcia, kliknięcie padło przed naturalnym końcem ~2,2 s), scena znika, a kliknięcie jest połknięte — nie trafia w pulpit pod spodem', sk1.po < 400 && sk1.kiedy < 2000 && sk1.scena === 0 && sk1.klik === 0, JSON.stringify(sk1));
  const sk2 = await skok('esc');
  ok('Esc też pomija pokaz', sk2.po < 400 && sk2.kiedy < 2000 && sk2.scena === 0, JSON.stringify(sk2));
  const przerw = await p.evaluate(() => { return import('/js/widowisko.js').then(({ widowisko }) => { const w = widowisko(); w.start(); const byla = !!document.querySelector('#gen-scena'); w.przerwij(); w.postep('x', .5); return { byla, jest: !!document.querySelector('#gen-scena') }; }); });
  ok('przerwij() natychmiast sprząta scenę (błąd lub przerwanie generowania), a późny postęp niczego nie psuje', przerw.byla && !przerw.jest);
  const wisi = await p.evaluate(() => import('/js/widowisko.js').then(async ({ widowisko }) => { const w = widowisko(); w.start(); const pr = w.zakoncz({ polecenia: [{ nr: 1, kw: 1 }], suma: 1 }); await new Promise(r => setTimeout(r, 200)); w.przerwij(); return Promise.race([pr.then(() => 'koniec'), new Promise(r => setTimeout(() => r('wisi'), 800))]); }));
  ok('przerwij() w trakcie pokazu wyników rozwiązuje obietnicę zakoncz() (nic nie wisi) i sprząta scenę', wisi === 'koniec' && (await p.locator('#gen-scena').count()) === 0, wisi);
  /* ---- cyfrowy deszcz zer i jedynek (jak w „Matrixie”) pod panelem pokazu ---- */
  const dz = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'); const czekaj = ms => new Promise(r => setTimeout(r, ms)), o = {};
    for (const [nazwa, lekki] of [['pelny', false], ['lekki', true]]) {
      const w = widowisko({ lekki }); w.start(); await czekaj(300);
      const s = document.querySelector('#gen-scena'), k = [...s.querySelectorAll('.gen-kol')], an = s.getAnimations({ subtree: true }).filter(a => a.animationName === 'zycie-gen-deszcz');
      const tekst = k.map(x => x.textContent).join(''), polowa = x => { const t = x.textContent.split('\n'); return t.length % 2 === 0 && t.slice(0, t.length / 2).join() === t.slice(t.length / 2).join(); };
      o[nazwa] = { kolumn: k.length, animacji: an.length, tylkoTransform: an.every(a => a.effect.getKeyframes().every(f => Object.keys(f).every(n => ['offset', 'easing', 'composite', 'computedOffset', 'transform'].includes(n)))),
        tylkoBity: /^[01\n]+$/.test(tekst), obaWarianty01: tekst.includes('0') && tekst.includes('1'), petlaBezSzwu: k.every(polowa), pod: getComputedStyle(s.querySelector('.gen-deszcz')).pointerEvents === 'none',
        wPanelu: !!s.querySelector('.gen-panel > .gen-deszcz:first-child'), glebia: (() => { const z = k.map(x => parseFloat(x.style.getPropertyValue('--z'))), t = k.map(x => parseFloat(x.style.getPropertyValue('--t'))), sr = a => a.reduce((u, v) => u + v, 0) / a.length, mz = sr(z), mt = sr(t);
          const kor = z.reduce((u, v, i) => u + (v - mz) * (t[i] - mt), 0) / Math.sqrt(z.reduce((u, v) => u + (v - mz) ** 2, 0) * t.reduce((u, v) => u + (v - mt) ** 2, 0) || 1); return { zMin: Math.min(...z), zMax: Math.max(...z), kor: Math.round(kor * 100) / 100, perspektywa: getComputedStyle(s.querySelector('.gen-deszcz')).perspective, zielony: /30, 255, 100|30 255 100/.test(getComputedStyle(k[0]).backgroundImage) }; })(),
        przedPanelem: [...s.children].map(c => c.className.split(' ')[0]).join(','), opFaza: getComputedStyle(s.querySelector('.gen-deszcz')).opacity };
      w.postep('x', .5); for (let n = 0; n < 60 && !s.classList.contains('faza-trasa'); n++) await czekaj(100);      // faza zmienia się z zegarem pokazu (co 90 ms), więc czekamy na klasę, a nie na stały czas
      await Promise.all(s.querySelector('.gen-deszcz').getAnimations().map(a => a.finished.catch(() => {}))); o[nazwa].opTrasa = getComputedStyle(s.querySelector('.gen-deszcz')).opacity;
      await w.zakoncz({ polecenia: [{ nr: 1, kw: 10 }], suma: 10 }).catch(() => {}); o[nazwa].poFinale = document.querySelectorAll('.gen-kol').length;
      w.przerwij(); await czekaj(100);
    }
    return o;
  });
  ok('deszcz zer i jedynek (w panelu pokazu): pełny wariant ma ok. 20 kolumn, lekki (grafika programowa) kilkanaście', dz.pelny.kolumn >= 16 && dz.pelny.kolumn <= 30 && dz.lekki.kolumn >= 8 && dz.lekki.kolumn <= 14, `pełny=${dz.pelny.kolumn} lekki=${dz.lekki.kolumn}`);
  ok('deszcz: każda kolumna to jedna animacja zycie-gen-deszcz i rusza wyłącznie transform (karta graficzna, bez canvasa)', dz.pelny.animacji === dz.pelny.kolumn && dz.lekki.animacji === dz.lekki.kolumn && dz.pelny.tylkoTransform && dz.lekki.tylkoTransform, JSON.stringify([dz.pelny.animacji, dz.lekki.animacji]));
  ok('deszcz: w kolumnach są wyłącznie zera i jedynki, a obie cyfry występują', dz.pelny.tylkoBity && dz.pelny.obaWarianty01 && dz.lekki.tylkoBity);
  ok('deszcz: obie połowy kolumny są identyczne (pętla bez szwu), warstwa nie łapie kliknięć i leży WEWNĄTRZ panelu pokazu, pod napisami', dz.pelny.petlaBezSzwu && dz.pelny.pod && dz.pelny.wPanelu && dz.lekki.wPanelu && /gen-tlo,gen-panel/.test(dz.pelny.przedPanelem), dz.pelny.przedPanelem);
  ok('deszcz: kolumny leżą na różnych głębokościach (translateZ w perspektywie), bliższe są szybsze, a kolor jest zielony', dz.pelny.glebia.zMin < -100 && dz.pelny.glebia.zMax > 60 && dz.pelny.glebia.kor < -0.5 && dz.pelny.glebia.perspektywa !== 'none' && dz.pelny.glebia.zielony, JSON.stringify(dz.pelny.glebia));
  ok('deszcz: im dalej pokaz (GPS → trasy), tym jaśniejszy; po wynikach i po przerwaniu znika ze strony', Number(dz.pelny.opTrasa) > Number(dz.pelny.opFaza) && dz.pelny.poFinale === 0 && dz.lekki.poFinale === 0, JSON.stringify([dz.pelny.opFaza, dz.pelny.opTrasa, dz.pelny.poFinale]));
  ok('bez błędów w konsoli (część 1)', t.bledy.length === 0, t.bledy.slice(0, 2).join(' | '));

  /* ---- punkty trasy zgłaszają się wywołującemu (dźwięk): raz na punkt, po kolei, tylko gdy naprawdę się zapalają ---- */
  const wp = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'), czekaj = ms => new Promise(r => setTimeout(r, ms)), zgl = [];
    const w = widowisko({ naPunkt: (i, n) => { zgl.push([i, n]); return -1; } }); w.start(); const na0 = zgl.length;      // −1: „dźwięk nic nie zagra” → kropki w domyślnym tempie
    w.postep('GPS', 0.10); await czekaj(900); const przy10 = zgl.length;
    w.postep('Trasy', 0.40); await czekaj(1600); const przy40 = zgl.length; w.postep('PDF', 0.85); await czekaj(2200); const koniec = zgl.length;      // kropki zgłaszają się, gdy linia do nich dochodzi — wszystkie siedem dopiero przy końcu linii (85 %)
    w.przerwij(); const w2 = widowisko({ naPunkt: () => { throw new Error('dźwięk padł'); } }); w2.start(); w2.postep('x', 0.4); await czekaj(1200); const dzialaMimoBledu = !!document.querySelector('#gen-scena'); w2.przerwij();
    return { na0, przy10, przy40, koniec, zgl: JSON.stringify(zgl), dzialaMimoBledu };
  });
  ok('punkty trasy: przy starcie nic nie gra, potem punkty zgłaszają się po jednym (0…6 z 7), po drodze 10% i 40% tylko część (tyle, ile linia minęła), wszystkie siedem dopiero przy końcu linii (85%) — i żaden dwa razy', wp.na0 === 0 && wp.przy10 > 0 && wp.przy10 < 7 && wp.przy40 >= wp.przy10 && wp.przy40 < 7 && wp.koniec === 7 && wp.zgl === JSON.stringify([0, 1, 2, 3, 4, 5, 6].map(i => [i, 7])), JSON.stringify(wp));
  ok('błąd w wywołaniu dźwięku nie psuje pokazu (scena działa dalej)', wp.dzialaMimoBledu);

  /* ---- synchronizacja: kropka zapala się dokładnie wtedy, gdy zabrzmi jej nuta (naPunkt zwraca opóźnienie w ms); pokaz wyników czeka na ostatnią kropkę; naKoniec po niej ---- */
  const sy = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'), czekaj = ms => new Promise(r => setTimeout(r, ms)), pyt = [], lit = [], t0 = performance.now(); let koniec = null, wynikKiedy = null;
    const w = widowisko({ naPunkt: (i, n) => { const za = 600 + i * 450; pyt.push({ i, za, kiedy: performance.now() }); return za; }, naKoniec: () => { koniec = performance.now(); } });
    w.start();
    new MutationObserver(() => { const s = document.querySelector('#gen-scena'); if (!s) return; s.querySelectorAll('.gen-punkty circle').forEach((c, i) => { if (c.classList.contains('on') && !lit.some(x => x.i === i)) lit.push({ i, kiedy: performance.now() }); }); if (s.classList.contains('faza-wynik') && wynikKiedy === null) wynikKiedy = performance.now(); }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['class'] });
    w.postep('x', 0.4); await czekaj(60);      // silnik skacze od razu do 40 %, a zaraz potem kończy: wszystkie siedem punktów „należy się” naraz (zakoncz() dopełnia linię do końca)
    const pr = w.zakoncz({ polecenia: [{ nr: 1, kw: 1 }], suma: 1 }); await czekaj(150); const onPoPierwszych = document.querySelectorAll('#gen-scena .gen-punkty circle.on').length;
    await pr; return { pyt, lit, koniec, wynikKiedy, onPoPierwszych };
  });
  const odch = sy.pyt.map(x => { const k = sy.lit.find(l => l.i === x.i); return k ? Math.round(k.kiedy - (x.kiedy + x.za)) : null; });
  ok('wszystkie 7 punktów zostało zgłoszonych dźwiękowi po jednym i zapaliło się każdy dokładnie po opóźnieniu, które dźwięk zwrócił (odchyłka ≤ 120 ms), po kolei', sy.pyt.length === 7 && sy.lit.length === 7 && sy.lit.every((l, i) => l.i === i) && odch.every(x => x !== null && Math.abs(x) <= 120), JSON.stringify(odch));
  ok('skok postępu nie zapala wszystkich kropek naraz: zaraz po skoku nie świeci jeszcze żadna (pierwsza czeka na swoją nutę)', sy.onPoPierwszych === 0, String(sy.onPoPierwszych));
  ok('pokaz wyników zaczyna się dopiero po zapaleniu ostatniej kropki, a naKoniec woła się raz — po niej i przed wynikami', sy.koniec !== null && sy.wynikKiedy !== null && sy.koniec >= sy.lit[6].kiedy - 5 && sy.wynikKiedy >= sy.lit[6].kiedy - 5, JSON.stringify({ ostatnia: Math.round(sy.lit[6].kiedy), koniec: Math.round(sy.koniec), wynik: Math.round(sy.wynikKiedy) }));
  const pom = await p.evaluate(async () => {
    const { widowisko } = await import('/js/widowisko.js'), czekaj = ms => new Promise(r => setTimeout(r, ms)); let koniec = 0;
    const w = widowisko({ naPunkt: i => 3000 + i * 3000, naKoniec: () => { koniec++; } }); w.start(); w.postep('x', 0.4); await czekaj(60);
    const t0 = performance.now(), pr = w.zakoncz({ polecenia: [{ nr: 1, kw: 1 }], suma: 1 }); await czekaj(200); document.body.click(); await pr; return { trwalo: Math.round(performance.now() - t0), scena: !!document.querySelector('#gen-scena'), koniec };
  });
  ok('kliknięcie w trakcie dogrywania kropek pomija czekanie: pokaz kończy się szybko (nie czeka kilkunastu sekund), scena sprzątnięta, naKoniec raz', pom.trwalo < 4000 && !pom.scena && pom.koniec === 1, JSON.stringify(pom));

  /* ---- część 2: prawdziwe generowanie z „życiem” ---- */
  await dane(p);
  await p.evaluate(() => {      // rejestrator: MutationObserver łapie KAŻDĄ zmianę napisu i fazy (próbkowanie co 100 ms gubiło krótkie napisy przy obciążonej stronie)
    window.__gen = { fazy: [], maxOn: 0, kafle: [], kwoty: [], teksty: new Set(), anim: new Set() };
    const zapisz = () => { const s = document.querySelector('#gen-scena'); if (!s) return; const g = window.__gen; for (const f of ['gps', 'trasa', 'druk', 'wynik']) if (s.classList.contains('faza-' + f) && !g.fazy.includes(f)) g.fazy.push(f); g.maxOn = Math.max(g.maxOn, s.querySelectorAll('.gen-punkty circle.on').length); g.teksty.add(s.querySelector('.gen-faza').textContent); document.getAnimations().forEach(x => { if (x.animationName) g.anim.add(x.animationName); }); const k = [...s.querySelectorAll('.gen-kafel b')].map(x => x.textContent); if (k.length) { g.kafle = k; g.kwoty = [...s.querySelectorAll('.gen-kafel .num')].map(x => x.textContent); g.razem = s.querySelector('.gen-razem').textContent; } };
    new MutationObserver(zapisz).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true }); setInterval(zapisz, 100);
  });
  const pojawil = p.waitForSelector('#gen-scena', { state: 'attached', timeout: 240000 });
  await generuj(p); await pojawil;
  const g = await p.evaluate(() => ({ ...window.__gen, teksty: [...window.__gen.teksty], anim: [...window.__gen.anim] }));
  const W = await p.evaluate(() => Object.values(window.__pmtDane.czytaj().miesiace)[0].wynik);
  ok('podczas generowania pojawia się pokaz i przechodzi wszystkie fazy: GPS → trasy → druk → wynik', ['gps', 'trasa', 'druk', 'wynik'].every(f => g.fazy.includes(f)), g.fazy.join('→'));
  ok('ruch widowiska naprawdę działa mimo trybu spokojnego (`.spokojne *{animation:none}`): wejście sceny, błysk punktów, kartki stosu, wachlarz — wszystko jako animacje „zycie-…”', ['zycie-gen-wejscie', 'zycie-gen-punkt', 'zycie-gen-kartka', 'zycie-gen-wachlarz'].every(n => g.anim.includes(n)), g.anim.join(' '));
  ok('punkty GPS zapaliły się wszystkie 7, prawdziwe napisy silnika były widoczne („Klastrowanie GPS (Dzień n/m)…”, „Renderowanie pliku PDF (n/6)…”)', g.maxOn === 7 && g.teksty.includes('Generowanie tras…') && g.teksty.some(x => /^Klastrowanie GPS \(Dzień \d+\/\d+\)…$/.test(x)) && g.teksty.some(x => /^Renderowanie pliku PDF \(\d+\/\d+\)…$/.test(x)), g.maxOn + ' | ' + g.teksty.join(' / '));
  const nr = W.dokumenty.map(x => 'P' + x.nr).concat('R'), suma = W.dokumenty.reduce((s, x) => s + x.kw, 0);
  ok('wachlarz pokazał dokładnie dokumenty z wyniku silnika (P1…P6 i R) z ich kwotami; suma „Razem” = suma poleceń', g.kafle.join() === nr.join() && g.kwoty.slice(0, -1).every((k, i) => Math.abs(parseFloat(bezSp(k).replace(',', '.')) - W.dokumenty[i].kw) < 0.005) && Math.abs(parseFloat(bezSp(g.kwoty[g.kwoty.length - 1]).replace(',', '.')) - suma) < 0.005 && bezSp(g.razem).includes(bezSp(suma.toFixed(2).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, ' '))), `${g.kafle.join()} | ${g.kwoty.join(' ')} | ${g.razem}`);
  await p.waitForTimeout(600);
  ok('po pokazie scena zniknęła, pulpit jest w stanie „po generowaniu” (7 probówek) i działa', (await p.locator('#gen-scena').count()) === 0 && (await p.locator('#kA.po-gen').count()) === 1 && (await p.locator('#fiolki .fiolka').count()) === 7);
  ok('bez błędów w konsoli (część 2)', t.bledy.length === 0, t.bledy.slice(0, 2).join(' | '));
  await t.zamknij();

  /* ---- część 3: „Ogranicz ruch” w systemie → bez pokazu ---- */
  t = await otworz({ w: 1440, h: 900, bezZycia: false, ruch: 'reduce' }); p = t.p; await dane(p);
  await p.evaluate(() => { window.__byla = false; new MutationObserver(() => { if (document.querySelector('#gen-scena')) window.__byla = true; }).observe(document.body, { childList: true, subtree: true }); });
  await generuj(p); await p.waitForTimeout(800);
  ok('przy „Ogranicz ruch” pokazu nie ma wcale, a generowanie kończy się normalnie', (await p.evaluate(() => window.__byla)) === false && (await p.locator('#kA.po-gen').count()) === 1 && (await p.locator('#fiolki .fiolka').count()) === 7);
  ok('bez błędów w konsoli (część 3)', t.bledy.length === 0, t.bledy.slice(0, 2).join(' | '));
  await t.zamknij(); process.exit(kod);
})().catch(e => { console.error('BŁĄD TESTU', e); process.exit(2); });
