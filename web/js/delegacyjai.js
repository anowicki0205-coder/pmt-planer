// DelegAI — lokalny asystent rozmowy (wariant A: bez zewnętrznego modelu językowego).
// Odpowiada na pytania o miesiąc, który jest na ekranie (limity, dni i trasy, plan wizyt, podpisy, wysyłka) oraz o to, jak coś zrobić w aplikacji.
// To czysta funkcja: dostaje MIGAWKĘ danych (zwykły obiekt, bez DOM-u), zwraca odpowiedź i nazwy akcji do wykonania przez okno. Niczego nie zapisuje
// i nigdzie nie wysyła — cała „wiedza” to dane z urządzenia i krótka lista zasad aplikacji poniżej. Pytania spoza tej listy dostają uczciwe „nie wiem”
// i podpowiedzi, a nie zgadywanie. Testy: testy/delegacyjai_test.js (silnik) i testy/delegacyjai_app.js (okno w aplikacji).
//
// Migawka (ctx), wszystko poza `dzis` i `limit` opcjonalne:
//   dzis    'RRRR-MM-DD' — dzisiejsza data na urządzeniu
//   imie    pierwsze imię użytkownika
//   fmt     (liczba, miejsca) → napis, jak w aplikacji (spacja twarda w tysiącach, przecinek); bez niego działa wbudowany
//   limit   { pol, dzien, min }  — limit polecenia, limit dnia, najmniejsza kwota
//   m       miesiąc na ekranie: { rok, mies, demo, stan:'plan'|'gotowe', etap:'ustaw'|'podpisz'|'wyslij'|'wyslane'|'przyklad', kwota, suma, stawka, silnik, tryb,
//             wolne:[dni], robocze:liczba, dni:[{ d, data, km, suma, etapy:[{skad,dokad,wyjazd,przyjazd,km,kwota}] }],
//             polecenia:[{nr,od,do,kw}], rozliczenie:bool, podpisane:[bool …], wyslane:bool, wyslaneKiedy:napis }
//   punktyDnia(iso) → [{ m, lat, lng }]  — FUNKCJA na żądanie (nie dane migawki): miejscowości z trasy dnia, bez domu; używana tylko przy pytaniu o pogodę i słońce
//   okolicaDomu()  → { lat, lng } | null  — okolica domu zaokrąglona do 0,1° (ok. 11 km), tylko do liczenia słońca na urządzeniu; nigdy nie jest wysyłana
//   plan    plan wizyt: { przyklad, okolica, dni:[{ data, km, wizyty:[{ g, s, m, a, ok }] }] }
// Odpowiedź: { id, html, chipy:[pytania do kliknięcia], akcje:[{ id, t, arg? }] }.

import { swietaPL, swietoDnia, dzienTygodnia, czyRoboczy, roboczeMiesiaca, najblizszeSwieto, roznicaDni, slonce, naMinuty, opisSymbolu, ostrzezenia } from './wiedza.js';

const MIES_D = ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia'];
const MIES_M = ['styczeń', 'luty', 'marzec', 'kwiecień', 'maj', 'czerwiec', 'lipiec', 'sierpień', 'wrzesień', 'październik', 'listopad', 'grudzień'];
const DNI = ['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela'];
const DNI_PREF = [/^poniedzial/, /^wtor(ek|k)/, /^sro(da|dy|de|dzie)$/, /^czwart(ek|k)/, /^piat(ek|k)/, /^sobot/, /^niedziel/];      // tylko dni tygodnia: „piąte polecenie” nie jest piątkiem
const W_DNIA = ['w poniedziałek', 'we wtorek', 'w środę', 'w czwartek', 'w piątek', 'w sobotę', 'w niedzielę'];
const MIES_PREF = [/^stycz/, /^lut/, /^mar[cz]/, /^kwie/, /^maj/, /^czerw/, /^lip/, /^sierp/, /^wrze/, /^pazdz/, /^listop/, /^grud/];
const NBSP = ' ';

/** Małe litery bez polskich znaków i bez interpunkcji — do porównań. */
export const norm = s => String(s == null ? '' : s).toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9./:\- ]+/g, ' ').replace(/\s+/g, ' ').trim();
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const dwa = n => String(n).padStart(2, '0');
const fmtWbud = (n, d = 2) => { let [c, u] = Math.abs(n).toFixed(d).split('.'); c = c.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP); return (n < 0 ? '−' : '') + c + (u ? ',' + u : ''); };
const b = t => `<b>${esc(t)}</b>`;
/** Odmiana rzeczownika przy liczbie: 1 dzień, 2–4 dni, 5+ dni (z wyjątkiem 12–14). */
const licz = (n, jeden, kilka, wiele) => `${n} ${n === 1 ? jeden : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? kilka : wiele}`;

const isoOd = d => `${d.getFullYear()}-${dwa(d.getMonth() + 1)}-${dwa(d.getDate())}`;
const dataZ = iso => new Date(`${iso}T12:00:00`);
const plus = (iso, n) => { const d = dataZ(iso); d.setDate(d.getDate() + n); return isoOd(d); };
const dzienTyg = iso => (dataZ(iso).getDay() + 6) % 7;      // 0 = poniedziałek
const krotka = iso => `${Number(iso.slice(8, 10))}.${dwa(Number(iso.slice(5, 7)))}`;
/** „piątek 16.10” z dopiskiem „dziś”/„jutro”/„pojutrze”/„wczoraj”, gdy to prawda. */
function etykieta(iso, dzis) {
  const r = dzis ? Math.round((dataZ(iso) - dataZ(dzis)) / 86400000) : null;
  const slowo = r === 0 ? 'dziś, ' : r === 1 ? 'jutro, ' : r === 2 ? 'pojutrze, ' : r === -1 ? 'wczoraj, ' : '';
  return `${slowo}${DNI[dzienTyg(iso)]} ${krotka(iso)}`;
}
const okres = (p, mies) => p.od === p.do ? `${dwa(p.od)}.${dwa(mies)}` : `${dwa(p.od)}–${dwa(p.do)}.${dwa(mies)}`;

/* ============================== rozumienie pytania ============================== */
function rozbij(pytanie) { const s = norm(pytanie); return { s, t: s.split(' ').filter(Boolean) }; }
/** Czy któreś słowo pytania zaczyna się od któregoś z przedrostków (polskie końcówki: limit/limitu/limicie, podpis/podpisane…). */
const ma = (q, ...pref) => q.t.some(x => pref.some(p => x.startsWith(p)));
const zawiera = (q, ...frazy) => frazy.some(f => q.s.includes(f));
/** Całe słowo (nie przedrostek): „ok” nie ma łapać „okolicy”. */
const jest = (q, ...slowa) => q.t.some(x => slowa.includes(x));

/** Data wskazana w pytaniu: dzisiaj/jutro/pojutrze/wczoraj, 12.10, 12 października, 2026-10-12, „w piątek”. Zwraca { iso } albo { dzienTyg } albo null. */
function wskazanaData(q, dzis) {
  if (ma(q, 'pojutrz')) return { iso: plus(dzis, 2) };
  if (ma(q, 'jutr')) return { iso: plus(dzis, 1) };
  if (ma(q, 'wczor')) return { iso: plus(dzis, -1) };
  if (ma(q, 'dzis', 'dzisiaj', 'dzisiej')) return { iso: dzis };
  let m = q.s.match(/\b(20\d\d)-(\d\d)-(\d\d)\b/); if (m) return { iso: `${m[1]}-${m[2]}-${m[3]}` };
  m = q.s.match(/\b(\d{1,2})[./-](\d{1,2})(?:[./-](20\d\d|\d\d))?\b/);
  if (m && Number(m[1]) >= 1 && Number(m[1]) <= 31 && Number(m[2]) >= 1 && Number(m[2]) <= 12) {
    const rok = m[3] ? (m[3].length === 2 ? 2000 + Number(m[3]) : Number(m[3])) : Number(dzis.slice(0, 4));
    return { iso: `${rok}-${dwa(m[2])}-${dwa(m[1])}`, wyraznie: true };
  }
  for (let i = 0; i < q.t.length - 1; i++) {
    if (!/^\d{1,2}$/.test(q.t[i])) continue;
    const mi = MIES_PREF.findIndex(r => r.test(q.t[i + 1]));
    if (mi >= 0 && Number(q.t[i]) >= 1 && Number(q.t[i]) <= 31) return { iso: `${dzis.slice(0, 4)}-${dwa(mi + 1)}-${dwa(q.t[i])}`, wyraznie: true };
  }
  const w = q.t.map(x => DNI_PREF.findIndex(r => r.test(x))).find(i => i >= 0);
  if (w !== undefined) return { dzienTyg: w };
  return null;
}
const poprawnaData = iso => { const d = dataZ(iso); return !isNaN(d) && isoOd(d) === iso; };

