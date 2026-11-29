// DelegacyjAI — silnik odpowiedzi (js/delegacyjai.js): czysta funkcja nad migawką danych, bez przeglądarki.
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
  ok('poradnik: jak wygenerować (3 kroki), jak podpisać (4 kroki z przyciskiem), jak wysłać', (() => {
    const g = o('jak wygenerować dokumenty?'), p = o('jak podpisać dokumenty?'), w = o('jak wysłać dokumenty?');
    return g.id === 'jak-generowanie' && (g.html.match(/<li>/g) || []).length === 3 && p.id === 'jak-podpis' && (p.html.match(/<li>/g) || []).length === 4 && p.akcje.some(a => a.id === 'podpis') && w.id === 'jak-wysylka'; })());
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

  console.log(`\n${n} kontroli, ${kod ? 'są błędy' : 'wszystko OK'}`); process.exit(kod);
})().catch(e => { console.error(e); process.exit(2); });
