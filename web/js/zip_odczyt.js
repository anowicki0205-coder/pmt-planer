// PMT Planer (web) — ODCZYT archiwów ZIP, także zahasłowanych: klasyczne szyfrowanie ZIP (PKWARE „ZipCrypto”, js/zipklasyczny.js) i AES-256 (WinZip AE-1/AE-2, js/zipaes.js).
// Służy panelowi administratora (admin.html): paczki od pracowników przychodzą zahasłowane hasłem z zakładki „Ustawienia”, a administrator zna to hasło.
// Wszystko dzieje się w przeglądarce — dokumenty (z PESEL-em) nie opuszczają komputera. Czyste funkcje — bez dostępu do interfejsu; sprawdza je testy/zip_odczyt_test.js.
import { crc32 } from './pliki.js';
import { pbkdf2Sha1, hmacSha1 } from './zipaes.js';
import { rozwinKlucz, ctrLE } from './sejf.js';

const TABELA = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
const krokCrc = (c, b) => ((c >>> 8) ^ TABELA[(c ^ b) & 0xFF]) >>> 0;

export class BladHasla extends Error { constructor(m) { super(m || 'złe hasło do paczki'); this.haslo = true; } }

/** Klasyczne rozszyfrowanie: odwrotność szyfrZip z js/zipklasyczny.js. */
function deszyfrZip(haslo) {
  let k0 = 0x12345678, k1 = 0x23456789, k2 = 0x34567890;
  const aktualizuj = b => { k0 = krokCrc(k0, b); k1 = (Math.imul((k1 + (k0 & 0xFF)) >>> 0, 134775813) + 1) >>> 0; k2 = krokCrc(k2, k1 >>> 24); };
  for (let i = 0; i < haslo.length; i++) aktualizuj(haslo.charCodeAt(i) & 0xFF);
  return c => { const t = (k2 & 0xFFFF) | 2, p = c ^ (((t * (t ^ 1)) >>> 8) & 0xFF); aktualizuj(p); return p; };
}