/* ============================== dane: dzień wyjazdu, plan wizyt ============================== */
const trasaDnia = (ctx, iso) => ctx.m && ctx.m.dni ? ctx.m.dni.find(d => d.data === iso) || null : null;
const wizytyDnia = (ctx, iso) => ctx.plan && ctx.plan.dni ? ctx.plan.dni.find(d => d.data === iso) || null : null;
const aktywnoscDni = ctx => [...new Set([...(ctx.m && ctx.m.dni ? ctx.m.dni.map(d => d.data) : []), ...(ctx.plan && ctx.plan.dni ? ctx.plan.dni.map(d => d.data) : [])])].sort();
const nazwaMiesiaca = m => m ? `${MIES_M[m.mies - 1]} ${m.rok}` : '';

/** Zdanie o trasie dnia z dokumentów: godziny, kilometry, kwota, miejscowości. */
function opisTrasy(F, tr) {
  const e = tr.etapy || [], przyst = e.slice(0, -1).map(x => x.dokad);
  const miejsca = przyst.length > 8 ? `${przyst.slice(0, 8).map(esc).join(' → ')} → … (${przyst.length})` : przyst.map(esc).join(' → ');
  return `<p>Trasa: ${b(F(tr.km, 1) + ' km')} · ${b(F(tr.suma) + ' zł')}${e.length ? ` · wyjazd ${esc(e[0].wyjazd)}, powrót ${esc(e[e.length - 1].przyjazd)}` : ''}.</p>` +
    (przyst.length ? `<p class="ai-trasa">${esc(e[0].skad)} → ${miejsca} → ${esc(e[e.length - 1].dokad)}</p>` : '');
}
function opisWizyt(pl, ctx, iso) {
  const w = pl.wizyty || [], zr = w.filter(x => x.ok).length, n = w.findIndex(x => !x.ok);
  let h = `<p>Plan wizyt: ${b(licz(w.length, 'wizyta', 'wizyty', 'wizyt'))}${iso === ctx.dzis && w.length ? ` · odhaczone ${b(zr + ' z ' + w.length)}` : ''}.</p>`;
  if (iso === ctx.dzis && n >= 0) h += `<p>Następna: ${b(w[n].g)} ${esc(w[n].s)} · ${esc(w[n].m)}${w[n].a ? `, ${esc(w[n].a)}` : ''}.</p>`;
  else if (iso === ctx.dzis && w.length) h += '<p>Wszystko odhaczone — komplet na dziś.</p>';
  else h += `<ul class="ai-lista">${w.slice(0, 6).map(x => `<li><span class="ai-g">${esc(x.g)}</span> ${esc(x.s)} · ${esc(x.m)}</li>`).join('')}${w.length > 6 ? `<li class="ai-wiecej">… i ${w.length - 6} więcej</li>` : ''}</ul>`;
  return h;
}

/* ============================== odpowiedzi ============================== */
/** Twarda spacja między liczbą a jednostką, żeby „6,05 zł” nie rozrywało się na końcu wiersza. */
const wynik = (id, html, chipy = [], akcje = []) => ({ id, html: html.replace(/(\d) (zł|km|%)/g, `$1${NBSP}$2`), chipy, akcje });
const brakMiesiaca = () => wynik('brak-miesiaca', '<p>Nie widzę jeszcze miesiąca z danymi. Wpisz swoje dane i wygeneruj dokumenty — wtedy odpowiem o limitach, trasach i podpisach.</p>', ['Jak wygenerować dokumenty?', 'Do czego służysz?'], [{ id: 'dane', t: 'Moje dane' }]);

