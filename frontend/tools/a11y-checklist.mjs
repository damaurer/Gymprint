#!/usr/bin/env node
// Prüfliste je Screen-ID (#127): erzeugt die Tabelle in docs/qualitaet/barrierefreiheit.md zwischen den
// Markierungen aus `e2e/screens.ts` und prüft, dass alle 88 IDs aus dem Klickdummy (design/screens.md)
// vorkommen und jeder genannte E2E-Test existiert.
// Aufruf: node tools/a11y-checklist.mjs [--check]
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import { SCREENS } from '../e2e/screens.ts';

export const DOC = fileURLToPath(new URL('../../docs/qualitaet/barrierefreiheit.md', import.meta.url));
const KLICKDUMMY = new URL('../../klickdummy/assets/screens.js', import.meta.url);
const E2E = new URL('../e2e/', import.meta.url);
const START = '<!-- prüfliste:start -->';
const END = '<!-- prüfliste:ende -->';

/** IDs aus dem Klickdummy in der Reihenfolge der Gruppen. */
export function designIds() {
  const source = readFileSync(KLICKDUMMY, 'utf8');
  const data = JSON.parse(source.slice(source.indexOf('{'), source.lastIndexOf('}') + 1));
  return data.groups.flatMap((group) => group.ids);
}

/** Abweichungen zwischen Design, Prüfliste und Tests; leer heißt vollständig. */
export function problems(screens = SCREENS, ids = designIds()) {
  const result = [];
  const known = new Set(screens.map((screen) => screen.id));
  for (const id of ids) if (!known.has(id)) result.push(`${id} fehlt in e2e/screens.ts`);
  for (const screen of screens) {
    if (!ids.includes(screen.id)) result.push(`${screen.id} gibt es im Design nicht`);
    if (!screen.path && !screen.e2e?.length && !screen.exempt) {
      result.push(`${screen.id} hat weder Route noch E2E-Test noch Begründung`);
    }
    for (const file of screen.e2e ?? []) {
      if (!existsSync(new URL(file, E2E))) result.push(`${screen.id}: ${file} fehlt`);
    }
  }
  return result;
}

export function table(screens = SCREENS) {
  const rows = [
    '| Screen-ID | Titel | Geprüft durch | Ergebnis |',
    '|---|---|---|---|',
    ...screens.map((screen) => {
      const checks = [
        screen.path ? `Route \`${screen.path}\` in \`accessibility.e2e.ts\`` : null,
        ...(screen.e2e ?? []).map((file) => `\`${file}\``),
      ].filter(Boolean);
      const result = screen.exempt ? `Ausnahme: ${screen.exempt}` : 'axe ohne Befund';
      return `| ${screen.id} | ${screen.title} | ${checks.join(', ') || '–'} | ${result} |`;
    }),
  ];
  return rows.join('\n');
}

export function render(doc) {
  const start = doc.indexOf(START);
  const end = doc.indexOf(END);
  if (start < 0 || end < start) throw new Error('Markierungen der Prüfliste fehlen');
  return `${doc.slice(0, start + START.length)}\n${table()}\n${doc.slice(end)}`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const errors = problems();
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
  const current = readFileSync(DOC, 'utf8');
  const next = render(current);
  if (process.argv.includes('--check')) {
    if (current !== next) {
      console.error(`${DOC} ist veraltet: node tools/a11y-checklist.mjs`);
      process.exit(1);
    }
  } else {
    writeFileSync(DOC, next);
    console.log(`geschrieben: ${DOC}`);
  }
}
