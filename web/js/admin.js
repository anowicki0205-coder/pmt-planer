// PMT Planer (web) — PANEL ADMINISTRATORA (admin.html). Administrator wrzuca załączniki z maili pracowników (zahasłowane paczki ZIP, PDF-y, skany, zdjęcia);
// panel rozpakowuje paczki hasłem z zakładki „Ustawienia”, układa dokumenty po osobie i miesiącu, sprawdza kompletność i podpisy, zamienia zdjęcia na PDF
// i składa dla każdej osoby zahasłowaną paczkę dla księgowości (to samo hasło i ten sam szyfr co paczki pracowników).
// WSZYSTKO W PRZEGLĄDARCE: żaden dokument ani hasło nie wychodzi z komputera (strona nie łączy się z żadnym serwerem). Hasło jest tylko w pamięci karty.
import { rozpakujZHaslem, zipZaszyfrowany } from './zip_odczyt.js';
import { grupuj, kompletnosc, rodzajDokumentu, plikiDlaKsiegowosci, nazwaPaczki, MIESIACE_PL, odmiana } from './admin_kontrola.js';
import { pdfZObrazow } from './pdf_z_obrazow.js';
import { podpisyWPdf, ocenPodpisElektroniczny } from './weryfikacja.js';
import { maObrazy } from './pdf_strony.js';
import { stronyZeSkanu } from './podpis_reczny.js';
import { zipujKlasycznie, hasloZgodneZEksploratorem } from './zipklasyczny.js';
import { zipujAes } from './zipaes.js';
import { wpisyZUpuszczenia, przejdzWpisy } from './upuszczanie.js';

const $ = (s, r = document) => r.querySelector(s);
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const miesiac = g => { const m = MIESIACE_PL[g.mies - 1]; return m.charAt(0).toUpperCase() + m.slice(1) + ' ' + g.rok; };

const stan = {
  haslo: '',
  pliki: [],            // [{ nazwa, bajty, zrodlo }] — rozpakowane i wgrane
  paczki: [],           // [{ nazwa, bajty, stan: 'ok'|'haslo'|'blad', opis, szyfr }]
  szyfrOsoby: new Map(), // klucz grupy → 'klasyczny' | 'aes' (jak przyszła paczka pracownika)
  oceny: new Map(),     // klucz dokumentu (grupa|dok|odcisk plików) → ocena
  potwierdzone: new Set(),
  gotowe: new Map(),    // klucz grupy → { nazwa, blob, zmiany }
};

/* ---------------------------------- wejście ---------------------------------- */
async function dodajPliki(lista) {
  for (const f of lista) {
    const bajty = new Uint8Array(await f.arrayBuffer());
    if (/\.zip$/i.test(f.name)) stan.paczki.push({ nazwa: f.name, bajty, stan: 'czeka', opis: '' });
    else stan.pliki.push({ nazwa: f.name, bajty, zrodlo: 'wgrany plik' });
  }
  await rozpakuj();
}
async function rozpakuj() {
  for (const p of stan.paczki) {
    if (p.stan === 'ok') continue;
    if (zipZaszyfrowany(p.bajty) && !stan.haslo) { p.stan = 'haslo'; p.opis = 'Paczka jest zahasłowana — wpisz hasło paczek u góry'; continue; }
    try {
      const w = await rozpakujZHaslem(p.bajty, stan.haslo);
      p.stan = 'ok'; p.szyfr = w.szyfr; p.opis = `${w.pliki.length} ${odmiana(w.pliki.length, 'plik', 'pliki', 'plików')}${w.szyfr !== 'brak' ? ', zahasłowana' : ''}`;
      for (const x of w.pliki) stan.pliki.push({ nazwa: x.nazwa, bajty: x.bajty, zrodlo: p.nazwa, szyfr: w.szyfr });
    } catch (e) {
      if (e.haslo) { p.stan = 'haslo'; p.opis = stan.haslo ? 'Złe hasło — ta paczka ma inne hasło (np. sprzed zmiany w „Ustawieniach”). Wpisz właściwe u góry' : e.message; }
      else { p.stan = 'blad'; p.opis = e.message || String(e); }
    }
  }
  pokaz();
}