function odpDzien(ctx, F, iso, wyraznie) {
  const tr = trasaDnia(ctx, iso), pl = wizytyDnia(ctx, iso), et = etykieta(iso, ctx.dzis);
  if (!tr && !pl) {
    const gdzieMiesiac = ctx.m && !ctx.m.demo && Number(iso.slice(5, 7)) !== ctx.m.mies ? ` Na ekranie jest ${esc(nazwaMiesiaca(ctx.m))} — przełącz miesiąc u góry, jeśli chodzi o inny.` : '';
    const wolny = ctx.m && ctx.m.wolne && ctx.m.wolne.includes(Number(iso.slice(8, 10))) && Number(iso.slice(5, 7)) === ctx.m.mies && Number(iso.slice(0, 4)) === ctx.m.rok;
    const dzienPracy = ctx.m && ctx.m.stan === 'gotowe' && Number(iso.slice(5, 7)) === ctx.m.mies && Number(iso.slice(0, 4)) === ctx.m.rok;
    return wynik('dzien-pusty', `<p>${b(et)}: ${wolny ? 'masz zaznaczony dzień wolny.' : dzienPracy ? 'nie ma trasy ani wizyt w planie.' : 'nic tu nie widzę.'}${gdzieMiesiac}</p>`, ['Kiedy następna delegacja?', 'Ile dni z trasą w tym miesiącu?']);
  }
  let h = `<p>${b(et)}</p>`;
  if (tr) h += opisTrasy(F, tr);
  else if (ctx.m && ctx.m.stan === 'plan' && Number(iso.slice(5, 7)) === ctx.m.mies) h += '<p>Trasa tego dnia powstanie po wygenerowaniu dokumentów.</p>';
  if (pl) h += opisWizyt(pl, ctx, iso) + (ctx.plan && ctx.plan.przyklad ? `<p class="ai-przypis">To przykładowy plan${ctx.plan.okolica ? ' z okolicy: ' + esc(ctx.plan.okolica) : ''} — sklepy są wymyślone, prawdziwy ułoży „Plan wizyt”.</p>` : '');
  if (pl && pl.wizyty.length && iso === ctx.dzis) return wynik('dzien', h, ['Kiedy następna delegacja?', 'Ile km w tym miesiącu?'], [{ id: 'dzis', t: 'Pokaż plan na dziś' }]);
  return wynik('dzien', h, ['Kiedy następna delegacja?', 'Ile km w tym miesiącu?'], tr && Number(iso.slice(5, 7)) === ctx.m.mies ? [{ id: 'dzien', t: 'Pokaż ten dzień', arg: Number(iso.slice(8, 10)) }] : []);
}
function odpDzienTygodnia(ctx, F, wd) {
  const dni = aktywnoscDni(ctx).filter(i => dzienTyg(i) === wd);
  if (!dni.length) return wynik('dzien-pusty', `<p>${esc(W_DNIA[wd][0].toUpperCase() + W_DNIA[wd].slice(1))} nie widzę żadnej trasy ani wizyt${ctx.m ? ` (${esc(nazwaMiesiaca(ctx.m))})` : ''}.</p>`, ['Kiedy następna delegacja?']);
  const przod = dni.filter(i => i >= ctx.dzis), cel = przod.length ? przod[0] : dni[0];
  const r = odpDzien(ctx, F, cel);
  const inne = dni.filter(i => i !== cel);
  if (inne.length) r.html += `<p class="ai-przypis">Dni z trasą lub planem ${W_DNIA[wd]} także: ${inne.slice(0, 6).map(krotka).join(', ')}${inne.length > 6 ? '…' : ''}. Zapytaj o konkretną datę, np. „co ${krotka(inne[0])}?”.</p>`;
  return r;
}
function odpNastepna(ctx, F) {
  const dni = aktywnoscDni(ctx), przod = dni.filter(i => i >= ctx.dzis);
  if (!dni.length) return ctx.m ? wynik('nastepna', '<p>Nie ma jeszcze dni z trasą — pojawią się po wygenerowaniu dokumentów.</p>', ['Jak wygenerować dokumenty?']) : brakMiesiaca();
  if (!przod.length) return wynik('nastepna', `<p>W tym, co widzę${ctx.m ? ` (${esc(nazwaMiesiaca(ctx.m))})` : ''}, nie ma już nic do przodu — ostatnia trasa była ${b(etykieta(dni[dni.length - 1], ctx.dzis))}.</p><p>Zmień miesiąc u góry albo wygeneruj następny.</p>`, ['Ile km w tym miesiącu?']);
  const r = odpDzien(ctx, F, przod[0]); r.id = 'nastepna'; r.html = `<p>Najbliższy wyjazd:</p>` + r.html;
  return r;
}
function odpLimit(ctx, F) {
  const m = ctx.m; if (!m || !m.polecenia || !m.polecenia.length) {
    return wynik('limit', `<p>Limit jednego polecenia to ${b(F(ctx.limit.pol) + ' zł')}, a jednego dnia — do ${b(F(ctx.limit.dzien) + ' zł')}. Po wygenerowaniu pokażę, ile którego polecenia zostało do limitu.</p>`, ['Jak wygenerować dokumenty?']);
  }
  const wiersze = m.polecenia.map(p => { const zost = ctx.limit.pol - p.kw; return { p, zost, proc: Math.round(p.kw / ctx.limit.pol * 100) }; });
  const najb = wiersze.reduce((a, x) => x.zost < a.zost ? x : a);
  let h = `<p>Limit polecenia: ${b(F(ctx.limit.pol) + ' zł')} (jeden dzień — do ${F(ctx.limit.dzien)} zł).</p><ul class="ai-lista">` +
    wiersze.map(x => `<li class="ai-lim"><span>${b('P' + x.p.nr)} <span class="ai-g">${okres(x.p, m.mies)}</span> · ${F(x.p.kw)} zł</span><span class="ai-reszta">zostaje ${b(F(x.zost) + ' zł')} <span class="ai-przypis">(${x.proc} %)</span></span><span class="ai-pasek${x.proc >= 85 ? ' blisko' : ''}" style="--p:${Math.min(1, Math.max(0, x.p.kw / ctx.limit.pol)).toFixed(3)}" aria-hidden="true"></span></li>`).join('') + '</ul>';
  h += najb.zost < 0 ? `<p>Uwaga: ${b('P' + najb.p.nr)} przekracza limit o ${F(-najb.zost)} zł.</p>` : `<p>Najbliżej limitu: ${b('P' + najb.p.nr)} — brakuje ${F(najb.zost)} zł do progu.</p>`;
  return wynik('limit', h, ['Co zostało do podpisu?', 'Ile mam razem w tym miesiącu?']);
}
function odpSuma(ctx, F) {
  const m = ctx.m; if (!m || m.stan !== 'gotowe' || !m.dni.length) {
    return m ? wynik('suma', `<p>Dokumenty nie są jeszcze wygenerowane${m.kwota ? `. Ustawiona kwota na ${esc(nazwaMiesiaca(m))}: ${b(F(m.kwota) + ' zł')}` : ''}. Sumy dni i kilometry pojawią się po generowaniu.</p>`, ['Jak wygenerować dokumenty?']) : brakMiesiaca();
  }
  const km = m.dni.reduce((a, d) => a + d.km, 0), najd = m.dni.reduce((a, d) => d.suma > a.suma ? d : a);
  const h = `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))}: ${b(F(m.suma) + ' zł')} za ${b(licz(m.dni.length, 'dzień', 'dni', 'dni'))} z trasą, razem ${b(F(km, 1) + ' km')}.</p>` +
    `<p>Stawka za kilometr: ${F(m.stawka)} zł (auto ${m.silnik ? 'powyżej' : 'do'} 900 cm³). Najdroższy dzień: ${b(etykieta(najd.data))} — ${F(najd.suma)} zł, ${F(najd.km, 1)} km.</p>`;
  return wynik('suma', h, ['Ile mam do limitu?', 'Kiedy następna delegacja?']);
}
function odpIleDni(ctx) {
  const m = ctx.m; if (!m) return brakMiesiaca();
  const wol = (m.wolne || []).length;
  const h = m.stan === 'gotowe'
    ? `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))}: ${b(licz(m.dni.length, 'dzień', 'dni', 'dni'))} z trasą w ${b(licz(m.polecenia.length, 'poleceniu', 'poleceniach', 'poleceniach'))} (plus rozliczenie wydatków). Dni pracy: ${m.robocze}${wol ? `, dni wolnych: ${wol}` : ''}.</p>`
    : `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))}: dni pracy ${b(m.robocze)}${wol ? `, dni wolnych ${b(wol)}` : ''}. Trasy ułożę po wygenerowaniu dokumentów.</p>`;
  return wynik('ile-dni', h, ['Ile mam razem w tym miesiącu?', 'Ile mam do limitu?']);
}
/** Miejscowości z tras miesiąca (bez domu), bez powtórzeń, w kolejności dni. */
function odpMiejscowosci(ctx) {
  const m = ctx.m; if (!m || !m.dni || !m.dni.length) return m ? wynik('miejscowosci', '<p>Miejscowości pojawią się po wygenerowaniu dokumentów — wtedy ułożę trasy.</p>', ['Jak wygenerować dokumenty?']) : brakMiesiaca();
  const dom = m.dni[0].etapy[0].skad, widziane = new Set(), L = [];
  for (const d of m.dni) for (const e of d.etapy) if (e.dokad !== dom && !widziane.has(e.dokad)) { widziane.add(e.dokad); L.push(e.dokad); }
  return wynik('miejscowosci', `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))}: ${b(licz(L.length, 'miejscowość', 'miejscowości', 'miejscowości'))} (każda tylko raz): ${L.slice(0, 24).map(esc).join(', ')}${L.length > 24 ? ` i ${L.length - 24} więcej` : ''}.</p>`, ['Dlaczego te miejscowości?', 'Kiedy następna delegacja?']);
}
function odpWolne(ctx) {
  const m = ctx.m; if (!m) return brakMiesiaca();
  const w = (m.wolne || []).slice().sort((a, c) => a - c);
  if (!w.length) return wynik('wolne-lista', `<p>W ${esc(nazwaMiesiaca(m))} nie masz zaznaczonych dni wolnych — wszystkie dni robocze są do pracy.</p>`, ['Jak zaznaczyć urlop?']);
  const dt = d => `${d}.${dwa(m.mies)} (${DNI[dzienTyg(`${m.rok}-${dwa(m.mies)}-${dwa(d)}`)]})`;
  return wynik('wolne-lista', `<p>Dni wolne w ${esc(nazwaMiesiaca(m))}: ${b(w.length)} — ${w.map(dt).map(esc).join(', ')}.</p>`, ['Jak zaznaczyć urlop?', 'Ile dni z trasą w tym miesiącu?']);
}
function odpKoniecMiesiaca(ctx) {
  const m = ctx.m; if (!m) return brakMiesiaca();
  const ost = new Date(m.rok, m.mies, 0).getDate(), teraz = ctx.dzis.slice(0, 7) === `${m.rok}-${dwa(m.mies)}` ? Number(ctx.dzis.slice(8, 10)) : null;
  if (teraz === null) return wynik('koniec-miesiaca', `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))} nie jest bieżącym miesiącem, więc nie liczę dni do jego końca.</p>`, ['Kiedy następna delegacja?']);
  const zost = ost - teraz, przed = (m.dni || []).filter(d => d.data >= ctx.dzis).length;
  return wynik('koniec-miesiaca', `<p>Do końca miesiąca ${b(licz(zost, 'dzień', 'dni', 'dni'))}${m.stan === 'gotowe' ? `, w tym ${b(licz(przed, 'dzień', 'dni', 'dni'))} z trasą przed Tobą (licząc dziś)` : ''}.</p>`, ['Kiedy następna delegacja?', 'Co mam teraz zrobić?']);
}
const nazwyDok = (m, idx) => idx.map(i => i < m.polecenia.length ? 'P' + m.polecenia[i].nr : 'rozliczenie wydatków');
function odpPodpisy(ctx) {
  const m = ctx.m; if (!m || m.stan !== 'gotowe' || !m.polecenia.length) return m ? wynik('podpisy', '<p>Dokumenty do podpisu powstaną po wygenerowaniu miesiąca.</p>', ['Jak wygenerować dokumenty?']) : brakMiesiaca();
  const razem = m.polecenia.length + (m.rozliczenie ? 1 : 0), czeka = []; for (let i = 0; i < razem; i++) if (!m.podpisane[i]) czeka.push(i);
  const zrobione = razem - czeka.length;
  if (m.wyslane) return wynik('podpisy', `<p>Wszystko gotowe: ${b(zrobione + ' z ' + razem)} dokumentów, a miesiąc jest już wysłany${m.wyslaneKiedy ? ` (${esc(m.wyslaneKiedy)})` : ''}.</p>`, ['Ile mam razem w tym miesiącu?']);
  if (!czeka.length) return wynik('podpisy', `<p>Wszystko podpisane i sprawdzone: ${b(zrobione + ' z ' + razem)}. Zostało tylko ${b('wysłanie')}.</p>`, ['Jak wysłać dokumenty?'], [{ id: 'wyslij', t: 'Przejdź do wysyłki' }]);
  const nazwy = nazwyDok(m, czeka), rozl = czeka.includes(m.polecenia.length);
  return wynik('podpisy', `<p>Gotowe: ${b(zrobione + ' z ' + razem)}. Czeka: ${nazwy.map(b).join(', ')}.</p>${rozl ? '<p class="ai-przypis">Rozliczenie wydatków nie wymaga podpisu — wystarczy wgrać plik.</p>' : ''}`, ['Jak podpisać dokumenty?', 'Gdzie są moje pliki?'], [{ id: 'podpis', t: 'Otwórz podpisywanie' }]);
}
function odpWyslane(ctx) {
  const m = ctx.m; if (!m) return brakMiesiaca();
  if (m.wyslane) return wynik('wyslane', `<p>Tak — dokumenty za ${esc(nazwaMiesiaca(m))} są ${b('wysłane')}${m.wyslaneKiedy ? `: ${esc(m.wyslaneKiedy)}` : ''}.</p>`, ['Ile mam razem w tym miesiącu?', 'Kiedy następna delegacja?']);
  if (m.demo) return wynik('wyslane', '<p>To przykładowy miesiąc — niczego nie wysyła się naprawdę.</p>', ['Jak wygenerować dokumenty?']);
  if (m.stan !== 'gotowe') return wynik('wyslane', `<p>Jeszcze nie: dokumenty za ${esc(nazwaMiesiaca(m))} nie są nawet wygenerowane.</p>`, ['Jak wygenerować dokumenty?']);
  return wynik('wyslane', `<p>Jeszcze nie — miesiąc ${esc(nazwaMiesiaca(m))} nie jest wysłany. Najpierw podpisz i wgraj dokumenty, potem odblokuje się wysyłka.</p>`, ['Co zostało do podpisu?', 'Jak wysłać dokumenty?'], [{ id: 'podpis', t: 'Otwórz podpisywanie' }]);
}
function odpCoDalej(ctx) {
  const m = ctx.m; if (!m) return brakMiesiaca();
  const imie = (ctx.imie || '').split(' ')[0];
  switch (m.etap) {
    case 'przyklad': return wynik('co-dalej', '<p>To jest ' + b('przykładowy miesiąc') + ' — tak wygląda gotowy komplet. Żeby zacząć naprawdę, wróć do swojego miesiąca (wybierz go u góry) i wygeneruj dokumenty.</p>', ['Jak wygenerować dokumenty?', 'Co to jest limit?']);
    case 'ustaw': return wynik('co-dalej', `<p>${esc(nazwaMiesiaca(m)[0].toUpperCase() + nazwaMiesiaca(m).slice(1))} czeka na ${b('wygenerowanie')}: kliknij „Rozlicz krok po kroku” — zapytam o kwotę i dni wolne, a potem wygeneruję dokumenty. Dni pracy: ${m.robocze}${m.kwota ? `, kwota ${F2(ctx, m.kwota)} zł` : ', kwoty jeszcze nie ma'}.</p>`, ['Jak wygenerować dokumenty?', 'Jak zaznaczyć urlop?']);
    case 'podpisz': { const r = odpPodpisy(ctx); r.id = 'co-dalej'; r.html = `<p>Następny krok: ${b('podpisanie')}.</p>` + r.html; return r; }
    case 'wyslij': return wynik('co-dalej', `<p>${imie ? esc(imie) + ', w' : 'W'}szystko podpisane — zostało ${b('wysłanie')}. W oknie dokumentów przygotuję wiadomość; wyślij ją z poczty i kliknij „Wiadomość wysłana”.</p>`, ['Jak wysłać dokumenty?'], [{ id: 'wyslij', t: 'Przejdź do wysyłki' }]);
    case 'wyslane': return wynik('co-dalej', `<p>Miesiąc ${esc(nazwaMiesiaca(m))} jest ${b('zamknięty')}${m.wyslaneKiedy ? ` (wysłano: ${esc(m.wyslaneKiedy)})` : ''}. Nic więcej tu nie czeka — możesz przejść do następnego miesiąca.</p>`, ['Kiedy następna delegacja?', 'Ile mam razem w tym miesiącu?']);
    default: return wynik('co-dalej', '<p>Nie wiem, na jakim etapie jest ten miesiąc.</p>');
  }
}
const F2 = (ctx, v) => (ctx.fmt || fmtWbud)(v);
function odpPostepDzis(ctx) {
  const pl = wizytyDnia(ctx, ctx.dzis);
  if (!pl || !pl.wizyty.length) return wynik('postep', '<p>Na dziś nie ma planu wizyt.</p>', ['Kiedy następna delegacja?']);
  const w = pl.wizyty, zr = w.filter(x => x.ok).length, n = w.findIndex(x => !x.ok);
  return wynik('postep', `<p>Odhaczone: ${b(zr + ' z ' + w.length)}. ${n >= 0 ? `Zostało ${b(w.length - zr)}; następna ok. ${b(w[n].g)} — ${esc(w[n].s)} · ${esc(w[n].m)}.` : 'Komplet — wszystko na dziś zrobione.'}</p>`, ['Kiedy następna delegacja?'], [{ id: 'dzis', t: 'Pokaż plan na dziś' }]);
}

