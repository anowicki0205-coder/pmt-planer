// PMT Planer (web) — rysunki do przewodnika krok po kroku (js/przewodnik.js, js/podpis.js): okno wyboru folderu z numerami miejsc do kliknięcia, dymek zgody przeglądarki, miejsce na podpis długopisem
// i kafelki dokumentów. Sam HTML/CSS i SVG w linii (bez plików graficznych): ostre na każdym ekranie, działa bez internetu. Teksty na rysunkach są takie, jak w polskim Windows.
const FOLDER = '<svg viewBox="0 0 48 40" aria-hidden="true"><path d="M4 8a4 4 0 0 1 4-4h10l5 5h17a4 4 0 0 1 4 4v3H4z" fill="#E9A93A"/><path d="M4 14h40v18a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z" fill="#FFCF63"/></svg>';

/** Okno „Wybierz folder”, które otworzy przeglądarka: 1 Pulpit → 2 Nowy folder → 3 zaznaczony „delegacje” i „Wybierz folder”. Kliknięcie w rysunek otwiera prawdziwe okno (klikanie w obrazek to częsty odruch). */
export const rysunekOknaFolderu = nazwa => `<div class="ry"><button type="button" class="ry-okno" data-akcja="folder-wskaz" aria-label="Wskaż folder — otwiera okno wyboru folderu"><span class="ry-w" aria-hidden="true">
  <span class="ry-pasek">Wybierz folder<i>✕</i></span>
  <span class="ry-narz"><span>Organizuj ▾</span><span class="ry-cel" data-nr="2">Nowy folder</span></span>
  <span class="ry-srodek"><span class="ry-boki"><span class="ry-cel akt" data-nr="1">Pulpit</span><span>Pobrane</span><span>Dokumenty</span></span>
    <span class="ry-pliki"><span class="ry-folder akt">${FOLDER}<em>${nazwa}</em></span><span class="ry-folder blady">${FOLDER}<em>inny folder</em></span></span></span>
  <span class="ry-dol"><span class="ry-pole">Folder: <b>${nazwa}</b></span><span class="ry-cel ry-ok" data-nr="3">Wybierz folder</span><span class="ry-anuluj">Anuluj</span></span>
</span></button><small class="ry-podpis">Tak będzie wyglądać okno, które się otworzy</small></div>`;

/** Dymek przeglądarki z pytaniem o zgodę na folder: wyróżniona odpowiedź, po której pytanie już nie wraca. */
export const rysunekZgody = () => `<div class="ry"><div class="ry-okno ry-zgoda" aria-hidden="true"><span class="ry-w"><span class="ry-pytanie">Zezwolić tej witrynie na edycję plików?</span><span class="ry-odp">Zezwól tym razem</span><span class="ry-odp ry-cel akt" data-nr="2">Zezwalaj przy każdej wizycie</span><span class="ry-odp">Nie zezwalaj</span></span></div><small class="ry-podpis">Tak mniej więcej wygląda pytanie przeglądarki</small></div>`;

/** Kartka z zaznaczonym miejscem „podpis pracownika”. */
export const rysunekPodpisu = () => `<div class="ry ry-kartka" aria-hidden="true"><svg viewBox="0 0 170 190"><rect x="12" y="8" width="146" height="174" rx="8" fill="#fff" stroke="#C9C1F5" stroke-width="1.6"/><g fill="#DDD8F6"><rect x="28" y="26" width="74" height="8" rx="4"/><rect x="28" y="46" width="114" height="5" rx="2.5"/><rect x="28" y="58" width="102" height="5" rx="2.5"/><rect x="28" y="70" width="110" height="5" rx="2.5"/><rect x="28" y="82" width="86" height="5" rx="2.5"/></g>
  <rect x="62" y="106" width="86" height="50" rx="10" fill="#EFEAFF" stroke="#7A3FE0" stroke-width="2" stroke-dasharray="5 4"/><path d="M74 136c6-18 14-20 12-6s6 8 10-2 8-8 7 2 7 6 12-1 8-3 14-3" fill="none" stroke="#2A1180" stroke-width="2.6" stroke-linecap="round"/><text x="105" y="170" text-anchor="middle" font-size="9.5" font-weight="700" fill="#4A1FB8">podpis pracownika</text></svg></div>`;

/** Kafelki poleceń (01, 02…): od razu widać, które podpisać w tej turze, które są gotowe, a które wymagają uwagi. dok: [{ nr, tytul, stan: czeka|trwa|ok|uwaga|zle, teraz }]. */
const OPIS = { trwa: 'sprawdzam', ok: 'podpisane', uwaga: 'sprawdź', zle: 'popraw' };
export const kafelkiDokumentow = dok => `<ul class="as-doki" aria-label="Stan poleceń">${dok.map(d => { const o = OPIS[d.stan] || (d.teraz ? 'do podpisu' : 'potem'); return `<li class="d-${d.stan}${d.teraz ? ' teraz' : ''}" title="${d.tytul}: ${o}"><b>${d.stan === 'ok' ? '✓' : d.nr}</b><small>${d.stan === 'ok' ? d.nr : o}</small></li>`; }).join('')}</ul>`;
