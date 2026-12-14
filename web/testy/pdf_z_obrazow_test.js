// Zdjęcia → PDF (js/pdf_z_obrazow.js zlozPdfZJpeg): PDF czyta NIEZALEŻNA biblioteka (pypdf, tryb ścisły). Sprawdza liczbę stron, format A4 (pionowa/pozioma jak obraz),
// że w PDF-ie jest dokładnie ten JPEG (bez zmian bajtów) i że przestrzeń barw zgadza się z obrazem (kolor, skala szarości, CMYK).
// Wymaga Pythona z pypdf i Pillow: PYTHON_PODPISY=<python> (to samo środowisko co testy podpisów) albo python3 z tymi bibliotekami.
// Uruchom: node testy/pdf_z_obrazow_test.js
const { execFileSync } = require('child_process'), path = require('path'), fs = require('fs'), os = require('os');
(async () => {
  const P = await import('../js/pdf_z_obrazow.js'); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const PY = [process.env.PYTHON_PODPISY, 'python3'].filter(Boolean).find(p => { try { execFileSync(p, ['-c', 'import pypdf, PIL'], { stdio: 'ignore' }); return true; } catch (e) { return false; } });
  if (!PY) { console.log('  BŁĄD brak Pythona z pypdf i Pillow (pip install pypdf pillow)'); process.exit(1); }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'pdfobr-'));
  execFileSync(PY, ['-I', '-c', `import sys
from PIL import Image, ImageDraw
d=sys.argv[1]
a=Image.new('RGB',(1240,1754),'white'); ImageDraw.Draw(a).text((100,100),'strona 1',fill='black'); a.save(d+'/a.jpg',quality=80)
b=Image.new('L',(1754,1240),255); ImageDraw.Draw(b).line((0,0,1754,1240),fill=0,width=9); b.save(d+'/b.jpg',quality=80, progressive=True)
c=Image.new('CMYK',(600,900),(0,0,0,0)); c.save(d+'/c.jpg',quality=80)`, tmp]);
  const jpg = ['a', 'b', 'c'].map(n => new Uint8Array(fs.readFileSync(path.join(tmp, n + '.jpg'))));
  ok('wymiary z nagłówka JPEG (zwykły, progresywny w skali szarości, CMYK)', JSON.stringify(jpg.map(P.wymiaryJpeg)) === JSON.stringify([{ h: 1754, w: 1240, skladowe: 3 }, { h: 1240, w: 1754, skladowe: 1 }, { h: 900, w: 600, skladowe: 4 }]), JSON.stringify(jpg.map(P.wymiaryJpeg)));
  const pdf = P.zlozPdfZJpeg(jpg); fs.writeFileSync(path.join(tmp, 'w.pdf'), pdf);
  const o = JSON.parse(execFileSync(PY, ['-I', '-c', `import sys, json, pypdf, hashlib
r=pypdf.PdfReader(sys.argv[1], strict=True)
wyn=[]
for p in r.pages:
  x=p['/Resources']['/XObject']['/Im0'].get_object()
  wyn.append({'w':round(float(p.mediabox.width)),'h':round(float(p.mediabox.height)),'cs':str(x['/ColorSpace']),'sha':hashlib.sha256(x._data).hexdigest()})
print(json.dumps(wyn))`, path.join(tmp, 'w.pdf')], { encoding: 'utf8' }));
  const sha = b => require('crypto').createHash('sha256').update(b).digest('hex');
  ok('pypdf (tryb ścisły) czyta PDF: 3 strony', o.length === 3, JSON.stringify(o));
  ok('strona pionowa A4 dla obrazu pionowego, pozioma dla poziomego', o[0].w === 595 && o[0].h === 842 && o[1].w === 842 && o[1].h === 595 && o[2].w === 595, JSON.stringify(o.map(x => [x.w, x.h])));
  ok('w PDF-ie są dokładnie te obrazy JPEG (bajt w bajt)', o.every((x, i) => x.sha === sha(jpg[i])));
  ok('przestrzeń barw zgodna z obrazem (RGB, szarość, CMYK)', o[0].cs === '/DeviceRGB' && o[1].cs === '/DeviceGray' && o[2].cs === '/DeviceCMYK', o.map(x => x.cs).join(' '));
  let e = null; try { P.zlozPdfZJpeg([new Uint8Array([1, 2, 3])]); } catch (x) { e = x; }
  ok('uszkodzony obraz → czytelny błąd', !!e && /uszkodzony obraz/.test(e.message), e && e.message);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(kod ? 'SĄ BŁĘDY' : 'WSZYSTKO OK'); process.exit(kod);
})();
