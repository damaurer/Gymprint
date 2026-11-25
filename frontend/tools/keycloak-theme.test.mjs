// Keycloak-Theme (#47): tokens.css und Schriften sind aktuell, das Theme nutzt nur Tokens und lokale Quellen.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import { staleFiles, tokensCss } from './keycloak-theme.mjs';

const THEME = new URL(
  '../../keycloak/theme/src/main/resources/theme/gymprint/login/',
  import.meta.url,
);

describe('Keycloak-Theme', () => {
  it('ist mit tokens.scss und den Schriften abgeglichen (sonst node tools/keycloak-theme.mjs)', () => {
    assert.deepEqual(staleFiles(), []);
  });

  it('übernimmt dunkel als Grundzustand und hell über prefers-color-scheme', () => {
    const css = tokensCss();
    assert.match(css, /:root \{\n {2}color-scheme: dark;[\s\S]*--gp-color-ground: #06070c;/);
    assert.match(
      css,
      /@media \(prefers-color-scheme: light\) \{\n {2}:root \{\n {4}color-scheme: light;[\s\S]*--gp-color-ground: #f3f5fa;/,
    );
    assert.match(css, /--gp-touch-min: 48px;/);
  });

  it('verwendet im eigenen CSS nur Tokens und keine fremden Quellen', () => {
    const css = readFileSync(new URL('resources/css/gymprint.css', THEME), 'utf8').replace(
      /\/\*[\s\S]*?\*\//g,
      '',
    );
    assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b|rgba?\(/i, 'feste Farben gehören in tokens.scss');
    assert.doesNotMatch(css, /url\(['"]?(https?:)?\/\//, 'nur Dateien aus dem Theme');
  });

  it('hat die Texte auf Deutsch und Englisch mit denselben Schlüsseln', () => {
    const keys = (lang) =>
      readFileSync(new URL(`messages/messages_${lang}.properties`, THEME), 'utf8')
        .split('\n')
        .filter((line) => line && !line.startsWith('#'))
        .map((line) => line.split('=')[0])
        .sort();
    assert.deepEqual(keys('de'), keys('en'));
  });
});
