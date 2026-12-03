#!/usr/bin/env node
// Prüft das Benutzerhandbuch docs/07 (#129):
// 1. Jede der 88 Screen-IDs aus design/screens.md steht in genau einer Zeile „**Screen-IDs:**“ eines Abschnitts,
//    und keine Zeile nennt eine unbekannte ID.
// 2. Anhang E (Verzeichnis der Bildschirme) ist aus diesen Zeilen und `e2e/screens.ts` erzeugt.
// 3. Anhang C entspricht der Kürzelreferenz docs/qualitaet/tastaturkuerzel.md (aus shortcuts-doc.mjs).
// 4. Bezeichnungen in „…“ kommen in den deutschen Texten der App vor (Übersetzungsdateien, Texte des Servers,
//    Anmeldeseiten, Reaktionsvorlagen); Zahlen gelten als Werte. Beispiele ohne Gegenstück stehen in EXAMPLES.
// Aufruf: node tools/handbook-check.mjs [--write]; Rückgabe 1 bei Fehlern.
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { SCREENS } from '../e2e/screens.ts';

const root = (path) => fileURLToPath(new URL(`../../${path}`, import.meta.url));
export const HANDBOOK = root('docs/07-benutzerhandbuch.md');
const SCREEN_LIST = root('docs/design/screens.md');
const SHORTCUTS = root('docs/qualitaet/tastaturkuerzel.md');
const START = '<!-- handbook-check:screens:start -->';
const END = '<!-- handbook-check:screens:end -->';
const SHORTCUTS_START =
  '<!-- Aus frontend/tools/shortcuts-doc.mjs (#127); Quelle docs/qualitaet/tastaturkuerzel.md -->';
const SHORTCUTS_END = '\n## D ';

/** Screen-IDs und Titel aus design/screens.md in der Reihenfolge der Liste. */
export function designScreens(text = readFileSync(SCREEN_LIST, 'utf8')) {
  return [...text.matchAll(/^\| ([A-Z][A-Za-z0-9]+) \| ([^|]+?) \|$/gm)]
    .map(([, id, title]) => ({ id, title }))
    .filter(({ id }) => id !== 'ID');
}