/* ---- krótkie poradniki (jak coś zrobić) ---- */
const PORADNIKI = {
  generowanie: () => wynik('jak-generowanie', '<p>Generowanie krok po kroku:</p><ol class="ai-kroki"><li>Uzupełnij ' + b('Moje dane') + ' (imię, PESEL, adres).</li><li>Kliknij ' + b('Rozlicz krok po kroku') + ': wpisz kwotę miesiąca i zaznacz dni wolne.</li><li>Kliknij ' + b('Generuj dokumenty') + ' (za pierwszym razem sprawdzisz jeszcze podsumowanie) — trasy ułożą się na Twoim urządzeniu.</li></ol>', ['Jak zaznaczyć urlop?', 'Co to jest limit?'], [{ id: 'dane', t: 'Moje dane' }]),
  podpis: () => wynik('jak-podpis', '<p>Okno podpisu prowadzi krok po kroku:</p><ol class="ai-kroki"><li>' + b('Wybierz sposób') + ' — elektronicznie na gov.pl (Profil Zaufany) albo odręcznie (wydruk i skan). Zmienisz go przyciskiem ' + b('Wstecz') + '.</li><li>' + b('Podpisz') + ' dokumenty; gov.pl przyjmuje najwyżej 5 plików naraz.</li><li>' + b('Wgraj') + ' podpisane pliki (przeciągnij je w okno albo wybierz).</li><li>' + b('Sprawdzenie') + ' — aplikacja zaznaczy, które dokumenty są gotowe.</li><li>' + b('Wyślij') + ' — gdy wszystko jest podpisane, przygotuję wiadomość z paczką.</li></ol><p class="ai-przypis">Rozliczenia wydatków nie podpisujesz — tylko je wgrywasz.</p>', ['Gdzie są moje pliki?', 'Co zostało do podpisu?'], [{ id: 'podpis', t: 'Otwórz podpisywanie' }]),
  wysylka: () => wynik('jak-wysylka', '<p>Wysyłka jest ostatnim krokiem okna dokumentów: gdy wszystkie dokumenty są podpisane i wgrane, aplikacja przygotuje wiadomość z paczką dla odbiorcy (na telefonie po kliknięciu ' + b('Wyślij') + '). Wyślij ją z poczty, a potem kliknij ' + b('Wiadomość wysłana') + ' — to zamyka miesiąc.</p>', ['Co zostało do podpisu?'], [{ id: 'wyslij', t: 'Przejdź do wysyłki' }]),
  wolne: () => wynik('jak-wolne', '<p>Urlop i dni wolne zaznaczasz w kalendarzu: ' + b('kliknij dzień') + ', a żeby zaznaczyć kilka naraz, ' + b('przeciągnij po dniach') + ' (przeciągnięcie od dnia wolnego przywraca dni do pracy). Najlepiej zrób to przed generowaniem.</p>', ['Jak zmienić kwotę?', 'Jak wygenerować dokumenty?']),
  kwota: () => wynik('jak-kwota', '<p>Kwotę ' + b('wpisujesz') + ' w dużym polu z cyframi. Po wygenerowaniu kliknięcie w kwotę zapyta „Zmienić kwotę?” — zmiana usuwa dokumenty (razem z wgranymi podpisami) i generuje je od nowa, więc robisz to świadomie.</p>', ['Co to jest limit?', 'Ile mam razem w tym miesiącu?']),
  pliki: () => wynik('gdzie-pliki', '<p>Pobrane dokumenty lądują tam, gdzie przeglądarka zapisuje pliki (zwykle folder ' + b('Pobrane') + '). Na komputerze (Chrome, Edge) najwygodniej wskazać w aplikacji folder ' + b('delegacje') + ' — wtedy pliki każdego miesiąca trafiają do jego podfolderu, a podpisane dokumenty wczytują się same.</p><p class="ai-przypis">Na telefonie i w Firefoksie wystarczy przeciągnąć albo wybrać podpisane pliki w oknie dokumentów.</p>', ['Jak podpisać dokumenty?'], [{ id: 'podpis', t: 'Otwórz podpisywanie' }]),
  instalacja: () => wynik('instalacja', '<p>Aplikację można dodać do ekranu głównego telefonu, a na komputerze zainstalować jako osobne okno. Pokażę kroki dla tego urządzenia (i kod QR, jeśli jesteś na komputerze).</p>', [], [{ id: 'instalacja', t: 'Pokaż instalację' }]),
  uwaga: () => wynik('uwaga', '<p>Coś nie działa albo masz pomysł? Użyj ' + b('„Napisz uwagę”') + ' — dołączy dane techniczne (bez Twoich danych osobowych) i pomoże je skopiować lub wysłać.</p>', [], [{ id: 'uwaga', t: 'Napisz uwagę' }]),
  trasy: () => wynik('trasy', '<p>Trasy układa program na Twoim urządzeniu: wyjeżdżasz z domu i wracasz do domu, ' + b('każda miejscowość pojawia się w miesiącu tylko raz') + ', a układ zależy od Twojego PESEL-u, więc każdy ma własną trasę. Kilometry są z mapy (bez internetu — z szacunku), a godziny uwzględniają porę dnia: wieczorem jedzie się szybciej, w szczycie wolniej.</p>', ['Ile km w tym miesiącu?', 'Co to jest limit?']),
  limitCo: () => wynik('limit-co', '<p>Limit to górna granica kwoty: ' + b('jedno polecenie') + ' nie może przekroczyć ustalonej kwoty, a ' + b('jeden dzień') + ' ma własny, niższy próg. Program tak dzieli dni między polecenia, żeby się mieściły — na kafelku „Dokumenty” widać, jak blisko limitu jest każde.</p>', ['Ile mam do limitu?']),
  tryb: () => wynik('tryb', '<p>' + b('Tryb pracy') + ' to „Tydzień” albo „Wieczory” (16:30–22:00) — od niego zależą godziny na dokumentach. ' + b('Auto') + ': powyżej albo do 900 cm³, co zmienia stawkę za kilometr. Oba ustawisz przed generowaniem; po generowaniu zmiana usuwa dokumenty tego miesiąca (aplikacja zapyta).</p>', ['Ile mam razem w tym miesiącu?']),
  usun: () => wynik('usun', '<p>Dokumenty miesiąca usuwa się przez ' + b('„Wygenerować od nowa?”') + ' — okno pojawia się po kliknięciu w dużą kwotę (albo przy zmianie trybu pracy i auta). Usuwa dokumenty razem z wgranymi podpisami, więc aplikacja zawsze pyta o potwierdzenie. Całe konto z urządzenia czyści dopiero „Usuń dane z urządzenia” w Moich danych.</p>', ['Jak zmienić kwotę?'], [{ id: 'dane', t: 'Moje dane' }]),
  haslo: () => wynik('haslo', '<p>Hasło zmienisz w menu konta (kółko z inicjałem w prawym górnym rogu) → ' + b('Zmień hasło') + '.</p>', ['Jak zmienić dane osobowe?'], [{ id: 'haslo', t: 'Zmień hasło' }]),
  dane: () => wynik('dane', '<p>Imię, PESEL, adres i stanowisko ustawiasz w ' + b('Moich danych') + ' (menu konta → „Moje dane”). Po zmianie adresu kolejne miesiące układają się od nowego domu; dokumenty już wygenerowane zostają, jakie były.</p>', ['Jak wygenerować dokumenty?'], [{ id: 'dane', t: 'Moje dane' }]),
  motyw: () => wynik('motyw', '<p>Wygląd przełączysz między ' + b('Nocą') + ' a ' + b('Dniem') + ' przyciskiem z księżycem albo słońcem w górnym pasku. Przełączyć teraz?</p>', [], [{ id: 'motyw', t: 'Przełącz motyw' }]),
  prywatnosc: () => wynik('prywatnosc', '<p>Nasza rozmowa ' + b('zostaje na tym urządzeniu') + ': działam lokalnie, bez zewnętrznego modelu językowego, treści pytań nie wysyłam i nie zapisuję na dysku — znika po odświeżeniu strony albo po „Wyczyść rozmowę”.</p><p class="ai-przypis">Jedyny wyjątek to pytanie o pogodę: wtedy aplikacja pobiera prognozę przez serwer firmy i wysyła tylko współrzędne miejscowości z Twojej trasy (zaokrąglone do ok. 1 km) — bez adresu domowego, imienia i treści pytania.</p>', ['Do czego służysz?']),
};

