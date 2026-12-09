// Strony zeskanowanego PDF-a jako obrazy — przez pdf.js (Mozilla, ten sam silnik, którym Firefox wyświetla PDF-y; vendor/pdfjs, licencja Apache-2.0).
// Dawniej program umiał wyjąć ze skanu tylko obraz JPEG. Skaner biurowy w trybie czarno-białym zapisuje stronę inaczej (CCITT G4, JBIG2, Flate 1-bit, JPEG 2000),
// więc takiego skanu nie dało się sprawdzić („nie umiem odczytać, np. czarno-biały”). pdf.js rysuje stronę dokładnie tak, jak wygląda — w każdym formacie, z obrotem strony
// i przycięciem — a rozpoznawanie podpisu (js/podpis_reczny.js) dostaje zwykły obraz. Moduł ładuje się dopiero przy pierwszym skanie (startu aplikacji nie spowalnia).

const baza = new URL('../vendor/pdfjs/', import.meta.url);
let obietnica = null;
/** pdf.js jest ładowany raz, przy pierwszej potrzebie. */
function pdfjs() {
  if (!obietnica) obietnica = import(new URL('pdf.min.mjs', baza).href).then(lib => { lib.GlobalWorkerOptions.workerSrc = new URL('pdf.worker.min.mjs', baza).href; return lib; }).catch(e => { obietnica = null; throw e; });
  return obietnica;
}
/** Czy PDF zawiera obraz strony (skan). Wygenerowany przez program dokument ma czcionki i nie ma obrazów; skan z warstwą tekstu (OCR) ma jedno i drugie — też jest skanem. */
export const maObrazy = bajty => /\/Subtype\s*\/Image/.test(new TextDecoder('latin1').decode(bajty));

/** Liczba stron PDF-a (bez rysowania). */
export async function liczbaStronPdf(bajty) {
  const lib = await pdfjs(), zadanie = lib.getDocument({ data: bajty.slice(), isEvalSupported: false, enableXfa: false, verbosity: 0 });
  try { return (await zadanie.promise).numPages; } finally { await zadanie.destroy(); }      // pdf.js 6: zamyka się zadanie ładowania (zwalnia też wątek roboczy)
}
/** Strony PDF-a jako ImageBitmap; dłuższy bok ok. `dlugi` px (2200 px ≈ 190 dpi dla A4 — dokładniej, niż potrzebuje rozpoznawanie podpisu). Najwyżej `maks` stron. */
export async function stronyPdf(bajty, { dlugi = 2200, maks = 30 } = {}) {
  const lib = await pdfjs();
  const zadanie = lib.getDocument({ data: bajty.slice(), wasmUrl: new URL('wasm/', baza).href, isEvalSupported: false, enableXfa: false, disableFontFace: true, useSystemFonts: false, verbosity: 0 });
  const doc = await zadanie.promise, strony = [];
  try {
    for (let n = 1; n <= Math.min(doc.numPages, maks); n++) {
      const strona = await doc.getPage(n), v1 = strona.getViewport({ scale: 1 }), vp = strona.getViewport({ scale: dlugi / Math.max(v1.width, v1.height) });
      const cv = document.createElement('canvas'); cv.width = Math.ceil(vp.width); cv.height = Math.ceil(vp.height);
      const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height);
      await strona.render({ canvas: cv, canvasContext: g, viewport: vp, background: '#ffffff' }).promise;
      strony.push(await createImageBitmap(cv)); strona.cleanup();
    }
  } finally { await zadanie.destroy(); }
  return strony;
}
/** Strony jako pliki JPEG (rozbicie wielostronicowego skanu na osobne dokumenty). */
export async function stronyPdfJakoJpeg(bajty, opcje) {
  const bm = await stronyPdf(bajty, opcje), wynik = [];
  for (const b of bm) {
    const cv = document.createElement('canvas'); cv.width = b.width; cv.height = b.height; cv.getContext('2d').drawImage(b, 0, 0);
    const blob = await new Promise(ok => cv.toBlob(ok, 'image/jpeg', .9)); if (blob) wynik.push(new Uint8Array(await blob.arrayBuffer()));
  }
  return wynik;
}
