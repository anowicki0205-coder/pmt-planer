// PMT Planer (web) — widowisko generowania: zamiast czekania na silnik użytkownik widzi, co się dzieje (punkty GPS zapalają się, trasa się rysuje, kartki układają się w stos),
// a po wyniku stos rozkłada się w wachlarz PRAWDZIWYCH dokumentów (numery i kwoty z silnika, suma liczy się w górę). Silnik zgłasza postęp w trzech krokach (GPS 10 %, trasy 40 %, PDF 85 %),
// więc między nimi pasek „dopełza” sam, żeby nic nie stało w miejscu. Kliknięcie albo Esc w czasie pokazu wyników pomija go (kliknięcie jest połykane, nie trafia w pulpit pod spodem).
// Czysty DOM — niczego nie wie o aplikacji; o tym, czy pokaz w ogóle ma ruszyć („życie”, „Ogranicz ruch” w systemie), decyduje wywołujący.

const NS = 'http://www.w3.org/2000/svg';
const PUNKTY = 7;
const PROGI = [0.10, 0.40, 0.85, 1];      // kroki zgłaszane przez silnik (most.py: generuj)
const ODSTEP_KROPEK = 330;      // ms między kolejnymi kropkami, gdy nie gra dźwięk (z dźwiękiem kropkę zapala moment, w którym zabrzmi jej nuta)
const SCIEZKA = 'M18 108C82 18 140 138 226 72S372 8 504 54';
const ogranicz = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const bity = (n, r) => { let s = ''; for (let i = 0; i < n; i++) s += (r() < .5 ? '0' : '1') + (i < n - 1 ? '\n' : ''); return s; };

/** Cyfrowy deszcz z zer i jedynek (jak w „Matrixie”) WEWNĄTRZ panelu pokazu (wypełnia puste pole pod i za krzywą trasy): kolumny cyfr przesuwają się w dół, każda z jasną „głową” i gasnącym ogonem. Koszt: tylko transform (karta graficzna),
 *  bez canvasa na pełny ekran i bez filtrów. Każda kolumna ma dwie identyczne połowy o wysokości będącej wielokrotnością okresu wzoru jasności, więc pętla nie ma szwu.
 *  lekki (grafika liczona procesorem): kilkanaście kolumn i bez migotania cyfr. Zwraca { box, kolumny, L }. */
function zbudujDeszcz(lekki) {
  const box = el('div', 'gen-deszcz'), szer = Math.min(560, (window.innerWidth || 600) * .92), wys = 300;      // panel pokazu ma do 560 px szerokości i ok. 200–260 px wysokości
  const N = Math.max(8, Math.min(lekki ? 12 : 24, Math.round(szer / (lekki ? 46 : 24)))), minL = Math.ceil(wys / 17.25) + 4, kolumny = [];
  let ziarno = 5; const r = () => { ziarno = (ziarno * 9301 + 49297) % 233280; return ziarno / 233280; };
  for (let i = 0; i < N; i++) {
    const m = 14 + Math.floor(r() * 18), dl = Math.round(m * (.55 + r() * .3)), L = m * Math.ceil(minL / m), k = el('i', 'gen-kol');
    const z = Math.round(-260 + r() * 420), g = (z + 260) / 420;      // głębia: −260…+160 px; g = 0 (daleko) … 1 (blisko). Daleko: mniejsze, wolniejsze, ciemniejsze; blisko: większe, szybsze, jaśniejsze
    k.style.cssText = `left:${((i + .15 + r() * .7) / N * 100).toFixed(2)}%;--z:${z}px;--P:${(m * 1.15).toFixed(2)}em;--s:${(dl * 1.15).toFixed(2)}em;--t:${(9.5 - 5 * g + r() * 1.5).toFixed(2)}s;--d:${(-r() * 9).toFixed(2)}s;--o:${(.3 + g * .65).toFixed(2)}`;
    const polowa = bity(L, r); k.dataset.l = String(L); k.textContent = polowa + '\n' + polowa; box.appendChild(k); kolumny.push(k);
  }
  return { box, kolumny };
}
const el = (nazwa, klasa, tekst) => { const e = document.createElement(nazwa); if (klasa) e.className = klasa; if (tekst !== undefined) e.textContent = tekst; return e; };
const svg = (nazwa, atr = {}) => { const e = document.createElementNS(NS, nazwa); for (const k in atr) e.setAttribute(k, atr[k]); return e; };

