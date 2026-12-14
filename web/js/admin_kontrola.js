// PMT Planer (web) — PANEL ADMINISTRATORA: rozpoznanie plików z paczek pracowników, kompletność, podpisy i paczka dla księgowości.
// Pliki z paczki mają nazwy nadane przez aplikację pracownika (js/podpis.js docelowe()): „delegacja_NN_Imie_Nazwisko_miesiac_RRRRr[_strNN].pdf|.jpg|.pdf.xades”
// i „rozliczenie_wydatkow_Imie_Nazwisko_miesiac_RRRRr…”. Z nazwy bierzemy osobę, miesiąc i dokument; kompletność = delegacje od 01 bez przerw + rozliczenie wydatków.
// Część czysta (rozpoznajPlik, grupuj, kompletnosc, plikiDlaKsiegowosci) działa w Node — sprawdza ją testy/admin_kontrola_test.js; ocena podpisów korzysta z modułów przeglądarki.

export const MIESIACE = ['styczen', 'luty', 'marzec', 'kwiecien', 'maj', 'czerwiec', 'lipiec', 'sierpien', 'wrzesien', 'pazdziernik', 'listopad', 'grudzien'];
export const MIESIACE_PL = ['styczeń', 'luty', 'marzec', 'kwiecień', 'maj', 'czerwiec', 'lipiec', 'sierpień', 'wrzesień', 'październik', 'listopad', 'grudzień'];
export const bezOgonkow = t => String(t).normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ł/g, 'l').replace(/Ł/g, 'L');
const WZOR = new RegExp('^(delegacja_(\\d{1,3})|rozliczenie_wydatkow)_(.+?)_(' + MIESIACE.join('|') + ')_(\\d{4})r(?:_str(\\d{1,3}))?(?:_(\\d{1,2}))?(\\.pdf\\.xades|\\.pdf\\.[a-z0-9]{2,8}|\\.pdf|\\.jpe?g|\\.png|\\.webp|\\.heic|\\.heif|\\.tiff?|\\.bmp|\\.gif)$', 'i');
export const OBRAZ = /\.(jpe?g|png|webp|heic|heif|tiff?|bmp|gif)$/i;

/** Nazwa pliku → { osoba ('Jan Kowalski'), plikOsoby ('Jan_Kowalski'), mies (1–12), rok, dok ('d01' | 'rozl'), nr (numer delegacji albo null), strona, rodzaj ('pdf'|'xades'|'podpis'|'obraz'), baza } albo null. */
export function rozpoznajPlik(nazwa) {
  const m = WZOR.exec(bezOgonkow(String(nazwa || '').trim()));
  if (!m) return null;
  const nr = m[2] ? parseInt(m[2], 10) : null, ext = m[8].toLowerCase(), mies = MIESIACE.indexOf(m[4].toLowerCase()) + 1;
  const plikOsoby = m[3], rodzaj = ext === '.pdf' ? 'pdf' : ext === '.pdf.xades' ? 'xades' : /^\.pdf\./.test(ext) ? 'podpis' : 'obraz';
  const baza = `${nr ? 'delegacja_' + String(nr).padStart(2, '0') : 'rozliczenie_wydatkow'}_${plikOsoby}_${MIESIACE[mies - 1]}_${m[5]}r`;
  return { osoba: plikOsoby.replace(/_+/g, ' ').trim(), plikOsoby, mies, rok: parseInt(m[5], 10), dok: nr ? 'd' + String(nr).padStart(2, '0') : 'rozl', nr, strona: m[6] ? parseInt(m[6], 10) : 0, kopia: m[7] ? parseInt(m[7], 10) : 0, rodzaj, rozszerzenie: ext, baza };
}

const kluczOsoby = r => `${r.plikOsoby.toLowerCase()}|${r.rok}|${String(r.mies).padStart(2, '0')}`;
const rowneBajty = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

/**
 * pliki: [{ nazwa, bajty, zrodlo }] (zrodlo = nazwa paczki albo „wgrany plik”) →
 * { grupy: [{ klucz, osoba, plikOsoby, mies, rok, dokumenty: Map(dok → { dok, nr, baza, pliki: [...] }), zrodla: Set, uwagi: [] }], nierozpoznane: [{ nazwa, zrodlo }] }.
 * Ten sam plik wrzucony dwa razy (identyczna treść) liczy się raz; inna treść pod tą samą nazwą → zostaje NOWSZY (wrzucony później) i uwaga dla administratora.
 */
