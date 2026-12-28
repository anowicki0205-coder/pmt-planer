// DelegAI — silnik odpowiedzi (js/delegacyjai.js): czysta funkcja nad migawką danych, bez przeglądarki.
// node delegacyjai_test.js
const path = require('path'), fs = require('fs'), { pathToFileURL } = require('url');
(async () => {
  const A = await import(pathToFileURL(path.join(__dirname, '..', 'js', 'delegacyjai.js')).href);
  let kod = 0, n = 0;
  const ok = (opis, w, szcz = '') => { n++; console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const tekst = h => h.replace(/<\/?(b|span|i|em)\b[^>]*>/g, '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;| /g, ' ').replace(/\s+/g, ' ').trim();

  /* ---- migawka wzorowana na przykładowym miesiącu (wrzesień 2026: dni 1,2,3,7,9,14,16,17,21,28,30; polecenia P1–P5 + rozliczenie) ---- */
  const dzien = (d, km, suma, miejsca) => {
    const e = []; let skad = 'Legionowo', h = 7;
    for (const mj of [...miejsca, 'Legionowo']) { e.push({ skad, dokad: mj, wyjazd: `0${h}:10`.slice(-5), przyjazd: `0${h + 1}:00`.slice(-5), km: 20, kwota: 23 }); skad = mj; h++; }
    return { d, data: `2026-09-${String(d).padStart(2, '0')}`, km, suma, etapy: e };
  };
  const dni = [dzien(1, 240.8, 277.03, ['Płońsk', 'Baboszewo', 'Raciąż']), dzien(2, 200.1, 230.12, ['Nasielsk', 'Pułtusk']), dzien(3, 150, 172.5, ['Serock']),
    dzien(7, 180, 207, ['Wyszków', 'Ostrów Mazowiecka']), dzien(9, 190, 218.5, ['Radzymin']), dzien(14, 205, 235.75, ['Mińsk Mazowiecki', 'Sulejówek']), dzien(16, 410.6, 472.17, ['Tłuszcz']),
    dzien(17, 150, 172.5, ['Wołomin']), dzien(21, 300, 345, ['Węgrów', 'Sokołów Podlaski']), dzien(28, 250, 287.5, ['Pruszków']), dzien(30, 260, 299, ['Grodzisk Mazowiecki'])];
  const baza = () => ({
    dzis: '2026-09-02', imie: 'Anna Przykładowa', limit: { pol: 986.34, dzien: 587.19, min: 50 },
    m: { rok: 2026, mies: 9, demo: false, stan: 'gotowe', etap: 'podpisz', kwota: 3684.3, suma: 3684.3, stawka: 1.15, silnik: true, tryb: 'tydzien', wolne: [4], robocze: 22, dni,
      polecenia: [{ nr: 1, od: 1, do: 3, kw: 637.26 }, { nr: 2, od: 7, do: 14, kw: 980.29 }, { nr: 3, od: 16, do: 16, kw: 472.17 }, { nr: 4, od: 17, do: 21, kw: 660.2 }, { nr: 5, od: 28, do: 30, kw: 934.38 }],
      rozliczenie: true, podpisane: [true, false, false, false, false, false], wyslane: false, wyslaneKiedy: '' },
    plan: null,
  });
  const o = (q, ctx = baza()) => A.odpowiedz(q, ctx);
  const t = (q, ctx) => tekst(o(q, ctx).html);
  const id = (q, ctx) => o(q, ctx).id;

  /* =============== powitanie, grzeczności, kim jest =============== */
  ok('„Cześć” → powitanie z imieniem (pierwsze imię)', id('Cześć!') === 'powitanie' && /Cześć, Anna!/.test(t('Cześć!')) && !/Przykładowa/.test(t('Cześć!')), t('Cześć!'));
  ok('powitanie bez imienia nie ma przecinka z pustką', /^Cześć! /.test(t('hej', { ...baza(), imie: '' })));
  ok('„dzięki” i „ok” → grzeczność, a „okolica” nie', id('dzięki') === 'dzieki' && id('ok') === 'dzieki' && id('okolica') !== 'dzieki', `${id('ok')} ${id('okolica')}`);
  ok('„kim jesteś” / „co potrafisz” / „pomoc” → opis możliwości z podpowiedziami', ['kim jesteś?', 'Co potrafisz', 'pomoc'].every(q => id(q) === 'kim') && o('pomoc').chipy.length >= 3);
  ok('prywatność rozmowy: lokalnie, nic nie wysyłam', id('czy ktoś widzi tę rozmowę?') === 'prywatnosc' && /nie wysyłam/.test(t('czy ktoś widzi tę rozmowę?')));

  /* =============== dni, trasy, daty =============== */
  ok('„Gdzie jadę jutro?” (dziś 2.09) → czwartek 3.09 z trasą, godzinami i miejscowością', (() => { const x = t('Gdzie jadę jutro?'); return id('Gdzie jadę jutro?') === 'dzien' && /jutro, czwartek 3\.09/.test(x) && /150,0 km/.test(x) && /Serock/.test(x) && /wyjazd 07:10/.test(x); })(), t('Gdzie jadę jutro?'));
  ok('„co mam dzisiaj” → środa 2.09', /dziś, środa 2\.09/.test(t('co mam dzisiaj')) && /200,1 km/.test(t('co mam dzisiaj')));
  ok('„pojutrze” = piątek 4.09 bez trasy; zaznaczony dzień wolny jest nazwany', /pojutrze, piątek 4\.09.*dzień wolny/.test(t('a pojutrze?')), t('a pojutrze?'));
  ok('data „16.09” i „16 września” i „2026-09-16” → ten sam dzień z trasą 410,6 km', ['co 16.09', 'co 16 września?', 'trasa 2026-09-16'].every(q => /środa 16\.09/.test(t(q)) && /410,6 km/.test(t(q)) && /Tłuszcz/.test(t(q))), t('co 16 września?'));
  ok('dzień bez trasy w miesiącu → „nie ma trasy ani wizyt”', /nie ma trasy ani wizyt/.test(t('co 10 września')), t('co 10 września'));
  ok('data spoza miesiąca z ekranu wspomina, jaki miesiąc jest na ekranie', /wrzesień 2026/.test(t('co 5 listopada')), t('co 5 listopada'));
  ok('nieistniejąca data (31.02) nie wywala i nie zgaduje', id('co 31.02') === 'nie-wiem');
  ok('„w poniedziałek” → najbliższy poniedziałek (7.09) i lista pozostałych', (() => { const x = t('Gdzie jadę w poniedziałek?'); return /poniedziałek 7\.09/.test(x) && /14\.09/.test(x) && /21\.09/.test(x); })(), t('Gdzie jadę w poniedziałek?'));
  ok('„w piątek” (we wrześniu żadnej trasy w piątek) → uczciwie: nie widzę', /W piątek nie widzę żadnej trasy/.test(t('gdzie jadę w piątek?')), t('gdzie jadę w piątek?'));
  ok('„piąte polecenie” to nie piątek (dzień tygodnia nie przechwytuje pytania o limit)', id('ile mi zostało w piątym poleceniu do limitu?') === 'limit', id('ile mi zostało w piątym poleceniu do limitu?'));
  ok('następna delegacja (dziś 4.09) → poniedziałek 7.09', /Najbliższy wyjazd/.test(t('kiedy następna delegacja?', { ...baza(), dzis: '2026-09-04' })) && /poniedziałek 7\.09/.test(t('kiedy następna delegacja?', { ...baza(), dzis: '2026-09-04' })));
  ok('następna delegacja, gdy wszystkie są za nami → informacja i wskazówka o zmianie miesiąca', /nie ma już nic do przodu/.test(t('kiedy następna delegacja?', { ...baza(), dzis: '2026-10-15' })));
  ok('ile dni z trasą → 11 dni w 5 poleceniach', /11 dni z trasą w 5 poleceniach/.test(t('ile mam dni z trasą w tym miesiącu?')), t('ile mam dni z trasą w tym miesiącu?'));

  /* =============== plan wizyt (sklepy) =============== */
  const plan = () => ({ przyklad: false, okolica: '', dni: [{ data: '2026-09-02', km: 200, wizyty: [{ g: '08:10', s: 'Żabka', m: 'Nasielsk', a: 'Rynek 1', ok: true }, { g: '09:30', s: 'Lidl', m: 'Pułtusk', a: 'Kościuszki 4', ok: false }, { g: '11:00', s: 'Biedronka', m: 'Pułtusk', a: 'Mickiewicza 2', ok: false }] },
    { data: '2026-09-03', km: 150, wizyty: [{ g: '08:00', s: 'Dino', m: 'Serock', a: 'Długa 9', ok: false }] }] });
  { const c = { ...baza(), plan: plan() };
    ok('plan na dziś: postęp „1 z 3” i następna wizyta o 09:30 (Lidl · Pułtusk)', (() => { const x = t('gdzie jadę dzisiaj?', c); return /odhaczone 1 z 3/.test(x) && /09:30 Lidl · Pułtusk/.test(x) && /Nasielsk → Pułtusk|Legionowo → Nasielsk → Pułtusk/.test(x); })(), t('gdzie jadę dzisiaj?', c));
    ok('„ile zostało wizyt” → postęp dnia i przycisk pokazujący plan', id('ile jeszcze zostało wizyt?', c) === 'postep' && o('ile jeszcze zostało wizyt?', c).akcje.some(a => a.id === 'dzis') && /Zostało 2/.test(t('ile jeszcze zostało wizyt?', c)), t('ile jeszcze zostało wizyt?', c));
    ok('plan na jutro: lista wizyt z godzinami', /08:00 Dino · Serock/.test(t('a jutro?', c)), t('a jutro?', c));
    ok('bez planu na dziś „ile zostało wizyt” mówi, że planu nie ma', /nie ma planu wizyt/.test(t('ile zostało wizyt?')), t('ile zostało wizyt?')); }

  /* =============== limity, kwoty, podpisy, wysyłka =============== */
  { const x = t('ile mam do limitu?');
    ok('limit: pięć poleceń z kwotą, resztą i procentem; najbliżej limitu P2 (zostaje 6,05 zł)', id('ile mam do limitu?') === 'limit' && /P1.*01–03\.09.*637,26.*zostaje 349,08/.test(x) && /P2.*07–14\.09.*980,29.*6,05/.test(x) && /Najbliżej limitu: P2/.test(x) && /99 %/.test(x), x); }
  ok('limit przekroczony → ostrzeżenie z kwotą przekroczenia', (() => { const c = baza(); c.m.polecenia[2].kw = 1000; return /Uwaga: P3 przekracza limit o 13,66 zł/.test(t('limit', c)); })());
  ok('limit bez miesiąca → ogólny opis z kwotami limitów', /986,34 zł/.test(t('jaki jest limit?', { dzis: '2026-09-02', limit: baza().limit, m: null })));
  ok('„co to jest limit” → wyjaśnienie, nie lista', id('co to jest limit?') === 'limit-co');
  { const x = t('ile mam razem w tym miesiącu?');
    ok('suma: kwota miesiąca, dni, kilometry, stawka i najdroższy dzień', id('ile mam razem w tym miesiącu?') === 'suma' && /3\s?684,30 zł/.test(x) && /11 dni/.test(x) && /2\s?536,5 km/.test(x) && /1,15 zł/.test(x) && /powyżej 900/.test(x) && /środa 16\.09/.test(x), x); }
  ok('„ile km” bez daty → suma; „ile km dziś” → trasa dzisiejsza', id('ile mam km?') === 'suma' && id('ile km dziś?') === 'dzien' && /200,1 km/.test(t('ile km dziś?')));
  ok('podpisy: gotowe 1 z 6, czeka P2–P5 i rozliczenie z uwagą, że rozliczenia się nie podpisuje', (() => { const x = t('co jeszcze do podpisu?'); return /Gotowe: 1 z 6/.test(x) && /Czeka: P2, P3, P4, P5, rozliczenie wydatków/.test(x) && /nie wymaga podpisu/.test(x) && o('co jeszcze do podpisu?').akcje.some(a => a.id === 'podpis'); })(), t('co jeszcze do podpisu?'));
  ok('wszystko podpisane → zostało tylko wysłanie', (() => { const c = baza(); c.m.podpisane = [true, true, true, true, true, true]; c.m.etap = 'wyslij'; return /Zostało tylko wysłanie/.test(t('ile mam podpisanych?', c)) && /wszystko podpisane/i.test(t('co teraz?', c)); })());
  ok('wysyłka: „czy wysłałem” przed i po wysłaniu (z datą)', (() => { const c = baza(); const przed = t('czy wysłałem dokumenty?', c); c.m.wyslane = true; c.m.wyslaneKiedy = '3.10.2026 14:05'; const po = t('czy wysłałem dokumenty?', c); return /Jeszcze nie/.test(przed) && /Tak/.test(po) && /3\.10\.2026 14:05/.test(po); })());
  ok('„co teraz?” zależy od etapu (podpisz → następny krok: podpisanie; ustaw → generowanie; przykład → to jest przykład)', (() => {
    const c = baza(); const a = t('co mam teraz zrobić?', c);
    const u = baza(); u.m.etap = 'ustaw'; u.m.stan = 'plan'; const b2 = t('co mam teraz zrobić?', u);
    const p = baza(); p.m.etap = 'przyklad'; p.m.demo = true; const c2 = t('co teraz', p);
    return /Następny krok: podpisanie/.test(a) && /wygenerowanie/.test(b2) && /przykładowy miesiąc/.test(c2); })());

  /* =============== poradniki i zgłoszenia =============== */
  ok('poradnik: jak wygenerować (3 kroki), jak podpisać (5 kroków — najpierw wybór sposobu — z przyciskiem), jak wysłać', (() => {
    const g = o('jak wygenerować dokumenty?'), p = o('jak podpisać dokumenty?'), w = o('jak wysłać dokumenty?');
    return g.id === 'jak-generowanie' && (g.html.match(/<li>/g) || []).length === 3 && p.id === 'jak-podpis' && (p.html.match(/<li>/g) || []).length === 5 && /Wybierz sposób/.test(p.html) && p.akcje.some(a => a.id === 'podpis') && w.id === 'jak-wysylka'; })());
  ok('poradnik: urlop, kwota, pliki, instalacja, uwaga, trasy, tryb', ['jak zaznaczyć urlop?', 'jak zmienić kwotę?', 'gdzie są moje pliki?', 'jak zainstalować aplikację na telefonie?', 'coś nie działa', 'dlaczego te miejscowości?', 'czym jest tryb wieczory?']
    .map(q => id(q)).join(',') === 'jak-wolne,jak-kwota,gdzie-pliki,instalacja,uwaga,trasy,tryb', ['jak zaznaczyć urlop?', 'jak zmienić kwotę?', 'gdzie są moje pliki?', 'jak zainstalować aplikację na telefonie?', 'coś nie działa', 'dlaczego te miejscowości?', 'czym jest tryb wieczory?'].map(q => id(q)).join(','));
  ok('akcje poradników: instalacja → „instalacja”, uwaga → „uwaga”, dane → „dane”', o('jak zainstalować na telefonie').akcje[0].id === 'instalacja' && o('zgłoś błąd').akcje[0].id === 'uwaga' && o('jak wygenerować dokumenty?').akcje.some(a => a.id === 'dane'));

  /* =============== dalsze tematy: miejscowości, dni wolne, koniec miesiąca, usuwanie, hasło, dane, motyw =============== */
  ok('miejscowości: lista bez powtórzeń i bez domu, z liczbą', (() => { const x = t('jakie miejscowości odwiedzam?'); return id('jakie miejscowości odwiedzam?') === 'miejscowosci' && /Płońsk/.test(x) && /Pruszków/.test(x) && !/Legionowo/.test(x) && /\d+ miejscowości/.test(x); })(), t('jakie miejscowości odwiedzam?'));
  ok('dni wolne: lista zaznaczonych (piątek 4.09), a „jak zaznaczyć urlop” to poradnik', /Dni wolne w wrzesień 2026: 1 — 4\.09 \(piątek\)/.test(t('które dni mam wolne?')) && id('jak zaznaczyć urlop?') === 'jak-wolne', t('które dni mam wolne?'));
  ok('koniec miesiąca: dziś 2.09 → 28 dni, w tym 10 z trasą przed Tobą', /Do końca miesiąca 28 dni, w tym 10 dni z trasą/.test(t('ile dni do końca miesiąca?')), t('ile dni do końca miesiąca?'));
  ok('„kiedy jadę” → najbliższy wyjazd', id('kiedy jadę?') === 'nastepna' && /Najbliższy wyjazd/.test(t('kiedy jadę?')));
  ok('usuwanie dokumentów → „Wygenerować od nowa?”; hasło → menu konta; dane → Moje dane; motyw → przycisk', id('jak usunąć dokumenty?') === 'usun' && /Wygenerować od nowa/.test(t('jak usunąć dokumenty?')) && id('jak zmienić hasło?') === 'haslo' && id('jak zmienić adres?') === 'dane' && o('zmień motyw').akcje[0].id === 'motyw');
  ok('„ile mi zostało” bez planu → limit; z planem na dziś → postęp wizyt', id('ile mi zostało?') === 'limit' && id('ile mi zostało?', { ...baza(), plan: plan() }) === 'postep');
  ok('przykładowy plan jest nazwany przykładem i jest „dzisiaj”', (() => { const c = { ...baza(), plan: { przyklad: true, okolica: 'Legionowo', dni: [{ data: '2026-09-02', km: 10, wizyty: [{ g: '08:00', s: 'Żabka', m: 'Legionowo', a: 'Rynek 1', ok: false }] }] } }; return /przykładowy plan z okolicy: Legionowo/.test(t('gdzie jadę dziś?', c)); })());
  ok('twarda spacja przed „zł”, „km” i „%” (liczba nie odrywa się od jednostki)', (() => { const h = o('ile mam do limitu?').html; return !/\d zł/.test(h) && /\d\u00A0zł/.test(h) && !/\d %/.test(h); })());
  ok('wiersz limitu ma pasek zużycia: P2 (99 %) złoty, P1 (65 %) zielony', (() => { const h = o('ile mam do limitu?').html; const w = h.match(/<li class="ai-lim">.*?<\/li>/g) || []; return w.length === 5 && /blisko/.test(w[1]) && !/blisko/.test(w[0]) && /--p:0\.646/.test(w[0]); })());

  /* =============== nie wiem, brak danych, odporność =============== */
  { const r = o('jaka jest stolica Francji?');
    ok('pytanie spoza wiedzy → uczciwe „nie wiem” z podpowiedziami i przyciskiem „Napisz uwagę”', r.id === 'nie-wiem' && /Tego nie wiem/.test(tekst(r.html)) && r.chipy.length >= 3 && r.akcje.some(a => a.id === 'uwaga'), r.id); }
  ok('puste pytanie i same znaki nie wywalają', o('').id === 'nie-wiem' && o('   ').id === 'nie-wiem' && o('?!?!').id === 'nie-wiem');
  ok('bez miesiąca: pytania o dane odpowiadają łagodnie, a nie błędem', (() => { const c = { dzis: '2026-09-02', limit: baza().limit, m: null, plan: null };
    return ['co teraz?', 'gdzie jadę jutro?', 'ile mam razem?', 'co do podpisu?', 'czy wysłałem?', 'kiedy następna delegacja?', 'ile mam dni?'].every(q => { const r = o(q, c); return r && typeof r.html === 'string' && r.html.length > 10; }); })());
  ok('nazwy z danych są zabezpieczone przed wstrzyknięciem HTML (miejscowość „<img onerror>”)', (() => { const c = baza(); c.m.dni = [dzien(2, 10, 20, ['<img src=x onerror=alert(1)>'])]; const h = o('co mam dzisiaj', c).html; return !/<img/.test(h) && /&lt;img/.test(h); })());
  ok('podpowiedzi zależą od stanu: bez miesiąca, po generowaniu, z planem na dziś', (() => { const a = A.podpowiedzi({ dzis: '2026-09-02', m: null }), b2 = A.podpowiedzi(baza()), c = A.podpowiedzi({ ...baza(), plan: plan() });
    return a.includes('Jak wygenerować dokumenty?') && b2.includes('Ile mam do limitu?') && c.includes('Gdzie jadę dziś?') && [a, b2, c].every(l => l.length >= 3 && l.length <= 4); })());
  ok('każda podpowiedź z listy kończy się sensowną odpowiedzią (nie „nie wiem”)', (() => { const c = { ...baza(), plan: plan() }; return [...new Set([...A.podpowiedzi(c), ...A.podpowiedzi(baza()), ...A.podpowiedzi({ dzis: c.dzis, m: null }), ...Object.values(['Jak zaznaczyć urlop?', 'Do czego służysz?', 'Jak zainstalować aplikację?', 'Jak wysłać dokumenty?', 'Jak podpisać dokumenty?', 'Gdzie są moje pliki?', 'Kiedy następna delegacja?', 'Ile mam razem w tym miesiącu?', 'Co to jest limit?', 'Jak zmienić kwotę?'])])]
      .every(q => { const r = o(q, c); return r.id !== 'nie-wiem'; }); })(), [...A.podpowiedzi(baza())].map(q => q + '→' + o(q).id).join(' | '));
  ok('odpowiedzi nie zawierają form rodzaju męskiego/żeńskiego (wysłałeś, zrobiłaś, pewien…)', (() => { const z = fs.readFileSync(path.join(__dirname, '..', 'js', 'delegacyjai.js'), 'utf8').split('\n').filter(l => !/^\s*(\/\/|\/\*)/.test(l)).join('\n'); return !/\b(wysła|zrobi|podpisa|by|mia|chcia|zapomnia|pomyli|zauwa[żz]y|wpisa|kliknę|doda)(ł|le)(em|am|eś|aś)\b/.test(z) && !/\b(pewien|pewna)\b/.test(z); })());

  /* =============== wiedza ogólna: pogoda (dwa kroki), słońce, kalendarz — dziś 6.12.2026 (niedziela), trasy 7.12 (poniedziałek) i 9.12 =============== */
  const trasaZ = (d, miejsca) => { const x = dzien(d, 200, 230, miejsca); x.data = `2026-12-${String(d).padStart(2, '0')}`; x.punkty = [{ m: 'Legionowo', lat: 52.4, lng: 20.93 }, ...miejsca.map((m, i) => ({ m, lat: 52.6 + i * 0.1, lng: 20.4 + i * 0.2 })), { m: 'Legionowo', lat: 52.4, lng: 20.93 }]; x.etapy = x.etapy.map((e, i, T) => ({ ...e, wyjazd: i === 0 ? '07:10' : e.wyjazd, przyjazd: i === T.length - 1 ? '16:40' : e.przyjazd })); return x; };
  const grudzien = () => { const T = [trasaZ(7, ['Płońsk', 'Raciąż', 'Ciechanów']), trasaZ(9, ['Pułtusk'])];      // współrzędne dostaje silnik NA ŻĄDANIE (funkcje), nie w danych migawki: dni nie mają pola „punkty”
    return { ...baza(), dzis: '2026-12-06', punktyDnia: iso => { const d = T.find(x => x.data === iso); return d ? d.punkty.slice(1, -1) : []; }, okolicaDomu: () => ({ lat: 52.4, lng: 20.9 }),
      m: { ...baza().m, mies: 12, dni: T.map(({ punkty, ...reszta }) => reszta), polecenia: [], rozliczenie: false, podpisane: [] } }; };
  const prognoza = (t0, o = {}) => Array.from({ length: 10 }, (_, i) => ({ data: `2026-12-${String(6 + i).padStart(2, '0')}`, tmin: t0 - 3, tmax: t0 + 1, opad: i === 1 ? 2.4 : 0, wiatr: i === 1 ? 15 : 4, symbol: i === 1 ? 'lightsnow' : 'cloudy', ...o }));
  const pytanie = o('Jaka będzie pogoda jutro na trasie?', grudzien());
  ok('pytanie o pogodę z Twojej wiadomości („jaka jest prognozowana pogoda”) jest rozumiane: silnik prosi o prognozę dla miejscowości z TRASY najbliższego dnia (bez domu — pierwszy i ostatni punkt)', o('jaka jest prognozowana pogoda', grudzien()).id === 'pogoda-czekaj' && JSON.stringify(o('jaka jest prognozowana pogoda', grudzien()).potrzebuje.punkty.map(p => p.m)) === '["Płońsk","Raciąż","Ciechanów"]', JSON.stringify(o('jaka jest prognozowana pogoda', grudzien()).potrzebuje));
  ok('migawka z danymi nie niesie współrzędnych (dni nie mają „punkty”), a funkcja punktyDnia oddaje same miejscowości BEZ domu (pierwszy i ostatni punkt trasy)', grudzien().m.dni.every(d => !('punkty' in d)) && !/lat"|lng"/.test(JSON.stringify(grudzien().m)) && !grudzien().punktyDnia('2026-12-07').some(p => p.m === 'Legionowo') && grudzien().punktyDnia('2026-12-07').length === 3);
  ok('„pogoda jutro na trasie” → dzień 7.12 i trzy miejscowości ze współrzędnymi; do serwera nie idzie nic poza nazwą i współrzędnymi', pytanie.potrzebuje.iso === '2026-12-07' && pytanie.potrzebuje.punkty.length === 3 && pytanie.potrzebuje.punkty.every(p => Object.keys(p).sort().join() === 'lat,lng,m'), JSON.stringify(pytanie.potrzebuje.punkty[0]));
  ok('pogoda: różne sformułowania trafiają w ten sam temat (ślisko, śnieg, wiatr, mróz, deszcz, temperatura, prognoza)', ['czy będzie ślisko w poniedziałek', 'czy będzie padał śnieg', 'jaki będzie wiatr jutro', 'czy będzie mróz', 'czy wziąć parasol jutro', 'jaka temperatura jutro', 'prognoza na jutro'].every(q => o(q, grudzien()).id === 'pogoda-czekaj'), ['czy będzie ślisko w poniedziałek', 'czy będzie padał śnieg', 'jaki będzie wiatr jutro'].map(q => o(q, grudzien()).id).join());
  ok('„pogoda w piątek” → najbliższy piątek (11.12) z trasą? piątku z trasą nie ma → uczciwie: brak trasy na ten dzień, bez zgadywania', (() => { const r = o('jaka pogoda w piątek', grudzien()); return r.id === 'pogoda-brak' && /nie mam trasy na ten dzień/.test(tekst(r.html)) && /nie wysyłam/.test(tekst(r.html)) && !r.potrzebuje; })());
  ok('pogoda dalej niż 10 dni → „za daleko” z datą końca prognozy; pogoda sprzed dziś → „już minął”', /za daleko.*wtorek 15\.12/.test(t('pogoda 20 grudnia', grudzien())) && /już minął/.test(t('jaka była pogoda wczoraj', grudzien())), t('pogoda 20 grudnia', grudzien()));
  ok('bez miesiąca (brak trasy w migawce) — „nie mam trasy na ten dzień”, a nie błąd', o('jaka będzie pogoda jutro').id === 'pogoda-brak');
  const zad = pytanie.potrzebuje;
  const opis = A.opiszPogode(grudzien(), zad, { ok: true, limit: false, punkty: [{ dni: prognoza(0) }, { dni: prognoza(-1) }, { dni: prognoza(1) }] });
  ok('prognoza → odpowiedź: dzień, zakres temperatur z trzech miejscowości (−4…2 °C), opad do 2,4 mm, wiatr do 54 km/h, wiersz na miejscowość z opisem po polsku', opis.id === 'pogoda' && /jutro, poniedziałek 7\.12/.test(tekst(opis.html)) && /od −4 °C do 2 °C/.test(tekst(opis.html)) && /opad do 2,4 mm/.test(tekst(opis.html)) && /wiatr do 54 km\/h/.test(tekst(opis.html)) && /Płońsk −3…1 °C, lekki śnieg/.test(tekst(opis.html)) && /Ciechanów −2…2 °C/.test(tekst(opis.html)), tekst(opis.html));
  ok('ostrzeżenia: śnieg przy mrozie → gołoledź; wiatr 54 km/h → podmuchy; każde raz', /gołoledź/.test(tekst(opis.html)) && /podmuchy/.test(tekst(opis.html)) && (tekst(opis.html).match(/gołoledź/g) || []).length === 1);
  ok('trasa zaczyna się przed wschodem słońca (07:10 < 07:32) — odpowiedź o pogodzie dodaje, że pierwsze kilometry będą po ciemku', /po ciemku/.test(tekst(opis.html)));
  ok('źródło i zastrzeżenie: MET Norway (CC BY 4.0), „to prognoza, nie pewność”; przycisk „Pokaż ten dzień” (7)', /MET Norway \(CC BY 4\.0\)/.test(tekst(opis.html)) && /nie pewność/.test(tekst(opis.html)) && opis.akcje.some(a => a.id === 'dzien' && a.arg === 7));
  ok('spokojny dzień (9.12: 5…9 °C, sucho) → bez ostrzeżeń, „bez opadów”', (() => { const z = o('pogoda w środę', grudzien()).potrzebuje, r = A.opiszPogode(grudzien(), z, { ok: true, punkty: [{ dni: prognoza(6) }] }); return z.iso === '2026-12-09' && /bez opadów/.test(tekst(r.html)) && !/Uwaga/.test(tekst(r.html)); })());
  ok('błędy pobrania mówią, co się stało: brak logowania, stary skrypt na serwerze, wygasły dostęp, brak sieci, limit — i nie udają prognozy', (() => { const w = x => tekst(A.opiszPogode(grudzien(), zad, x).html);
    return /zalogowanym hasłem/.test(w({ ok: false, powod: 'logowanie' })) && /nie jest jeszcze włączona po stronie serwera/.test(w({ ok: false, powod: 'nieznana' })) && /dostęp do aplikacji wygasł/.test(w({ ok: false, powod: 'dostep' })) && /brak połączenia/.test(w({ ok: false, powod: 'siec' })) && /wyczerpany dzienny limit/.test(w({ ok: true, limit: true, punkty: [null, null, null] })) && /nie opublikował/.test(w({ ok: true, punkty: [{ dni: [] }, null, null] })); })());
  ok('podpowiedź „Jaka będzie pogoda na trasie?” pojawia się, gdy jest trasa w ciągu 10 dni, i kończy się odpowiedzią (nie „nie wiem”); bez trasy jej nie ma', A.podpowiedzi(grudzien()).includes('Jaka będzie pogoda na trasie?') && o('Jaka będzie pogoda na trasie?', grudzien()).id !== 'nie-wiem' && !A.podpowiedzi(baza()).includes('Jaka będzie pogoda na trasie?'), A.podpowiedzi(grudzien()).join(' | '));
  ok('prywatność: nadal „zostaje na tym urządzeniu” i „treści pytań nie wysyłam”, ale uczciwie o wyjątku: przy pogodzie idą współrzędne miejscowości z trasy (bez adresu domowego)', /zostaje na tym urządzeniu/.test(t('czy ktoś widzi tę rozmowę?')) && /treści pytań nie wysyłam/.test(t('czy ktoś widzi tę rozmowę?')) && /współrzędne miejscowości z Twojej trasy/.test(t('czy ktoś widzi tę rozmowę?')) && /bez adresu domowego/.test(t('czy ktoś widzi tę rozmowę?')));
  /* słońce */
  const zmrok = o('Czy wrócę przed zmrokiem?', grudzien());
  ok('„czy wrócę przed zmrokiem” → najbliższy dzień z trasą (7.12): wschód ≈ 7:32, zachód ≈ 15:24; wracasz 16:40, czyli po zachodzie → końcówka po ciemku; wyjazd 07:10 przed wschodem', zmrok.id === 'slonce' && /jutro, poniedziałek 7\.12/.test(tekst(zmrok.html)) && /zachód 15:2\d/.test(tekst(zmrok.html)) && /po zachodzie słońca.*końcówka trasy po ciemku/.test(tekst(zmrok.html)) && /przed wschodem słońca.*po ciemku/.test(tekst(zmrok.html)), tekst(zmrok.html));
  ok('„o której zachodzi słońce” bez daty → dziś, bez trasy: okolica domu, policzone na urządzeniu; „21.12” → najkrótszy dzień (7 h 4x min)', /dziś, niedziela 6\.12.*zachód 15:2\d/.test(t('o której zachodzi słońce', grudzien())) && /okolicy Twojego domu/.test(t('o której zachodzi słońce', grudzien())) && /21\.12.*dzień trwa 7 h 4\d min/.test(t('o której zachodzi słońce 21.12', grudzien())), t('o której zachodzi słońce 21.12', grudzien()));
  ok('bez trasy i bez domu → środek Polski z uczciwym zastrzeżeniem', /środka Polski/.test(t('o której zachodzi słońce', { ...baza(), dzis: '2026-12-06', okolicaDomu: () => null })));
  ok('lato: dzień długi (ponad 16 h), wyjazd 07:10 i powrót 16:40 → „całą trasę masz za dnia”', (() => { const c = grudzien(); c.dzis = '2026-06-20'; c.m = { ...c.m, mies: 6, dni: [{ ...trasaZ(22, ['Płońsk']), data: '2026-06-22' }] }; const x = tekst(o('czy wrócę przed zmrokiem', c).html); return /dzień trwa 16 h/.test(x) && /całą trasę masz za dnia/.test(x) && !/po ciemku/.test(x); })());
  /* kalendarz */
  ok('najbliższe święto od 6.12.2026: Wigilia (czwartek 24.12), za 18 dni; potem trzy kolejne', (() => { const x = t('kiedy najbliższe święto', grudzien()); return /Wigilia Bożego Narodzenia — czwartek 24\.12, za 18 dni/.test(x) && /Potem: Boże Narodzenie \(25\.12\).*Nowy Rok \(1\.01\)/.test(x); })());
  ok('dni robocze: grudzień 2026 = 21 (z listą świąt w tygodniu: 24.12 i 25.12), a „w listopadzie” = 20 (11.11)', /21 dni roboczych/.test(t('ile dni roboczych w grudniu', grudzien())) && /24\.12.*25\.12/.test(t('ile dni roboczych w grudniu', grudzien())) && /Listopad 2026: 20 dni roboczych/.test(t('ile dni roboczych jest w listopadzie', grudzien())), t('ile dni roboczych w grudniu', grudzien()));
  ok('„czy 24 grudnia jest wolny od pracy” → tak, Wigilia (od 2025); „czy 26 grudnia…” → święto; zwykły dzień roboczy 8.12 → roboczy', /Wigilia Bożego Narodzenia — dzień ustawowo wolny/.test(t('czy 24 grudnia jest wolny od pracy', grudzien())) && /Drugi dzień Bożego Narodzenia/.test(t('czy 26 grudnia jest świętem', grudzien())) && /zwykły dzień roboczy/.test(t('czy 8 grudnia jest dniem roboczym', grudzien())), t('czy 8 grudnia jest dniem roboczym', grudzien()));
  ok('„ile dni do świąt” → Wigilia za 18 dni, Boże Narodzenie za 19; „jaki dzień tygodnia będzie 1 stycznia” → piątek 1.01.2027 (data bez roku, która minęła, liczy się na przyszły rok)', /Wigilia.*za 18 dni.*za 19 dni/.test(t('ile dni do świąt', grudzien())) && /piątek 1\.01 \(2027\).*Nowy Rok/.test(t('jaki dzień tygodnia będzie 1 stycznia', grudzien())), t('ile dni do świąt', grudzien()));
  ok('stare pytania nie zmieniają tematu: „ile dni do końca miesiąca”, „jak zaznaczyć urlop”, „ciemny motyw”, „gdzie jadę jutro”, „ile mam do limitu”, „wiatr” w innym sensie nie psuje limitu', o('ile dni do końca miesiąca', grudzien()).id === 'koniec-miesiaca' && o('jak zaznaczyć urlop', grudzien()).id === 'jak-wolne' && o('ciemny motyw', grudzien()).id === 'motyw' && o('gdzie jadę jutro', grudzien()).id === 'dzien' && o('ile mam do limitu', grudzien()).id === 'limit', ['ile dni do końca miesiąca', 'jak zaznaczyć urlop', 'ciemny motyw', 'gdzie jadę jutro', 'ile mam do limitu'].map(q => o(q, grudzien()).id).join());
  ok('„kim jesteś” wymienia nowe możliwości (pogoda na trasie, zmrok, święta, dni robocze)', /pogoda na Twojej trasie/.test(t('kim jesteś?')) && /czy wrócisz przed zmrokiem/.test(t('kim jesteś?')) && /najbliższe święto/.test(t('kim jesteś?')));

  console.log(`\n${n} kontroli, ${kod ? 'są błędy' : 'wszystko OK'}`); process.exit(kod);
})().catch(e => { console.error(e); process.exit(2); });