function odpKim(ctx) {
  return wynik('kim', '<p>Jestem ' + b('DelegAI') + ' — asystent, który zna Twój miesiąc na ekranie. Mogę powiedzieć:</p><ul class="ai-lista"><li>gdzie jedziesz dziś, jutro, w piątek albo konkretnego dnia,</li><li>ile zostało do limitu i ile masz razem,</li><li>co jeszcze czeka na podpis i czy dokumenty są wysłane,</li><li>jaka będzie pogoda na Twojej trasie (prognoza na ok. 10 dni) i czy wrócisz przed zmrokiem,</li><li>kiedy wschodzi i zachodzi słońce, kiedy jest najbliższe święto i ile jest dni roboczych,</li><li>jak coś zrobić: generowanie, podpis, wysyłka, urlop, pliki.</li></ul><p class="ai-przypis">Odpowiadam na to, co wiem z danych w aplikacji, z kalendarza i z prognozy — przy innych pytaniach powiem uczciwie, że nie wiem.</p>', podpowiedzi(ctx));
}
function odpPowitanie(ctx) {
  const imie = (ctx.imie || '').split(' ')[0];
  return wynik('powitanie', `<p>Cześć${imie ? ', ' + esc(imie) : ''}! Jestem ${b('DelegAI')}. Zapytaj o limity, dni i trasy, podpisy albo wysyłkę — odpowiadam z danych na Twoim urządzeniu.</p>`, podpowiedzi(ctx));
}
function odpDzieki() { return wynik('dzieki', '<p>Proszę! Pytaj dalej, jeśli czegoś potrzebujesz.</p>', ['Co mam teraz zrobić?']); }
function odpNieWiem(ctx) {
  return wynik('nie-wiem', '<p>Tego nie wiem na pewno — znam dane z aplikacji (limity, dni, trasy, podpisy, wysyłka) i podstawowe zasady jej użycia. Spróbuj inaczej sformułować pytanie albo wybierz jedno z poniższych.</p>', podpowiedzi(ctx), [{ id: 'uwaga', t: 'Napisz uwagę' }]);
}

/** Podpowiedzi pod polem pytania zależne od tego, co jest na ekranie. */
export function podpowiedzi(ctx) {
  const m = ctx.m, L = [];
  if (!m) return ['Jak wygenerować dokumenty?', 'Do czego służysz?', 'Jak zainstalować aplikację?'];
  L.push('Co mam teraz zrobić?');
  if (ctx.plan && wizytyDnia(ctx, ctx.dzis)) L.push('Gdzie jadę dziś?');
  if (m.stan === 'gotowe') { const bliska = aktywnoscDni(ctx).find(d => d >= ctx.dzis && miejscowosciDnia(ctx, d).length && Math.round((dataZ(d) - dataZ(ctx.dzis)) / 86400000) <= DNI_DO_PRZODU); if (bliska) L.push('Jaka będzie pogoda na trasie?'); }
  if (m.stan === 'gotowe') L.push('Ile mam do limitu?', 'Kiedy następna delegacja?', m.etap === 'wyslane' ? 'Ile mam razem w tym miesiącu?' : 'Co zostało do podpisu?');
  else L.push('Jak wygenerować dokumenty?', 'Jak zaznaczyć urlop?', 'Co to jest limit?');
  return L.slice(0, 4);
}

/* ============================== wiedza ogólna: pogoda, słońce, kalendarz ============================== */
const stopnie = n => (n < 0 ? '−' : '') + Math.abs(n);
const kmh = ms => Math.round(ms * 3.6);
const DNI_DO_PRZODU = 9;      // prognoza MET obejmuje ok. 10 dób: dziś + 9
/** Miejscowości z trasy dnia (ctx.punktyDnia daje je bez domu), nie więcej niż 6, rozłożone równomiernie wzdłuż trasy. */
function miejscowosciDnia(ctx, iso) {
  const p = typeof ctx.punktyDnia === 'function' ? ctx.punktyDnia(iso) || [] : [];
  const uniq = []; for (const x of p) if (x && Number.isFinite(x.lat) && Number.isFinite(x.lng) && !uniq.some(u => u.m === x.m)) uniq.push(x);
  return uniq.length <= 6 ? uniq : Array.from({ length: 6 }, (_, i) => uniq[Math.round(i * (uniq.length - 1) / 5)]);
}
/** Dzień, o który pytano: data z pytania, „w piątek” = najbliższy piątek od dziś; bez daty — najbliższy dzień z trasą (gdy pytanie o trasę) albo dziś. */
function dzienPytania(q, ctx, domyslnieTrasa) {
  const w = wskazanaData(q, ctx.dzis);
  if (w && w.iso) return w.iso;
  if (w && w.dzienTyg !== undefined) { for (let i = 0; i < 7; i++) { const iso = plus(ctx.dzis, i); if (dzienTyg(iso) === w.dzienTyg) return iso; } }
  if (domyslnieTrasa) { const d = aktywnoscDni(ctx).find(x => x >= ctx.dzis && trasaDnia(ctx, x)); if (d) return d; }
  return ctx.dzis;
}
const dlugoscDnia = s => { const m = s.minZ - s.minW; return `${Math.floor(m / 60)} h ${dwa(m % 60)} min`; };
/** Zdanie o tym, jak trasa dnia ma się do wschodu i zachodu słońca (godziny wyjazdu i powrotu są z dokumentów). */
function zdanieOZmroku(tr, s) {
  const e = (tr && tr.etapy) || []; if (!e.length || !s) return '';
  const wyj = naMinuty(e[0].wyjazd), pow = naMinuty(e[e.length - 1].przyjazd); if (wyj == null || pow == null) return '';
  const c = [];
  if (wyj < s.minW) c.push(`wyjeżdżasz o ${esc(e[0].wyjazd)}, jeszcze przed wschodem słońca (${s.wschod}) — pierwsze kilometry po ciemku`);
  if (pow > s.minZ) c.push(`wracasz około ${esc(e[e.length - 1].przyjazd)}, czyli ${licz(pow - s.minZ, 'minutę', 'minuty', 'minut')} po zachodzie słońca (${s.zachod}) — końcówka trasy po ciemku`);
  else if (s.minZ - pow < 45) c.push(`wracasz około ${esc(e[e.length - 1].przyjazd)}, tuż przed zachodem słońca (${s.zachod})`);
  else if (!c.length) c.push(`wyjeżdżasz o ${esc(e[0].wyjazd)}, a wracasz około ${esc(e[e.length - 1].przyjazd)} — całą trasę masz za dnia`);
  else c.push(`wracasz około ${esc(e[e.length - 1].przyjazd)}, jeszcze za dnia`);
  return `<p>Twoja trasa: ${c.join('; ')}.</p>`;
}
const srodek = pts => ({ lat: pts.reduce((a, p) => a + p.lat, 0) / pts.length, lng: pts.reduce((a, p) => a + p.lng, 0) / pts.length });

