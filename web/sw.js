// PMT Planer (web) — service worker: aplikacja działa bez internetu po pierwszym uruchomieniu.
// Plik sw.js jest GENEROWANY (narzedzia/zbuduj_sw.py): lista plików i wersja wynikają z zawartości katalogu.
const WERSJA = '288fdb3fd3a0';
const CACHE = 'pmt-web-' + WERSJA;
const PLIKI = [
 "./",
 "./css/admin.css",
 "./css/aplikacja.css",
 "./css/chmurka.css",
 "./css/holo.css",
 "./css/rozmowa.css",
 "./ikony/ikona-180.png",
 "./ikony/ikona-maskable-192.png",
 "./ikony/ikona-maskable-512.png",
 "./ikony/logo-128.webp",
 "./ikony/logo-192.png",
 "./ikony/logo-512.png",
 "./index.html",
 "./js/admin.js",
 "./js/admin_kontrola.js",
 "./js/adres.js",
 "./js/aplikacja.js",
 "./js/chmurka.js",
 "./js/delegacyjai.js",
 "./js/dokument_atrapa.js",
 "./js/dostep.js",
 "./js/dzwiek.js",
 "./js/folder.js",
 "./js/holo.js",
 "./js/karuzela.js",
 "./js/krypto_js.js",
 "./js/magazyn.js",
 "./js/ms_powrot.js",
 "./js/odswiezanie.js",
 "./js/outlook.js",
 "./js/pdf_strony.js",
 "./js/pdf_z_obrazow.js",
 "./js/pliki.js",
 "./js/poczta.js",
 "./js/podpis.js",
 "./js/podpis_reczny.js",
 "./js/pomoc.js",
 "./js/przegladarka.js",
 "./js/przeniesienie.js",
 "./js/przewodnik.js",
 "./js/przewodnik_rysunki.js",
 "./js/rozmowa.js",
 "./js/sejf.js",
 "./js/silnik.js",
 "./js/silnik.worker.js",
 "./js/upuszczanie.js",
 "./js/weryfikacja.js",
 "./js/widowisko.js",
 "./js/wiedza.js",
 "./js/zip_odczyt.js",
 "./js/zipaes.js",
 "./js/zipklasyczny.js",
 "./js/zywe.js",
 "./manifest.webmanifest",
 "./przyklad/miesiac.json",
 "./przyklad/plan.json",
 "./silnik/boot.py",
 "./silnik/drogi.bin",
 "./silnik/fonty/LiberationSans-Bold.ttf",
 "./silnik/fonty/LiberationSans-Regular.ttf",
 "./silnik/most.py",
 "./silnik/pmt_silnik.py",
 "./silnik/sieci_cel.txt",
 "./vendor/czcionki/geist-latin-ext-wght-normal.woff2",
 "./vendor/czcionki/geist-latin-wght-normal.woff2",
 "./vendor/paczki/defusedxml-0.7.1-py2.py3-none-any.whl",
 "./vendor/paczki/et_xmlfile-2.0.0-py3-none-any.whl",
 "./vendor/paczki/fonttools-4.56.0-py3-none-any.whl",
 "./vendor/paczki/fpdf2-2.8.9-py3-none-any.whl",
 "./vendor/paczki/openpyxl-3.1.5-py2.py3-none-any.whl",
 "./vendor/paczki/pillow-11.3.0-cp313-cp313-pyodide_2025_0_wasm32.whl",
 "./vendor/pdfjs/pdf.min.mjs",
 "./vendor/pdfjs/pdf.worker.min.mjs",
 "./vendor/pdfjs/wasm/jbig2.wasm",
 "./vendor/pdfjs/wasm/openjpeg.wasm",
 "./vendor/pdfjs/wasm/qcms_bg.wasm",
 "./vendor/pyodide/pyodide-lock.json",
 "./vendor/pyodide/pyodide.asm.js",
 "./vendor/pyodide/pyodide.asm.wasm",
 "./vendor/pyodide/pyodide.mjs",
 "./vendor/pyodide/python_stdlib.zip",
 "./vendor/qr/qrcode.mjs"
];
const SKROTY = {
 "./css/admin.css": "2bab1cf6d622f1f5",
 "./css/aplikacja.css": "9fe4fbbffe1dd293",
 "./css/chmurka.css": "419d31dff0bf92c5",
 "./css/holo.css": "ac59707a2cd47da3",
 "./css/rozmowa.css": "b4fc8d08abe599af",
 "./ikony/ikona-180.png": "18889881dd7c13bd",
 "./ikony/ikona-maskable-192.png": "cb65f20940d626f2",
 "./ikony/ikona-maskable-512.png": "dbd3a136a5efdb96",
 "./ikony/logo-128.webp": "b6d1105a5f46f0b2",
 "./ikony/logo-192.png": "6f1af7c8a362f1aa",
 "./ikony/logo-512.png": "d14d554fd2207fee",
 "./index.html": "660aa330a34bfce8",
 "./js/admin.js": "406f989b4eeedbb8",
 "./js/admin_kontrola.js": "b25c6fc36463047a",
 "./js/adres.js": "810fcdd2ef8c6172",
 "./js/aplikacja.js": "fcbb8258d57b6b93",
 "./js/chmurka.js": "c770edca736897f4",
 "./js/delegacyjai.js": "ad2f5b3afed3aaaf",
 "./js/dokument_atrapa.js": "dd6c781d71e04fc8",
 "./js/dostep.js": "1c782ad879db2e3d",
 "./js/dzwiek.js": "0438d8855ca0e7db",
 "./js/folder.js": "189ef687974457e4",
 "./js/holo.js": "4b00c731f8edbf89",
 "./js/karuzela.js": "d64507d7e8c41a91",
 "./js/krypto_js.js": "d5adbfd578434c89",
 "./js/magazyn.js": "4b50220968cf07cf",
 "./js/ms_powrot.js": "e82d612397a0cdf0",
 "./js/odswiezanie.js": "a03bfa908b7706e4",
 "./js/outlook.js": "10a7490e2141fdaf",
 "./js/pdf_strony.js": "93ffa9a56fa2663e",
 "./js/pdf_z_obrazow.js": "39773fe1ec99ee2d",
 "./js/pliki.js": "631ce377322eca94",
 "./js/poczta.js": "08cd8a11e66f3dd7",
 "./js/podpis.js": "65b2712f68485ab5",
 "./js/podpis_reczny.js": "75b5c8212f2f2896",
 "./js/pomoc.js": "14a7187c8781a211",
 "./js/przegladarka.js": "971e41505fe6bad4",
 "./js/przeniesienie.js": "6a373490ec3038b5",
 "./js/przewodnik.js": "28b2bc3370662e03",
 "./js/przewodnik_rysunki.js": "35a1f0556dc07f34",
 "./js/rozmowa.js": "425d6364658c514a",
 "./js/sejf.js": "c9969d31c10a7ed6",
 "./js/silnik.js": "24dffcabc4f5282c",
 "./js/silnik.worker.js": "f3fc038ad985c53d",
 "./js/upuszczanie.js": "315130764a52dfd4",
 "./js/weryfikacja.js": "3c9708428096e4c4",
 "./js/widowisko.js": "28c3e51de91b206b",
 "./js/wiedza.js": "bc6a18a99c3e0aab",
 "./js/zip_odczyt.js": "c6682e0d253495e4",
 "./js/zipaes.js": "c1dee26cba7fd40e",
 "./js/zipklasyczny.js": "7e7f284e5079f43d",
 "./js/zywe.js": "f21249efda740918",
 "./manifest.webmanifest": "6ee157d9cfb7b428",
 "./przyklad/miesiac.json": "2c799e98b3922cc8",
 "./przyklad/plan.json": "7de1a4627f7fe5e5",
 "./silnik/boot.py": "3016d346355bb8ed",
 "./silnik/drogi.bin": "5942897d136699d2",
 "./silnik/fonty/LiberationSans-Bold.ttf": "3973aa5054fb467d",
 "./silnik/fonty/LiberationSans-Regular.ttf": "4659bc0c58c5028d",
 "./silnik/most.py": "dfd91e33c7c088a0",
 "./silnik/pmt_silnik.py": "597924550ef90257",
 "./silnik/sieci_cel.txt": "d252e908cd50d2e5",
 "./vendor/czcionki/geist-latin-ext-wght-normal.woff2": "824f485b5d26e2f2",
 "./vendor/czcionki/geist-latin-wght-normal.woff2": "19f9c92546aa300c",
 "./vendor/paczki/defusedxml-0.7.1-py2.py3-none-any.whl": "a352e7e428770286",
 "./vendor/paczki/et_xmlfile-2.0.0-py3-none-any.whl": "7a91720bc7568435",
 "./vendor/paczki/fonttools-4.56.0-py3-none-any.whl": "1088182f68c303b5",
 "./vendor/paczki/fpdf2-2.8.9-py3-none-any.whl": "6e1d94af6d631195",
 "./vendor/paczki/openpyxl-3.1.5-py2.py3-none-any.whl": "5282c12b107bffee",
 "./vendor/paczki/pillow-11.3.0-cp313-cp313-pyodide_2025_0_wasm32.whl": "7e1168616481f685",
 "./vendor/pdfjs/pdf.min.mjs": "3a88402882cfa3e7",
 "./vendor/pdfjs/pdf.worker.min.mjs": "1e64c8240e54735e",
 "./vendor/pdfjs/wasm/jbig2.wasm": "466f45c2a61a6981",
 "./vendor/pdfjs/wasm/openjpeg.wasm": "7ea4b2b04613370a",
 "./vendor/pdfjs/wasm/qcms_bg.wasm": "663d86126d5f5fcb",
 "./vendor/pyodide/pyodide-lock.json": "3256ffc76388de0e",
 "./vendor/pyodide/pyodide.asm.js": "1263f02b5b26099b",
 "./vendor/pyodide/pyodide.asm.wasm": "e2f4ee75b325e35e",
 "./vendor/pyodide/pyodide.mjs": "23213d27e9dacbda",
 "./vendor/pyodide/python_stdlib.zip": "4298b6ee445cb724",
 "./vendor/qr/qrcode.mjs": "86e07bd03bcfd50b",
 "./": "660aa330a34bfce8"
};
/* Poprzednie pamięci z mapą skrótów (zapisaną na końcu udanej instalacji): plik o tym samym skrócie jest identyczny, więc można go skopiować. */
async function pamieciPoprzednie() {
  const w = [];
  for (const k of await caches.keys()) {
    if (!k.startsWith('pmt-web-') || k === CACHE) continue;
    const c = await caches.open(k), r = await c.match('./__skroty.json');
    if (r) { try { w.push({ c, skroty: await r.json() }); } catch (err) { /* uszkodzona mapa: tej pamięci nie używamy */ } }
  }
  return w;
}
/* Instalacja jest NIEPODZIELNA: nowa wersja trafia do pamięci cała albo wcale. Brak któregoś pliku przerywa instalację — poprzedni service worker zostaje
   z kompletem (dawniej błąd był połykany, a aktywacja kasowała starą pamięć, więc bez zasięgu silnik nie wstawał). Niezmienione pliki są kopiowane ze starej pamięci. */
