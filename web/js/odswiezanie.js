// DelegAI przed logowaniem: DWA osobne okna nad ekranem logowania (od 7.12, na prośbę właściciela: instrukcja instalacji była mało widoczna pod linkiem) —
// pierwsze o twardym odświeżeniu, drugie o instalacji jako programu; bąbel nad oknem logowania (ten sam szklany wygląd co powitanie DelegAI, z jego awatarem) z dwiema wskazówkami (prośba właściciela 7.12):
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
  // wszyscy użytkownicy pracują na laptopach, gdzie klawisze F często wymagają Fn — dlatego najpierw Fn + Ctrl + F5, a Ctrl + F5 jako wariant
  const skrot = mac ? `naciśnij ${SKROT.mac}` : `naciśnij ${SKROT.winFn}<span class="odsw-fn">Jeśli klawisze F działają u Ciebie bez Fn: ${SKROT.win}</span>`;
  return { stan: 'prosba', html: `<p class="ai-wita-t">Cześć! Jestem <b>DelegAI</b>.</p><p class="ai-wita-o"><b>Zanim się zalogujesz:</b> odśwież stronę na twardo, żeby mieć najnowszą wersję programu — ${skrot}</p>` };
}
/** Krótka instrukcja instalacji strony jako programu na pulpicie, dla danej przeglądarki. */
export function instrukcjaInstalacji(pr = przegladarka()) {
  const koniec = 'Pojawi się własne okno bez paska adresu, a w oknie instalacji zaznacz skrót na pulpicie i na pasku zadań. Dane zostają te same.';
  if (pr === 'edge') return `<ol class="odsw-kroki"><li>Kliknij ikonę ${KBD('⊕')} <b>„Zainstaluj”</b> po prawej stronie paska adresu (albo <b>⋯ → Aplikacje → Zainstaluj tę witrynę jako aplikację</b>).</li><li>Potwierdź <b>„Zainstaluj”</b>.</li></ol><p class="ai-wita-o">${koniec}</p>`;
  if (pr === 'chrome') return `<ol class="odsw-kroki"><li>Kliknij ikonę ${KBD('⊕')} <b>„Zainstaluj”</b> po prawej stronie paska adresu (albo <b>⋮ → Zapisz i udostępnij → Zainstaluj stronę jako aplikację</b>).</li><li>Potwierdź <b>„Zainstaluj”</b>.</li></ol><p class="ai-wita-o">${koniec}</p>`;
  return '<p class="ai-wita-o">Tę przeglądarkę trudno zamienić w program na pulpicie. Otwórz stronę w <b>Microsoft Edge</b> (jest w Windows) albo <b>Google Chrome</b> — tam jest to jedno kliknięcie ikony „Zainstaluj” w pasku adresu, a program działa też w pełni (zapis w folderze „delegacje”).</p>';
}

/** Treść osobnego okna o instalacji (zawsze rozwinięte). */
export function trescPulpitu(pr = przegladarka()) {
  return `<p class="ai-wita-t">Chcesz mieć program na pulpicie?</p>${instrukcjaInstalacji(pr)}`;
}