/* ---------------------------------- ocena podpisów ---------------------------------- */
const odcisk = d => d.pliki.map(p => p.nazwa + ':' + p.bajty.length).join('|');
const kluczDok = (g, d) => `${g.klucz}|${d.dok}|${odcisk(d)}`;
async function podgladDolu(bm) {
  const w = 640, s = w / bm.width, h = Math.round(bm.height * s), y0 = Math.round(h * 0.45);
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h - y0;
  const cx = cv.getContext('2d'); cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height); cx.drawImage(bm, 0, -y0, w, h);
  return cv.toDataURL('image/jpeg', 0.8);
}
async function ocenOdreczny(d, wymagany) {
  const strony = []; let powod = '';
  for (const p of d.pliki.filter(x => x.rodzaj === 'obraz' || x.rodzaj === 'pdf')) { const s = await stronyZeSkanu(p.bajty, p.nazwa); strony.push(...s.strony); if (s.powod) powod = s.powod; }
  if (!strony.length) return { stan: 'uwaga', metoda: 'skan', tekst: (powod || 'Nie umiem odczytać obrazu') + ' — otwórz plik i obejrzyj go sam', reczny: true };
  const podglad = await podgladDolu(strony[strony.length - 1]);
  if (!wymagany) return { stan: 'ok', metoda: 'skan', tekst: `Skan (${strony.length} ${odmiana(strony.length, 'strona', 'strony', 'stron')}) — rozliczenie wydatków nie wymaga podpisu`, podglad };
  return { stan: 'uwaga', metoda: 'odręczny', tekst: `Podpis odręczny na skanie (${strony.length} ${odmiana(strony.length, 'strona', 'strony', 'stron')}). Aplikacja pracownika sprawdziła go przy wysyłce — obejrzyj dół ostatniej strony i potwierdź`, podglad, reczny: true };
}
async function ocenDokument(g, d) {
  const wymagany = d.dok !== 'rozl', rodzaj = rodzajDokumentu(d);
  const pdf = d.pliki.filter(p => p.rodzaj === 'pdf').pop();
  if (rodzaj === 'xades') {
    const x = d.pliki.find(p => p.rodzaj === 'xades');
    if (!pdf) return { stan: 'zle', metoda: 'XAdES', tekst: 'Jest plik podpisu, ale brakuje samego dokumentu PDF' };
    const o = await ocenPodpisElektroniczny({ xades: new TextDecoder().decode(x.bajty), oryginal: pdf.bajty, imie: g.osoba, pesel: null });
    return zElektronicznego(o, 'XAdES');
  }
  if (rodzaj === 'podpis') return { stan: 'uwaga', metoda: 'inny plik podpisu', tekst: 'Podpis w osobnym pliku, którego nie umiem sprawdzić — sprawdź go w programie, którym podpisano' };
  if (rodzaj === 'pdf' && !d.pliki.some(p => p.rodzaj === 'obraz')) {
    if (podpisyWPdf(pdf.bajty).length) return zElektronicznego(await ocenPodpisElektroniczny({ bajty: pdf.bajty, imie: g.osoba, pesel: null }), 'PAdES');
    if (maObrazy(pdf.bajty)) return ocenOdreczny(d, wymagany);
    return wymagany ? { stan: 'zle', metoda: 'brak', tekst: 'PDF bez podpisu elektronicznego i bez skanu — dokument nie jest podpisany' } : { stan: 'ok', metoda: 'bez podpisu', tekst: 'Rozliczenie wydatków nie wymaga podpisu (plik z aplikacji)' };
  }
  if (rodzaj === 'obrazy' || rodzaj === 'pdf') return ocenOdreczny(d, wymagany);
  return { stan: 'zle', metoda: 'brak', tekst: 'Brak pliku dokumentu' };
}
function zElektronicznego(o, metoda) {
  const glowna = o.kontrole.find(c => c.stan === 'zle') || o.kontrole.find(c => c.stan === 'uwaga') || o.kontrole.find(c => c.id === 'osoba') || o.kontrole[0];
  const kto = o.sygnatariusz && !(glowna && glowna.tekst.includes(o.sygnatariusz)) ? ` · ${o.sygnatariusz}` : '';
  return { stan: o.stan, metoda: (o.kontrole.some(c => c.id === 'pieczec') ? 'podpis zaufany' : 'podpis elektroniczny') + ` (${metoda})`, tekst: (glowna ? glowna.tekst : '') + kto, kontrole: o.kontrole, reczny: o.stan === 'uwaga' };
}
let oceniam = false;
async function ocenWszystko(grupy) {
  if (oceniam) return; oceniam = true;
  try {
    for (const g of grupy) for (const d of g.dokumenty.values()) {
      const k = kluczDok(g, d); if (stan.oceny.has(k)) continue;
      stan.oceny.set(k, { stan: 'czeka', tekst: 'Sprawdzam…' }); rysuj();
      try { stan.oceny.set(k, await ocenDokument(g, d)); } catch (e) { console.error('ocena', e); stan.oceny.set(k, { stan: 'uwaga', metoda: '?', tekst: 'Nie udało się sprawdzić: ' + (e.message || e), reczny: true }); }
      rysuj();
    }
  } finally { oceniam = false; }
  if (aktualneGrupy().some(g => [...g.dokumenty.values()].some(d => !stan.oceny.has(kluczDok(g, d))))) ocenWszystko(aktualneGrupy());
}
const ocenaDok = (g, d) => { const o = stan.oceny.get(kluczDok(g, d)) || { stan: 'czeka', tekst: 'Sprawdzam…' }; return o.reczny && stan.potwierdzone.has(kluczDok(g, d)) ? Object.assign({}, o, { stan: 'ok', potwierdzony: true }) : o; };

