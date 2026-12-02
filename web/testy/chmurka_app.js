// „Szybka instrukcja” (chmurka) przy „Otwórz gov.pl” w oknie podpisu: pokazuje się dopiero, gdy ten przycisk jest aktywny (po pobraniu dokumentów) i nic jeszcze nie wczytano; nie ma jej na głównym ekranie,
// przy wyborze sposobu podpisu ani na telefonie; po kliknięciu „Otwórz gov.pl” podświetla krok 2; ✕ chowa ją do następnego miesiąca (pamięć); nie zasłania przycisku; nieprzezroczysta.
// NODE_PATH=/opt/node22/lib/node_modules node chmurka_app.js
const { wpiszAdres, otworz, generuj } = require('./wspolne');
(async () => {
  let kod = 0; const ok = (o, w, s = '') => { console.log((w ? '  OK   ' : '  BŁĄD ') + o + (s ? ' — ' + s : '')); if (!w) kod = 1; };
  const przygotuj = async opc => {
    const t = await otworz({ ...opc, chmurka: true, widokPodpisu: 'asystent' }); const p = t.p;
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
    await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await p.waitForTimeout(3000);
    await p.fill('#kwota-in', '5000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
    await generuj(p, opc.mobile ? { tap: true } : {}); await p.waitForTimeout(3000);
    return t;
  };
  const widac = p => p.locator('#chm-podpis').isVisible();
  {
    const t = await przygotuj({ w: 1440, h: 900 }), p = t.p;
    ok('główny ekran po wygenerowaniu: chmurki nie ma (jest dopiero przy „Otwórz gov.pl”)', !(await widac(p)));
    await p.click('#podpisz'); await p.waitForSelector('#asystent', { timeout: 30000 }); await p.waitForTimeout(800);
    ok('okno podpisu, wybór sposobu: chmurki nie ma', !(await widac(p)));
    await p.click('[data-sposob="gov"]'); await p.waitForTimeout(600);
    ok('po wyborze „elektronicznie”, przed pobraniem dokumentów (przycisk „Otwórz gov.pl” jeszcze nieaktywny): chmurki nie ma', !(await widac(p)) && (await p.locator('a#otworz-gov').count()) === 0);
    await Promise.all([p.waitForEvent('download', { timeout: 60000 }).catch(() => {}), p.click('[data-akcja="pobierz-do-podpisu"]')]); await p.waitForSelector('a#otworz-gov', { timeout: 60000 }); await p.waitForTimeout(1200);
    ok('po pobraniu dokumentów, gdy „Otwórz gov.pl” jest aktywny: chmurka jest widoczna, z trzema krokami (bez folderu krok 2 każe wgrać pliki), teraz krok 1 (podpisz na gov.pl)', await widac(p) && /wgraj/.test(await p.locator('#chm-podpis li[data-k="2"]').textContent()) && (await p.locator('#chm-podpis .chm-kroki li').count()) === 3 && (await p.locator('#chm-podpis li.teraz').getAttribute('data-k')) === '1');
    const g = await p.evaluate(() => { const c = document.querySelector('#chm-podpis').getBoundingClientRect(), b = document.querySelector('#otworz-gov').getBoundingClientRect(), al = (getComputedStyle(document.querySelector('#chm-podpis')).backgroundColor.match(/[\d.]+/g) || []).map(Number)[3]; return { c: [c.left, c.top, c.right, c.bottom].map(Math.round), vw: innerWidth, vh: innerHeight, strona: document.querySelector('#chm-podpis').dataset.strona, naPrzycisku: !(c.right <= b.left || c.left >= b.right || c.bottom <= b.top || c.top >= b.bottom), blisko: Math.abs((c.top + c.bottom) / 2 - (b.top + b.bottom) / 2) < 40, al }; });
    ok('chmurka stoi obok przycisku (z prawej, na jego wysokości), w całości w oknie, nie zasłania go, tło prawie nieprzezroczyste', g.strona === 'prawo' && g.blisko && g.c[0] >= 0 && g.c[2] <= g.vw && g.c[1] >= 0 && g.c[3] <= g.vh && !g.naPrzycisku && g.al >= .9, JSON.stringify(g));
    await p.evaluate(() => document.querySelector('#otworz-gov').addEventListener('click', e => e.preventDefault(), { capture: false, once: false }));      // bez otwierania prawdziwej karty gov.pl
    await p.click('#otworz-gov'); await p.waitForTimeout(500);
    ok('po kliknięciu „Otwórz gov.pl” podświetla się krok 2 (wróć i wgraj), krok 1 jest zrobiony', (await p.locator('#chm-podpis li.teraz').getAttribute('data-k')) === '2' && await p.locator('#chm-podpis li[data-k="1"].zrobione').count() === 1);
    await p.click('#chm-podpis .chm-x'); await p.waitForTimeout(300);
    ok('✕ chowa chmurkę i zapamiętuje to dla tego miesiąca', !(await widac(p)) && /^\d{4}-\d{2}$/.test(await p.evaluate(() => localStorage.getItem('pmt-ui-chmurka-podpis'))));
    await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 });
    await p.click('#podpisz'); await p.waitForSelector('a#otworz-gov', { timeout: 30000 }); await p.waitForTimeout(800);
    ok('po ponownym otwarciu okna schowana chmurka nie wraca', !(await widac(p)));
    ok('zamknięte okno: chmurki nie ma', await (async () => { await p.keyboard.press('Escape'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached', timeout: 20000 }); return !(await widac(p)); })());
    console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1; await t.zamknij();
  }
  {
    /* tryb z folderem (Chrome, Edge): program obserwuje folder i sam wczytuje podpisane pliki — krok 2 nie każe niczego wgrywać */
    const t = await otworz({ w: 1440, h: 900, folder: true, chmurka: true, widokPodpisu: 'asystent', pocztaDomyslna: null }), p = t.p;
    await p.goto(t.adres + '/index.html'); await p.waitForSelector('#arkusz-tlo.otwarty', { timeout: 120000 });
    await p.fill('#d-imie', 'Jan Testowy'); await p.fill('#d-pesel', '90010112349'); await wpiszAdres(p, 'ul. Testowa 1, 00-001 Warszawa');
    await p.click('#zapisz-dane'); await p.waitForSelector('#arkusz-tlo:not(.otwarty)', { state: 'attached' }); await p.waitForTimeout(3000);
    await p.fill('#kwota-in', '5000'); await p.press('#kwota-in', 'Enter'); await p.waitForTimeout(1200);
    await generuj(p); await p.waitForTimeout(3000);
    await p.click('#podpisz'); await p.waitForSelector('#asystent [data-akcja="folder-wskaz"]', { timeout: 30000 });
    ok('folder: przed wskazaniem folderu chmurki nie ma', !(await widac(p)));
    await p.click('#asystent [data-akcja="folder-wskaz"]'); await p.waitForSelector('#asystent .as-wybor', { timeout: 40000 }); await p.click('#asystent [data-sposob="gov"]');
    await p.waitForSelector('a#otworz-gov', { timeout: 40000 }); await p.waitForTimeout(1500);
    const k2 = await p.locator('#chm-podpis li[data-k="2"]').textContent();
    ok('folder: chmurka przy „Otwórz gov.pl” jest, a jej krok 2 mówi „wczytaj podpisane pliki — jedno kliknięcie, resztę zrobię sam” (nie każe ich wgrywać)', await widac(p) && /resztę zrobię sam/.test(k2) && /jedno kliknięcie/.test(k2) && !/wgraj/i.test(k2), JSON.stringify(k2));
    console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1; await t.zamknij();
  }
  {
    const t = await przygotuj({ w: 390, h: 844, mobile: true }), p = t.p;
    await p.click('#podpisz'); await p.waitForSelector('#asystent', { timeout: 30000 }); await p.waitForTimeout(600);
    const gov = p.locator('[data-sposob="gov"]'); if (await gov.count()) await gov.click(); await p.waitForTimeout(600);
    await Promise.all([p.waitForEvent('download', { timeout: 60000 }).catch(() => {}), p.click('[data-akcja="pobierz-do-podpisu"]')]); await p.waitForSelector('a#otworz-gov', { timeout: 60000 }); await p.waitForTimeout(1200);
    ok('telefon: „Otwórz gov.pl” jest aktywny, ale chmurki nie ma (karta pod spodem pokazuje te same kroki, a chmurka zasłaniałaby przyciski)', !(await widac(p)));
    console.log('  błędy konsoli:', JSON.stringify(t.bledy.slice(0, 3))); if (t.bledy.length) kod = 1; await t.zamknij();
  }
  console.log('KONIEC kod=' + kod); process.exit(kod);
})().catch(e => { console.error(e); process.exit(1); });
