// js/przegladarka.js — treść powiadomienia przy uruchomieniu. NODE_PATH=/opt/node22/lib/node_modules node przegladarka_test.js
const path = require('path'), url = require('url');
(async () => {
  const P = await import(url.pathToFileURL(path.join(__dirname, '..', 'js', 'przegladarka.js')).href); let kod = 0;
  const ok = (o, w, s = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + o + (s ? ' — ' + s : '')); if (!w) kod = 1; };
  const FF = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0', SA = 'Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15', ED = 'Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/130.0 Safari/537.36 Edg/130.0', CH = 'Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/130.0 Safari/537.36';
  ok('rozpoznanie przeglądarki: Firefox, Safari, Edge, Chrome', P.przegladarka(FF) === 'firefox' && P.przegladarka(SA) === 'safari' && P.przegladarka(ED) === 'edge' && P.przegladarka(CH) === 'chrome');
  ok('Edge, Chrome (obsługują foldery) i telefon: brak powiadomienia', P.tresc({ obslugujeFoldery: true, ua: ED }) === '' && P.tresc({ obslugujeFoldery: true, ua: CH }) === '' && P.tresc({ obslugujeFoldery: false, dotyk: true, ua: FF }) === '');
  const f = P.tresc({ obslugujeFoldery: false, ua: FF }), s = P.tresc({ obslugujeFoldery: false, ua: SA }), b = P.tresc({ obslugujeFoldery: false, brave: true, ua: CH });
  ok('Firefox: komunikat nazywa Firefoksa, mówi, że w pełni działa w Edge i Chrome, i że zapisuje w folderze „delegacje”', /W Firefoksie/.test(f) && /Edge/.test(f) && /Chrome/.test(f) && /w pełni/.test(f) && /„delegacje”/.test(f));
  ok('Safari i Brave dostają własne nazwy w komunikacie', /W Safari/.test(s) && /W Brave/.test(b));
  console.log('KONIEC kod=' + kod); process.exit(kod);
})();