/** Pogoda: odpowiedź powstaje w dwóch krokach. Tu — pytanie o dzień i miejscowości; okno rozmowy pobiera prognozę (przez serwer aplikacji) i dopiero opiszPogode() układa odpowiedź. */
function odpPogoda(ctx, q) {
  const iso = dzienPytania(q, ctx, true), et = etykieta(iso, ctx.dzis), r = Math.round((dataZ(iso) - dataZ(ctx.dzis)) / 86400000);
  const chipy = ['Co mam teraz zrobić?', 'Kiedy następna delegacja?'];
  if (!poprawnaData(iso)) return odpNieWiem(ctx);
  if (r < 0) return wynik('pogoda-brak', `<p>${b(et)}: ten dzień już minął — prognozę mam tylko od dziś, na ok. 10 dni do przodu.</p>`, chipy);
  if (r > DNI_DO_PRZODU) return wynik('pogoda-brak', `<p>${b(et)}: to za daleko — prognoza sięga ok. 10 dni od dziś (do ${esc(etykieta(plus(ctx.dzis, DNI_DO_PRZODU), null))}).</p>`, chipy);
  const tr = trasaDnia(ctx, iso), miejsca = miejscowosciDnia(ctx, iso);
  if (!miejsca.length) return wynik('pogoda-brak', `<p>${b(et)}: ${tr ? 'nie mam współrzędnych miejscowości z tej trasy' : 'nie mam trasy na ten dzień, więc nie wiem, dla jakich miejscowości sprawdzić prognozę'}.</p><p class="ai-przypis">Prognozę podaję dla miejscowości z wygenerowanej trasy — adresu domowego nie sprawdzam ani nie wysyłam.</p>`, chipy);
  const w = wynik('pogoda-czekaj', `<p>Sprawdzam prognozę na ${b(et)}…</p>`, []);
  w.potrzebuje = { rodzaj: 'pogoda', iso, punkty: miejsca.map(x => ({ m: x.m, lat: x.lat, lng: x.lng })) };
  return w;
}
/** Układa odpowiedź o pogodzie z prognozy pobranej przez okno rozmowy. odp: { ok, powod:'logowanie'|'nieznana'|'dostep'|'siec', limit, punkty:[{ dni:[{ data, tmin, tmax, opad, wiatr, symbol }] } | null] }. */
export function opiszPogode(ctx, zad, odp) {
  const F = ctx.fmt || fmtWbud, et = etykieta(zad.iso, ctx.dzis), chipy = ['Czy wrócę przed zmrokiem?', 'Co mam teraz zrobić?'];
  const brak = tekst => wynik('pogoda-brak', `<p>${tekst}</p>`, ['Co mam teraz zrobić?']);
  if (!odp || odp.ok === false) {
    switch (odp && odp.powod) {
      case 'logowanie': return brak('Prognozę pobieram przez serwer aplikacji, a do tego trzeba być zalogowanym hasłem (w przykładzie się nie da). Wyloguj się i zaloguj ponownie.');
      case 'nieznana': return brak('Prognoza pogody nie jest jeszcze włączona po stronie serwera — administrator musi zaktualizować skrypt aplikacji.');
      case 'dostep': return brak('Twój dostęp do aplikacji wygasł — skontaktuj się z administratorem.');
      default: return brak('Nie udało się teraz pobrać prognozy (brak połączenia z serwerem albo serwer jest zajęty). Spróbuj za chwilę.');
    }
  }
  const dane = (odp.punkty || []).map((p, i) => { const d = p && Array.isArray(p.dni) && p.dni.find(x => x.data === zad.iso); return d && zad.punkty[i] ? { ...d, m: zad.punkty[i].m } : null; }).filter(Boolean);
  if (!dane.length) return brak(odp.limit ? 'Prognoza jest chwilowo niedostępna (wyczerpany dzienny limit zapytań) — spróbuj za kilka godzin.' : `Nie mam prognozy na ${b(et)} — dostawca danych jej nie opublikował albo jest niedostępny. Spróbuj później.`);
  const tmin = Math.min(...dane.map(d => d.tmin)), tmax = Math.max(...dane.map(d => d.tmax)), opad = Math.max(...dane.map(d => d.opad)), wiatr = Math.max(...dane.map(d => d.wiatr));
  let h = `<p>${b(et)} — prognoza dla ${licz(dane.length, 'miejscowość', 'miejscowości', 'miejscowości')} na trasie:</p>` +
    `<p>temperatura od ${b(stopnie(tmin) + ' °C')} do ${b(stopnie(tmax) + ' °C')}, ${opad > 0 ? 'opad do ' + b(F(opad, 1) + ' mm') : 'bez opadów'}, wiatr do ${b(kmh(wiatr) + ' km/h')}.</p>` +
    `<ul class="ai-lista">${dane.map(d => { const o = opisSymbolu(d.symbol); return `<li><span>${b(d.m)} ${stopnie(d.tmin)}…${stopnie(d.tmax)} °C${o ? ', ' + esc(o) : ''}${d.opad > 0 ? ', ' + F(d.opad, 1) + ' mm' : ''}, wiatr ${kmh(d.wiatr)} km/h</span></li>`; }).join('')}</ul>`;
  const uwagi = [...new Set(dane.flatMap(d => ostrzezenia(d)))];
  if (uwagi.length) h += `<p>${b('Uwaga')}: ${uwagi.map(esc).join('; ')}.</p>`;
  const tr = trasaDnia(ctx, zad.iso), gdzie = zad.punkty.length ? srodek(zad.punkty) : null, zm = gdzie ? zdanieOZmroku(tr, slonce(zad.iso, gdzie.lat, gdzie.lng)) : '';
  if (zm && /po ciemku|tuż przed zachodem/.test(zm)) h += zm;
  h += '<p class="ai-przypis">Źródło prognozy: MET Norway (CC BY 4.0). To prognoza, nie pewność — przed wyjazdem sprawdź ją jeszcze raz.</p>';
  const dzien = tr && ctx.m && Number(zad.iso.slice(5, 7)) === ctx.m.mies && Number(zad.iso.slice(0, 4)) === ctx.m.rok ? [{ id: 'dzien', t: 'Pokaż ten dzień', arg: Number(zad.iso.slice(8, 10)) }] : [];
  return wynik('pogoda', h, chipy, dzien);
}

function odpSlonce(ctx, q) {
  const iso = dzienPytania(q, ctx, ma(q, 'wroc', 'wracam', 'trasa', 'trasy', 'jade', 'jazd') || zawiera(q, 'przed zmrokiem', 'po zmroku', 'po ciemku')), et = etykieta(iso, ctx.dzis);
  if (!poprawnaData(iso)) return odpNieWiem(ctx);
  const tr = trasaDnia(ctx, iso), pt = miejscowosciDnia(ctx, iso), dom = typeof ctx.okolicaDomu === 'function' ? ctx.okolicaDomu() : null;
  const gdzie = pt.length ? srodek(pt) : (dom && Number.isFinite(dom.lat) ? dom : null), zrodlo = pt.length ? 'dla Twojej trasy' : gdzie ? 'dla okolicy Twojego domu' : 'dla środka Polski (Łódź) — bez wygenerowanej trasy nie znam Twojej okolicy, więc godziny mogą się różnić o kilkanaście minut';
  const s = gdzie ? slonce(iso, gdzie.lat, gdzie.lng) : slonce(iso, 51.76, 19.46);
  if (!s) return odpNieWiem(ctx);
  const h = `<p>${b(et)}: wschód słońca ${b(s.wschod)}, zachód ${b(s.zachod)} — dzień trwa ${dlugoscDnia(s)}.</p>${zdanieOZmroku(tr, s)}<p class="ai-przypis">Policzone na urządzeniu ${zrodlo}.</p>`;
  return wynik('slonce', h, ['Jaka będzie pogoda na trasie?', 'Co mam teraz zrobić?'], tr && ctx.m && Number(iso.slice(5, 7)) === ctx.m.mies ? [{ id: 'dzien', t: 'Pokaż ten dzień', arg: Number(iso.slice(8, 10)) }] : []);
}