self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE), stare = await pamieciPoprzednie();
    await Promise.all(PLIKI.map(async u => {
      for (const s of stare) if (SKROTY[u] && s.skroty[u] === SKROTY[u]) { const r = await s.c.match(u); if (r) { await c.put(u, r); return; } }
      await c.add(new Request(u, { cache: 'reload' }));
    }));
    try { await c.add(new Request('./sekret.txt', { cache: 'reload' })); } catch (err) { /* plik dokłada dopiero wdrożenie (web-pages.yml); bez niego zapytania idą bez podpisu */ }
    await c.put('./__skroty.json', new Response(JSON.stringify(SKROTY), { headers: { 'content-type': 'application/json' } }));
    self.skipWaiting();
  })());
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('pmt-web-') && k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});
/* Kod aplikacji (strona, skrypty, style, silnik) idzie z pamięci TEJ wersji: wszystkie moduły pochodzą z jednego wydania. Dawniej każdy plik szedł najpierw z sieci
   z limitem 4 s, więc na wolnym łączu po wdrożeniu mieszały się nowe i stare moduły (SyntaxError przy imporcie). Nową wersję przynosi w całości nowy service worker
   (wersja zmienia się z każdym plikiem), a aplikacja prosi wtedy o odświeżenie. Sieć tylko, gdy pliku w pamięci nie ma. */
