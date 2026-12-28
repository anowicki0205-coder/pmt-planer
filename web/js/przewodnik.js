// PMT Planer (web) — PRZEWODNIK (prośba właściciela 28.12): program prowadzi krok po kroku przez cały proces. Wszędzie te same cztery kroki, co na pulpicie:
//   1 Ustaw (kwota → dni wolne, tryb pracy, auto) · 2 Generuj (sprawdzenie danych i liczenie) · 3 Podpisz (wybór sposobu → podpis → wczytanie plików) · 4 Wyślij.
// Zasada: jeden ekran = jedno pytanie i jeden duży przycisk. Tu są pasek kroków (używa go też okno „Dokumenty do podpisu”, js/podpis.js) i dwa ekrany kroku „Ustaw”.
// Kreator niczego nie liczy sam: korzysta z tych samych funkcji co pola na pulpicie (kwota, dni wolne, tryb, silnik), więc obie drogi zawsze pokazują to samo.
export const KROKI = ['Ustaw', 'Generuj', 'Podpisz', 'Wyślij'];
/** Pasek kroków; teraz = numer bieżącego kroku (1–4), 5 = wszystko zrobione. */
export const pasekKrokow = teraz => `<ol class="as-kroki" aria-label="Postęp: ${teraz > 4 ? 'wszystko gotowe' : `krok ${teraz} z 4, ${KROKI[teraz - 1]}`}">${KROKI.map((t, i) => `<li class="${i + 1 < teraz ? 'zrobione' : i + 1 === teraz ? 'teraz' : ''}"${i + 1 === teraz ? ' aria-current="step"' : ''}><i>${i + 1 < teraz ? '✓' : i + 1}</i><span>${t}</span></li>`).join('')}</ol>`;
/** Nadtytuł karty: „Krok 3 z 4 · Sposób podpisu” — ten sam w każdym oknie procesu. */
export const podkrok = (nr, tekst) => `<p class="as-podkrok">${nr > 4 ? '' : `Krok ${nr} z 4 · `}${tekst}</p>`;

