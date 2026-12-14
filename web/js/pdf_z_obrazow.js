// PMT Planer (web) — zdjęcia i skany (JPEG, PNG, WebP…) → jeden PDF, strona po stronie. Dla panelu administratora: księgowość dostaje same PDF-y.
// Każdy obraz przechodzi przez przeglądarkę (createImageBitmap → płótno → JPEG): uwzględnia to obrót zapisany w EXIF przez telefon (surowy JPEG w PDF-ie leżałby bokiem),
// zmniejsza bardzo duże zdjęcia i zamienia PNG/WebP na JPEG. Strona ma format A4 (pionowa albo pozioma — jak obraz), obraz wpisany w nią w całości.
// zlozPdfZJpeg jest czystą funkcją (bez przeglądarki) — sprawdza ją testy/pdf_z_obrazow_test.js.

const A4 = { w: 595.28, h: 841.89 };      // punkty PDF (1/72 cala)

const tekstNaBajty = s => { const b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i) & 255; return b; };

/** Wymiary z nagłówka JPEG (znacznik SOFn) → { w, h, skladowe } albo null. */
export function wymiaryJpeg(b) {
  if (!(b[0] === 0xFF && b[1] === 0xD8)) return null;
  for (let i = 2; i + 9 < b.length;) {
    if (b[i] !== 0xFF) { i++; continue; }
    const m = b[i + 1], dl = (b[i + 2] << 8) | b[i + 3];
    if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) return { h: (b[i + 5] << 8) | b[i + 6], w: (b[i + 7] << 8) | b[i + 8], skladowe: b[i + 9] };
    if (m === 0xD8 || (m >= 0xD0 && m <= 0xD7) || m === 0x01) { i += 2; continue; }
    i += 2 + dl;
  }
  return null;
}

/** strony: [Uint8Array z JPEG-iem] → Uint8Array z PDF-em (jedna strona A4 na obraz). */
export function zlozPdfZJpeg(strony) {
  if (!strony.length) throw new Error('brak stron do PDF-a');
  const obiekty = [];      // [numer] = Uint8Array treści obiektu (bez „n 0 obj”)
  const dodaj = tresc => { obiekty.push(typeof tresc === 'string' ? tekstNaBajty(tresc) : tresc); return obiekty.length; };
  const katalog = dodaj(''), drzewo = dodaj('');      // uzupełnione na końcu
  const kids = [];
  for (const jpg of strony) {
    const wym = wymiaryJpeg(jpg); if (!wym || !wym.w || !wym.h) throw new Error('uszkodzony obraz JPEG');
    const pozioma = wym.w > wym.h, sw = pozioma ? A4.h : A4.w, sh = pozioma ? A4.w : A4.h;
    const s = Math.min(sw / wym.w, sh / wym.h), dw = wym.w * s, dh = wym.h * s, dx = (sw - dw) / 2, dy = (sh - dh) / 2;
    const przestrzen = wym.skladowe === 1 ? '/DeviceGray' : wym.skladowe === 4 ? '/DeviceCMYK' : '/DeviceRGB';
    const nagl = tekstNaBajty(`<< /Type /XObject /Subtype /Image /Width ${wym.w} /Height ${wym.h} /ColorSpace ${przestrzen} /BitsPerComponent 8 /Filter /DCTDecode${wym.skladowe === 4 ? ' /Decode [1 0 1 0 1 0 1 0]' : ''} /Length ${jpg.length} >>\nstream\n`);
    const kon = tekstNaBajty('\nendstream'), obraz = new Uint8Array(nagl.length + jpg.length + kon.length); obraz.set(nagl); obraz.set(jpg, nagl.length); obraz.set(kon, nagl.length + jpg.length);
    const nObr = dodaj(obraz);
    const rys = `q ${dw.toFixed(2)} 0 0 ${dh.toFixed(2)} ${dx.toFixed(2)} ${dy.toFixed(2)} cm /Im0 Do Q`;
    const nTr = dodaj(`<< /Length ${rys.length} >>\nstream\n${rys}\nendstream`);
    kids.push(dodaj(`<< /Type /Page /Parent ${drzewo} 0 R /MediaBox [0 0 ${sw.toFixed(2)} ${sh.toFixed(2)}] /Resources << /XObject << /Im0 ${nObr} 0 R >> >> /Contents ${nTr} 0 R >>`));
  }
  obiekty[katalog - 1] = tekstNaBajty(`<< /Type /Catalog /Pages ${drzewo} 0 R >>`);
  obiekty[drzewo - 1] = tekstNaBajty(`<< /Type /Pages /Kids [${kids.map(k => k + ' 0 R').join(' ')}] /Count ${kids.length} >>`);
  const czesci = [tekstNaBajty('%PDF-1.4\n%\xE2\xE3\xCF\xD3\n')], przes = []; let poz = czesci[0].length;
  obiekty.forEach((o, i) => { const a = tekstNaBajty(`${i + 1} 0 obj\n`), z = tekstNaBajty('\nendobj\n'); przes.push(poz); czesci.push(a, o, z); poz += a.length + o.length + z.length; });
  const xref = `xref\n0 ${obiekty.length + 1}\n0000000000 65535 f \n` + przes.map(p => String(p).padStart(10, '0') + ' 00000 n \n').join('') +
    `trailer\n<< /Size ${obiekty.length + 1} /Root ${katalog} 0 R /Producer (PMT Planer) >>\nstartxref\n${poz}\n%%EOF\n`;
  czesci.push(tekstNaBajty(xref));
  const wynik = new Uint8Array(czesci.reduce((s, c) => s + c.length, 0)); let o = 0; for (const c of czesci) { wynik.set(c, o); o += c.length; }
  return wynik;
}

/** Obraz w dowolnym formacie, który zna przeglądarka → JPEG (obrót z EXIF uwzględniony, dłuższy bok najwyżej `dlugi` px). Tylko w przeglądarce. */
export async function obrazNaJpeg(bajty, { dlugi = 2400, jakosc = 0.85 } = {}) {
  let bm;
  try { bm = await createImageBitmap(new Blob([bajty]), { imageOrientation: 'from-image' }); }
  catch (e) { throw new Error('przeglądarka nie umie odczytać tego obrazu (np. HEIC z iPhone’a) — zapisz go jako JPG i wgraj ponownie'); }
  const s = Math.min(1, dlugi / Math.max(bm.width, bm.height)), w = Math.max(1, Math.round(bm.width * s)), h = Math.max(1, Math.round(bm.height * s));
  const pl = typeof OffscreenCanvas === 'function' ? new OffscreenCanvas(w, h) : Object.assign(document.createElement('canvas'), { width: w, height: h });
  const cx = pl.getContext('2d'); cx.fillStyle = '#fff'; cx.fillRect(0, 0, w, h); cx.drawImage(bm, 0, 0, w, h); try { bm.close(); } catch (e) { /* stare przeglądarki */ }
  const blob = pl.convertToBlob ? await pl.convertToBlob({ type: 'image/jpeg', quality: jakosc }) : await new Promise(ok => pl.toBlob(ok, 'image/jpeg', jakosc));
  return new Uint8Array(await blob.arrayBuffer());
}

/** obrazy: [Uint8Array] w kolejności stron → Uint8Array z PDF-em. */
export async function pdfZObrazow(obrazy, opcje) {
  const jpg = []; for (const b of obrazy) jpg.push(await obrazNaJpeg(b, opcje));
  return zlozPdfZJpeg(jpg);
}
