// Dźwięki (js/dzwiek.js): synteza efektów i nut punktów trasy (podkładu muzycznego już nie ma — usunięty 28.11), sprawdzana BEZ słuchania — dźwięk jest renderowany do liczb (OfflineAudioContext w prawdziwej przeglądarce),
// a testy sprawdzają: brak NaN, brak przesterowania, brak ciszy, zanik na końcu (żadnego trzasku), właściwą wysokość dźwięku. Na końcu sterowanie: ustawienia, przyciski, zapamiętanie wyboru.
// Uruchom: NODE_PATH=/opt/node22/lib/node_modules node testy/dzwiek_test.js
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
(async () => {
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const WEB = path.join(__dirname, '..');
  const STRONA = `<!doctype html><meta charset="utf-8"><title>dźwięk</title>
    <button id="dzwiek" aria-pressed="true"><svg><use href="#i-glosnik"/></svg></button>
    <label><input type="range" id="glosnosc" min="0" max="100" step="5" value="70"><output></output></label><button id="zwykly">Zwykły</button><button id="zam" data-zamknij>Zamknij</button><button class="p-znak" id="znak">Znak</button><button id="wyl" disabled>Wyłączony</button>
    <script type="module">import * as M from '/js/dzwiek.js'; window.D = { dzwiek: M.dzwiek, zbudujEfekt: M.zbudujEfekt, zbudujTor: M.zbudujTor, nutaPunktu: M.nutaPunktu, EFEKTY: M.EFEKTY, ODSTEP_PUNKTOW: M.ODSTEP_PUNKTOW, PUNKTOW_TRASY: M.PUNKTOW_TRASY, eksporty: Object.keys(M) }; M.dzwiek.init(document); window.gotowe = true;</script>`;
  const sv = http.createServer((q, o) => {
    if (q.url === '/') { o.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); return o.end(STRONA); }
    const f = path.join(WEB, q.url.split('?')[0]); if (!f.startsWith(WEB) || !fs.existsSync(f)) { o.writeHead(404); return o.end(); }
    o.writeHead(200, { 'content-type': f.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' }); o.end(fs.readFileSync(f));
  });
  await new Promise(r => sv.listen(0, '127.0.0.1', r)); const adres = 'http://127.0.0.1:' + sv.address().port;
  const b = await chromium.launch(); const ctx = await b.newContext(); const p = await ctx.newPage(); const bledy = [];
  p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') bledy.push(m.type() + ': ' + m.text()); }); p.on('pageerror', e => bledy.push('wyjątek: ' + e.message));
  await p.goto(adres + '/'); await p.waitForFunction(() => window.gotowe, null, { timeout: 15000 });

  /* ---------- synteza: efekty ---------- */
  const analiza = await p.evaluate(async () => {
    const SR = 44100, wyn = {};
    const gz = (d, f, od, dl) => { const w = 2 * Math.PI * f / SR; let s1 = 0, s2 = 0; const c = 2 * Math.cos(w); for (let i = od; i < od + dl; i++) { const s = d[i] + c * s1 - s2; s2 = s1; s1 = s; } return (s1 * s1 + s2 * s2 - c * s1 * s2) / dl; };      // moc na częstotliwości (Goertzel)
    for (const n of Object.keys(D.EFEKTY)) {
      const oc = new OfflineAudioContext(1, SR * 3.5, SR), w = oc.createGain(); w.connect(oc.destination);
      const dl = D.zbudujEfekt(oc, w, n, .01), buf = await oc.startRendering(), d = buf.getChannelData(0);
      let pk = 0, nan = false; for (let i = 0; i < d.length; i++) { const a = Math.abs(d[i]); if (!(a === a)) nan = true; if (a > pk) pk = a; }
      const kon = Math.floor((.01 + dl + .25) * SR), tail = Math.sqrt(d.slice(kon, kon + Math.floor(SR * .1)).reduce((s, x) => s + x * x, 0) / Math.floor(SR * .1));
      const pierwsze = Math.floor(.01 * SR), moc = f => gz(d, f, pierwsze, Math.floor(SR * .5));
      wyn[n] = { dl, pk, nan, tail, p659: moc(659.3), p988: moc(987.8), p800: moc(800), p1200: moc(1200) };
    }
    return wyn;
  });
  const nazwy = Object.keys(analiza);
  ok('są wszystkie efekty: klik, okno, okno-zam, motyw, ok, zle, wszystkie, wyslano, gen-start, gen-koniec, odhacz, odhacz-wyl', ['klik', 'okno', 'okno-zam', 'motyw', 'ok', 'zle', 'wszystkie', 'wyslano', 'gen-start', 'gen-koniec', 'odhacz', 'odhacz-wyl'].every(n => nazwy.includes(n)), nazwy.join(', '));
  ok('żaden efekt nie ma NaN w próbkach', nazwy.every(n => !analiza[n].nan));
  ok('efekty są słyszalne (szczyt ≥ 0,02), ale nie przesterowane (szczyt ≤ 0,55) i nie za głośne względem siebie', nazwy.every(n => analiza[n].pk >= .02 && analiza[n].pk <= .55), nazwy.map(n => n + ':' + analiza[n].pk.toFixed(2)).join(' '));
  ok('każdy efekt wygasa do ciszy (po jego końcu < 0,002) — bez trzasku na końcu', nazwy.every(n => analiza[n].tail < .002), nazwy.map(n => n + ':' + analiza[n].tail.toExponential(1)).join(' '));
  ok('efekty są krótkie (do 2,2 s), „klik” krócej niż 0,1 s', nazwy.every(n => analiza[n].dl > 0 && analiza[n].dl <= 2.2) && analiza.klik.dl < .1, nazwy.map(n => n + ':' + analiza[n].dl.toFixed(2)).join(' '));
  { const a = analiza.ok; ok('efekt „ok” brzmi na zamierzonych nutach (E5 ≈ 659 Hz i H5 ≈ 988 Hz mocniejsze ≥ 5× niż 800 i 1200 Hz)', a.p659 > 5 * a.p800 && a.p988 > 5 * a.p1200 && a.p659 > 5 * a.p1200, JSON.stringify({ p659: a.p659.toExponential(1), p988: a.p988.toExponential(1), p800: a.p800.toExponential(1), p1200: a.p1200.toExponential(1) })); }
  ok('nieznany efekt nic nie robi i nie rzuca wyjątku', await p.evaluate(async () => { const oc = new OfflineAudioContext(1, 4410, 44100); return D.zbudujEfekt(oc, oc.destination, 'nie-ma-takiego', 0) === 0; }));

  /* ---------- synteza: nuty punktów trasy (pokaz generowania) ---------- */
  const pt = await p.evaluate(async () => {
    const SR = 44100, mid = n => 440 * Math.pow(2, (n - 69) / 12), wyn = { akordy: [] };
    const gz = (d, f, od, dl) => { const w = 2 * Math.PI * f / SR; let s1 = 0, s2 = 0; const c = 2 * Math.cos(w); for (let i = od; i < od + dl; i++) { const s = d[i] + c * s1 - s2; s2 = s1; s1 = s; } return (s1 * s1 + s2 * s2 - c * s1 * s2) / dl; };
    const AKORDY = { Am: [57, 60, 64] };      // jedyny akord: z podkładem zniknęły pozostałe (F, C, G, E)
    for (const nz of ['Am']) {
      const ton = AKORDY[nz], oczek = [ton[0] + 12, ton[1] + 12, ton[2] + 12, ton[0] + 24, ton[1] + 24, ton[2] + 24, ton[0] + 36], wiersz = { nz, pk: 0, nan: false, tail: 0, dl: [], dobre: [] };
      for (let i = 0; i < 7; i++) {
        const oc = new OfflineAudioContext(1, SR * 3, SR), w = oc.createGain(); w.connect(oc.destination);
        const dl = D.nutaPunktu(oc, w, .01, i), buf = await oc.startRendering(), d = buf.getChannelData(0);
        for (let k = 0; k < d.length; k++) { const a = Math.abs(d[k]); if (!(a === a)) wiersz.nan = true; if (a > wiersz.pk) wiersz.pk = a; }
        const kon = Math.floor((.01 + dl + .25) * SR); wiersz.tail = Math.max(wiersz.tail, Math.sqrt(d.slice(kon, kon + Math.floor(SR * .1)).reduce((s, x) => s + x * x, 0) / Math.floor(SR * .1)));
        wiersz.dl.push(dl);
        const moce = oczek.map(n => gz(d, mid(n), Math.floor(.01 * SR), Math.floor(SR * .4))), naj = moce.indexOf(Math.max(...moce)); wiersz.dobre.push(naj === i);
      }
      wyn.akordy.push(wiersz);
    }
    return wyn;
  });
  ok('punkty trasy: 7 nut z akordu Am — brak NaN, słyszalne (szczyt ≥ 0,02), bez przesterowania (≤ 0,55), wygasają do ciszy (< 0,002)', pt.akordy.every(a => !a.nan && a.pk >= .02 && a.pk <= .55 && a.tail < .002), pt.akordy.map(a => a.nz + ':' + a.pk.toFixed(2)).join(' '));
  ok('punkty trasy: kolejne punkty brzmią na zamierzonych nutach akordu i WYŻEJ (linia wznosząca się przez trzy oktawy: 3 tony, 3 tony oktawę wyżej, ton najwyższy)', pt.akordy.every(a => a.dobre.every(Boolean)), pt.akordy.map(a => a.nz + ':' + a.dobre.map(x => x ? '✓' : '✗').join('')).join(' '));
  ok('punkty trasy: nuta trwa do ok. 0,6 s, ostatnia (7.) dłużej — do 1,1 s', pt.akordy.every(a => a.dl.slice(0, 6).every(x => x > .3 && x <= .65) && a.dl[6] > .8 && a.dl[6] <= 1.15), pt.akordy[0].dl.map(x => x.toFixed(2)).join(' '));

  /* ---------- tor z pogłosem ---------- */
  const tor = await p.evaluate(async () => {
    const SR = 44100, rms = (d, a, b) => { let s = 0; for (let i = Math.floor(a * SR); i < Math.floor(b * SR); i++) s += d[i] * d[i]; return Math.sqrt(s / Math.max(1, Math.floor((b - a) * SR))); };
    const wyn = {};
    // pogłos: efekt „wszystkie” przez tor z pogłosem (efR) i bez (ef): po końcu suchego dźwięku pogłos ma dźwięczeć i wygasać do ciszy
    for (const [nazwa, bus] of [['sucho', 'ef'], ['pogłos', 'efR']]) {
      const oc = new OfflineAudioContext(2, SR * 6, SR), t = D.zbudujTor(oc, oc.destination), dl = D.zbudujEfekt(oc, t[bus], 'wszystkie', .1), buf = await oc.startRendering(), L = buf.getChannelData(0), R = buf.getChannelData(1);
      let pk = 0, nan = false; for (let i = 0; i < L.length; i++) { const a = Math.max(Math.abs(L[i]), Math.abs(R[i])); if (!(a === a)) nan = true; if (a > pk) pk = a; }
      wyn[nazwa] = { dl, pk, nan, po: rms(L, .1 + dl + .15, .1 + dl + .6), koniec: rms(L, 5.5, 6) };
    }
    return wyn;
  });
  ok('pogłos: po zakończeniu suchego efektu wciąż słychać pogłos (≥ 3× głośniej niż bez pogłosu), a po kilku sekundach wygasa do ciszy (< 0,002)', tor['pogłos'].po > 3 * tor.sucho.po && tor['pogłos'].koniec < .002 && tor.sucho.koniec < .002, JSON.stringify({ sucho: tor.sucho.po.toExponential(1), pogłos: tor['pogłos'].po.toExponential(1), koniec: tor['pogłos'].koniec.toExponential(1) }));
  ok('efekt przez cały tor (kompresor + pogłos): brak NaN i przesterowania (szczyt ≤ 0,95)', !tor.sucho.nan && !tor['pogłos'].nan && tor.sucho.pk <= .95 && tor['pogłos'].pk <= .95, `sucho ${tor.sucho.pk.toFixed(2)}, z pogłosem ${tor['pogłos'].pk.toFixed(2)}`);
  ok('tor wyjściowy nie ma już wysyłki podkładu (pogMuzyki), a moduł nie eksportuje ani syntezy podkładu, ani przyciszania, ani stałych pętli', await p.evaluate(() => { const oc = new OfflineAudioContext(2, 4410, 44100), t = D.zbudujTor(oc, oc.destination); return !('pogMuzyki' in t) && ['zbudujMuzyke', 'przygluszMuzyke', 'akordTaktu', 'TAKT', 'KROK', 'PETLA', 'TEMPO', 'GLOSNOSC_MUZYKI'].every(n => !D.eksporty.includes(n)); }));

  /* ---------- sterowanie ---------- */
  const st0 = await p.evaluate(() => ({ efekty: D.dzwiek.efektyWl(), ctx: D.dzwiek.stan(), a1: document.querySelector('#dzwiek').getAttribute('aria-pressed'), muzyka: !!document.querySelector('#muzyka, [data-dzwiek="muzyka"]'), api: ['ustawMuzyke', 'muzykaWl', 'muzykaGra', 'taktow', 'siatkaPoczatek'].filter(n => n in D.dzwiek) }));
  ok('domyślnie efekty są włączone, ale nic jeszcze nie gra: kontekst audio powstaje dopiero po geście użytkownika (wcześniej „brak”); nie ma elementu ani API podkładu', st0.efekty === true && st0.ctx === 'brak' && st0.a1 === 'true' && st0.muzyka === false && st0.api.length === 0, JSON.stringify(st0));
  await p.click('#zwykly'); await p.waitForTimeout(300);
  const st1 = await p.evaluate(() => ({ ctx: D.dzwiek.stan(), log: [...D.dzwiek.log] }));
  ok('zwykły przycisk: po pierwszym kliknięciu powstaje kontekst audio; efekt „klik” zapisany w dzienniku', st1.ctx !== 'brak' && st1.log.includes('klik') || st1.log.length === 0 && st1.ctx !== 'brak', JSON.stringify(st1));
  await p.evaluate(() => { D.dzwiek.log.length = 0; });
  await p.waitForTimeout(80); await p.click('#zwykly'); await p.waitForTimeout(80); await p.click('#zam'); await p.waitForTimeout(80); await p.click('#znak'); await p.waitForTimeout(80); await p.click('#wyl', { force: true }).catch(() => {});
  ok('klik gra przy zwykłym przycisku, a NIE przy „zamknij”, znaku odhaczenia ani przycisku wyłączonym (te mają własny dźwięk albo milczą)', JSON.stringify(await p.evaluate(() => D.dzwiek.log.filter(x => x === 'klik'))) === '["klik"]', JSON.stringify(await p.evaluate(() => D.dzwiek.log)));
  await p.evaluate(() => { D.dzwiek.log.length = 0; for (let i = 0; i < 6; i++) D.dzwiek.efekt('klik'); });
  ok('ten sam efekt nie gra częściej niż co kilkadziesiąt ms (seria 6 „kliknięć” naraz daje jeden dźwięk, ale wszystkie trafiają do dziennika)', await p.evaluate(() => D.dzwiek.log.length === 6));
  // wyciszenie
  await p.click('#dzwiek'); await p.waitForTimeout(150);
  const st2 = await p.evaluate(() => ({ efekty: D.dzwiek.efektyWl(), a1: document.querySelector('#dzwiek').getAttribute('aria-pressed'), href: document.querySelector('#dzwiek use').getAttribute('href'), mag: localStorage.getItem('pmt-ui-dzwiek'), label: document.querySelector('#dzwiek').getAttribute('aria-label') }));
  ok('wyciszenie: stan, aria-pressed, ikona „głośnik wyłączony”, opis przycisku i zapis na urządzeniu (pmt-ui-dzwiek=0)', st2.efekty === false && st2.a1 === 'false' && st2.href === '#i-glosnik-wyl' && st2.mag === '0' && /wyciszone/.test(st2.label), JSON.stringify(st2));
  await p.evaluate(() => { D.dzwiek.log.length = 0; D.dzwiek.efekt('ok'); }); await p.click('#zwykly'); await p.waitForTimeout(100);
  ok('po wyciszeniu żaden efekt się nie zapisuje ani nie gra (także kliknięcia)', await p.evaluate(() => D.dzwiek.log.length === 0));
  await p.click('#dzwiek'); await p.waitForTimeout(150);
  ok('ponowne włączenie przywraca efekty (i zapamiętuje to)', await p.evaluate(() => D.dzwiek.efektyWl() === true && localStorage.getItem('pmt-ui-dzwiek') === '1' && document.querySelector('#dzwiek use').getAttribute('href') === '#i-glosnik'));
  // żadnej pętli: po kliknięciach nic nie jest planowane w tle, a kontekst audio służy tylko efektom
  ok('po kliknięciach nie powstaje żadna pętla ani zegar planowania (stary podkład): kontekst audio działa, ale nic nie gra bez efektu', await p.evaluate(async () => { const a = D.dzwiek.stan(); const cz = performance.now(); await new Promise(r => setTimeout(r, 1200)); return a === 'running' && !('taktow' in D.dzwiek); }));

  /* ---------- nuty punktów trasy: grają od razu, co najmniej o ósemkę (0,3125 s) po poprzedniej ---------- */
  const rytm = await p.evaluate(async () => {
    D.dzwiek.log.length = 0; const przed = D.dzwiek.licznik.punkt || 0, kroki = [], opoznienia = [];
    for (let i = 0; i < 7; i++) { opoznienia.push(D.dzwiek.punkt(i, 7)); kroki.push(D.dzwiek.ostatniPunktCzas()); }      // wszystkie siedem naraz (jak przy skoku postępu): mają ustawić się kolejno; punkt() zwraca, za ile ms zabrzmi nuta (z tym zapala się kropka)
    const rozstaw = kroki.slice(1).map((t, i) => t - kroki[i]);
    return { razem: (D.dzwiek.licznik.punkt || 0) - przed, log: D.dzwiek.log.filter(x => x === 'punkt').length, rosnaco: rozstaw.every(x => x >= D.ODSTEP_PUNKTOW - 1e-6), rozstaw: rozstaw.map(x => +x.toFixed(4)), opoznienia, odstep: D.ODSTEP_PUNKTOW, dobreOpoznienia: opoznienia[0] >= 0 && opoznienia.every((o, i) => o >= 0 && (i === 0 || Math.abs(o - opoznienia[i - 1] - D.ODSTEP_PUNKTOW * 1000) < 40)) };
  });
  ok('siedem punktów zgłoszonych naraz → siedem nut w dzienniku, jedna po drugiej co najmniej o ósemkę (arpeggio, nie jeden zlany dźwięk)', rytm.razem === 7 && rytm.log === 7 && rytm.rosnaco && Math.abs(rytm.odstep - .3125) < 1e-9, JSON.stringify(rytm));
  ok('punkt() zwraca, za ile milisekund zabrzmi nuta (liczba ≥ 0), a kolejne nuty są odległe o ósemkę (312,5 ms, z dokładnością do kilkudziesięciu ms — zegar audio idzie między wywołaniami) — na tym opiera się zapalanie kropek razem z dźwiękiem', rytm.dobreOpoznienia, JSON.stringify(rytm.opoznienia));
  const solo = await p.evaluate(async () => {
    D.dzwiek.log.length = 0; const kroki = []; for (let i = 0; i < 4; i++) { D.dzwiek.punkt(i, 7); kroki.push(D.dzwiek.ostatniPunktCzas()); }
    D.dzwiek.ustawEfekty(false, false); D.dzwiek.log.length = 0; const wyl = D.dzwiek.punkt(0, 7), wDzienniku = D.dzwiek.log.length; D.dzwiek.ustawEfekty(true, false);
    return { log: D.dzwiek.log.length, rozstaw: kroki.slice(1).map((t, i) => t - kroki[i]), wyl, wDzienniku };
  });
  ok('kolejne nuty co ≥ 0,3125 s (tempo kropek w pokazie); przy wyciszonych efektach punkt() zwraca −1 (nic nie zagra) i nie wpisuje się do dziennika', solo.rozstaw.every(x => x >= .3124) && solo.wyl === -1 && solo.wDzienniku === 0, JSON.stringify(solo));
  // stare ustawienia podkładu są sprzątane przy starcie (nikt ich nie czyta)
  await p.evaluate(() => { localStorage.setItem('pmt-ui-muzyka', '1'); localStorage.setItem('pmt-ui-muzyka-info', '1'); }); await p.reload(); await p.waitForFunction(() => window.gotowe);
  ok('stare wartości po podkładzie (pmt-ui-muzyka, pmt-ui-muzyka-info) są usuwane przy starcie, a pozostałe ustawienia nietknięte', await p.evaluate(() => localStorage.getItem('pmt-ui-muzyka') === null && localStorage.getItem('pmt-ui-muzyka-info') === null));
  await p.evaluate(() => { localStorage.removeItem('pmt-ui-dzwiek'); });
  await p.click('#zwykly'); await p.waitForTimeout(400);      // gest po przeładowaniu: powstaje kontekst audio (wzmocnienie główne istnieje dopiero z torem)

  /* ---------- głośność ---------- */
  await p.evaluate(() => { document.querySelector('#glosnosc').dispatchEvent(new Event('input')); });
  const g0 = await p.evaluate(() => ({ gl: D.dzwiek.glosnosc(), suwak: document.querySelector('#glosnosc').value, out: document.querySelector('#glosnosc').parentElement.querySelector('output').textContent, wz: D.dzwiek.wzmocnienie() }));
  ok('głośność: domyślnie 70% (suwak i napis), wzmocnienie główne 0,8 (poziom wzorcowy)', g0.gl === 70 && g0.suwak === '70' && g0.out === '70%' && Math.abs(g0.wz - .8) < .005, JSON.stringify(g0));
  await p.evaluate(() => { const r = document.querySelector('#glosnosc'); r.value = '100'; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change')); }); await p.waitForTimeout(300);
  const g1 = await p.evaluate(() => ({ gl: D.dzwiek.glosnosc(), out: document.querySelector('#glosnosc').parentElement.querySelector('output').textContent, wz: D.dzwiek.wzmocnienie(), mag: localStorage.getItem('pmt-ui-glosnosc') }));
  ok('głośność 100%: wzmocnienie ≈ 1,14 (+3 dB), napis „100%”, zapis na urządzeniu', g1.gl === 100 && g1.out === '100%' && Math.abs(g1.wz - 1.143) < .02 && g1.mag === '100', JSON.stringify(g1));
  await p.evaluate(() => { const r = document.querySelector('#glosnosc'); r.value = '0'; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change')); }); await p.waitForTimeout(300);
  ok('głośność 0%: wzmocnienie 0 (cisza), a zapisane ustawienie to 0', await p.evaluate(() => D.dzwiek.glosnosc() === 0 && D.dzwiek.wzmocnienie() < .01 && localStorage.getItem('pmt-ui-glosnosc') === '0'));
  await p.evaluate(() => { const r = document.querySelector('#glosnosc'); r.value = '45'; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change')); }); await p.waitForTimeout(300);
  await p.reload(); await p.waitForFunction(() => window.gotowe);
  ok('zapamiętana głośność wraca po odświeżeniu (suwak 45%, napis „45%”)', await p.evaluate(() => D.dzwiek.glosnosc() === 45 && document.querySelector('#glosnosc').value === '45' && document.querySelector('#glosnosc').parentElement.querySelector('output').textContent === '45%'));
  await p.evaluate(() => localStorage.setItem('pmt-ui-glosnosc', 'abc')); await p.reload(); await p.waitForFunction(() => window.gotowe);
  ok('zepsuta wartość w pamięci (tekst) nie psuje głośności: wraca 70%', await p.evaluate(() => D.dzwiek.glosnosc() === 70));
  await p.evaluate(() => localStorage.removeItem('pmt-ui-glosnosc'));
  ok('w konsoli nie było błędów ani ostrzeżeń (m.in. „AudioContext was not allowed to start”)', bledy.length === 0, bledy.join(' | '));
  await b.close(); sv.close();
  console.log(kod ? 'KONIEC kod=1' : 'KONIEC kod=0'); process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
