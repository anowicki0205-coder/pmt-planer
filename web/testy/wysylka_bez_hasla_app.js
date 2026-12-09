// Wysyłka po zalogowaniu NUMEREM TELEFONU (konto bez własnego hasła — pusta kolumna „Haslo hash”): serwer nie wyda hasła do paczki, bo nie ma czym sprawdzić podpisu hasłem.
// Dawniej aplikacja pisała „Wyloguj się i zaloguj ponownie hasłem”, a ponowne logowanie telefonem niczego nie zmieniało (zgłoszenie użytkownika 9.12: dalej brak pliku .eml).
// Teraz: po logowaniu telefonem hasło trzeba ustawić OD RAZU (okno bez „Później”, wyjście tylko „Wyloguj się”); zabezpieczenie „bez-hasla” w pobieraniu zostaje; po ustawieniu wysyłka działa bez przelogowania.
// NODE_PATH=/opt/node22/lib/node_modules node wysylka_bez_hasla_app.js
const { otworz } = require('./wspolne'); const { BackendMock } = require('./backend_mock');
(async () => {
  let kod = 0; const ok = (opis, w, szcz = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + opis + (!w && szcz ? ' — ' + szcz : '')); if (!w) kod = 1; };
  const B = new BackendMock(); B.paczka = { haslo: 'Admin-Haslo-Paczki#2026', wazne_do: '2099-12-31', adres: 'odbiorca@example.com' }; B.uzytkownicy['66666'] = { imie: 'Patrycja Testowa', telefon: '600700800', hash: '', wazne_do: '2099-12-31' };
  const czekajAplikacje = p => p.waitForFunction(() => !document.querySelector('#aplikacja').classList.contains('zamknieta') && !document.querySelector('#ladowanie').classList.contains('widoczny'), null, { timeout: 180000, polling: 200 });
  const t = await otworz({ w: 1280, h: 860, zalogowany: false, backend: B }); const p = t.p;
  const zaloguj = async (pp, haslo) => { await pp.goto(t.adres + '/index.html'); await pp.waitForSelector('#dz-form', { state: 'attached', timeout: 120000 }); await pp.waitForTimeout(800); await pp.fill('#dz-kod', '66666'); await pp.fill('#dz-haslo', haslo); await pp.keyboard.press('Enter'); await czekajAplikacje(pp); };
  const haslo = pp => pp.evaluate(async () => { const d = await import('/js/dostep.js'); const r = await d.pobierzHasloPaczki(); return { ok: r.ok, powod: r.powod || '', komunikat: r.komunikat || '', bez: d.bezWlasnegoHasla() }; });
  await zaloguj(p, '600 700 800');
  await p.waitForSelector('#zh-form', { timeout: 60000 });
  const okno = await p.locator('#arkusz').innerText();
  ok('po zalogowaniu telefonem: OBOWIĄZKOWE „Ustaw własne hasło” — bez „Później”, jedyne wyjście to „Wyloguj się”', /Ustaw własne hasło/.test(okno) && !/Później/.test(okno) && (await p.locator('#zh-wyloguj').count()) === 1 && (await p.locator('#arkusz [data-zamknij]').count()) === 0, okno.slice(0, 200));
  ok('tekst okna jest neutralny („Logujesz się numerem telefonu”, nie „Zalogowałeś”) i mówi, po co hasło (wysyłka) oraz że telefon zostaje do resetu', /Logujesz się numerem telefonu/.test(okno) && !/Zalogowałeś/.test(okno) && /nie wyśle dokumentów/.test(okno) && /resetu/.test(okno));
  await p.keyboard.press('Escape'); await p.mouse.click(8, 8); await p.waitForTimeout(600);
  ok('Esc ani kliknięcie obok NIE zamykają okna (nie da się go pominąć)', (await p.locator('#zh-form').count()) === 1);
  const r1 = await haslo(p);
  ok('zabezpieczenie zostaje: dopóki hasło nie jest ustawione, pobranie hasła do paczki mówi wprost „ustaw własne hasło” (bez mylącego „wyloguj się”) i nie pyta serwera', !r1.ok && r1.powod === 'bez-hasla' && /numerem telefonu/.test(r1.komunikat) && !/Wyloguj/.test(r1.komunikat) && r1.bez && !(B.log || []).some(l => l.kod === '66666' && /haslo_paczki/.test(l.zdarzenie)), JSON.stringify(r1));
  await Promise.all([p.waitForNavigation({ timeout: 60000 }), p.click('#zh-wyloguj')]); await p.waitForSelector('#dz-form', { state: 'attached', timeout: 120000 });
  ok('„Wyloguj się” wraca do ekranu logowania', (await p.locator('#dz-form').count()) === 1);
  /* nowa karta: znów telefonem, tym razem ustawia hasło w oknie po zalogowaniu → pobranie działa od razu */
  const p2 = await t.ctx.newPage(); p2.setDefaultTimeout(180000);
  await zaloguj(p2, '600700800'); await p2.waitForSelector('#zh-form', { timeout: 60000 });
  await p2.fill('#zh-nowe', 'MojeHaslo77'); await p2.fill('#zh-pow', 'MojeHaslo77'); await p2.click('#zh-ok');
  await p2.waitForFunction(() => !document.querySelector('#zh-form'), null, { timeout: 60000 }); await p2.waitForTimeout(800);
  const r2 = await haslo(p2);
  ok('po ustawieniu własnego hasła okno się zamyka, a hasło do paczki pobiera się OD RAZU (bez wylogowania i ponownego logowania)', r2.ok === true && !r2.bez && (await p2.locator('#arkusz-tlo.dostep').count()) === 0, JSON.stringify(r2));
  ok('na serwerze konto ma już skrót hasła (kolumna „Haslo hash”)', !!B.uzytkownicy['66666'].hash);
  console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1;
  await t.zamknij(); process.exit(kod);
})().catch(e => { console.error('PRZERWANO:', e); process.exit(2); });
