#!/usr/bin/env node
// Erzeugt die Tabelle der Tastaturkürzel (Benutzerhandbuch Anhang C, #127) aus dem Katalog
// `src/app/core/shortcuts/shortcut-catalog.ts` und den deutschen Übersetzungen. Dieselbe Quelle nutzt
// die Übersicht hinter `?`, damit Handbuch und App nie auseinanderlaufen.
// Aufruf: node tools/shortcuts-doc.mjs [--check]; schreibt docs/qualitaet/tastaturkuerzel.md,
// mit --check Rückgabe 1, wenn die Datei nicht dem Katalog entspricht.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import {
  SHORTCUT_CATALOG,
  isSingleKey,
  parseKeys,
} from '../src/app/core/shortcuts/shortcut-catalog.ts';

export const TARGET = fileURLToPath(new URL('../../docs/qualitaet/tastaturkuerzel.md', import.meta.url));
const DE = JSON.parse(readFileSync(new URL('../public/i18n/de.json', import.meta.url), 'utf8'));

function text(key) {
  const value = key.split('.').reduce((node, part) => node?.[part], DE);
  if (typeof value !== 'string') throw new Error(`Übersetzung fehlt: ${key}`);
  return value;
}

const KEY_NAMES = {
  ' ': 'shortcuts.key.space',
  Enter: 'shortcuts.key.enter',
  PageUp: 'shortcuts.key.pageUp',
  PageDown: 'shortcuts.key.pageDown',
  Escape: 'shortcuts.key.escape',
};
const ARROWS = { ArrowLeft: '←', ArrowRight: '→', ArrowUp: '↑', ArrowDown: '↓' };

/** Taste wie in der Übersicht der App, z. B. „Strg + Z“. */
export function keyLabel(keys) {
  const parsed = parseKeys(keys);
  const parts = [];
  if (parsed.ctrl) parts.push(`${text('shortcuts.key.ctrl')}/⌘`);
  if (parsed.alt) parts.push(text('shortcuts.key.alt'));
  if (parsed.shift) parts.push(text('shortcuts.key.shift'));
  parts.push(
    KEY_NAMES[parsed.key] ? text(KEY_NAMES[parsed.key]) : (ARROWS[parsed.key] ?? parsed.key.toUpperCase()),
  );
  return parts.map((part) => `<kbd>${part}</kbd>`).join(' + ');
}

export function render(catalog = SHORTCUT_CATALOG) {
  const lines = [
    '# Tastaturkürzel (Benutzerhandbuch Anhang C)',
    '',
    '<!-- Erzeugt von frontend/tools/shortcuts-doc.mjs aus shortcut-catalog.ts; nicht von Hand ändern. -->',
    '',
    'Belegung nach Klärung #23 Punkt 8 (ADR 0011, ADR 0100). Die Übersicht in der App öffnet `?` oder',
    '„Einstellungen › Darstellung › Tastaturkürzel anzeigen“. Mit ⌘ auf dem Mac gilt alles, was hier Strg heißt.',
    '',
    'Kürzel aus einer einzelnen Taste (Spalte „Einzeltaste“) lassen sich unter „Einstellungen › Darstellung ›',
    'Einzeltasten-Kürzel“ ausschalten, z. B. für Screenreader im Lesemodus oder Spracheingabe (WCAG 2.1.4).',
    'Dann gelten nur Kürzel mit Strg bzw. ⌘ und die Tasten im fokussierten Bedienelement.',
    '',
  ];
  for (const area of catalog) {
    lines.push(`## ${text(area.title)}`, '');
    if (area.kind === 'element') {
      lines.push('Gilt im fokussierten Bedienelement.', '');
    }
    lines.push('| Taste | Aktion | Einzeltaste |', '|---|---|---|');
    for (const shortcut of area.shortcuts) {
      const single = area.kind === 'service' && isSingleKey(shortcut.keys) ? 'ja' : '–';
      lines.push(`| ${keyLabel(shortcut.keys)} | ${text(shortcut.description)} | ${single} |`);
    }
    lines.push('');
  }
  lines.push(
    '## Außerdem',
    '',
    '- `Tab` und `Umschalt + Tab` führen durch alle Bedienelemente; der erste Tab zeigt „Zum Inhalt springen“.',
    '- Große Zahleneingaben ändern den Wert auch mit dem Mausrad.',
    '- Ziehgriffe lassen sich mit den Pfeiltasten verschieben; jede Wischaktion gibt es auch im Menü der Zeile.',
    '',
  );
  return lines.join('\n');
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const content = render();
  if (process.argv.includes('--check')) {
    let current = '';
    try {
      current = readFileSync(TARGET, 'utf8');
    } catch {
      // fehlt noch
    }
    if (current !== content) {
      console.error(`${TARGET} ist veraltet: node tools/shortcuts-doc.mjs`);
      process.exit(1);
    }
  } else {
    writeFileSync(TARGET, content);
    console.log(`geschrieben: ${TARGET}`);
  }
}