const KOD = /\/(index\.html|manifest\.webmanifest|css\/[^/]+|js\/[^/]+|silnik\/[^/]+\.py)?$/;
async function ZSieci(c, q, limitMs) {
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), limitMs);
  try { const r = await fetch(q, { cache: 'no-cache', signal: ctl.signal }); if (r.ok) c.put(q, r.clone()); return r; } finally { clearTimeout(t); }
}
self.addEventListener('fetch', e => {
  const q = e.request; if (q.method !== 'GET') return;
  const u = new URL(q.url); if (u.origin !== location.origin) return;       // sieć zewnętrzna (drogi, współrzędne) idzie prosto do internetu
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const trafienie = await c.match(q, { ignoreSearch: true });
    if (/\/__adres\.json$/.test(u.pathname)) { try { return await fetch(q, { cache: 'no-store' }); } catch (err) { return new Response('{"adres":""}', { status: 200, headers: { 'content-type': 'application/json' } }); } }      // adres komputera w sieci zmienia się: nigdy z pamięci
    if (/\/ms_powrot\.html$/.test(u.pathname)) return fetch(q, { cache: 'no-store' });      // strona powrotu po logowaniu Microsoft: w adresie jest jednorazowy kod — nigdy do pamięci podręcznej
    if (/\/(menedzer|sekret|odbiorca|uwagi|adres_aplikacji|poczta_microsoft)\.txt(\.txt)?$/.test(u.pathname)) { try { return await ZSieci(c, q, 8000) } catch (err) {} return trafienie || new Response('', { status: 404 }); }      // pliki ustawień: zawsze najpierw z sieci (zmiana adresu/odbiorcy działa od razu), kopia tylko bez internetu
    if (KOD.test(u.pathname) && !/\/vendor\//.test(u.pathname)) {
      if (trafienie) return trafienie;
      try { return await fetch(q, { cache: 'no-cache' }); } catch (err) { return new Response('Brak połączenia', { status: 503 }); }      // bez zapisu do pamięci: nie dokładamy do niej pliku z innego wydania
    }
    if (trafienie) return trafienie;
    try { const r = await fetch(q); if (r.ok) c.put(q, r.clone()); return r; } catch (err) { return new Response('Brak połączenia', { status: 503 }); }
  })());
});