function odpKalendarz(ctx, q) {
  const dzis = ctx.dzis, w = wskazanaData(q, dzis), chipy = ['Kiedy następna delegacja?', 'Co mam teraz zrobić?'];
  const opisDnia = iso => { const sw = swietoDnia(iso), wd = dzienTygodnia(iso); return sw ? `${b(sw)} — dzień ustawowo wolny od pracy` : wd >= 5 ? 'weekend, dzień wolny' : 'zwykły dzień roboczy'; };
  const zaIle = iso => { const r = roznicaDni(dzis, iso); return r === 0 ? 'to dziś' : r === 1 ? 'to jutro' : r > 0 ? `to za ${licz(r, 'dzień', 'dni', 'dni')}` : `to było ${licz(-r, 'dzień', 'dni', 'dni')} temu`; };
  if (ma(q, 'robocz') && (jest(q, 'ile') || zawiera(q, 'dni robocz', 'liczba dni'))) {      // ile dni roboczych w miesiącu (a „czy 8 grudnia jest dniem roboczym” to pytanie o jeden dzień — niżej)
    const mi = q.t.map(x => MIES_PREF.findIndex(r => r.test(x))).find(i => i >= 0);
    const mies = mi !== undefined ? mi + 1 : w && w.iso ? Number(w.iso.slice(5, 7)) : (ctx.m ? ctx.m.mies : Number(dzis.slice(5, 7)));
    const rok = w && w.iso ? Number(w.iso.slice(0, 4)) : ctx.m && ctx.m.mies === mies ? ctx.m.rok : Number(dzis.slice(0, 4));
    const sw = [...swietaPL(rok)].filter(([d]) => Number(d.slice(5, 7)) === mies && dzienTygodnia(d) < 5);
    return wynik('kalendarz', `<p>${MIES_M[mies - 1][0].toUpperCase() + MIES_M[mies - 1].slice(1)} ${rok}: ${b(licz(roboczeMiesiaca(rok, mies), 'dzień roboczy', 'dni robocze', 'dni roboczych'))} (poniedziałek–piątek bez świąt).</p>${sw.length ? `<p class="ai-przypis">Święta w tygodniu: ${sw.map(([d, n]) => `${krotka(d)} (${esc(n)})`).join(', ')}.</p>` : ''}`, chipy);
  }
  if (zawiera(q, 'do swiat', 'do bozego narodzenia', 'do wigilii') || (zawiera(q, 'ile dni do') && jest(q, 'wigilii', 'swiat'))) {
    const rok = Number(dzis.slice(0, 4)), wig = ((r) => (swietoDnia(`${r}-12-24`) ? `${r}-12-24` : `${r}-12-25`));
    const cel = wig(rok) >= dzis ? wig(rok) : wig(rok + 1), bn = `${cel.slice(0, 4)}-12-25`;
    return wynik('kalendarz', `<p>${cel.endsWith('24') ? 'Wigilia' : 'Boże Narodzenie'} (${esc(etykieta(cel, null))}): ${zaIle(cel)}, a Boże Narodzenie (${krotka(bn)}) ${zaIle(bn)}.</p>`, chipy);
  }
  if (zawiera(q, 'ile dni do') && w && w.iso) return wynik('kalendarz', `<p>${b(etykieta(w.iso, dzis))}: ${zaIle(w.iso)} (${opisDnia(w.iso)}).</p>`, chipy);
  if (w && (w.iso || w.dzienTyg !== undefined)) {
    let iso = dzienPytania(q, ctx, false);
    if (w.iso && iso < dzis && !/\b20\d\d\b/.test(q.s)) { const nast = `${Number(iso.slice(0, 4)) + 1}${iso.slice(4)}`; if (poprawnaData(nast)) iso = nast; }      // data bez roku, która już minęła: chodzi o następny rok („jaki dzień tygodnia będzie 1 stycznia”)
    return wynik('kalendarz', `<p>${b(etykieta(iso, dzis))}${w.iso ? ` (${iso.slice(0, 4)})` : ''}: ${opisDnia(iso)}; ${zaIle(iso)}.</p>${trasaDnia(ctx, iso) ? `<p class="ai-przypis">W tym dniu masz trasę — zapytaj „co mam ${krotka(iso)}”.</p>` : ''}`, chipy);
  }
  const n = najblizszeSwieto(dzis), nast = [...swietaPL(Number(dzis.slice(0, 4))), ...swietaPL(Number(dzis.slice(0, 4)) + 1)].filter(([d]) => d > (n ? n.iso : dzis)).sort((a, c) => a[0].localeCompare(c[0])).slice(0, 3);
  return wynik('kalendarz', n ? `<p>Najbliższe święto: ${b(n.nazwa)} — ${esc(etykieta(n.iso, dzis))}${n.dni === 0 ? '' : `, za ${licz(n.dni, 'dzień', 'dni', 'dni')}`}.</p>${nast.length ? `<p class="ai-przypis">Potem: ${nast.map(([d, nz]) => `${esc(nz)} (${krotka(d)})`).join(', ')}.</p>` : ''}` : '<p>Nie widzę najbliższego święta.</p>', chipy);
}