/* ---------------------------------- paczka dla księgowości ---------------------------------- */
async function przygotuj(g) {
  if (!stan.haslo) { komunikat('Wpisz hasło paczek u góry — paczka dla księgowości dostaje to samo hasło co paczki pracowników', true); $('#haslo').focus(); return; }
  const szyfr = stan.szyfrOsoby.get(g.klucz) === 'aes' ? 'aes' : 'klasyczny';
  if (szyfr === 'klasyczny' && !hasloZgodneZEksploratorem(stan.haslo)) { komunikat('Hasło ma polskie albo inne znaki spoza ASCII — Eksplorator Windows nie otworzyłby paczki. Zmień hasło w „Ustawieniach” (bez polskich liter)', true); return; }
  const { pliki, zmiany } = await plikiDlaKsiegowosci(g, pdfZObrazow);
  const blob = szyfr === 'aes' ? zipujAes(pliki, stan.haslo) : await zipujKlasycznie(pliki, stan.haslo);
  const nazwa = nazwaPaczki(g); stan.gotowe.set(g.klucz, { nazwa, blob, zmiany, liczba: pliki.length, szyfr });
  pobierz(blob, nazwa); rysuj();
}
function pobierz(blob, nazwa) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = nazwa; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000); }
function otworz(bajty, nazwa) { const typ = /\.pdf$/i.test(nazwa) ? 'application/pdf' : /\.png$/i.test(nazwa) ? 'image/png' : /\.xades$|\.xml$/i.test(nazwa) ? 'text/xml' : 'image/jpeg'; window.open(URL.createObjectURL(new Blob([bajty], { type: typ })), '_blank', 'noopener'); }

