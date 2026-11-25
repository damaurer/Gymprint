// Keycloak-Theme „gymprint“ (#47, ADR 0022): übernimmt die Design-Tokens aus src/styles/tokens.scss als
// reines CSS und die lokalen Schriften (Latin) in das Login-Theme unter keycloak/theme/. Das Theme selbst
// (CSS, Texte, Fußzeile) ist von Hand geschrieben; nur tokens.css und die Schriften entstehen hier.
//
// Aufruf: node tools/keycloak-theme.mjs           schreibt die Dateien
//         node tools/keycloak-theme.mjs --check   bricht ab, wenn etwas veraltet ist (pnpm test:ci)
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

import { loadThemes } from './contrast.mjs';

const TOKENS = new URL('../src/styles/tokens.scss', import.meta.url);
const RESOURCES = new URL(
  '../../keycloak/theme/src/main/resources/theme/gymprint/login/resources/',
  import.meta.url,
);
const FONTS = new URL('../node_modules/@fontsource-variable/', import.meta.url);

/** Schriften wie in der App; Latin reicht für Deutsch und Englisch. */
export const FONT_FILES = [
  ['inter/files/inter-latin-wght-normal.woff2', 'inter-latin-wght-normal.woff2'],
  ['inter/LICENSE', 'LICENSE-inter.txt'],
  [
    'space-grotesk/files/space-grotesk-latin-wght-normal.woff2',
    'space-grotesk-latin-wght-normal.woff2',
  ],
  ['space-grotesk/LICENSE', 'LICENSE-space-grotesk.txt'],
];

function block(source, opener) {
  const start = source.indexOf(opener);
  if (start < 0) throw new Error(`${opener} fehlt in tokens.scss`);
  let depth = 0;
  for (let i = source.indexOf('{', start); i < source.length; i++) {
    if (source[i] === '{') depth++;
    if (source[i] === '}' && --depth === 0) return source.slice(source.indexOf('{', start) + 1, i);
  }
  throw new Error(`${opener} ist nicht geschlossen`);
}

/** Deklarationen der obersten Ebene; verschachtelte Blöcke (Haltepunkte) bleiben außen vor. */
function topLevel(body) {
  let depth = 0;
  let flat = '';
  for (const char of body) {
    if (char === '{') depth++;
    if (depth === 0) flat += char;
    if (char === '}') depth--;
  }
  const result = [];
  for (const match of flat
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .matchAll(/(--gp-[\w-]+)\s*:\s*([^;]+);/g)) {
    result.push([match[1], match[2].replace(/\s+/g, ' ').trim()]);
  }
  return result;
}

const rule = (selector, declarations, indent = '') =>
  `${indent}${selector} {\n${declarations.map(([name, value]) => `${indent}  ${name}: ${value};`).join('\n')}\n${indent}}\n`;

/** tokens.css: dunkel als Grundzustand, hell bei prefers-color-scheme: light, wie in der App. */
export function tokensCss(source = readFileSync(TOKENS, 'utf8')) {
  const { dark, overrides } = loadThemes(source);
  const prefixed = (tokens) =>
    Object.entries(tokens).map(([name, value]) => [`--gp-${name}`, value]);
  return [
    '/* Generiert von frontend/tools/keycloak-theme.mjs aus frontend/src/styles/tokens.scss. Nicht von Hand ändern. */\n',
    rule(':root', [
      ['color-scheme', 'dark'],
      ...topLevel(block(source, ':root {')),
      ...prefixed(dark),
    ]),
    `@media (prefers-color-scheme: light) {\n${rule(':root', [['color-scheme', 'light'], ...prefixed(overrides)], '  ')}}\n`,
    `@media (prefers-reduced-motion: reduce) {\n${rule(':root', topLevel(block(source, '@mixin reduced-motion {')), '  ')}}\n`,
  ].join('\n');
}

function outputs() {
  return [
    { target: new URL('css/tokens.css', RESOURCES), content: Buffer.from(tokensCss()) },
    ...FONT_FILES.map(([from, to]) => ({
      target: new URL(`fonts/${to}`, RESOURCES),
      content: readFileSync(new URL(from, FONTS)),
    })),
  ];
}

/** Liste der veralteten Dateien (leer, wenn alles passt). */
export function staleFiles() {
  return outputs()
    .filter(({ target, content }) => !existsSync(target) || !readFileSync(target).equals(content))
    .map(({ target }) => fileURLToPath(target));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (process.argv.includes('--check')) {
    const stale = staleFiles();
    if (stale.length > 0) {
      console.error(
        `Keycloak-Theme veraltet, bitte node tools/keycloak-theme.mjs ausführen:\n${stale.join('\n')}`,
      );
      process.exit(1);
    }
  } else {
    for (const { target, content } of outputs()) {
      mkdirSync(dirname(fileURLToPath(target)), { recursive: true });
      writeFileSync(target, content);
    }
  }
}
