#!/usr/bin/env node
// Prüft die Übersetzungen (#37, NFA-08):
// 1. Jede Übersetzungsdatei (public/i18n/<sprache>.json und public/i18n/<bereich>/<sprache>.json)
//    gibt es in allen Sprachen, und alle haben dieselben Schlüssel mit nicht leeren Texten.
// 2. Jeder feste Schlüssel, den der Code verwendet (`'a.b' | translate`, `instant('a.b')`, `get`, `stream`, `t('a.b')`),
//    steht in einer Übersetzungsdatei; sonst zeigt die Oberfläche den rohen Schlüssel.
// 3. In Vorlagen (*.html und `template:` in *.ts unter src/app) steht kein fester Text zwischen
//    Tags. Erlaubt sind Interpolationen, Zahlen, Zeichen wie „·“ oder „+“, die Wortmarke, Einheiten
//    und Code in <code> und <kbd>.
// Aufruf: node tools/i18n-check.mjs [frontend-verzeichnis]; Rückgabe 1 bei Fehlern.

import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

export const LANGUAGES = ['de', 'en'];

/** Wörter, die keine Übersetzung brauchen: Marke und Einheiten. */
const ALLOWED_WORDS = new Set(['GYMPRINT', 'Gymprint', 'kg', 'lb', 'km', 'm', 's', 'min']);

function flatten(object, prefix = '') {
  return Object.entries(object).flatMap(([key, value]) =>
    value !== null && typeof value === 'object'
      ? flatten(value, `${prefix}${key}.`)
      : [[`${prefix}${key}`, value]],
  );
}

/** Ordner mit Übersetzungen: das Wurzelverzeichnis und je Bereich ein Unterordner. */
function translationFolders(i18nDir) {
  return [
    i18nDir,
    ...readdirSync(i18nDir)
      .map((name) => join(i18nDir, name))
      .filter((path) => statSync(path).isDirectory()),
  ];
}

export function checkKeys(i18nDir) {
  const errors = [];
  for (const folder of translationFolders(i18nDir)) {
    const name = relative(i18nDir, folder) || '(gemeinsam)';
    const files = Object.fromEntries(
      LANGUAGES.map((lang) => {
        const path = join(folder, `${lang}.json`);
        return [lang, existsSync(path) ? new Map(flatten(JSON.parse(readFileSync(path, 'utf8')))) : null];
      }),
    );
    for (const lang of LANGUAGES) {
      if (!files[lang]) errors.push(`${name}: ${lang}.json fehlt`);
    }
    const present = LANGUAGES.filter((lang) => files[lang]);
    const all = new Set(present.flatMap((lang) => [...files[lang].keys()]));
    for (const key of all) {
      for (const lang of present) {
        const value = files[lang].get(key);
        if (value === undefined) errors.push(`${name}: Schlüssel ${key} fehlt in ${lang}.json`);
        else if (typeof value !== 'string' || value.trim() === '') {
          errors.push(`${name}: Schlüssel ${key} ist in ${lang}.json leer`);
        }
      }
    }
  }
  return errors;
}

/** Text zwischen Tags ohne Interpolation, Kontrollfluss oder Kommentar. */
export function hardcodedTexts(template) {
  const stripped = template
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/\{\{[\s\S]*?\}\}/g, ' ')
    .replace(/@let\b[^;]*;/g, ' ')
    .replace(/@(if|else if|for|switch|case|defer)\b[^{]*\{/g, ' ')
    .replace(/@(else|default|empty|placeholder|loading|error)\s*\{/g, ' ')
    .replace(/<(style|script|code|kbd)\b[\s\S]*?<\/\1>/g, ' ');
  const texts = [];
  for (const match of stripped.matchAll(/>([^<>]+)</g)) {
    const words = match[1]
      .replace(/[{}]/g, ' ')
      .split(/\s+/)
      .filter((word) => /\p{L}{2,}/u.test(word) && !ALLOWED_WORDS.has(word));
    if (words.length > 0) texts.push(words.join(' '));
  }
  return texts;
}

/** Alle Schlüssel aus der gemeinsamen Datei und den Bereichsdateien (deutsche Fassung). */
function knownKeys(i18nDir) {
  const known = new Set();
  for (const folder of translationFolders(i18nDir)) {
    const path = join(folder, 'de.json');
    if (existsSync(path)) for (const [key] of flatten(JSON.parse(readFileSync(path, 'utf8')))) known.add(key);
  }
  return known;
}

const KEY = String.raw`[a-zA-Z][\w-]*(?:\.[\w-]+)+`;
const KEY_USES = [
  new RegExp(String.raw`'(${KEY})'\s*\|\s*translate\b`, 'g'),
  new RegExp(String.raw`(?:\.(?:instant|get|stream)|\bt)\(\s*'(${KEY})'`, 'g'),
];

/** Feste Übersetzungsschlüssel in Quelltext oder Vorlage; zusammengesetzte (`'a.' + x`) bleiben außen vor. */
export function usedKeys(source) {
  return [...new Set(KEY_USES.flatMap((pattern) => [...source.matchAll(pattern)].map((match) => match[1])))];
}

function* sources(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* sources(path);
    else if (name.endsWith('.html') || (name.endsWith('.ts') && !name.endsWith('.spec.ts'))) {
      yield [path, readFileSync(path, 'utf8')];
    }
  }
}

export function checkUsedKeys(appDir, i18nDir) {
  const known = knownKeys(i18nDir);
  const errors = [];
  for (const [path, source] of sources(appDir)) {
    for (const key of usedKeys(source)) {
      if (!known.has(key)) errors.push(`${relative(appDir, path)}: Schlüssel ${key} fehlt in den Übersetzungen`);
    }
  }
  return errors;
}

function* templates(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      yield* templates(path);
    } else if (name.endsWith('.html')) {
      yield [path, readFileSync(path, 'utf8')];
    } else if (name.endsWith('.ts') && !name.endsWith('.spec.ts')) {
      const source = readFileSync(path, 'utf8');
      for (const match of source.matchAll(/template:\s*`([\s\S]*?)`/g)) yield [path, match[1]];
    }
  }
}

export function checkTemplates(appDir) {
  const errors = [];
  for (const [path, template] of templates(appDir)) {
    for (const text of hardcodedTexts(template)) {
      errors.push(`${relative(appDir, path)}: fester Text „${text}“, bitte über eine Übersetzung`);
    }
  }
  return errors;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const root = process.argv[2] ?? join(fileURLToPath(new URL('.', import.meta.url)), '..');
  const errors = [
    ...checkKeys(join(root, 'public/i18n')),
    ...checkUsedKeys(join(root, 'src/app'), join(root, 'public/i18n')),
    ...checkTemplates(join(root, 'src/app')),
  ];
  for (const error of errors) console.error(`✖ ${error}`);
  if (errors.length > 0) process.exit(1);
  console.log('Übersetzungen vollständig, alle verwendeten Schlüssel vorhanden, keine festen Texte in Vorlagen.');
}