async function inflate(dane) {
  if (typeof DecompressionStream !== 'function') throw new Error('ta przeglądarka nie rozpakuje ZIP-a — rozpakuj plik na dysku');
  return new Uint8Array(await new Response(new Blob([dane]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer());
}

const rowne = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

/** Czy archiwum ma choć jeden zaszyfrowany plik (wtedy trzeba hasła). */
export function zipZaszyfrowany(bajty) {
  try { return wpisy(bajty).some(w => w.flagi & 1); } catch (e) { return false; }
}

function wpisy(bajty) {
  const dv = new DataView(bajty.buffer, bajty.byteOffset, bajty.byteLength);
  let e = -1;
  for (let i = bajty.length - 22; i >= Math.max(0, bajty.length - 22 - 65535); i--) if (dv.getUint32(i, true) === 0x06054b50) { e = i; break; }
  if (e < 0) throw new Error('to nie jest archiwum ZIP');
  const ile = dv.getUint16(e + 10, true); let p = dv.getUint32(e + 16, true);
  if (ile === 0xFFFF || p === 0xFFFFFFFF) throw new Error('archiwum ZIP64 nie jest obsługiwane — rozpakuj je na dysku');
  const wynik = [], utf8 = new TextDecoder('utf-8');      // nazwy z naszej aplikacji są bez polskich znaków; inne (np. z Eksploratora, strona kodowa OEM) mogą się wyświetlić krzywo — treść plików i tak jest dobra
  for (let n = 0; n < ile; n++) {
    if (p + 46 > bajty.length || dv.getUint32(p, true) !== 0x02014b50) throw new Error('uszkodzone archiwum ZIP');
    const flagi = dv.getUint16(p + 8, true), metoda = dv.getUint16(p + 10, true), crc = dv.getUint32(p + 16, true), skomp = dv.getUint32(p + 20, true), rozm = dv.getUint32(p + 24, true);
    const dlN = dv.getUint16(p + 28, true), dlE = dv.getUint16(p + 30, true), dlK = dv.getUint16(p + 32, true), lok = dv.getUint32(p + 42, true);
    const pelna = utf8.decode(bajty.subarray(p + 46, p + 46 + dlN));
    const extra = bajty.subarray(p + 46 + dlN, p + 46 + dlN + dlE);
    p += 46 + dlN + dlE + dlK;
    wynik.push({ pelna, flagi, metoda, crc, skomp, rozm, lok, extra });
  }
  return wynik.map(w => Object.assign(w, { dv }));
}

/** Pole AES (0x9901) z dodatkowych danych wpisu: { wersja, sila, metoda } albo null. */
function poleAes(extra) {
  const dv = new DataView(extra.buffer, extra.byteOffset, extra.byteLength);
  for (let i = 0; i + 4 <= extra.length;) {
    const id = dv.getUint16(i, true), dl = dv.getUint16(i + 2, true);
    if (id === 0x9901 && dl >= 7) return { wersja: dv.getUint16(i + 4, true), sila: extra[i + 8], metoda: dv.getUint16(i + 9, true) };
    i += 4 + dl;
  }
  return null;
}

/**
 * bajty: Uint8Array z archiwum ZIP, haslo: tekst (może być pusty, gdy archiwum nie jest zaszyfrowane)
 * → Promise<{ pliki: [{ nazwa, sciezka, bajty }], szyfr: 'brak' | 'klasyczny' | 'aes' }>.
 * Złe hasło → BladHasla. Foldery, pliki ukryte i śmieci z macOS (__MACOSX) są pomijane.
 */
export async function rozpakujZHaslem(bajty, haslo = '') {
  const lista = wpisy(bajty), pliki = []; let szyfr = 'brak';
  for (const w of lista) {
    const nazwa = w.pelna.split('/').pop();
    if (!nazwa || w.pelna.endsWith('/') || nazwa.startsWith('.') || /(^|\/)__MACOSX\//.test(w.pelna)) continue;
    if (w.rozm > 200 * 1048576) throw new Error('plik w archiwum jest zbyt duży');
    const dv = w.dv, start = w.lok + 30 + dv.getUint16(w.lok + 26, true) + dv.getUint16(w.lok + 28, true);
    let dane = bajty.subarray(start, start + w.skomp), metoda = w.metoda, sprawdzCrc = true;
    if (w.flagi & 1) {
      if (!haslo) throw new BladHasla('paczka jest zahasłowana — wpisz hasło');
      if (metoda === 99) {
        szyfr = 'aes';
        const a = poleAes(w.extra); if (!a) throw new Error('nieznany wariant szyfrowania AES');
        const dlSoli = { 1: 8, 2: 12, 3: 16 }[a.sila], dlKlucza = { 1: 16, 2: 24, 3: 32 }[a.sila];
        if (!dlSoli) throw new Error('nieznana siła szyfrowania AES');
        if (dlKlucza !== 32) throw new Error('paczka jest zaszyfrowana AES-128/192 — obsługuję AES-256 (tak szyfruje aplikacja i 7-Zip); rozpakuj ją na dysku');
        const sol = dane.subarray(0, dlSoli), weryf = dane.subarray(dlSoli, dlSoli + 2), szyfrogram = dane.subarray(dlSoli + 2, dane.length - 10), kod = dane.subarray(dane.length - 10);
        const kl = pbkdf2Sha1(new TextEncoder().encode(haslo), sol, 1000, dlKlucza * 2 + 2);
        if (!rowne(kl.subarray(dlKlucza * 2, dlKlucza * 2 + 2), weryf)) throw new BladHasla();
        if (!rowne(hmacSha1(kl.slice(dlKlucza, dlKlucza * 2), szyfrogram).subarray(0, 10), kod)) throw new Error(`plik „${nazwa}” w paczce jest uszkodzony (nie zgadza się kod uwierzytelniający)`);
        dane = ctrLE(rozwinKlucz(kl.slice(0, dlKlucza)), szyfrogram);
        metoda = a.metoda; sprawdzCrc = a.wersja === 1;      // AE-2 zeruje CRC (zastępuje go kod uwierzytelniający)
      } else {
        szyfr = 'klasyczny';
        if (w.flagi & 0x40) throw new Error('to szyfrowanie ZIP nie jest obsługiwane — rozpakuj paczkę na dysku');
        const d = deszyfrZip(haslo), jawne = new Uint8Array(dane.length);
        for (let i = 0; i < dane.length; i++) jawne[i] = d(dane[i]);
        const kontrolny = w.flagi & 8 ? (dv.getUint16(w.lok + 10, true) >>> 8) & 0xFF : w.crc >>> 24;      // bit 3: sprawdzian z godziny zapisu, inaczej starszy bajt CRC
        if (jawne[11] !== kontrolny) throw new BladHasla();
        dane = jawne.subarray(12);
      }
    }
    let wynik;
    if (metoda === 0) wynik = dane.slice();
    else if (metoda === 8) { try { wynik = await inflate(dane); } catch (e) { if (w.flagi & 1) throw new BladHasla(); throw e; } }
    else throw new Error('nieobsługiwany sposób kompresji w archiwum ZIP');
    if (sprawdzCrc && w.crc && crc32(wynik) !== w.crc) { if (w.flagi & 1) throw new BladHasla(); throw new Error(`plik „${nazwa}” w paczce jest uszkodzony`); }
    pliki.push({ nazwa, sciezka: w.pelna, bajty: wynik });
  }
  return { pliki, szyfr };
}