/** Abschnitte mit Screen-IDs: Überschrift, IDs und Ort (Route) aus der Zeile „**Screen-IDs:**“. */
export function handbookSections(text = readFileSync(HANDBOOK, 'utf8')) {
  const sections = [];
  let heading = null;
  let fence = false;
  for (const line of text.split('\n')) {
    if (line.startsWith('```')) fence = !fence;
    if (fence) continue;
    const match = /^(#{2,4}) (.+)$/.exec(line);
    if (match) heading = match[2].trim();
    if (!line.startsWith('**Screen-IDs:**') || !heading) continue;
    const [ids, ...rest] = line.slice('**Screen-IDs:**'.length).split(' · ');
    sections.push({
      heading,
      ids: [...ids.replace(/\(.*\)/g, '').matchAll(/`([A-Za-z0-9]+)`/g)].map((m) => m[1]),
      place: rest.join(' · ').replace(/^Routen? /, '') || null,
    });
  }
  return sections;
}

/** Abweichungen zwischen Screenliste und Handbuch; leer heißt vollständig. */
export function problems(screens = designScreens(), sections = handbookSections()) {
  const result = [];
  const known = new Set(screens.map((screen) => screen.id));
  const seen = new Map();
  for (const section of sections) {
    for (const id of section.ids) {
      if (!known.has(id))
        result.push(`${id} (${section.heading}) gibt es in design/screens.md nicht`);
      else if (seen.has(id)) result.push(`${id} steht in ${seen.get(id)} und ${section.heading}`);
      else seen.set(id, section.heading);
    }
  }
  for (const { id } of screens) if (!seen.has(id)) result.push(`${id} fehlt im Handbuch`);
  return result;
}

/** Abschnittsnummer aus der Überschrift, z. B. „11.3“ aus „11.3 Kontrahent ansehen“. */
const sectionNumber = (heading) => /^([0-9]+(?:\.[0-9]+[a-z]?)?)/.exec(heading)?.[1] ?? heading;

export function table(screens = designScreens(), sections = handbookSections()) {
  const byId = new Map(sections.flatMap((section) => section.ids.map((id) => [id, section])));
  const checks = new Map(SCREENS.map((screen) => [screen.id, screen]));
  const rows = screens.map(({ id, title }) => {
    const section = byId.get(id);
    const check = checks.get(id);
    const place = check?.path ? `\`${check.path}\`` : (section?.place ?? check?.exempt ?? '–');
    return `| ${id} | ${title} | ${section ? sectionNumber(section.heading) : '–'} | ${place} |`;
  });
  return ['| Screen-ID | Titel | Abschnitt | Route oder Ort |', '|---|---|---|---|', ...rows].join(
    '\n',
  );
}

/** Anhang C: Kürzelreferenz ohne Titel und Hinweis, Überschriften eine Ebene tiefer. */
export function shortcutsAppendix(text = readFileSync(SHORTCUTS, 'utf8')) {
  const body = text
    .split('\n')
    .slice(1)
    .join('\n')
    .replace(/^\n?<!--.*-->\n\n/, '');
  return body.replace(/^(#+) /gm, '#$1 ').trimEnd();
}

export function render(doc) {
  const start = doc.indexOf(START);
  const end = doc.indexOf(END);
  if (start < 0 || end < start) throw new Error('Markierungen für Anhang E fehlen');
  let next = `${doc.slice(0, start + START.length)}\n${table()}\n${doc.slice(end)}`;
  const c = next.indexOf(SHORTCUTS_START);
  const d = next.indexOf(SHORTCUTS_END, c);
  if (c < 0 || d < c) throw new Error('Anhang C fehlt');
  next = `${next.slice(0, c + SHORTCUTS_START.length)}\n\n${shortcutsAppendix()}\n${next.slice(d)}`;
  return next;
}

/** Bezeichnungen in „…“ mit Verschachtelung, außerhalb von Code. */
export function quotedLabels(text) {
  const labels = [];
  const prose = text.replace(/```[\s\S]*?```/g, '').replace(/`[^`\n]*`/g, '');
  const stack = [];
  for (let i = 0; i < prose.length; i++) {
    if (prose[i] === '„') stack.push(i);
    else if (prose[i] === '“' && stack.length) labels.push(prose.slice(stack.pop() + 1, i));
  }
  return labels;
}

const flatten = (value) =>
  value !== null && typeof value === 'object'
    ? Object.values(value).flatMap(flatten)
    : [String(value)];

function walk(dir, name) {
  return readdirSync(dir).flatMap((entry) => {
    const path = join(dir, entry);
    return statSync(path).isDirectory() ? walk(path, name) : entry === name ? [path] : [];
  });
}

/** Alle deutschen Texte der App, Auszeichnung entfernt, Platzhalter als „\u0000“. */
export function appTexts() {
  const json = walk(root('frontend/public/i18n'), 'de.json').flatMap((file) =>
    flatten(JSON.parse(readFileSync(file, 'utf8'))),
  );
  const properties = [
    ...readdirSync(root('src/main/resources/i18n'))
      .filter((file) => /^[a-z-]+\.properties$/.test(file))
      .map((file) => root(`src/main/resources/i18n/${file}`)),
    root('keycloak/theme/src/main/resources/theme/gymprint/login/messages/messages_de.properties'),
  ].flatMap((file) =>
    readFileSync(file, 'utf8')
      .split('\n')
      .filter((line) => line.includes('=') && !line.startsWith('#'))
      .map((line) => line.slice(line.indexOf('=') + 1)),
  );
  // Vorlagen der Reaktionen (Seed per Liquibase): Texte in einfachen Anführungszeichen.
  const reactions = [
    ...readFileSync(
      root('src/main/resources/db/changelog/rival/0004-rival-reaction.yaml'),
      'utf8',
    ).matchAll(/'([^']+)'/g),
  ].map((m) => m[1]);
  return [...json, ...properties, ...reactions]
    .flatMap((text) =>
      // ICU-Auswahl wie {count, plural, one {# Satz} other {# Sätze}}: jede Form zählt.
      [text, ...[...text.matchAll(/\{([^{}]*)\}/g)].map((m) => m[1])],
    )
    .map((text) =>
      normalize(text.replace(/\{\{[^}]*\}\}|\{[0-9a-z_]*\}|\{[0-9],[^{}]*\}|#/gi, '\u0000')),
    );
}

const normalize = (text) =>
  text
    .replace(/<[^>]+>|\*\*/g, '')
    .replace(/\\u([0-9a-f]{4})/gi, (_, code) => String.fromCharCode(parseInt(code, 16)))
    .replace(/[„“"'‚‘’…?.:!]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase();

const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/**
 * Beispiele im Handbuch, die keine Bezeichnung der App sind: Namen, Eingaben und Werte einer Person, Sprachbeispiele
 * und Vorlagen späterer Ausbaustufen.
 */
export const EXAMPLES = new Set([
  'Studio Mitte',
  'Sam Becker',
  'Sam hat ein Training gestartet · Tag A Push',
  'Sam hat ein Training gestartet · Tag A Push · heute, 18:42',
  'Noah · Neue Bestleistung: Bankdrücken, 85 kg × 5',
  'Sam · reagiert: Das hole ich mir zurück!',
  '2 neue Bestleistungen: …',
  'Sitz 4 · Polster 2',
  'Hähnchenbrust',
  'Push/Pull/Beine',
  'Wie hat sich mein Bankdrücken entwickelt?',
  'Ist das Gewicht zu schwer?',
  'Ist das zu schwer für mich?',
  'Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln',
  'Mach mir das Programm leichter',
  'das waren nur sieben, nicht acht',
  'die nächsten zwei Sätze mit fünf Kilo mehr',
  'Typisches Fitnessstudio',
]);

/** Bezeichnungen, die in keinem Text der App vorkommen; „A › B“ prüft jeden Teil, Zahlen gelten als Platzhalter. */
export function unknownLabels(text = readFileSync(HANDBOOK, 'utf8'), texts = appTexts()) {
  const joined = texts.join('\n');
  const patterns = texts
    .filter(
      (entry) => entry.includes('\u0000') && entry.replace(/\u0000|[^a-zäöüß]/g, '').length >= 3,
    )
    .map((entry) => new RegExp(`^${entry.split('\u0000').map(escape).join('.+?')}$`));
  const numbers = (part) => part.replace(/[−+]?[0-9][0-9.,:–×]*/g, '\u0000');
  const known = (part) =>
    joined.includes(part) ||
    !/[a-zäöüß]{3}/.test(numbers(part)) ||
    patterns.some((pattern) =>
      [part, numbers(part), numbers(part).replace(/^\u0000 /, '')].some((form) =>
        pattern.test(form),
      ),
    );
  const unknown = new Set();
  for (const label of quotedLabels(text)) {
    if (label.includes('**') || EXAMPLES.has(label)) continue;
    if (known(normalize(label))) continue;
    const plain = label
      .replace(/„[^“]*“/g, '')
      .replace(/\p{Extended_Pictographic}/gu, '')
      .replace(/\s+/g, ' ');
    // Erst als Ganzes, sonst Teile einer Pfadangabe („A › B“), einer Zeile („A · B“) und Sätze einzeln;
    // „…“ steht für einen Wert.
    const parts = plain
      .split(/ › | · |(?<=[.:]) (?=[A-ZÄÖÜ])|…/)
      .map(normalize)
      .filter((part) => part.length > 2);
    if (!known(normalize(plain)) && parts.some((part) => !known(part))) unknown.add(label);
  }
  return [...unknown];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const errors = problems();
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
  const current = readFileSync(HANDBOOK, 'utf8');
  const next = render(current);
  if (process.argv.includes('--write')) {
    writeFileSync(HANDBOOK, next);
    console.log(`geschrieben: ${HANDBOOK}`);
  } else if (current !== next) {
    console.error('Anhang C oder E ist veraltet: node tools/handbook-check.mjs --write');
    process.exit(1);
  }
  const unknown = unknownLabels();
  if (unknown.length) {
    console.error(
      'Bezeichnungen ohne Treffer in den Texten der App (Text anpassen oder in EXAMPLES aufnehmen):',
    );
    for (const label of unknown) console.error(`  „${label}“`);
    process.exit(1);
  }
}