/** Dwa OSOBNE okna DelegAI nad ekranem logowania (obydwa od razu widoczne, każde z własnym ✕): #odsw-rada — twarde odświeżenie, #odsw-pulpit — instalacja jako program. */
export function zainstalujRadeOdswiezenia({ doc = document, arkTlo, arkTresc, arkusz, ik = () => '' }) {
  if (!arkTlo || !arkTresc || !arkusz) return { odswiez() {} };
  const dotyk = () => matchMedia('(pointer:coarse)').matches;
  const swieza = zSieci(), rada = trescRady({ swieza, mac: czyMac() });
  const okna = {
    rada: { id: 'odsw-rada', el: null, schowane: false, stan: rada.stan, awatar: true, tresc: () => rada.html, kolejnosc: ['nad', 'pod', 'prawo', 'lewo'] },
    pulpit: { id: 'odsw-pulpit', el: null, schowane: false, stan: 'pulpit', awatar: false, tresc: () => trescPulpitu(), kolejnosc: ['prawo', 'lewo', 'pod', 'nad'] },
  };
  const widoczne = () => !dotyk() && arkTlo.classList.contains('otwarty') && arkTlo.classList.contains('dostep') && !!arkTresc.querySelector('#dz-form');
  const nachodzi = (a, b) => !(a.bottom <= b.top || a.top >= b.bottom || a.right <= b.left || a.left >= b.right);
  const html = o => `<div class="pod" aria-hidden="true"></div><i class="ai-ogon" aria-hidden="true"></i><div class="w"><button type="button" class="ai-wita-x" aria-label="Zamknij">${ik('i-zamknij')}</button>
    ${o.awatar ? `<div class="odsw-wiersz"><span class="ai-av" aria-hidden="true">${ik('i-rozmowa')}</span><div>${o.tresc()}</div></div>` : `<div class="odsw-wiersz"><span class="ai-av odsw-pulpit-ik" aria-hidden="true">${ik('i-pobierz')}</span><div>${o.tresc()}</div></div>`}</div>`;
  /** Ustawia okno w pierwszym miejscu z listy, które się mieści i nie nachodzi na okno logowania ani na inne okno; brak miejsca → schowane. */
  function ustaw(o, zajete) {
    const el = o.el, r = arkusz.getBoundingClientRect(), M = 12, OD = 16, W = Math.min(o === okna.rada ? 430 : 360, innerWidth - 2 * M);
    for (const k of o.kolejnosc) {
      let w = W, lewo, gora;
      el.style.width = w + 'px';
      if (k === 'prawo' || k === 'lewo') { const wolne = k === 'prawo' ? innerWidth - r.right - OD - M : r.left - OD - M; if (wolne < 250) continue; w = Math.min(W, wolne); el.style.width = w + 'px'; }
      const h = el.offsetHeight;
      if (k === 'nad') { if (r.top - OD - h < M) continue; gora = r.top - OD - h; lewo = r.left + r.width / 2 - w / 2; }
      else if (k === 'pod') { if (r.bottom + OD + h > innerHeight - M) continue; gora = r.bottom + OD; lewo = r.left + r.width / 2 - w / 2; }
      else { lewo = k === 'prawo' ? r.right + OD : r.left - OD - w; gora = r.top + r.height / 2 - h / 2; }
      lewo = Math.max(M, Math.min(lewo, innerWidth - w - M)); gora = Math.max(M, Math.min(gora, innerHeight - h - M));
      const pr = { left: lewo, right: lewo + w, top: gora, bottom: gora + h };
      if (nachodzi(pr, r) || zajete.some(z => nachodzi(pr, z))) continue;
      el.classList.remove('schowana'); Object.assign(el.style, { left: lewo + 'px', top: gora + 'px' });
      el.dataset.kierunek = k; el.style.setProperty('--ai-ox', (r.left + r.width / 2 - lewo) + 'px'); el.style.setProperty('--ai-oy', (r.top + r.height / 2 - gora) + 'px');
      zajete.push(pr); return;
    }
    el.classList.add('schowana');
  }
  function odswiez() {
    const zajete = [];
    for (const o of Object.values(okna)) {
      if (!widoczne() || o.schowane) { if (o.el) { o.el.remove(); o.el = null; } continue; }
      if (!o.el) {
        o.el = doc.createElement('div'); o.el.id = o.id; o.el.className = 'ai-wita odsw-rada szklo dym'; o.el.dataset.stan = o.stan; o.el.setAttribute('role', 'note'); o.el.innerHTML = html(o);
        o.el.querySelector('.ai-wita-x').addEventListener('click', () => { o.schowane = true; odswiez(); }); doc.body.appendChild(o.el);
      }
      ustaw(o, zajete);
    }
  }
  const przelicz = () => { if (okna.rada.el || okna.pulpit.el) odswiez(); };
  new MutationObserver(odswiez).observe(arkTlo, { attributes: true, attributeFilter: ['class'] });
  new MutationObserver(odswiez).observe(arkTresc, { childList: true });
  if (typeof ResizeObserver === 'function') new ResizeObserver(przelicz).observe(arkusz);
  addEventListener('resize', przelicz); arkusz.addEventListener('transitionend', przelicz); arkusz.addEventListener('animationend', przelicz);
  return { odswiez, stan: () => rada.stan };
}