/* ---------------------------------- widok ---------------------------------- */
let grupyTeraz = [], nierozpoznaneTeraz = [];
const aktualneGrupy = () => grupyTeraz;
function pokaz() {
  const { grupy, nierozpoznane } = grupuj(stan.pliki); grupyTeraz = grupy; nierozpoznaneTeraz = nierozpoznane;
  for (const g of grupy) { const s = stan.pliki.find(p => p.szyfr && p.szyfr !== 'brak' && g.zrodla.has(p.zrodlo)); if (s) stan.szyfrOsoby.set(g.klucz, s.szyfr); }
  rysuj(); ocenWszystko(grupy);
}
const IKONA = { ok: '✓', uwaga: '!', zle: '✕', czeka: '…' };
const NAZWA_DOK = d => d.dok === 'rozl' ? 'Rozliczenie wydatków' : 'Delegacja ' + String(d.nr).padStart(2, '0');
function stanGrupy(g) {
  const k = kompletnosc(g), oc = [...g.dokumenty.values()].map(d => ocenaDok(g, d));
  const czeka = oc.some(o => o.stan === 'czeka'), zle = oc.filter(o => o.stan === 'zle').length, uwaga = oc.filter(o => o.stan === 'uwaga').length;
  return { k, czeka, zle, uwaga, gotowa: k.ok && !czeka && !zle && !uwaga };
}
function rysuj() {
  const paczki = $('#paczki'), lista = $('#osoby');
  paczki.innerHTML = stan.paczki.map(p => `<li class="pz ${p.stan}"><span class="pz-n">${esc(p.nazwa)}</span><span class="pz-o">${esc(p.opis || 'Rozpakowuję…')}</span></li>`).join('');
  $('#sekcja-paczki').hidden = !stan.paczki.length;
  const sz = grupyTeraz.map(stanGrupy), ileGot = sz.filter(s => s.gotowa).length;
  $('#podsumowanie').innerHTML = grupyTeraz.length ? `<b>${grupyTeraz.length}</b> ${odmiana(grupyTeraz.length, 'zestaw', 'zestawy', 'zestawów')} (osoba + miesiąc) · gotowych do wysłania: <b>${ileGot}</b>` : '';
  $('#wszystkie').hidden = ileGot < 2;
  lista.innerHTML = grupyTeraz.map((g, gi) => {
    const s = sz[gi], got = stan.gotowe.get(g.klucz);
    const wiersze = [...g.dokumenty.values()].map(d => {
      const o = ocenaDok(g, d), kd = kluczDok(g, d);
      return `<li class="dok ${o.stan}">
        <span class="ik" aria-hidden="true">${IKONA[o.stan] || '?'}</span>
        <span class="dn">${NAZWA_DOK(d)}<small>${esc(o.metoda || '')}</small></span>
        <span class="dt">${esc(o.potwierdzony ? 'Podpis potwierdzony przez Ciebie' : o.tekst)}</span>
        <span class="da">${d.pliki.map((p, pi) => `<button class="maly" data-otworz="${gi}|${esc(d.dok)}|${pi}" title="${esc(p.nazwa)}">${esc(p.rodzaj === 'obraz' ? (p.strona ? 'str. ' + p.strona : 'zdjęcie') : p.rodzaj === 'xades' ? 'podpis .xades' : 'PDF')}</button>`).join('')}
          ${o.reczny && !o.potwierdzony ? `<button class="maly potw" data-potwierdz="${esc(kd)}">Potwierdź podpis</button>` : ''}${o.potwierdzony ? `<button class="maly" data-cofnij="${esc(kd)}">Cofnij</button>` : ''}</span>
        ${o.podglad && (o.reczny || d.dok === 'rozl') ? `<img class="pg" alt="Dół ostatniej strony skanu" src="${o.podglad}">` : ''}
      </li>`;
    }).join('');
    const przycisk = got ? `<button class="glowny" data-przygotuj="${gi}">Pobierz ponownie</button>` : s.gotowa ? `<button class="glowny" data-przygotuj="${gi}">Przygotuj paczkę dla księgowości</button>` : `<button class="drugi" data-przygotuj="${gi}" data-mimo="1">Przygotuj mimo uwag</button>`;
    return `<section class="osoba ${s.gotowa ? 'gotowa' : s.zle || !s.k.ok ? 'zle' : 'uwaga'}">
      <header><h3>${esc(g.osoba)} <span>${miesiac(g)}</span></h3><p class="komplet ${s.k.ok ? 'ok' : 'zle'}">${esc(s.k.opis)}</p></header>
      <ul class="doki">${wiersze}</ul>
      ${g.uwagi.length ? `<p class="uwagi">${g.uwagi.map(esc).join('<br>')}</p>` : ''}
      <footer><span class="zr">Z: ${[...g.zrodla].map(esc).join(', ')}</span>${przycisk}</footer>
      ${got ? `<p class="got">✓ Zapisano <b>${esc(got.nazwa)}</b> (${got.liczba} ${odmiana(got.liczba, 'plik', 'pliki', 'plików')}, ${got.szyfr === 'aes' ? 'AES-256' : 'zahasłowana jak paczki pracowników'})${got.zmiany.length ? ' · zamienione na PDF: ' + got.zmiany.map(esc).join('; ') : ''}</p>` : ''}
    </section>`;
  }).join('');
  $('#nierozpoznane').innerHTML = nierozpoznaneTeraz.length ? `<h2>Nie rozpoznaję tych plików</h2><p>Nazwa nie pochodzi z aplikacji (np. zdjęcie zrobione telefonem). Wgraj je pracownikowi do aplikacji albo zmień nazwę na nazwę dokumentu, np. <code>delegacja_01_Imie_Nazwisko_listopad_2026r.jpg</code>.</p><ul>${nierozpoznaneTeraz.map(n => `<li>${esc(n.nazwa)} <small>(${esc(n.zrodlo)})</small></li>`).join('')}</ul>` : '';
  $('#pusto').hidden = !!(grupyTeraz.length || stan.paczki.length || nierozpoznaneTeraz.length);
}
let zegarK = null;
function komunikat(t, zle = false) { const k = $('#komunikat'); k.textContent = t; k.className = zle ? 'zle' : ''; k.hidden = false; clearTimeout(zegarK); zegarK = setTimeout(() => { k.hidden = true; }, 9000); }

/* ---------------------------------- zdarzenia ---------------------------------- */
/* Panel otwiera się w aplikacji (menu konta → „Panel administratora”, tylko konta z listy „administratorzy”). Aplikacja pobiera hasło paczek z serwera
   i przekazuje je tu (postMessage z tej samej strony). Otwarty wprost pod adresem panel podpowiada, żeby wejść przez aplikację, ale działa z ręcznie wpisanym hasłem. */
