// PMT Planer (web) — powiadomienie przy uruchomieniu (prośba właściciela 4.12): w przeglądarce bez dostępu do folderów (Firefox, Safari, Brave…) na komputerze użytkownik od razu dowiaduje się,
// że program w pełni pracuje w Microsoft Edge i Google Chrome (zapisuje dokumenty w folderze „delegacje” i sam wczytuje podpisane pliki). Pokazuje się raz; „Rozumiem” zapamiętuje wybór na urządzeniu
// (pmt-ui-przegl-start = „1”). W Edge, Chrome i na telefonie nie pokazuje się wcale. Testy mają je domyślnie wyłączone (opcja przegl: true w testy/wspolne.js).
const KLUCZ = 'pmt-ui-przegl-start';
const ukryte = () => { try { return localStorage.getItem(KLUCZ) === '1'; } catch (e) { return false; } };
const zapamietaj = () => { try { localStorage.setItem(KLUCZ, '1'); } catch (e) { /* bez pamięci wróci przy następnym uruchomieniu */ } };

export function przegladarka(ua = (typeof navigator !== 'undefined' && navigator.userAgent) || '') {
  return /Edg\//.test(ua) ? 'edge' : /Firefox\//.test(ua) ? 'firefox' : /Chrome\//.test(ua) ? 'chrome' : /Safari\//.test(ua) ? 'safari' : 'inna';
}
/** Treść powiadomienia albo '' (gdy nic pokazywać: przeglądarka obsługuje foldery, telefon, już zamknięte). */
export function tresc({ obslugujeFoldery, dotyk, brave = false, ua } = {}) {
  if (obslugujeFoldery || dotyk) return '';
  const pr = przegladarka(ua), nazwa = brave ? 'Brave' : pr === 'firefox' ? 'Firefoksie' : pr === 'safari' ? 'Safari' : 'tej przeglądarce';
  return `W ${nazwa} program działa tylko częściowo: dokumenty pobierasz i wczytujesz ręcznie. <b>W Microsoft Edge (jest w Windows) albo Google Chrome pracuje w pełni</b> — sam zapisuje dokumenty w folderze „delegacje” i wczytuje podpisane pliki. Otwórz go tam.`;
}

export function zainstalujRadePrzegladarki({ doc = document, obslugujeFoldery, dotyk, arkTlo }) {
  const brave = !!(typeof navigator !== 'undefined' && navigator.brave && navigator.brave.isBrave);
  const t = tresc({ obslugujeFoldery: obslugujeFoldery(), dotyk: dotyk(), brave });
  if (!t || ukryte()) return null;
  const el = doc.createElement('div'); el.className = 'przegl-start'; el.id = 'przegl-start'; el.setAttribute('role', 'note'); el.hidden = true;
  el.innerHTML = `<span>${t}</span><button type="button" class="przegl-ok">Rozumiem</button>`;
  doc.body.appendChild(el);
  el.querySelector('.przegl-ok').addEventListener('click', () => { zapamietaj(); el.remove(); });
  // pokazujemy, gdy aplikacja skończy wchodzić (żadne okno — logowanie, dane — nie jest otwarte); najdłużej czekamy ok. minuty
  let proby = 0; const t0 = setInterval(() => { proby++; if (!el.isConnected) return clearInterval(t0); if (!arkTlo.classList.contains('otwarty')) { el.hidden = false; clearInterval(t0); } else if (proby > 60) clearInterval(t0); }, 1000);
  return el;
}
