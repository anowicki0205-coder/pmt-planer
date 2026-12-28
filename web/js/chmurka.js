// PMT Planer (web) — „Szybka instrukcja” w chmurce przy przycisku „Otwórz gov.pl” w oknie „Dokumenty do podpisu” (prośba właściciela 2.12):
// w chwili, gdy użytkownik ma przejść na gov.pl: 1) podpisz dokumenty na gov.pl, 2) wróć tu — w trybie z folderem (Chrome, Edge) program sam wczytuje i sprawdza podpisane pliki, w innych przeglądarkach trzeba je przeciągnąć na okno, 3) kliknij „Wyślij”.
// Pokazuje się, gdy przycisk „Otwórz gov.pl” jest aktywny i nic jeszcze nie wczytano (pierwsza wizyta na gov.pl w miesiącu); po kliknięciu przycisku podświetla się krok 2 (użytkownik jest już na gov.pl,
// a wracając widzi, co dalej). ✕ chowa ją do następnego miesiąca (pamięć na urządzeniu: pmt-ui-chmurka-podpis = „RRRR-MM” ukrytego miesiąca; „nigdy” = wyłączona — tak robią testy, których nie dotyczy).
// Położenie: z prawej strony przycisku jako niska wstążka (trzy kroki w rzędzie), a gdy tam brak miejsca — z lewej, nad nim albo pod nim jako karta. Na wąskim ekranie (< 700 px, telefon) jej nie ma: karta okna pokazuje te same kroki. Bez animacji (tryb spokojny).

const KLUCZ = 'pmt-ui-chmurka-podpis';
const czytaj = () => { try { return localStorage.getItem(KLUCZ) || ''; } catch (e) { return ''; } };
const zapisz = v => { try { localStorage.setItem(KLUCZ, v); } catch (e) { /* bez pamięci chmurka po prostu wróci po odświeżeniu */ } };

/* Krok 2 zależy od trybu okna: z dostępem do folderu (Chrome, Edge) program obserwuje folder, a przycisk „Wczytaj podpisane pliki z „Pobrane”” otwiera ten folder od razu (bez ręcznego szukania i wgrywania);
   w przeglądarce bez dostępu do folderów (Firefox, Safari) podpisane pliki trzeba przeciągnąć na okno albo wybrać. */
export const KROKI = [
  ['Podpisz na gov.pl', 'Profil Zaufany'],
  ['Wróć tu i wgraj podpisane pliki', 'przeciągnij je albo wybierz'],
  ['Kliknij „Wyślij”', 'resztą zajmie się program']
];
export const KROK2_FOLDER = ['Wróć tu i wczytaj podpisane pliki', 'jedno kliknięcie — resztę zrobię sam'];
export const kroki = folderowy => folderowy ? [KROKI[0], KROK2_FOLDER, KROKI[2]] : KROKI;

/** Który krok jest teraz: 0 = chmurka niepotrzebna (nie ma aktywnego „Otwórz gov.pl” albo podpisy już wczytano). */
export function biezacyKrok({ gdzieGov, podpisanych, poKliknieciu }) {
  if (!gdzieGov || podpisanych > 0) return 0;
  return poKliknieciu ? 2 : 1;
}

