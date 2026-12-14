// Odczyt zahasłowanych paczek (js/zip_odczyt.js) — dla panelu administratora. Sprawdza: paczki z NASZEJ aplikacji (klasyczna i AES-256) oraz paczki zrobione NIEZALEŻNYMI programami:
// „zip -e” (Info-ZIP, klasyczne szyfrowanie — tak samo jak Eksplorator/7-Zip „ZipCrypto”) i pyzipper (WinZip AES-256, jak 7-Zip/WinRAR). Złe hasło musi dać czytelny błąd, nie śmieci.
// Uruchom: node testy/zip_odczyt_test.js   (opcjonalnie PYZ_PYTHON=<python z pyzipper>; bez „zip”/pyzipper te części są pomijane z informacją)
const { execFileSync } = require('child_process'), path = require('path'), fs = require('fs'), os = require('os');
(async () => {
  const R = await import('../js/zip_odczyt.js'), K = await import('../js/zipklasyczny.js'), A = await import('../js/zipaes.js'), P = await import('../js/pliki.js'); let kod = 0;
  const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'zipodczyt-'));
  const los = n => new Uint8Array(require('crypto').randomBytes(n));
  const pdf = n => { const b = new Uint8Array(n); b.set(new TextEncoder().encode('%PDF-1.4\n')); for (let i = 9; i < n; i++) b[i] = i % 7 === 0 ? 32 : 65 + (i % 26); return b; };      // ściśliwy (deflate) jak prawdziwy PDF
  const pliki = [{ nazwa: 'delegacja_01_Jan_Testowy_Listopad_2026r.pdf', bajty: pdf(30000) }, { nazwa: 'delegacja_02_Jan_Testowy_Listopad_2026r_str01.jpg', bajty: los(5000) }, { nazwa: 'pusty.txt', bajty: new Uint8Array(0) }];
  const takieSame = (a, b) => a.length === b.length && a.every((p, i) => p.nazwa === b[i].nazwa && Buffer.compare(Buffer.from(p.bajty), Buffer.from(b[i].bajty)) === 0);
  const HASLO = 'Admin#Haslo-2026';
  const bajty = async blob => new Uint8Array(await blob.arrayBuffer());
  const blad = async f => { try { await f(); return null; } catch (e) { return e; } };

  /* ---- paczki z aplikacji ---- */
  const kl = await bajty(await K.zipujKlasycznie(pliki, HASLO));
  ok('paczka z aplikacji (klasyczne szyfrowanie) jest rozpoznana jako zahasłowana', R.zipZaszyfrowany(kl));
  { const w = await R.rozpakujZHaslem(kl, HASLO); ok('paczka z aplikacji (klasyczne szyfrowanie, deflate) rozpakowana dobrym hasłem — te same nazwy i treść, szyfr „klasyczny”', takieSame(w.pliki, pliki) && w.szyfr === 'klasyczny', w.szyfr); }
  { const e = await blad(() => R.rozpakujZHaslem(kl, 'zle-haslo')); ok('klasyczna: złe hasło → BladHasla (nie śmieci)', !!e && e.haslo === true, e && e.message); }
  { const e = await blad(() => R.rozpakujZHaslem(kl, '')); ok('klasyczna: bez hasła → prośba o hasło', !!e && e.haslo === true && /wpisz hasło/.test(e.message), e && e.message); }
  const aes = await bajty(A.zipujAes(pliki, HASLO));
  { const w = await R.rozpakujZHaslem(aes, HASLO); ok('paczka z aplikacji (AES-256) rozpakowana dobrym hasłem, szyfr „aes”', takieSame(w.pliki, pliki) && w.szyfr === 'aes', w.szyfr); }
  { const e = await blad(() => R.rozpakujZHaslem(aes, 'zle-haslo')); ok('AES: złe hasło → BladHasla', !!e && e.haslo === true, e && e.message); }
  { const zwykla = await bajty(P.zipuj(pliki)); const w = await R.rozpakujZHaslem(zwykla, ''); ok('zwykły ZIP bez hasła też się otwiera (szyfr „brak”)', takieSame(w.pliki, pliki) && w.szyfr === 'brak' && !R.zipZaszyfrowany(zwykla)); }
  { const e = await blad(() => R.rozpakujZHaslem(new TextEncoder().encode('to nie zip'), HASLO)); ok('plik, który nie jest ZIP-em → czytelny błąd', !!e && /nie jest archiwum ZIP/.test(e.message), e && e.message); }

  /* ---- niezależne programy ---- */
  const dir = path.join(tmp, 'src'); fs.mkdirSync(dir); pliki.forEach(p => fs.writeFileSync(path.join(dir, p.nazwa), p.bajty));
  let zipJest = true; try { execFileSync('zip', ['-v'], { stdio: 'ignore' }); } catch (e) { zipJest = false; }
  if (zipJest) {
    const z = path.join(tmp, 'infozip.zip');
    execFileSync('zip', ['-q', '-e', '-P', HASLO, '-j', z, ...pliki.map(p => path.join(dir, p.nazwa))]);
    const w = await R.rozpakujZHaslem(new Uint8Array(fs.readFileSync(z)), HASLO);
    ok('paczka z Info-ZIP („zip -e”, klasyczne szyfrowanie jak w Eksploratorze/7-Zip ZipCrypto) rozpakowana', takieSame(w.pliki, pliki) && w.szyfr === 'klasyczny', w.pliki.map(p => p.nazwa).join(', '));
    const e = await blad(() => R.rozpakujZHaslem(new Uint8Array(fs.readFileSync(z)), 'inne')); ok('Info-ZIP: złe hasło → BladHasla', !!e && e.haslo === true, e && e.message);
    const zs = path.join(tmp, 'strumien.zip');      // zapis strumieniowy (bit 3, deskryptor danych): sprawdzian hasła z godziny zapisu
    execFileSync('bash', ['-c', `cat "${path.join(dir, pliki[0].nazwa)}" | zip -q -e -P '${HASLO}' "${zs}" -`]);
    const ws = await R.rozpakujZHaslem(new Uint8Array(fs.readFileSync(zs)), HASLO);
    ok('Info-ZIP zapis strumieniowy (deskryptor danych, bit 3) też się rozszyfrowuje', ws.pliki.length === 1 && Buffer.compare(Buffer.from(ws.pliki[0].bajty), Buffer.from(pliki[0].bajty)) === 0);
  } else console.log('  (pominięto: brak programu „zip”)');
  const PY = process.env.PYZ_PYTHON || ['/tmp/pzvenv/bin/python', 'python3'].find(p => { try { execFileSync(p, ['-c', 'import pyzipper'], { stdio: 'ignore' }); return true; } catch (e) { return false; } });
  if (PY) {
    const z = path.join(tmp, 'pyzipper.zip');
    execFileSync(PY, ['-I', '-c', `import pyzipper,sys,os
with pyzipper.AESZipFile(sys.argv[1],'w',compression=pyzipper.ZIP_DEFLATED,encryption=pyzipper.WZ_AES) as z:
  z.setpassword(sys.argv[2].encode())
  for n in sys.argv[4:]: z.write(os.path.join(sys.argv[3],n),n)`, z, HASLO, dir, ...pliki.map(p => p.nazwa)]);
    const w = await R.rozpakujZHaslem(new Uint8Array(fs.readFileSync(z)), HASLO);
    ok('paczka z pyzipper (WinZip AES-256 z kompresją deflate, jak 7-Zip/WinRAR) rozpakowana', takieSame(w.pliki, pliki) && w.szyfr === 'aes');
    const e = await blad(() => R.rozpakujZHaslem(new Uint8Array(fs.readFileSync(z)), 'inne')); ok('pyzipper: złe hasło → BladHasla', !!e && e.haslo === true, e && e.message);
  } else console.log('  (pominięto: brak pyzipper)');
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(kod ? 'SĄ BŁĘDY' : 'WSZYSTKO OK'); process.exit(kod);
})();
