// DelegAI przed logowaniem: bąbel nad oknem logowania (ten sam szklany wygląd co powitanie DelegAI, z jego awatarem) z dwiema wskazówkami (prośba właściciela 7.12):
//  1) „odśwież stronę na twardo (Ctrl + F5; na laptopie Fn + Ctrl + F5)”, żeby każdy pracował na najnowszej wersji. Strona wie, skąd się wzięła: zwykłe otwarcie idzie z kopii w pamięci przeglądarki
//     (service worker — może być starsza), a twarde odświeżenie i pierwsze wejście ładują ją prosto z sieci (navigator.serviceWorker.controller pusty) — wtedy bąbel mówi „✓ masz najnowszą wersję”;
//  2) „jak mieć program na pulpicie” — rozwijana, krótka instrukcja instalacji strony jako aplikacji (Edge / Chrome; w innych przeglądarkach podpowiedź, by użyć Edge albo Chrome).
// Tylko na komputerze (na telefonie nie ma Ctrl + F5, a instalację pokazuje pomoc) i tylko przy formularzu logowania; ✕ chowa bąbel do następnego otwarcia strony.
import { przegladarka } from './przegladarka.js';

const KBD = t => `<kbd>${t}</kbd>`;
const NB = h => `<span class="odsw-nb">${h}</span>`;      // skrót nie łamie się w środku wiersza
const SKROT = { win: NB(`${KBD('Ctrl')} + ${KBD('F5')}`), winFn: NB(`${KBD('Fn')} + ${KBD('Ctrl')} + ${KBD('F5')}`), mac: NB(`${KBD('Cmd')} + ${KBD('Shift')} + ${KBD('R')}`) };
/** Czy ta strona przyszła prosto z sieci (twarde odświeżenie, pierwsze wejście albo przeglądarka bez service workera) — wtedy to na pewno najnowsza wersja. */
export function zSieci(nav = globalThis.navigator) { try { return !(nav && nav.serviceWorker && nav.serviceWorker.controller); } catch (e) { return true; } }
export function czyMac(nav = globalThis.navigator) { try { const p = (nav.userAgentData && nav.userAgentData.platform) || nav.platform || ''; return /mac/i.test(p) && !/iphone|ipad/i.test(nav.userAgent || ''); } catch (e) { return false; } }
/** Główna wskazówka (twarde odświeżenie) albo potwierdzenie. */
export function trescRady({ swieza, mac }) {
  if (swieza) return { stan: 'ok', html: '<p class="ai-wita-t">Cześć! Jestem <b>DelegAI</b>.</p><p class="ai-wita-o"><b>✓ Masz najnowszą wersję programu</b> — strona jest świeżo pobrana. Możesz się logować.</p>' };
  const skrot = mac ? `naciśnij ${SKROT.mac}` : `naciśnij ${SKROT.win}<span class="odsw-fn">Na laptopie, gdy to nie działa: ${SKROT.winFn}</span>`;
  return { stan: 'prosba', html: `<p class="ai-wita-t">Cześć! Jestem <b>DelegAI</b>.</p><p class="ai-wita-o"><b>Zanim się zalogujesz:</b> odśwież stronę na twardo, żeby mieć najnowszą wersję programu — ${skrot}</p>` };
}
/** Krótka instrukcja instalacji strony jako programu na pulpicie, dla danej przeglądarki. */
export function instrukcjaInstalacji(pr = przegladarka()) {
  const koniec = 'Pojawi się własne okno bez paska adresu, a w oknie instalacji zaznacz skrót na pulpicie i na pasku zadań. Dane zostają te same.';
  if (pr === 'edge') return `<ol class="odsw-kroki"><li>Kliknij ikonę ${KBD('⊕')} <b>„Zainstaluj”</b> po prawej stronie paska adresu (albo <b>⋯ → Aplikacje → Zainstaluj tę witrynę jako aplikację</b>).</li><li>Potwierdź <b>„Zainstaluj”</b>.</li></ol><p class="ai-wita-o">${koniec}</p>`;
  if (pr === 'chrome') return `<ol class="odsw-kroki"><li>Kliknij ikonę ${KBD('⊕')} <b>„Zainstaluj”</b> po prawej stronie paska adresu (albo <b>⋮ → Zapisz i udostępnij → Zainstaluj stronę jako aplikację</b>).</li><li>Potwierdź <b>„Zainstaluj”</b>.</li></ol><p class="ai-wita-o">${koniec}</p>`;
  return '<p class="ai-wita-o">Tę przeglądarkę trudno zamienić w program na pulpicie. Otwórz stronę w <b>Microsoft Edge</b> (jest w Windows) albo <b>Google Chrome</b> — tam jest to jedno kliknięcie ikony „Zainstaluj” w pasku adresu, a program działa też w pełni (zapis w folderze „delegacje”).</p>';
}

