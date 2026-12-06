// DelegAI — wiedza liczona na urządzeniu (js/wiedza.js): święta zgodne z silnikiem w Pythonie, dni robocze, wschód i zachód słońca, opisy pogody.
// node wiedza_test.js
const path = require('path'), cp = require('child_process'), { pathToFileURL } = require('url');
(async () => {
  const W = await import(pathToFileURL(path.join(__dirname, '..', 'js', 'wiedza.js')).href);
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const PYZ = process.env.PYTHON || 'python3';

  /* ---- święta: ta sama lista co w silniku (pmt_silnik.swieta_w_roku) ---- */
  const lata = [2024, 2025, 2026, 2027, 2028, 2030, 2035];
  const py = cp.spawnSync(PYZ, ['-I', '-c', 'import sys, json\nsys.path.insert(0, sys.argv[1])\nimport pmt_silnik as S\nprint(json.dumps({r: sorted(d.isoformat() for d in S.swieta_w_roku(r)) for r in json.loads(sys.argv[2])}))', path.join(__dirname, '..', 'silnik'), JSON.stringify(lata)], { encoding: 'utf8' });
  if (py.status !== 0) { ok('silnik w Pythonie daje listę świąt do porównania', false, (py.stderr || '').slice(-300)); }
  else { const P = JSON.parse(py.stdout); for (const r of lata) { const js = [...W.swietaPL(r).keys()].sort(); ok(`święta ${r}: ${js.length} dni, lista identyczna jak w silniku`, JSON.stringify(js) === JSON.stringify(P[r]), `${js.join(',')} ≠ ${P[r].join(',')}`); } }
  ok('Wielkanoc 2026 = 5 kwietnia, 2027 = 28 marca; Boże Ciało 2026 = 4 czerwca', W.swietoDnia('2026-04-05') === 'Wielkanoc' && W.swietoDnia('2027-03-28') === 'Wielkanoc' && W.swietoDnia('2026-06-04') === 'Boże Ciało');
  ok('Wigilia: wolna od 2025, w 2024 jeszcze nie', W.swietoDnia('2025-12-24') !== '' && W.swietoDnia('2024-12-24') === '' && W.swietoDnia('2026-12-24') === 'Wigilia Bożego Narodzenia');
  ok('dzień tygodnia: 6.12.2026 to niedziela (6), 7.12 poniedziałek (0), 11.11.2026 środa (2)', W.dzienTygodnia('2026-12-06') === 6 && W.dzienTygodnia('2026-12-07') === 0 && W.dzienTygodnia('2026-11-11') === 2);
  ok('dzień roboczy: środa 11.11 (święto) NIE, czwartek 12.11 tak, sobota 14.11 nie', !W.czyRoboczy('2026-11-11') && W.czyRoboczy('2026-11-12') && !W.czyRoboczy('2026-11-14'));
  ok('dni robocze: listopad 2026 = 20 (21 dni pon.–pt. minus 11.11; 1.11 to niedziela), grudzień 2026 = 21 (23 dni pon.–pt. minus 24 i 25.12; 26.12 to sobota)', W.roboczeMiesiaca(2026, 11) === 20 && W.roboczeMiesiaca(2026, 12) === 21, `${W.roboczeMiesiaca(2026, 11)} / ${W.roboczeMiesiaca(2026, 12)}`);
  ok('najbliższe święto od 6.12.2026 = Wigilia (24.12, za 18 dni); od 27.12.2026 = Nowy Rok 2027 (za 5 dni); w dniu święta: 0 dni', (() => { const a = W.najblizszeSwieto('2026-12-06'), b = W.najblizszeSwieto('2026-12-27'), c = W.najblizszeSwieto('2026-12-25'); return a.iso === '2026-12-24' && a.dni === 18 && b.iso === '2027-01-01' && b.dni === 5 && c.dni === 0; })());
  ok('różnica dni: 6.12 → 24.12 = 18, przez zmianę czasu (28.03 → 30.03.2026) = 2', W.roznicaDni('2026-12-06', '2026-12-24') === 18 && W.roznicaDni('2026-03-28', '2026-03-30') === 2);

  /* ---- słońce: Warszawa (52,23 N; 21,01 E), wartości z tablic (±3 min); czas polski z przejściem na letni ---- */
  const blisko = (a, b, tol = 3) => Math.abs(W.naMinuty(a) - W.naMinuty(b)) <= tol;
  const zim = W.slonce('2026-12-21', 52.23, 21.01), lat = W.slonce('2026-06-21', 52.23, 21.01), rown = W.slonce('2026-03-20', 52.23, 21.01);
  ok('Warszawa 21.12 (najkrótszy dzień): wschód ≈ 7:44, zachód ≈ 15:25', blisko(zim.wschod, '07:44') && blisko(zim.zachod, '15:25'), JSON.stringify(zim));
  ok('Warszawa 21.06 (najdłuższy dzień, czas letni): wschód ≈ 4:15, zachód ≈ 21:00', blisko(lat.wschod, '04:15') && blisko(lat.zachod, '21:00'), JSON.stringify(lat));
  // równonoc: południe słoneczne ≈ 11:43 CET (21° E to 24 min przed południkiem czasu środkowoeuropejskiego, +7 min równania czasu), dzień ≈ 12 h 8 min → wschód ≈ 5:40, zachód ≈ 17:47
  ok('Warszawa 20.03 (równonoc, czas zimowy): wschód ≈ 5:40, zachód ≈ 17:47', blisko(rown.wschod, '05:40') && blisko(rown.zachod, '17:47') && Math.abs((rown.minZ - rown.minW) - 728) <= 4, JSON.stringify(rown));
  const gd = W.slonce('2026-12-21', 54.35, 18.65), pz = W.slonce('2026-12-21', 50.06, 19.94);
  ok('im dalej na północ, tym krótszy zimowy dzień: Gdańsk krócej niż Kraków; Gdańsk zachodzi wcześniej niż Kraków', (gd.minZ - gd.minW) < (pz.minZ - pz.minW) && gd.minZ < pz.minZ + 5, `${gd.wschod}–${gd.zachod} / ${pz.wschod}–${pz.zachod}`);
  ok('w Polsce słońce zawsze wschodzi i zachodzi (nigdy null), zachód po wschodzie, cały rok', (() => { for (let m = 1; m <= 12; m++) for (const d of [1, 15, 28]) { const s = W.slonce(`2026-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`, 51.4, 21.1); if (!s || s.minZ <= s.minW) return false; } return true; })());

  /* ---- pogoda: opisy i ostrzeżenia ---- */
  ok('opisy symboli MET po polsku (także z _day/_night i „andthunder”)', W.opisSymbolu('lightsnow') === 'lekki śnieg' && W.opisSymbolu('partlycloudy_day') === 'częściowe zachmurzenie' && W.opisSymbolu('rainandthunder') === 'burza' && W.opisSymbolu('heavyrain') === 'ulewny deszcz' && W.opisSymbolu('lightsleet') === 'lekki deszcz ze śniegiem' && W.opisSymbolu('cloudy') === 'pochmurno' && W.opisSymbolu('') === '' && W.opisSymbolu('coś nieznanego') === '');
  const ost = d => W.ostrzezenia({ tmin: 5, tmax: 10, opad: 0, wiatr: 3, symbol: 'cloudy', ...d });
  ok('spokojna doba (5…10 °C, sucho, słaby wiatr) → bez ostrzeżeń', ost({}).length === 0);
  ok('śnieg przy mrozie → gołoledź; mokro przy 1 °C → ślisko rano; sam przymrozek → przymrozek; −10 → duży mróz', /gołoledź/.test(ost({ tmin: -2, symbol: 'lightsnow', opad: 1 })[0]) && /śliska rano/.test(ost({ tmin: 1, opad: 1.2, symbol: 'rain' })[0]) && /przymrozek/.test(ost({ tmin: -1 })[0]) && /duży mróz/.test(ost({ tmin: -10 })[0]));
  ok('wiatr ≥ 50 km/h (14 m/s = 50,4) ostrzega z liczbą km/h, 13 m/s (46,8) nie; burza i mgła mają własne ostrzeżenia; obfity opad ≥ 10 mm', /ok\. 50 km\/h/.test(ost({ wiatr: 14 }).join(' ')) && ost({ wiatr: 13 }).length === 0 && /burza/.test(ost({ symbol: 'rainandthunder' })[0]) && /mgła/.test(ost({ symbol: 'fog' })[0]) && /obfity opad/.test(ost({ opad: 12, symbol: 'rain' }).join(' ')));
  process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
