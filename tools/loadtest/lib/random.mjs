// Zufall mit festem Startwert (#126): gleiche Eingabe ergibt dieselben Daten und dieselben IDs. Ein zweiter Lauf des
// Generators erzeugt also nichts doppelt; der Import meldet die Datensätze als „schon vorhanden“.
import { createHash } from 'node:crypto';

/** mulberry32: klein, schnell und für Testdaten gut genug. Liefert Zahlen in [0, 1). */
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Ganzzahl in [min, max]. */
export const int = (random, min, max) => min + Math.floor(random() * (max - min + 1));

export const pick = (random, list) => list[Math.floor(random() * list.length)];

/** UUID Version 4 aus dem Zufallsstrom. */
export function uuid(random) {
  const bytes = Array.from({ length: 16 }, () => Math.floor(random() * 256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  return format(bytes);
}

/** Wie {@code UUID.nameUUIDFromBytes} in Java (Version 3, MD5). */
export function nameUuid(name) {
  const bytes = [...createHash('md5').update(name, 'utf8').digest()];
  bytes[6] = (bytes[6] & 0x0f) | 0x30;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  return format(bytes);
}

/** ID einer Übung aus dem Grundbestand (Exercise.libraryId). */
export const libraryId = (slug) => nameUuid(`gymprint:exercise:${slug}`);

function format(bytes) {
  const hex = bytes.map((b) => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