export function zainstalujRadeOdswiezenia({ doc = document, arkTlo, arkTresc, arkusz, ik = () => '' }) {
  if (!arkTlo || !arkTresc || !arkusz) return { odswiez() {} };
  const dotyk = () => matchMedia('(pointer:coarse)').matches;
  const swieza = zSieci(), tresc = trescRady({ swieza, mac: czyMac() });
  let el = null, schowana = false, instalacja = false;
  const widoczna = () => !schowana && !dotyk() && arkTlo.classList.contains('otwarty') && arkTlo.classList.contains('dostep') && !!arkTresc.querySelector('#dz-form');
  const html = () => `<div class="pod" aria-hidden="true"></div><i class="ai-ogon" aria-hidden="true"></i><div class="w"><button type="button" class="ai-wita-x" aria-label="Zamknij">${ik('i-zamknij')}</button>
    <div class="odsw-wiersz"><span class="ai-av" aria-hidden="true">${ik('i-rozmowa')}</span><div>${tresc.html}</div></div>
    <button type="button" class="odsw-pulpit" aria-expanded="${instalacja}">${instalacja ? '▾' : '▸'} Jak mieć program na pulpicie?</button>${instalacja ? `<div class="odsw-instal">${instrukcjaInstalacji()}</div>` : ''}</div>`;
  function ustaw() {
    if (!el) return;
    const r = arkusz.getBoundingClientRect(), M = 12, OD = 16, w = Math.min(430, innerWidth - 2 * M); el.style.width = w + 'px';
    const h = el.offsetHeight, lewo = Math.max(M, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - M));
    let gora, kier;
    if (r.top - OD - h >= M) { gora = r.top - OD - h; kier = 'nad'; }
    else if (r.bottom + OD + h <= innerHeight - M) { gora = r.bottom + OD; kier = 'pod'; }
    else {      // ani nad, ani pod (np. po rozwinięciu instrukcji): obok okna, tam na komputerze jest miejsce; ogonek wtedy znika
      const wolneL = r.left - OD - M, wolneP = innerWidth - r.right - OD - M, szer = Math.max(wolneL, wolneP);
      if (szer < 280) { el.classList.add('schowana'); return; }      // bardzo wąskie i niskie okno: bąbel nie może zasłonić logowania
      const sw = Math.min(w, szer); el.style.width = sw + 'px'; const hb = el.offsetHeight;
      el.classList.remove('schowana'); el.dataset.kierunek = 'bok'; el.dataset.strona = 'bok';
      Object.assign(el.style, { left: (wolneP >= wolneL ? r.right + OD : r.left - OD - sw) + 'px', top: Math.max(M, Math.min(r.top + r.height / 2 - hb / 2, innerHeight - hb - M)) + 'px' }); return;
    }
    el.classList.remove('schowana'); Object.assign(el.style, { left: lewo + 'px', top: gora + 'px' });
    el.dataset.kierunek = kier; el.dataset.strona = kier === 'nad' ? 'gora' : 'dol'; el.style.setProperty('--ai-ox', (r.left + r.width / 2 - lewo) + 'px');
  }
  function rysuj() { el.innerHTML = html(); el.querySelector('.ai-wita-x').addEventListener('click', () => { schowana = true; odswiez(); }); el.querySelector('.odsw-pulpit').addEventListener('click', () => { instalacja = !instalacja; rysuj(); ustaw(); }); }
  function odswiez() {
    if (!widoczna()) { if (el) { el.remove(); el = null; } return; }
    if (!el) { el = doc.createElement('div'); el.id = 'odsw-rada'; el.className = 'ai-wita odsw-rada szklo dym'; el.dataset.stan = tresc.stan; el.setAttribute('role', 'note'); rysuj(); doc.body.appendChild(el); }
    ustaw();
  }
  new MutationObserver(odswiez).observe(arkTlo, { attributes: true, attributeFilter: ['class'] });
  new MutationObserver(odswiez).observe(arkTresc, { childList: true });
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => { if (el) ustaw(); }).observe(arkusz);
  addEventListener('resize', () => { if (el) ustaw(); });
  arkusz.addEventListener('transitionend', () => { if (el) ustaw(); }); arkusz.addEventListener('animationend', () => { if (el) ustaw(); });
  return { odswiez, stan: () => tresc.stan };
}
