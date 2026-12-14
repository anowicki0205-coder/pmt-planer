// Panel administratora — część czysta (js/admin_kontrola.js): rozpoznanie plików z paczek, grupowanie po osobie i miesiącu, kompletność, pliki dla księgowości.
// Uruchom: node testy/admin_kontrola_test.js
(async () => {
  const A = await import('../js/admin_kontrola.js'); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const b = s => new TextEncoder().encode(s);

  const r1 = A.rozpoznajPlik('delegacja_03_Jan_Maria_Kowalski_listopad_2026r.pdf');
  ok('delegacja: osoba (z kilkoma członami), miesiąc, rok, numer, rodzaj', r1 && r1.osoba === 'Jan Maria Kowalski' && r1.mies === 11 && r1.rok === 2026 && r1.nr === 3 && r1.dok === 'd03' && r1.rodzaj === 'pdf', JSON.stringify(r1));
  const r2 = A.rozpoznajPlik('rozliczenie_wydatków_Anna_Żak_październik_2026r.pdf');
  ok('rozliczenie z polskimi znakami w nazwie (miesiąc i osoba) też rozpoznane', r2 && r2.dok === 'rozl' && r2.mies === 10 && r2.osoba === 'Anna Zak', JSON.stringify(r2));
  const r3 = A.rozpoznajPlik('delegacja_02_Anna_Zak_pazdziernik_2026r_str02.jpg');
  ok('skan wielostronicowy: numer strony i rodzaj „obraz”', r3 && r3.strona === 2 && r3.rodzaj === 'obraz' && r3.baza === 'delegacja_02_Anna_Zak_pazdziernik_2026r', JSON.stringify(r3));
  ok('podpis XAdES w osobnym pliku: rodzaj „xades”', (A.rozpoznajPlik('delegacja_01_Anna_Zak_pazdziernik_2026r.pdf.xades') || {}).rodzaj === 'xades');
  ok('nazwa z „_2” (druga wersja pliku) rozpoznana', (A.rozpoznajPlik('delegacja_01_Anna_Zak_pazdziernik_2026r_2.pdf') || {}).kopia === 2);
  ok('obce pliki nie są rozpoznane (Skan.jpg, notatka.txt, delegacja bez miesiąca)', !A.rozpoznajPlik('Skan 2026-11-03.jpg') && !A.rozpoznajPlik('notatka.txt') && !A.rozpoznajPlik('delegacja_01_Jan.pdf'));

  const pliki = [
    { nazwa: 'delegacja_01_Jan_Kowalski_listopad_2026r.pdf', bajty: b('A1'), zrodlo: 'paczka1.zip' },
    { nazwa: 'delegacja_03_Jan_Kowalski_listopad_2026r_str02.jpg', bajty: b('C2'), zrodlo: 'paczka1.zip' },
    { nazwa: 'delegacja_03_Jan_Kowalski_listopad_2026r_str01.jpg', bajty: b('C1'), zrodlo: 'paczka1.zip' },
    { nazwa: 'delegacja_01_Jan_Kowalski_listopad_2026r.pdf', bajty: b('A1'), zrodlo: 'paczka1-kopia.zip' },      // ten sam plik drugi raz
    { nazwa: 'delegacja_01_Anna_Zak_listopad_2026r.pdf', bajty: b('Z1'), zrodlo: 'anna.zip' },
    { nazwa: 'delegacja_01_Anna_Zak_listopad_2026r.pdf.xades', bajty: b('<x/>'), zrodlo: 'anna.zip' },
    { nazwa: 'rozliczenie_wydatkow_Anna_Zak_listopad_2026r.pdf', bajty: b('R'), zrodlo: 'anna.zip' },
    { nazwa: 'rozliczenie_wydatkow_Anna_Zak_listopad_2026r.pdf', bajty: b('R-nowsze'), zrodlo: 'anna-poprawka.zip' },
    { nazwa: 'Skan.jpg', bajty: b('?'), zrodlo: 'wgrany plik' },
  ];
  const { grupy, nierozpoznane } = A.grupuj(pliki);
  ok('dwie osoby za listopad, posortowane po nazwisku/imieniu', grupy.length === 2 && grupy[0].osoba === 'Anna Zak' && grupy[1].osoba === 'Jan Kowalski', grupy.map(g => g.osoba).join(', '));
  const jan = grupy[1], anna = grupy[0];
  ok('identyczny plik wrzucony dwa razy liczy się raz', jan.dokumenty.get('d01').pliki.length === 1 && !jan.uwagi.length);
  ok('strony skanu w kolejności stron (str01, str02)', jan.dokumenty.get('d03').pliki.map(p => p.strona).join() === '1,2');
  ok('inna treść pod tą samą nazwą → zostaje nowsza wersja i uwaga', new TextDecoder().decode(anna.dokumenty.get('rozl').pliki[0].bajty) === 'R-nowsze' && anna.uwagi.length === 1, anna.uwagi.join(' | '));
  ok('obcy plik trafia do „nierozpoznanych”', nierozpoznane.length === 1 && nierozpoznane[0].nazwa === 'Skan.jpg');
  const kj = A.kompletnosc(jan), ka = A.kompletnosc(anna);
  ok('kompletność: brak delegacji 02 i rozliczenia u Jana', !kj.ok && kj.brakujace.join() === 'delegacja 02,rozliczenie wydatków', kj.opis);
  ok('kompletność: Anna ma komplet (1 delegacja + rozliczenie)', ka.ok && /Komplet: 1 delegacja i rozliczenie/.test(ka.opis), ka.opis);
  ok('rodzaj podpisu z plików: XAdES / PDF / zdjęcia', A.rodzajDokumentu(anna.dokumenty.get('d01')) === 'xades' && A.rodzajDokumentu(jan.dokumenty.get('d01')) === 'pdf' && A.rodzajDokumentu(jan.dokumenty.get('d03')) === 'obrazy');
  ok('nazwa paczki dla księgowości jak u pracownika', A.nazwaPaczki(jan) === 'Dokumenty_Jan_Kowalski_listopad_2026.zip', A.nazwaPaczki(jan));
  const wywolania = [];
  const { pliki: pk, zmiany } = await A.plikiDlaKsiegowosci(jan, async obr => { wywolania.push(obr.map(x => new TextDecoder().decode(x)).join('+')); return b('PDF'); });
  ok('dla księgowości: PDF zostaje, zdjęcia (w kolejności stron) → jeden PDF pod nazwą dokumentu', pk.map(p => p.nazwa).join() === 'delegacja_01_Jan_Kowalski_listopad_2026r.pdf,delegacja_03_Jan_Kowalski_listopad_2026r.pdf' && wywolania.join() === 'C1+C2' && zmiany.length === 1, pk.map(p => p.nazwa).join() + ' | ' + zmiany.join());
  const { pliki: pa } = await A.plikiDlaKsiegowosci(anna, async () => b('x'));
  ok('podpis XAdES: do paczki idzie PDF i plik podpisu (bez niego podpis nie istnieje)', pa.map(p => p.nazwa).join() === 'delegacja_01_Anna_Zak_listopad_2026r.pdf,delegacja_01_Anna_Zak_listopad_2026r.pdf.xades,rozliczenie_wydatkow_Anna_Zak_listopad_2026r.pdf', pa.map(p => p.nazwa).join());
  console.log(kod ? 'SĄ BŁĘDY' : 'WSZYSTKO OK'); process.exit(kod);
})();