export function zainstalujPrzewodnik(k) {
  const { $, ik, arkTresc, fmt, bezZnacznikow: esc } = k;
  let ekran = 'kwota', pokazBlad = false;
  const aktywny = () => !!$('#przewodnik', arkTresc);
  const okres = () => `${k.MIES[k.M().mies - 1]} ${k.M().rok}`;
  const blad = () => (pokazBlad || ekran === 'dni') && k.M().bladParametrow ? `<p class="prz-blad" role="alert">${esc(k.M().bladParametrow)}</p>` : '';

  function kalendarz() {
    const m = k.M(), pusty = (new Date(m.rok, m.mies - 1, 1).getDay() + 6) % 7; let h = '';
    for (const d of ['pn', 'wt', 'śr', 'cz', 'pt', 'sb', 'nd']) h += `<span class="prz-dn" aria-hidden="true">${d}</span>`;
    for (let i = 0; i < pusty; i++) h += '<span aria-hidden="true"></span>';
    for (let d = 1; d <= m.N; d++) h += m.robocze0.has(d) ? `<button type="button" class="prz-d" data-prz-dzien="${d}" aria-pressed="${m.wolne.has(d)}" aria-label="${d} ${k.MIES_D[m.mies - 1]}: ${m.wolne.has(d) ? 'wolne' : 'praca'}">${d}</button>` : `<span class="prz-d nie">${d}</span>`;
    return `<div class="prz-kal num" role="group" aria-label="Dni wolne">${h}</div>`;
  }
  const seg = (nazwa, opis, poz) => `<div class="prz-opcja"><span>${opis}</span><div class="as-sposoby" role="group" aria-label="${opis}">${poz.map(([v, t, on]) => `<button type="button" data-prz-${nazwa}="${v}" aria-pressed="${on}">${t}</button>`).join('')}</div></div>`;
  function tresc() {
    const m = k.M();
    if (ekran === 'kwota') return `${podkrok(1, 'Kwota')}<h3 class="as-tytul">Ile masz do rozliczenia za ${okres()}?</h3>
      <div class="prz-uklad prz-uklad-kwota"><div class="prz-lewa"><label class="prz-kwota num"><input id="prz-kwota" type="text" inputmode="decimal" autocomplete="off" placeholder="0,00" aria-label="Kwota do rozliczenia w złotych" value="${m.kwota ? fmt(m.kwota) : ''}" data-pierwsze><span aria-hidden="true">zł</span></label>
      <div class="prz-miara" id="prz-miara" aria-hidden="true"${m.maksymalna ? '' : ' hidden'}><i style="width:${miara(m.kwota)}%"></i></div><p class="as-gdzie" id="prz-zakres">${zakres()}</p><div id="prz-blad">${blad()}</div></div>
      <p class="prz-suma"><b id="prz-dni">${m.robocze.size}</b><span>${dniPracy(m.robocze.size)}</span><small>Urlop i zwolnienia zaznaczysz na następnym ekranie.</small></p></div>`;
    const n = m.wolne.size;
    return `${podkrok(1, 'Dni wolne')}<h3 class="as-tytul">Czy były dni wolne?</h3>
      <p>Zaznacz urlop i zwolnienia — nie będzie wtedy tras. Nie było? Idź dalej.</p><div class="prz-uklad">${kalendarz()}<div class="prz-bok">
      <p class="prz-suma" id="prz-ile" aria-live="polite"><b>${m.robocze.size}</b><span>${dniPracy(m.robocze.size)}</span><small>${n ? `Wolne: ${[...m.wolne].sort((a, b) => a - b).join(', ')}` : 'Nie zaznaczono dni wolnych.'}</small></p>
      ${seg('tryb', 'Tryb pracy', [['tydzien', 'Tydzień', m.tryb !== 'wieczory'], ['wieczory', 'Wieczory 16:30–22:00', m.tryb === 'wieczory']])}
      ${seg('silnik', 'Silnik auta', [['1', 'powyżej 900 cm³', !!m.silnik], ['0', 'do 900 cm³', !m.silnik]])}</div></div><div id="prz-blad">${blad()}</div>`;
  }
  const zakres = () => { const m = k.M(); return m.maksymalna ? `Od ${fmt(k.minKwota(), 0)} do ${fmt(m.maksymalna, 0)} zł przy ${m.robocze.size} dniach pracy.` : ''; };
  const dniPracy = n => n === 1 ? 'dzień pracy' : 'dni pracy';
  const miara = kwota => { const m = k.M(); return m.maksymalna ? Math.max(0, Math.min(100, Math.round((kwota || 0) / m.maksymalna * 100))) : 0; };
  /* pasek na dole karty: „Wstecz” po lewej, jeden duży przycisk po prawej — w tym samym miejscu, co w oknie podpisu; poza #prz-tresc, żeby odświeżenie treści w trakcie sprawdzania nie podmieniło klikniętego przycisku */
  const przyciski = () => `<div class="as-akcja" id="prz-dol">${ekran === 'kwota' ? '' : `<button type="button" class="as-wstecz" id="prz-wstecz">${ik('i-lewo')}Wstecz</button>`}<span class="as-linki"></span><button type="button" class="przycisk glowny as-duzy" id="prz-dalej">${ekran === 'kwota' ? 'Dalej' : 'Generuj dokumenty'}</button></div>`;
  const html = () => `${k.naglowekArkusza('Rozliczenie · ' + okres())}<div class="asystent" id="przewodnik" data-ekran="${ekran}">${pasekKrokow(1)}<div class="as-karta nowa"><div class="as-tresc" id="prz-tresc">${tresc()}</div>${przyciski()}</div></div>`;

  /** Otwiera kreator. Kwota wpisana już na pulpicie i poprawna → od razu drugi ekran (dni wolne); „Wstecz” wraca do kwoty. */
  function otworz(od) {
    const m = k.M(); pokazBlad = false;
    ekran = od || (m.kwota > 0 && !m.bladParametrow ? 'dni' : 'kwota');
    k.otworzArkusz(html(), null, { szeroki: true, prowadzi: true });
  }
  function przejdz(nowy) { ekran = nowy; pokazBlad = false; k.zmienArkusz(html()); }
  /** Po każdej zmianie parametrów (także z pulpitu): zakres kwoty, komunikat, a na ekranie dni — kalendarz i przełączniki; fokus zostaje na klikniętym przycisku. */
  function odswiez() {
    if (!aktywny() || k.M().stan !== 'plan') return;
    if (ekran === 'kwota') { const z = $('#prz-zakres', arkTresc), b = $('#prz-blad', arkTresc); const p = $('#prz-miara', arkTresc); if (p) p.hidden = !k.M().maksymalna; if (z) z.textContent = zakres(); if (b) b.innerHTML = blad(); return; }
    const f = document.activeElement, znak = f && ['data-prz-dzien', 'data-prz-tryb', 'data-prz-silnik'].filter(a => f.hasAttribute(a)).map(a => `[${a}="${f.getAttribute(a)}"]`)[0];
    $('#prz-tresc', arkTresc).innerHTML = tresc();
    const wroc = znak && $(znak, arkTresc); if (wroc) wroc.focus({ preventScroll: true });
  }
  async function dalej() {
    const b = $('#prz-dalej', arkTresc); if (!b || b.disabled) return; b.disabled = true;
    try {
      if (ekran === 'kwota') k.ustawKwote(k.parsujKwote($('#prz-kwota', arkTresc).value), true);
      pokazBlad = true; await k.odswiezParametry();
      if (!aktywny()) return;
      if (k.M().bladParametrow) { odswiez(); const w = $('#prz-kwota', arkTresc); if (w) w.focus(); return; }
      if (ekran === 'kwota') przejdz('dni');
      else { k.zamknijArkusz(); await k.generuj(); }
    } finally { b.disabled = false; }
  }
  arkTresc.addEventListener('click', e => {
    if (!aktywny()) return;
    const b = e.target.closest('button'); if (!b) return;
    if (b.id === 'prz-dalej') dalej();
    else if (b.id === 'prz-wstecz') przejdz('kwota');
    else if (b.dataset.przDzien) { k.przelaczWolne(Number(b.dataset.przDzien)); odswiez(); }      // zaznaczenie widać od razu, zakres kwoty chwilę później
    else if (b.dataset.przTryb) k.przelaczTryb(b.dataset.przTryb).then(odswiez);
    else if (b.dataset.przSilnik) { k.ustawSilnik(b.dataset.przSilnik === '1'); odswiez(); }
  });
  arkTresc.addEventListener('input', e => { if (e.target.id === 'prz-kwota') { const p = $('#prz-miara i', arkTresc); if (p) p.style.width = miara(k.parsujKwote(e.target.value)) + '%'; } });      // pasek pokazuje, jaka to część tego, co da się rozliczyć w miesiącu
  arkTresc.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.id === 'prz-kwota') { e.preventDefault(); dalej(); } });
  return { otworz, odswiez, aktywny };
}