/* ============================== wybór odpowiedzi ============================== */
/** Ocena „ile pytanie pasuje” do każdej tematyki; wygrywa najwyższa, a poniżej progu jest uczciwe „nie wiem”. */
function wybierz(q, ctx) {
  const s = q.s, W = [];
  const dod = (waga, id, f = null) => W.push({ waga, id, f });
  const dataW = wskazanaData(q, ctx.dzis);
  const jak = jest(q, 'jak') || zawiera(q, 'w jaki sposob', 'gdzie kliknac');
  const pytaOLiczbe = jest(q, 'ile', 'jaka', 'jaki', 'jakie') || ma(q, 'laczn', 'razem', 'suma', 'sume');

  if (q.t.length <= 3 && (ma(q, 'czesc', 'witaj', 'siema') || jest(q, 'hej', 'elo', 'hello', 'hejka', 'hi') || s.startsWith('dzien dobry') || s === 'dobry wieczor')) dod(10, 'powitanie');
  if (q.t.length <= 5 && (ma(q, 'dzieki', 'dziekuj', 'dzieks') || jest(q, 'thx', 'super', 'swietnie', 'ok', 'okej', 'git', 'dobra'))) dod(9, 'dzieki');
  if (zawiera(q, 'kim jestes', 'co potrafisz', 'co umiesz', 'w czym', 'co mozesz', 'do czego sluzysz', 'jak sie nazywasz', 'pomoc', 'jak to dziala', 'czym sie zajmujesz', 'jak z tego korzystac', 'jak uzywac', 'jak korzystac', 'co tu mozna') || ma(q, 'help', 'pomoz', 'instrukcj')) dod(9, 'kim');
  if (ma(q, 'prywat', 'bezpiecz', 'poufn') || zawiera(q, 'czy wysylasz', 'ktos widzi', 'ktos czyta', 'gdzie ta rozmowa', 'zapisujesz')) dod(9, 'prywatnosc');
  if (zawiera(q, 'co teraz', 'co dalej', 'co mam zrobic', 'co mam teraz', 'co jeszcze mam', 'co jest do zrobienia', 'na czym stoje', 'jak mi idzie', 'podsumowan', 'status', 'od czego zaczac', 'co nastepne', 'co z moimi', 'zalegl', 'do zrobienia', 'czy cos mam') && !dataW) dod(9, 'co-dalej');
  if (ma(q, 'pogod', 'prognoz', 'deszcz', 'snieg', 'sniezn', 'opad', 'mroz', 'przymroz', 'slisk', 'golole', 'wiatr', 'wichur', 'burz', 'mgl', 'temperatur', 'zimno', 'cieplo', 'upal', 'parasol', 'ulew') && !ma(q, 'dlaczego', 'czemu')) dod(10, 'pogoda');
  if (jest(q, 'slonce', 'slonca', 'sloncu', 'wschod', 'wschodu', 'wschodzi', 'zachod', 'zachodu', 'zachodzi', 'zmrok', 'zmroku', 'swit', 'switu', 'zmierzch', 'zmierzchu') || zawiera(q, 'po ciemku', 'przed zmrokiem', 'po zmroku', 'czy bedzie ciemno', 'jak dlugo jasno')) dod(10, 'slonce');
  if (!jak && (ma(q, 'swiet', 'swiatecz', 'robocz') || jest(q, 'swiat', 'wigilia', 'wigilii') || zawiera(q, 'wolny od pracy', 'wolne od pracy', 'dzien wolny od pracy'))) dod(10, 'kalendarz');
  if (zawiera(q, 'jaki dzien tygodnia', 'jaki to dzien', 'ktory to dzien tygodnia') || (zawiera(q, 'ile dni do') && !ma(q, 'wyjazd', 'delegac', 'trasa', 'trasy', 'polecen', 'limit', 'konca'))) dod(10, 'kalendarz');
  if (dataW && !jak) dod(8 + (dataW.wyraznie ? 1 : 0), 'data');
  if (zawiera(q, 'nastepn', 'najblizsz', 'kolejn') && ma(q, 'delegac', 'wyjazd', 'trasa', 'trase', 'jazd', 'jade', 'jedz', 'polecen')) dod(9, 'nastepna');
  if (jest(q, 'kiedy') && ma(q, 'jade', 'jedz', 'jazd', 'wyjezd', 'wyjazd', 'delegac') && !dataW) dod(9, 'nastepna');
  if (zawiera(q, 'do konca miesiaca', 'do konca m') || (ma(q, 'koniec', 'koncu') && ma(q, 'miesiac'))) dod(9, 'koniec-miesiaca');
  if (ma(q, 'miejscowo', 'miast', 'wsie', 'odwiedz') && !ma(q, 'dlaczego', 'czemu', 'skad') && !zawiera(q, 'jak liczone', 'jak ukladane')) dod(8, 'miejscowosci');
  if (ma(q, 'wolne', 'wolnych', 'urlop') && !jak && (jest(q, 'ktore', 'jakie', 'kiedy', 'ile', 'mam', 'jakie') || ma(q, 'zaznaczon'))) dod(10, 'wolne-lista');
  if (jest(q, 'ile') && ma(q, 'zostalo', 'pozostalo', 'brakuje') && !ma(q, 'wizyt', 'sklep', 'przystan', 'dni', 'dzien', 'podpis', 'dokument')) dod(8, ctx.plan && wizytyDnia(ctx, ctx.dzis) ? 'postep' : 'limit');
  if (ma(q, 'limit', 'przekrocz', 'maksym', 'pulap', 'przekracz')) dod(jak || zawiera(q, 'co to', 'czym jest', 'co znaczy', 'wyjasnij') ? 7 : 9, 'limit');
  if (zawiera(q, 'co to', 'czym jest', 'co znaczy', 'wyjasnij') && ma(q, 'limit')) dod(10, 'limit-co');
  if (ma(q, 'podpis', 'podpisan', 'niepodpisan', 'podpisal') && !jak) dod(jest(q, 'gdzie') ? 9 : 8, jest(q, 'gdzie') ? 'jak-podpis' : 'podpisy');
  if (ma(q, 'gotow') && ma(q, 'dokument', 'polecen')) dod(8, 'podpisy');
  if (ma(q, 'podpis', 'podpisa', 'profil zaufan', 'zaufan', 'gov') && jak) dod(9, 'jak-podpis');
  if (ma(q, 'wysl', 'wysy', 'wysle', 'wyslan', 'wysyl') && !jak && jest(q, 'czy', 'kiedy', 'juz', 'ile')) dod(9, 'wyslane');
  if (ma(q, 'wysl', 'wysy', 'wysle', 'wysyl') && (jak || jest(q, 'gdzie') || ma(q, 'przycisk', 'guzik'))) dod(9, 'jak-wysylka');
  if (ma(q, 'wyslan') && !jak) dod(8, 'wyslane');
  if (ma(q, 'ile', 'razem', 'laczn', 'suma', 'sume', 'kwot', 'zl', 'zlot', 'stawk', 'kilometr', 'km', 'przejecha', 'wyjdzie', 'zarobi', 'wyplat', 'rozlicz') && !jak && !dataW) dod(7, 'suma');
  if (pytaOLiczbe && ma(q, 'dni', 'dzien', 'wyjazd', 'delegacji', 'polecen', 'dokument', 'trasy', 'tras') && !dataW) dod(8, 'ile-dni');
  if (zawiera(q, 'zostalo', 'pozostalo', 'jeszcze') && ma(q, 'wizyt', 'sklep', 'przystan', 'punkt')) dod(9, 'postep');
  if (ma(q, 'gdzie') && ma(q, 'plik', 'dokument', 'pobran', 'pdf', 'zapisan', 'folder', 'delegacje')) dod(10, 'gdzie-pliki');
  if (ma(q, 'zainstal', 'instal', 'iphone', 'android') || zawiera(q, 'ekran glowny') || jest(q, 'qr', 'ios') || (ma(q, 'telefon') && (jak || ma(q, 'aplikac')))) dod(9, 'instalacja');
  if (ma(q, 'blad', 'awari', 'zgloszen', 'uwag', 'zglosic', 'zepsut', 'wiesza', 'zawiesz', 'przycina') || zawiera(q, 'nie dziala', 'nie moge', 'cos nie')) dod(9, 'uwaga');
  if (ma(q, 'dlaczego', 'czemu', 'skad') && ma(q, 'trasa', 'trase', 'tras', 'miejscowo', 'miasto', 'miast', 'wsie', 'wies', 'km', 'kilometr')) dod(10, 'trasy');
  if (zawiera(q, 'jak liczone', 'jak liczysz', 'jak wyliczone', 'jak ukladane', 'jak powstaja')) dod(9, 'trasy');
  if (ma(q, 'urlop', 'wolne', 'wolny', 'wolnego', 'zwolnien', 'chorob', 'swiet')) dod(jak || ma(q, 'zaznacz', 'ustaw', 'dodac', 'oznacz') ? 10 : 6, 'jak-wolne');
  if (ma(q, 'kwot') && (jak || ma(q, 'zmien', 'zmiany', 'ustaw', 'wpisa', 'popraw', 'edyt'))) dod(10, 'jak-kwota');
  if (ma(q, 'tryb', 'wieczor', 'tydzien', 'silnik', 'pojemnosc', 'cm3', '900') && !ma(q, 'motyw', 'nocn')) dod(8, 'tryb');
  if (ma(q, 'usun', 'skasuj', 'wykasuj', 'kasowa', 'wyczysc') && ma(q, 'dokument', 'miesiac', 'delegac', 'polecen', 'od nowa')) dod(10, 'usun');
  if (ma(q, 'haslo', 'hasla', 'hasle', 'zaloguj', 'logowan')) dod(9, 'haslo');
  if (ma(q, 'dane', 'danych', 'adres', 'pesel', 'imie', 'stanowisk', 'profil') && (jak || ma(q, 'zmien', 'zmian', 'popraw', 'ustaw', 'edyt', 'gdzie')) && !ma(q, 'zaufan')) dod(9, 'dane');
  if (ma(q, 'motyw', 'nocny', 'nocna', 'ciemny', 'ciemna', 'jasny', 'jasna') || zawiera(q, 'tryb nocny', 'tryb dzien', 'ciemny motyw')) dod(9, 'motyw');
  if (jak && ma(q, 'wygener', 'wygen', 'generow', 'zrobic', 'zaczac', 'ulozyc', 'utworzyc', 'stworzyc', 'zacznij') && !ma(q, 'usun', 'skasuj')) dod(9, 'jak-generowanie');
  if (!W.length) return null;
  W.sort((a, c) => c.waga - a.waga); return W[0].waga >= 6 ? W[0].id : null;
}

/** Główna funkcja: pytanie + migawka danych → odpowiedź. */
export function odpowiedz(pytanie, ctx) {
  const q = rozbij(pytanie), F = ctx.fmt || fmtWbud;
  if (!q.s) return odpNieWiem(ctx);
  const id = wybierz(q, ctx);
  switch (id) {
    case 'powitanie': return odpPowitanie(ctx);
    case 'dzieki': return odpDzieki();
    case 'kim': return odpKim(ctx);
    case 'prywatnosc': return PORADNIKI.prywatnosc();
    case 'co-dalej': return odpCoDalej(ctx);
    case 'data': { const d = wskazanaData(q, ctx.dzis); if (d.iso) return poprawnaData(d.iso) ? odpDzien(ctx, F, d.iso, d.wyraznie) : odpNieWiem(ctx); return odpDzienTygodnia(ctx, F, d.dzienTyg); }
    case 'nastepna': return odpNastepna(ctx, F);
    case 'pogoda': return odpPogoda(ctx, q);
    case 'slonce': return odpSlonce(ctx, q);
    case 'kalendarz': return odpKalendarz(ctx, q);
    case 'limit': return odpLimit(ctx, F);
    case 'limit-co': return PORADNIKI.limitCo();
    case 'podpisy': return odpPodpisy(ctx);
    case 'wyslane': return odpWyslane(ctx);
    case 'suma': return odpSuma(ctx, F);
    case 'ile-dni': return odpIleDni(ctx);
    case 'postep': return odpPostepDzis(ctx);
    case 'jak-podpis': return PORADNIKI.podpis();
    case 'jak-wysylka': return PORADNIKI.wysylka();
    case 'jak-wolne': return PORADNIKI.wolne();
    case 'jak-kwota': return PORADNIKI.kwota();
    case 'jak-generowanie': return PORADNIKI.generowanie();
    case 'gdzie-pliki': return PORADNIKI.pliki();
    case 'instalacja': return PORADNIKI.instalacja();
    case 'uwaga': return PORADNIKI.uwaga();
    case 'trasy': return PORADNIKI.trasy();
    case 'tryb': return PORADNIKI.tryb();
    case 'miejscowosci': return odpMiejscowosci(ctx);
    case 'wolne-lista': return odpWolne(ctx);
    case 'koniec-miesiaca': return odpKoniecMiesiaca(ctx);
    case 'usun': return PORADNIKI.usun();
    case 'haslo': return PORADNIKI.haslo();
    case 'dane': return PORADNIKI.dane();
    case 'motyw': return PORADNIKI.motyw();
    default: return odpNieWiem(ctx);
  }
}
export const powitanie = ctx => odpPowitanie(ctx);
