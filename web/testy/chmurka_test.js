// js/chmurka.js — czysta część: który krok „Szybkiej instrukcji” jest teraz. NODE_PATH=/opt/node22/lib/node_modules node chmurka_test.js
const path = require('path'), url = require('url');
(async () => {
  const C = await import(url.pathToFileURL(path.join(__dirname, '..', 'js', 'chmurka.js')).href); let kod = 0;
  const ok = (o, w, s = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + o + (s ? ' — ' + s : '')); if (!w) kod = 1; };
  const b = C.biezacyKrok;
  ok('„Otwórz gov.pl” aktywny, nic nie wczytano, jeszcze nie kliknięty = krok 1 (podpisz na gov.pl)', b({ gdzieGov: true, podpisanych: 0, poKliknieciu: false }) === 1);
  ok('po kliknięciu „Otwórz gov.pl” = krok 2 (wróć i wgraj)', b({ gdzieGov: true, podpisanych: 0, poKliknieciu: true }) === 2);
  ok('gdy część podpisów już wczytano (kolejna tura na gov.pl) chmurki nie ma — użytkownik wie, jak to działa', b({ gdzieGov: true, podpisanych: 2, poKliknieciu: false }) === 0);
  ok('bez aktywnego przycisku „Otwórz gov.pl” (wybór sposobu, pobieranie, wysyłka) chmurki nie ma', b({ gdzieGov: false, podpisanych: 0, poKliknieciu: false }) === 0);
  ok('tryb z folderem: krok 2 mówi „wczytaj … jedno kliknięcie” (bez „wgraj”); bez folderu: „wgraj … przeciągnij”', !/wgraj/i.test(C.kroki(true)[1].join(' ')) && /jedno kliknięcie/.test(C.kroki(true)[1][1]) && /wgraj/.test(C.kroki(false)[1][0]) && /przeciągnij/.test(C.kroki(false)[1][1]) && C.kroki(true)[0] === C.KROKI[0] && C.kroki(true)[2] === C.KROKI[2]);
  ok('trzy kroki: podpisz na gov.pl, wróć i wgraj, „Wyślij”', C.KROKI.length === 3 && /gov\.pl/.test(C.KROKI[0][0]) && /wgraj/.test(C.KROKI[1][0]) && /Wyślij/.test(C.KROKI[2][0]));
  console.log('KONIEC kod=' + kod); process.exit(kod);
})();