/** opcje: { fmt: liczba → tekst („1 234,50”), naPunkt: (i, n) → ms | cokolwiek — wywoływane raz dla każdego punktu trasy (i-ty z n) w chwili, gdy kolejka go przydziela; ma zagrać nutę i ZWRÓCIĆ, za ile milisekund
 *  ona zabrzmi — kropka zapali się dokładnie wtedy (bez dźwięku: wynik inny niż liczba ≥ 0 → kropki co ODSTEP_KROPEK), naKoniec: () — raz, po zapaleniu ostatniej kropki, tuż przed pokazem wyników }.
 *  Kropki zapalają się JEDNA PO DRUGIEJ (nie wszystkie naraz, gdy silnik skoczy w postępie), każda razem ze swoją nutą, a pokaz wyników czeka, aż zapali się ostatnia. */
export function widowisko(opcje = {}) {
  const fmt = opcje.fmt || (x => Number(x).toFixed(2).replace('.', ','));
  let root = null, sciezka = null, kropki = [], faza = null, proc = null, razem = null, wachlarz = null, etapyEl = null, etapyLi = [], etapNr = -1;
  let deszcz = null, zegarDeszczu = 0;
  let vRzecz = 0, vWid = 0, zegar = 0, pominiete = false, czekanie = null, liczenie = null, zapalone = 0, przydzielone = 0, ostatniaKropka = -Infinity, zegaryKropek = [];

  /** Przydziela kropce i-tej chwilę zapalenia: pyta o dźwięk (ma zagrać nutę i podać, za ile zabrzmi) i zapala kropkę dokładnie wtedy; kolejne zawsze później niż poprzednia (kolejność i odstęp). */
  function przydziel(i) {
    let za = NaN; try { if (opcje.naPunkt) za = Number(opcje.naPunkt(i, PUNKTY)); } catch (e) { /* dźwięk nie psuje pokazu */ }
    const teraz = performance.now(), zDzwiekiem = Number.isFinite(za) && za >= 0;
    const kiedy = Math.max(zDzwiekiem ? teraz + za : teraz, ostatniaKropka + (zDzwiekiem ? 1 : ODSTEP_KROPEK));
    ostatniaKropka = kiedy;
    zegaryKropek.push(setTimeout(() => { zapalone = Math.max(zapalone, i + 1); rysuj(); }, Math.max(0, kiedy - teraz)));
  }
  function rysuj() {
    if (!root) return;
    /* Kropka zapala się, gdy narysowana linia DOCHODZI do niej (ustalenie z właścicielem; wcześniej wszystkie siedem „należało się” już przy 40 % postępu, więc świeciły przed linią).
       Kropki leżą na ścieżce w równych odstępach (i-ta na i/(PUNKTY−1) jej długości), a linia rośnie od 10 % do 85 % postępu — i-ta „należy się”, gdy linia przejdzie i/(PUNKTY−1) ścieżki.
       Dalej obowiązuje kolejka: każda po jednej, razem ze swoją nutą (jeśli linia skoczy, kropki dogrywają się kolejno). */
    const f = ogranicz((vWid - PROGI[0]) / (PROGI[2] - PROGI[0])), jasne = f > 0 ? Math.min(PUNKTY, Math.floor(f * (PUNKTY - 1) + 1e-9) + 1) : 0;      // pierwsza kropka (początek ścieżki) zapala się, gdy linia zaczyna się rysować
    for (; przydzielone < jasne; przydzielone++) przydziel(przydzielone);
    kropki.forEach((c, i) => c.classList.toggle('on', i < zapalone));
    sciezka.style.strokeDashoffset = String(1 - f);
    proc.textContent = Math.round(ogranicz(vWid) * 100) + '%';
    root.classList.toggle('faza-gps', vRzecz < PROGI[1]); root.classList.toggle('faza-trasa', vRzecz >= PROGI[1] && vRzecz < PROGI[2]); root.classList.toggle('faza-druk', vRzecz >= PROGI[2]);
  }
  function krok() {      // wyświetlany postęp dogania prawdziwy, a między krokami silnika wolno „dopełza” do progu następnego (nigdy go nie przekracza)
    const nast = PROGI.find(p => p > vRzecz + 1e-9) ?? 1, sufit = Math.max(vRzecz, nast - 0.03);
    vWid = vWid < vRzecz ? vWid + (vRzecz - vWid) * 0.3 + 0.002 : Math.min(sufit, vWid + (sufit - vWid) * 0.02 + 0.0005);
    rysuj();
  }
  const czekaj = (ms, przerywalne = true) => new Promise(ok => { if (przerywalne && pominiete) return ok(); const t = setTimeout(() => { czekanie = null; ok(); }, ms); czekanie = () => { clearTimeout(t); czekanie = null; ok(); }; });
  const pominWKliku = e => { if (e.type === 'keydown' && e.key !== 'Escape') return; e.preventDefault(); e.stopPropagation(); pominiete = true; if (liczenie) liczenie(); if (czekanie) czekanie(); };      // bez czekania na klatkę animacji: pominięcie działa od razu, także gdy strona jest obciążona
  function usun() {
    if (liczenie) liczenie(); if (czekanie) czekanie();      // przerwanie w trakcie pokazu nie zostawia wiszącej obietnicy
    clearInterval(zegar); zegar = 0; clearInterval(zegarDeszczu); zegarDeszczu = 0; deszcz = null; document.removeEventListener('click', pominWKliku, true); document.removeEventListener('keydown', pominWKliku, true);
    zegaryKropek.forEach(clearTimeout); zegaryKropek = [];
    if (root) root.remove(); root = null; kropki = []; etapyEl = null; etapyLi = []; etapNr = -1;
  }
  /** Lista etapów pod tytułem (np. Trasy · Drogi · Kwoty i godziny · Dokumenty): trwający świeci, ukończone mają ptaszek. Wywołujący zna kolejność, pokaz tylko ją rysuje. */
  function etapy(lista) {
    if (!root) return;
    if (etapyEl) etapyEl.remove();
    etapyEl = el('ol', 'gen-etapy'); etapNr = -1; etapyLi = (lista || []).map(t => { const li = el('li', '', t); etapyEl.appendChild(li); return li; });
    const gora = root.querySelector('.gen-gora'); if (gora) gora.after(etapyEl); etap(0);
  }
  function etap(nr) {      // tylko do przodu: etapu nie cofamy, gdy kolejne zgłoszenia przychodzą w innej kolejności
    if (!root || !etapyLi.length) return;
    etapNr = Math.max(etapNr, nr);
    etapyLi.forEach((li, i) => { li.className = i < etapNr ? 'ok' : (i === etapNr ? 'teraz' : ''); });
  }

  function start() {
    if (root) return;
    root = el('div', 'gen-scena faza-gps' + (opcje.lekki ? ' gen-lekki' : '')); root.id = 'gen-scena'; root.setAttribute('aria-hidden', 'true');
    deszcz = zbudujDeszcz(!!opcje.lekki);
    const panel = el('div', 'gen-panel'), gora = el('div', 'gen-gora'), plansza = el('div', 'gen-plansza'), dol = el('div', 'gen-dol');
    faza = el('b', 'gen-faza', 'Start…'); proc = el('span', 'gen-proc num', '0%'); gora.append(faza, proc);
    const rys = svg('svg', { class: 'gen-trasa', viewBox: '0 0 520 130', preserveAspectRatio: 'xMidYMid meet' }), punkty = svg('g', { class: 'gen-punkty' });
    sciezka = svg('path', { d: SCIEZKA, class: 'gen-sciezka', pathLength: '1' });
    rys.append(svg('path', { d: SCIEZKA, class: 'gen-sciezka-tlo' }), sciezka, punkty);
    const stos = el('div', 'gen-stos'); for (let i = 0; i < 4; i++) { const k = el('i'); k.style.setProperty('--k', String(i)); stos.appendChild(k); }
    wachlarz = el('div', 'gen-wachlarz'); razem = el('span', 'gen-razem'); dol.appendChild(razem);
    plansza.append(rys, stos, wachlarz); panel.append(deszcz.box, gora, plansza, dol); root.append(el('div', 'gen-tlo'), panel); document.body.appendChild(root);
    if (!opcje.lekki) zegarDeszczu = setInterval(() => { if (document.hidden || !deszcz) return; for (let j = 0; j < 2; j++) { const k = deszcz.kolumny[Math.floor(Math.random() * deszcz.kolumny.length)], p = bity(Number(k.dataset.l), Math.random); k.textContent = p + '\n' + p; } }, 320);      // migotanie: dwie kolumny co 0,32 s dostają nowe cyfry
    const dl = sciezka.getTotalLength ? sciezka.getTotalLength() : 0;      // punkty leżą na ścieżce (długość da się zmierzyć dopiero po wstawieniu do strony)
    for (let i = 0; i < PUNKTY; i++) { const p = dl ? sciezka.getPointAtLength(dl * i / (PUNKTY - 1)) : { x: 18 + i * 81, y: 70 }; const c = svg('circle', { cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: '5.5' }); punkty.appendChild(c); kropki.push(c); }
    vRzecz = vWid = 0; zapalone = przydzielone = 0; ostatniaKropka = -Infinity; zegaryKropek = []; pominiete = false; rysuj(); zegar = setInterval(krok, 90);
  }
  function postep(tekst, v) {
    if (!root) return;
    vRzecz = Math.max(vRzecz, Number(v) || 0);
    if (tekst) faza.textContent = String(tekst).replace(/\.{3}$/, '…');
  }
  /** Pokaz wyników: stos rozkłada się w wachlarz dokumentów z prawdziwymi kwotami; kwoty i suma liczą się w górę. Wraca, gdy pokaz się skończy (albo użytkownik go pominie). */
  async function zakoncz(d) {
    if (!root) return;
    clearInterval(zegar); zegar = 0; vRzecz = vWid = 1; rysuj(); faza.textContent = 'Gotowe'; etap(etapyLi.length);      // rysuj() przydziela też kropki, które jeszcze czekają w kolejce
    document.addEventListener('click', pominWKliku, true); document.addEventListener('keydown', pominWKliku, true);      // pominięcie działa już podczas dogrywania kropek
    if (zapalone < PUNKTY && !pominiete) await czekaj(Math.max(0, ostatniaKropka - performance.now()) + 250);      // ostatnia kropka zapala się razem z ostatnią nutą — dopiero potem wyniki
    if (!root) return;
    zegaryKropek.forEach(clearTimeout); zegaryKropek = []; zapalone = PUNKTY; rysuj();
    try { if (opcje.naKoniec) opcje.naKoniec(); } catch (e) { /* dźwięk nie psuje pokazu */ }
    root.classList.remove('faza-gps', 'faza-trasa', 'faza-druk'); root.classList.add('faza-wynik');
    const wiersze = [...(d.polecenia || []).map(p => ({ znak: 'P' + p.nr, kw: Number(p.kw) || 0 })), { znak: 'R', kw: Number(d.suma) || 0 }], liczniki = [];
    wiersze.forEach((w, i) => {
      const kafel = el('div', 'gen-kafel'), kw = el('span', 'num', fmt(0)); kafel.style.setProperty('--i', String(i));
      const kartka = el('i', 'gen-kartka'); for (let j = 0; j < 4; j++) kartka.appendChild(el('span', 'l'));
      kafel.append(kartka, el('b', '', w.znak), kw); wachlarz.appendChild(kafel); liczniki.push({ el: kw, do: w.kw });
    });
    const poleceń = wiersze.length - 1, ile = poleceń === 1 ? 'polecenie' : poleceń > 1 && poleceń < 5 ? 'polecenia' : 'poleceń';
    const ustawSume = x => { razem.textContent = `Razem ${fmt(x)} zł · ${poleceń} ${ile} i rozliczenie`; };
    ustawSume(0);
    const t0 = performance.now(), DL = 900;
    await new Promise(ok => {
      liczenie = () => { liczenie = null; ok(); };
      const nastepna = () => {      // klatka animacji, a gdy jej nie ma (obciążona strona, karta w tle) — zegar: liczenie zawsze dobiega końca w ~DL, a nie czeka na powrót do karty
        let bylo = false; const raz = () => { if (bylo) return; bylo = true; clearTimeout(t); klatka(); }; const t = setTimeout(raz, 80); requestAnimationFrame(raz);
      };
      const klatka = () => {
        if (!root || !liczenie) return;
        const x = pominiete ? 1 : ogranicz((performance.now() - t0) / DL), e = 1 - Math.pow(1 - x, 3);
        liczniki.forEach(l => { l.el.textContent = fmt(l.do * e); }); ustawSume((Number(d.suma) || 0) * e);
        x < 1 ? nastepna() : liczenie();
      };
      klatka();
    });
    if (!root) return;      // przerwane w trakcie liczenia
    await czekaj(1000);
    if (root && !pominiete) { root.classList.add('gen-znika'); await czekaj(300, false); }
    usun();
  }
  return { start, postep, etapy, etap, zakoncz, przerwij: usun };
}
