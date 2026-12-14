// Panel administratora (admin.html) w przeglądarce: zahasłowane paczki od dwóch osób (klasyczna i AES-256), złe i dobre hasło, kontrola kompletności,
// podpis elektroniczny poprawny (PAdES), podpis XAdES złożony przez INNĄ osobę, skan z podpisem odręcznym (podgląd + ręczne potwierdzenie), rozliczenie bez podpisu,
// obcy plik („nierozpoznane”) i gotowa paczka dla księgowości: zdjęcia → PDF, to samo hasło i szyfr — otwierana niezależnie (Python zipfile / pyzipper, pypdf).
// Wymaga Pythona z pypdf i pyzipper (PYTHON_PODPISY albo PYZ_PYTHON). Uruchom: NODE_PATH=/opt/node22/lib/node_modules node testy/admin_app.js
const { chromium } = require('playwright'); const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
const { serwer } = require('./wspolne');
(async () => {
  const PY = [process.env.PYTHON_PODPISY, process.env.PYZ_PYTHON, 'python3'].filter(Boolean).find(p => { try { cp.execFileSync(p, ['-c', 'import pypdf, pyzipper'], { stdio: 'ignore' }); return true; } catch (e) { return false; } });
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  if (!PY) { ok('Python z pypdf i pyzipper', false); process.exit(1); }
  const DANE = path.join(__dirname, 'dane'), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'admin-')), HASLO = 'Admin-Haslo-Paczki#2026';
  const K = await import('../js/zipklasyczny.js'), A = await import('../js/zipaes.js');
  const czytaj = f => new Uint8Array(fs.readFileSync(path.join(DANE, f)));
  const jan = [
    { nazwa: 'delegacja_01_Jan_Testowy_listopad_2026r.pdf', bajty: czytaj('podpisy/ok_jan.pdf') },
    { nazwa: 'delegacja_02_Jan_Testowy_listopad_2026r_str01.jpg', bajty: czytaj('skany/z_01.jpg') },
    { nazwa: 'delegacja_02_Jan_Testowy_listopad_2026r_str02.jpg', bajty: czytaj('skany/z_02.jpg') },
    { nazwa: 'rozliczenie_wydatkow_Jan_Testowy_listopad_2026r.pdf', bajty: czytaj('podpisy/oryg_rozliczenie.pdf') },
  ];
  const anna = [
    { nazwa: 'delegacja_01_Anna_Kowalska_listopad_2026r.pdf', bajty: czytaj('podpisy/oryg.pdf') },
    { nazwa: 'delegacja_01_Anna_Kowalska_listopad_2026r.pdf.xades', bajty: czytaj('podpisy/ok.xades') },      // podpisał Jan Testowy — nie ta osoba
  ];
  const zJan = path.join(tmp, 'Dokumenty_Jan_Testowy_listopad_2026.zip'), zAnna = path.join(tmp, 'Dokumenty_Anna_Kowalska_listopad_2026.zip'), obcy = path.join(tmp, 'IMG_2041.jpg');
  fs.writeFileSync(zJan, Buffer.from(await (await K.zipujKlasycznie(jan, HASLO)).arrayBuffer()));
  fs.writeFileSync(zAnna, Buffer.from(await A.zipujAes(anna, HASLO).arrayBuffer()));
  fs.copyFileSync(path.join(DANE, 'skany/z_03.jpg'), obcy);

  const sv = await serwer({}), b = await chromium.launch(), ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true }), p = await ctx.newPage();
  const bledy = []; p.on('pageerror', e => bledy.push(e.message)); p.on('console', m => { if (m.type() === 'error') bledy.push(m.text()); });
  const zewn = []; await ctx.route(u => !u.href.startsWith(sv.adres), r => { zewn.push(r.request().url()); r.abort(); });
  await p.goto(sv.adres + '/admin.html'); await p.waitForSelector('#strefa');
  await p.screenshot({ path: path.join(tmp, '0_start.png') });
  await p.setInputFiles('#wybor', [zJan, zAnna, obcy]);
  await p.waitForFunction(() => document.querySelectorAll('#paczki .pz').length === 2);
  ok('paczki bez hasła: obie czekają na hasło (komunikat)', (await p.locator('#paczki .pz.haslo').count()) === 2 && /wpisz hasło/i.test(await p.locator('#paczki').innerText()));
  ok('obcy plik (zdjęcie z telefonu) trafia do „Nie rozpoznaję”', /IMG_2041\.jpg/.test(await p.locator('#nierozpoznane').innerText()));
  await p.fill('#haslo', 'zle-haslo'); await p.press('#haslo', 'Enter'); await p.waitForTimeout(800);
  ok('złe hasło: paczki dalej zamknięte, komunikat „Złe hasło”', (await p.locator('#paczki .pz.haslo').count()) === 2 && /Złe hasło/.test(await p.locator('#paczki').innerText()));
  await p.fill('#haslo', HASLO); await p.press('#haslo', 'Enter');
  await p.waitForFunction(() => document.querySelectorAll('#paczki .pz.ok').length === 2, null, { timeout: 20000 });
  ok('dobre hasło: obie paczki otwarte (klasyczna i AES-256)', /4 pliki, zahasłowana/.test(await p.locator('#paczki').innerText()) && /2 pliki, zahasłowana/.test(await p.locator('#paczki').innerText()));
  await p.waitForFunction(() => document.querySelectorAll('.osoba').length === 2 && !document.querySelector('.dok.czeka'), null, { timeout: 90000 });
  const osoba = i => p.locator('.osoba').nth(i), wiersz = (i, j) => osoba(i).locator('.dok').nth(j);
  const klasa = async l => (await l.getAttribute('class')).replace('dok', '').trim();
  ok('dwa zestawy, po nazwisku: Anna Kowalska, Jan Testowy — listopad 2026', /Anna Kowalska\s*Listopad 2026/.test(await osoba(0).locator('h3').innerText()) && /Jan Testowy\s*Listopad 2026/.test(await osoba(1).locator('h3').innerText()));
  ok('Anna: niekompletna — brak rozliczenia wydatków', /Brakuje: rozliczenie wydatków/.test(await osoba(0).locator('.komplet').innerText()));
  ok('Anna: podpis XAdES złożyła INNA osoba → błąd (czerwony)', (await klasa(wiersz(0, 0))) === 'zle' && /inna osoba|innej osoby|Jan Testowy/i.test(await wiersz(0, 0).innerText()), await wiersz(0, 0).innerText());
  ok('Jan: komplet (2 delegacje i rozliczenie)', /Komplet: 2 delegacje i rozliczenie wydatków/.test(await osoba(1).locator('.komplet').innerText()));
  ok('Jan, delegacja 01: poprawny podpis elektroniczny (PAdES), podpisał Jan Testowy', (await klasa(wiersz(1, 0))) === 'ok' && /PAdES/.test(await wiersz(1, 0).innerText()) && /Jan Testowy/.test(await wiersz(1, 0).innerText()), await wiersz(1, 0).innerText());
  ok('Jan, delegacja 02 (skan 2 strony): do obejrzenia — podgląd dołu ostatniej strony i „Potwierdź podpis”', (await klasa(wiersz(1, 1))) === 'uwaga' && /2 strony/.test(await wiersz(1, 1).innerText()) && (await wiersz(1, 1).locator('img.pg').count()) === 1 && (await wiersz(1, 1).locator('[data-potwierdz]').count()) === 1, await wiersz(1, 1).innerText());
  ok('Jan, rozliczenie bez podpisu: w porządku (podpis niewymagany)', (await klasa(wiersz(1, 2))) === 'ok' && /nie wymaga podpisu/.test(await wiersz(1, 2).innerText()));
  ok('przed potwierdzeniem: Jan nie jest „gotowy” (przycisk „mimo uwag”)', (await osoba(1).locator('[data-mimo]').count()) === 1);
  await p.screenshot({ path: path.join(tmp, '1_kontrola.png'), fullPage: true });
  await wiersz(1, 1).locator('[data-potwierdz]').click();
  ok('po „Potwierdź podpis”: delegacja 02 zielona, zestaw Jana gotowy', (await klasa(wiersz(1, 1))) === 'ok' && /potwierdzony przez Ciebie/.test(await wiersz(1, 1).innerText()) && (await osoba(1).getAttribute('class')).includes('gotowa'));
  const [dl] = await Promise.all([p.waitForEvent('download'), osoba(1).locator('[data-przygotuj]').click()]);
  const zKs = path.join(tmp, 'ks_' + dl.suggestedFilename()); await dl.saveAs(zKs);
  ok('paczka dla księgowości: nazwa jak u pracownika', dl.suggestedFilename() === 'Dokumenty_Jan_Testowy_listopad_2026.zip', dl.suggestedFilename());
  const wyn = JSON.parse(cp.execFileSync(PY, ['-I', '-c', `import sys, json, zipfile, io, pypdf, hashlib
z=zipfile.ZipFile(sys.argv[1]); w={}
for i in z.infolist():
  d=z.read(i, pwd=sys.argv[2].encode()); r=pypdf.PdfReader(io.BytesIO(d))
  w[i.filename]={'zaszyfrowany': bool(i.flag_bits & 1), 'strony': len(r.pages), 'sha': hashlib.sha256(d).hexdigest()}
print(json.dumps(w))`, zKs, HASLO], { encoding: 'utf8' }));
  const sha = b => require('crypto').createHash('sha256').update(b).digest('hex');
  ok('paczka zahasłowana tym samym hasłem (klasyczne szyfrowanie — otwiera ją Eksplorator), same PDF-y', Object.keys(wyn).length === 3 && Object.values(wyn).every(x => x.zaszyfrowany), Object.keys(wyn).join(', '));
  ok('podpisany PDF bez zmian (podpis zostaje ważny — bajt w bajt)', (wyn['delegacja_01_Jan_Testowy_listopad_2026r.pdf'] || {}).sha === sha(jan[0].bajty));
  ok('dwa zdjęcia skanu → jeden PDF „delegacja_02…pdf” z 2 stronami', (wyn['delegacja_02_Jan_Testowy_listopad_2026r.pdf'] || {}).strony === 2, JSON.stringify(wyn['delegacja_02_Jan_Testowy_listopad_2026r.pdf']));
  ok('rozliczenie wydatków w paczce bez zmian', (wyn['rozliczenie_wydatkow_Jan_Testowy_listopad_2026r.pdf'] || {}).sha === sha(jan[3].bajty));
  ok('po przygotowaniu: informacja o zapisanej paczce i zamianie zdjęć na PDF', /Zapisano Dokumenty_Jan_Testowy_listopad_2026\.zip/.test(await osoba(1).innerText()) && /2 zdjęcia → delegacja_02/.test(await osoba(1).innerText()));
  p.once('dialog', d => d.accept());
  const [dlA] = await Promise.all([p.waitForEvent('download'), osoba(0).locator('[data-przygotuj]').click()]);
  const zA = path.join(tmp, 'ks_anna.zip'); await dlA.saveAs(zA);
  const wA = cp.execFileSync(PY, ['-I', '-c', `import sys, pyzipper
z=pyzipper.AESZipFile(sys.argv[1]); z.setpassword(sys.argv[2].encode()); print(','.join(sorted(i.filename+':'+('aes' if (i.flag_bits & 1 and b'\\x01\\x99' in i.extra) else 'inny') for i in z.infolist()))); [z.read(n) for n in z.namelist()]`, zA, HASLO], { encoding: 'utf8' }).trim();
  ok('„mimo uwag” (po potwierdzeniu w oknie): paczka Anny w szyfrze, w którym przyszła (AES-256), z PDF-em i plikiem podpisu', /delegacja_01_Anna_Kowalska_listopad_2026r\.pdf:aes/.test(wA) && /\.pdf\.xades:aes/.test(wA), wA);
  await p.screenshot({ path: path.join(tmp, '2_gotowe.png'), fullPage: true });
  ok('strona nie łączy się z niczym poza sobą (dokumenty i hasło zostają w przeglądarce)', zewn.length === 0, zewn.join(', '));
  ok('bez błędów w konsoli', bledy.length === 0, bledy.join(' | '));
  console.log('  zrzuty: ' + tmp);
  await b.close(); sv.s.close();
  console.log(kod ? 'SĄ BŁĘDY' : 'WSZYSTKO OK'); process.exit(kod);
})();
