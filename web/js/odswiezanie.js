// Chmurka nad oknem logowania: „Zanim się zalogujesz — odśwież stronę na twardo (Ctrl + F5)”, żeby każdy pracował na najnowszej wersji programu (prośba właściciela 7.12).
// Strona wie, skąd się wzięła: zwykłe otwarcie idzie z kopii w pamięci przeglądarki (service worker — wtedy może to być starsza wersja), a twarde odświeżenie (Ctrl + F5) i pierwsze wejście
// ładują stronę prosto z sieci (navigator.serviceWorker.controller jest wtedy pusty). Dlatego chmurka ma dwa stany: prośbę o Ctrl + F5 albo zielone „✓ masz najnowszą wersję”.
// Tylko na komputerze (na telefonie nie ma Ctrl + F5 — tam aktualizacja przychodzi sama) i tylko przy formularzu logowania; ✕ chowa ją do następnego otwarcia strony.

const SKROTY = {
  win: '<kbd>Ctrl</kbd> + <kbd>F5</kbd>',
  winFn: '<kbd>Fn</kbd> + <kbd>Ctrl</kbd> + <kbd>F5</kbd>',
  mac: '<kbd>Cmd</kbd> + <kbd>Shift</kbd> + <kbd>R</kbd>',
};
/** Czy ta strona przyszła prosto z sieci (twarde odświeżenie, pierwsze wejście albo przeglądarka bez service workera) — wtedy to na pewno najnowsza wersja. */
export function zSieci(nav = globalThis.navigator) {
  try { return !(nav && nav.serviceWorker && nav.serviceWorker.controller); } catch (e) { return true; }
}
export function czyMac(nav = globalThis.navigator) {
  try { const p = (nav.userAgentData && nav.userAgentData.platform) || nav.platform || ''; return /mac/i.test(p) && !/iphone|ipad/i.test(nav.userAgent || ''); } catch (e) { return false; }
}
/** Treść chmurki dla stanu strony. */
export function trescRady({ swieza, mac }) {
  if (swieza) return { stan: 'ok', html: '<div class="chm-nag"><b>✓ Najnowsza wersja</b><button type="button" class="chm-x" aria-label="Zamknij">✕</button></div><p class="odsw-t">Strona jest świeżo pobrana — pracujesz na najnowszej wersji programu. Możesz się logować.</p>' };
  const skrot = mac ? `naciśnij ${SKROTY.mac}` : `naciśnij ${SKROTY.win}<span class="odsw-fn">Na laptopie, gdy to nie działa: ${SKROTY.winFn}</span>`;
  return { stan: 'prosba', html: `<div class="chm-nag"><b>Zanim się zalogujesz</b><button type="button" class="chm-x" aria-label="Zamknij">✕</button></div><p class="odsw-t">Odśwież stronę na twardo, żeby mieć najnowszą wersję programu: ${skrot}</p>` };
}

export function zainstalujRadeOdswiezenia({ doc = document, arkTlo, arkTresc, arkusz }) {
  if (!arkTlo || !arkTresc || !arkusz) return { odswiez() {} };
  const dotyk = () => matchMedia('(pointer:coarse)').matches;
  const swieza = zSieci(), tresc = trescRady({ swieza, mac: czyMac() });
  let el = null, schowana = false;
  const widocznaTeraz = () => !schowana && !dotyk() && arkTlo.classList.contains('otwarty') && arkTlo.classList.contains('dostep') && !!arkTresc.querySelector('#dz-form');
  function ustaw() {
    if (!el) return;
    const r = arkusz.getBoundingClientRect(), M = 12, OD = 14, w = Math.min(420, innerWidth - 2 * M);
    el.style.width = w + 'px';
    const h = el.offsetHeight, lewo = Math.max(M, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - M));
    let gora, strona;
    if (r.top - OD - h >= M) { gora = r.top - OD - h; strona = 'gora'; }                 // nad oknem (ogonek w dół, do okna)
    else if (r.bottom + OD + h <= innerHeight - M) { gora = r.bottom + OD; strona = 'dol'; }   // za mało miejsca nad oknem: pod nim (ogonek w górę)
    else { el.classList.add('schowana'); return; }                                         // bardzo niskie okno: chmurka nie może zasłonić logowania
    el.classList.remove('schowana');
    Object.assign(el.style, { left: lewo + 'px', top: gora + 'px' });
    el.dataset.strona = strona; el.style.setProperty('--ogon', (r.left + r.width / 2 - lewo) + 'px');
  }
  function odswiez() {
    if (!widocznaTeraz()) { if (el) { el.remove(); el = null; } return; }
    if (!el) {
      el = doc.createElement('div'); el.id = 'odsw-rada'; el.className = 'chm-podpis odsw-rada'; el.dataset.stan = tresc.stan;
      el.setAttribute('role', 'note'); el.innerHTML = tresc.html + '<i class="chm-ogon" aria-hidden="true"></i>';
      el.querySelector('.chm-x').addEventListener('click', () => { schowana = true; odswiez(); });
      doc.body.appendChild(el);
    }
    ustaw();
  }
  new MutationObserver(odswiez).observe(arkTlo, { attributes: true, attributeFilter: ['class'] });
  new MutationObserver(odswiez).observe(arkTresc, { childList: true });
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => { if (el) ustaw(); }).observe(arkusz);      // okno logowania rośnie (komunikat) i jest wyśrodkowane — chmurka idzie za nim
  addEventListener('resize', () => { if (el) ustaw(); });
  arkusz.addEventListener('transitionend', () => { if (el) ustaw(); }); arkusz.addEventListener('animationend', () => { if (el) ustaw(); });
  return { odswiez, stan: () => tresc.stan };
}