export function grupuj(pliki) {
  const grupy = new Map(), nierozpoznane = [];
  for (const p of pliki) {
    const r = rozpoznajPlik(p.nazwa);
    if (!r) { if (!/^(thumbs\.db|desktop\.ini)$/i.test(p.nazwa)) nierozpoznane.push({ nazwa: p.nazwa, zrodlo: p.zrodlo }); continue; }
    const k = kluczOsoby(r);
    if (!grupy.has(k)) grupy.set(k, { klucz: k, osoba: r.osoba, plikOsoby: r.plikOsoby, mies: r.mies, rok: r.rok, dokumenty: new Map(), zrodla: new Set(), uwagi: [] });
    const g = grupy.get(k); g.zrodla.add(p.zrodlo || 'wgrany plik');
    if (!g.dokumenty.has(r.dok)) g.dokumenty.set(r.dok, { dok: r.dok, nr: r.nr, baza: r.baza, pliki: [] });
    const d = g.dokumenty.get(r.dok), nazwaN = bezOgonkow(p.nazwa).toLowerCase(), byl = d.pliki.findIndex(x => bezOgonkow(x.nazwa).toLowerCase() === nazwaN);
    const wpis = { nazwa: p.nazwa, bajty: p.bajty, zrodlo: p.zrodlo, ...r };
    if (byl >= 0) {
      if (rowneBajty(d.pliki[byl].bajty, p.bajty)) continue;
      g.uwagi.push(`Plik „${p.nazwa}” był dwa razy z różną treścią — biorę wersję z „${p.zrodlo || 'wgrany plik'}” (wrzuconą później)`);
      d.pliki[byl] = wpis;
    } else d.pliki.push(wpis);
  }
  for (const g of grupy.values()) for (const d of g.dokumenty.values()) d.pliki.sort((a, b) => a.strona - b.strona || a.kopia - b.kopia || a.nazwa.localeCompare(b.nazwa));
  const lista = [...grupy.values()].sort((a, b) => a.rok - b.rok || a.mies - b.mies || a.osoba.localeCompare(b.osoba, 'pl'));
  for (const g of lista) g.dokumenty = new Map([...g.dokumenty.entries()].sort(([a], [b]) => (a === 'rozl') - (b === 'rozl') || a.localeCompare(b)));
  return { grupy: lista, nierozpoznane };
}

/** Kompletność zestawu jednej osoby za miesiąc: delegacje od 01 bez przerw i rozliczenie wydatków. → { ok, delegacji, brakujace: ['delegacja 02', …], rozliczenie: bool, opis } */
export function kompletnosc(g) {
  const nry = [...g.dokumenty.values()].filter(d => d.nr).map(d => d.nr).sort((a, b) => a - b);
  const maks = nry.length ? nry[nry.length - 1] : 0, brakujace = [];
  for (let n = 1; n <= maks; n++) if (!nry.includes(n)) brakujace.push('delegacja ' + String(n).padStart(2, '0'));
  const rozliczenie = g.dokumenty.has('rozl');
  if (!maks) brakujace.unshift('delegacje (żadnej nie ma)');
  if (!rozliczenie) brakujace.push('rozliczenie wydatków');
  const ok = !brakujace.length;
  return { ok, delegacji: nry.length, brakujace, rozliczenie, opis: ok ? `Komplet: ${nry.length} ${odmiana(nry.length, 'delegacja', 'delegacje', 'delegacji')} i rozliczenie wydatków` : 'Brakuje: ' + brakujace.join(', ') };
}

export const odmiana = (n, j, m, w) => n === 1 ? j : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? m : w;

/** Jak wygląda podpis dokumentu, z samych plików (bez czytania treści): 'xades' | 'pdf' (PDF z podpisem albo bez — rozstrzyga ocena) | 'obrazy' | 'podpis' (inny plik podpisu) | 'brak'. */
export function rodzajDokumentu(d) {
  if (d.pliki.some(p => p.rodzaj === 'xades')) return 'xades';
  if (d.pliki.some(p => p.rodzaj === 'podpis')) return 'podpis';
  if (d.pliki.some(p => p.rodzaj === 'pdf')) return 'pdf';
  if (d.pliki.some(p => p.rodzaj === 'obraz')) return 'obrazy';
  return 'brak';
}

export const nazwaPaczki = g => `Dokumenty_${g.plikOsoby}_${MIESIACE[g.mies - 1]}_${g.rok}.zip`;      // tak samo jak paczka pracownika (js/podpis.js nazwaZip)

/**
 * Pliki do paczki dla księgowości (same PDF-y; przy podpisie XAdES także plik podpisu, bez niego podpis nie istnieje).
 * pdfZObrazow: async (Uint8Array[]) → Uint8Array (w przeglądarce js/pdf_z_obrazow.js). → { pliki: [{ nazwa, bajty }], zmiany: ['delegacja_02…: 2 zdjęcia → PDF', …] }
 */
export async function plikiDlaKsiegowosci(g, pdfZObrazow) {
  const pliki = [], zmiany = [];
  for (const d of g.dokumenty.values()) {
    const pdfy = d.pliki.filter(p => p.rodzaj === 'pdf'), obrazy = d.pliki.filter(p => p.rodzaj === 'obraz'), podpisy = d.pliki.filter(p => p.rodzaj === 'xades' || p.rodzaj === 'podpis');
    if (pdfy.length) pliki.push({ nazwa: d.baza + '.pdf', bajty: pdfy[pdfy.length - 1].bajty });
    for (const s of podpisy) pliki.push({ nazwa: d.baza + s.rozszerzenie, bajty: s.bajty });
    if (obrazy.length) {
      const nazwa = d.baza + (pdfy.length ? '_skan' : '') + '.pdf';
      pliki.push({ nazwa, bajty: await pdfZObrazow(obrazy.map(o => o.bajty)) });
      zmiany.push(`${d.baza}: ${obrazy.length} ${odmiana(obrazy.length, 'zdjęcie', 'zdjęcia', 'zdjęć')} → ${nazwa}`);
    }
  }
  return { pliki, zmiany };
}