export function zainstalujChmurke({ doc = document, arkTlo, arkTresc, stan }) {
  const el = doc.createElement('div');
  el.className = 'chm-podpis'; el.id = 'chm-podpis'; el.hidden = true;
  el.setAttribute('role', 'note'); el.setAttribute('aria-label', 'Szybka instrukcja');
  el.innerHTML = `<i class="chm-ogon" aria-hidden="true"></i>
    <div class="chm-nag"><b>Szybka instrukcja</b><button type="button" class="chm-x" aria-label="Ukryj instrukcję do następnego miesiąca" title="Ukryj do następnego miesiąca">✕</button></div>
    <ol class="chm-kroki">${KROKI.map(([t, o], i) => `<li data-k="${i + 1}"><span class="chm-nr">${i + 1}</span><span><b>${t}</b><small>${o}</small></span></li>`).join('')}</ol>`;
  let folderowy = null;      // tryb okna ostatnio wpisany w krok 2
  doc.body.appendChild(el);
  let miesiac = '', poKliknieciu = false;

  const gov = () => { const a = arkTresc.querySelector('#otworz-gov'); return a && a.tagName === 'A' ? a : null; };

  el.querySelector('.chm-x').addEventListener('click', () => { zapisz(miesiac); el.hidden = true; const a = gov(); a && a.focus({ preventScroll: true }); });
  // klik w „Otwórz gov.pl” (otwiera nową kartę): od teraz podświetlamy krok 2 — użytkownik wraca z gov.pl i od razu widzi, co dalej
  arkTresc.addEventListener('click', e => { if (e.target.closest && e.target.closest('#otworz-gov')) { poKliknieciu = true; odswiez(); } });

  function poloz(a) {
    const b = a.getBoundingClientRect(), vw = innerWidth, vh = innerHeight, ark = (arkTresc.closest('.arkusz') || arkTresc).getBoundingClientRect();
    if (!b.width || b.bottom < ark.top + 8 || b.top > ark.bottom - 8 || b.bottom < 0 || b.top > vh) { el.classList.add('schowana'); return; }
    el.classList.remove('schowana');
    // obok przycisku jest zwykle wąski pas (nad nim lista kroków, pod nim pole wgrywania) — gdy po prawej jest dość miejsca, chmurka jest niską wstążką (trzy kroki w rzędzie), inaczej kartą z trzema wierszami
    const wolne = Math.min(ark.right - 12, vw - 8) - (b.right + 14), poziomo = wolne >= 470;
    el.classList.toggle('poziom', poziomo);
    const W = poziomo ? Math.min(620, wolne) : Math.min(300, vw - 16); el.style.width = W + 'px';
    const H = el.offsetHeight, srodY = b.top + b.height / 2, srodX = b.left + b.width / 2;
    let x, y, strona;
    if (b.right + 14 + W <= vw - 8) { strona = 'prawo'; x = b.right + 14; y = srodY - H / 2; }
    else if (b.left - 14 - W >= 8) { strona = 'lewo'; x = b.left - 14 - W; y = srodY - H / 2; }
    else if (b.top - 12 - H >= 8) { strona = 'gora'; x = srodX - W / 2; y = b.top - 12 - H; }
    else { strona = 'dol'; x = srodX - W / 2; y = b.bottom + 12; }
    x = Math.max(8, Math.min(vw - W - 8, x)); y = Math.max(8, Math.min(vh - H - 8, y));
    el.dataset.strona = strona; el.style.left = Math.round(x) + 'px'; el.style.top = Math.round(y) + 'px';
    // ogonek celuje w środek przycisku (wzdłuż boku chmurki)
    const o = strona === 'prawo' || strona === 'lewo' ? srodY - y : srodX - x, maks = (strona === 'prawo' || strona === 'lewo' ? H : W) - 18;
    el.style.setProperty('--ogon', Math.round(Math.max(18, Math.min(maks, o))) + 'px');
  }

  /** Pokazuje, chowa albo przestawia chmurkę — wołane po każdej zmianie zawartości okna, przewinięciu i zmianie rozmiaru. */
  function odswiez() {
    const s = stan();      // { podpisanych, miesiac: 'RRRR-MM', wylaczona: przewodnik krok po kroku mówi to samo na karcie }
    miesiac = s.miesiac || '';
    const a = arkTlo.classList.contains('otwarty') && !s.wylaczona ? gov() : null;
    if (!a) poKliknieciu = false;
    const krok = biezacyKrok({ gdzieGov: !!a, podpisanych: s.podpisanych, poKliknieciu });
    const ukryta = czytaj(), widac = !!krok && ukryta !== 'nigdy' && ukryta !== miesiac && innerWidth >= 700;      // na wąskim ekranie (telefon) karta pod spodem i tak pokazuje te same kroki, a chmurka zasłaniałaby przycisk i pole wgrywania
    el.hidden = !widac;
    if (!widac) return;
    const fol = !!arkTresc.querySelector('#kk-folder-stan');      // asystent w trybie z folderem pokazuje „Obserwuję folder…” — pliki wczytują się same
    if (fol !== folderowy) { folderowy = fol; const [t, o] = kroki(fol)[1]; const li = el.querySelector('li[data-k="2"]'); li.querySelector('b').textContent = t; li.querySelector('small').textContent = o; }
    el.querySelectorAll('.chm-kroki li').forEach(li => { const n = +li.dataset.k; li.classList.toggle('teraz', n === krok); li.classList.toggle('zrobione', n < krok); });
    poloz(a);
  }

  addEventListener('resize', odswiez); addEventListener('scroll', odswiez, { passive: true, capture: true });
  if ('MutationObserver' in globalThis) {
    new MutationObserver(odswiez).observe(arkTresc, { childList: true, subtree: true, attributes: true, attributeFilter: ['href', 'disabled'] });
    new MutationObserver(odswiez).observe(arkTlo, { attributes: true, attributeFilter: ['class'] });
  }
  return { odswiez, el };
}