const wAplikacji = window.parent !== window;
function przyjmijHaslo(e) {
  if (e.origin !== location.origin || e.source !== window.parent || !e.data || e.data.typ !== 'pmt-haslo') return;
  const h = $('#haslo'), info = $('#haslo-info');
  if (typeof e.data.haslo === 'string' && e.data.haslo) {
    h.value = e.data.haslo; h.dispatchEvent(new Event('change'));
    info.textContent = 'Hasło pobrane z arkusza (zakładka „Ustawienia”).'; info.className = 'haslo-info ok';
  } else { info.textContent = (e.data.komunikat || 'Nie udało się pobrać hasła paczek') + ' — możesz wpisać je ręcznie.'; info.className = 'haslo-info zle'; }
}
function start() {
  const strefa = $('#strefa'), wybor = $('#wybor');
  document.documentElement.classList.toggle('w-aplikacji', wAplikacji);
  if (wAplikacji) window.addEventListener('message', przyjmijHaslo);
  else { const info = $('#haslo-info'); info.textContent = 'Najwygodniej otworzyć panel z aplikacji: menu konta → „Panel administratora” (hasło wpisze się samo).'; info.className = 'haslo-info'; }
  $('#haslo').addEventListener('change', e => { stan.haslo = e.target.value; for (const p of stan.paczki) if (p.stan === 'haslo') p.stan = 'czeka'; rozpakuj(); });
  $('#haslo').addEventListener('keydown', e => { if (e.key === 'Enter') e.target.dispatchEvent(new Event('change')); });
  $('#pokaz-haslo').addEventListener('click', () => { const h = $('#haslo'); h.type = h.type === 'password' ? 'text' : 'password'; });
  wybor.addEventListener('change', async () => { await dodajPliki([...wybor.files]); wybor.value = ''; });
  strefa.addEventListener('click', e => { if (e.target === strefa || e.target.closest('.strefa-tresc')) wybor.click(); });
  strefa.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); wybor.click(); } });
  for (const t of ['dragenter', 'dragover']) document.addEventListener(t, e => { e.preventDefault(); strefa.classList.add('nad'); });
  document.addEventListener('dragleave', e => { if (!e.relatedTarget) strefa.classList.remove('nad'); });
  document.addEventListener('drop', async e => {
    e.preventDefault(); strefa.classList.remove('nad');
    const zr = wpisyZUpuszczenia(e.dataTransfer); const { pliki } = await przejdzWpisy(zr);
    await dodajPliki(pliki.map(x => x.plik));
  });
  document.addEventListener('click', async e => {
    const t = e.target.closest('button'); if (!t) return;
    if (t.dataset.otworz) { const [gi, dok, pi] = t.dataset.otworz.split('|'); const p = grupyTeraz[+gi].dokumenty.get(dok).pliki[+pi]; otworz(p.bajty, p.nazwa); }
    else if (t.dataset.potwierdz) { stan.potwierdzone.add(t.dataset.potwierdz); rysuj(); }
    else if (t.dataset.cofnij) { stan.potwierdzone.delete(t.dataset.cofnij); rysuj(); }
    else if (t.dataset.przygotuj) {
      const g = grupyTeraz[+t.dataset.przygotuj], s = stanGrupy(g);
      if (t.dataset.mimo && !confirm(`${g.osoba}, ${miesiac(g)}: ${s.k.ok ? '' : s.k.opis + '. '}${s.zle ? `${s.zle} ${odmiana(s.zle, 'dokument ma', 'dokumenty mają', 'dokumentów ma')} błąd podpisu. ` : ''}${s.uwaga ? `${s.uwaga} do obejrzenia. ` : ''}Przygotować paczkę mimo to?`)) return;
      try { t.disabled = true; await przygotuj(g); } catch (er) { console.error(er); komunikat('Nie udało się przygotować paczki: ' + (er.message || er), true); } finally { t.disabled = false; }
    } else if (t.id === 'wszystkie') { for (const g of grupyTeraz) if (stanGrupy(g).gotowa && !stan.gotowe.has(g.klucz)) { try { await przygotuj(g); } catch (er) { komunikat('Nie udało się: ' + (er.message || er), true); } } }
    else if (t.id === 'wyczysc') { if (!confirm('Usunąć z panelu wszystkie wrzucone pliki? (z dysku nic nie znika)')) return; Object.assign(stan, { pliki: [], paczki: [], oceny: new Map(), potwierdzone: new Set(), gotowe: new Map(), szyfrOsoby: new Map() }); pokaz(); }
  });
  pokaz();
}
start();
