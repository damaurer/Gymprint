// Symbole (#33): Raster und Farbe, Abgleich mit dem Klickdummy, Beschriftung von Symbolschaltflächen.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { describe, it } from 'node:test';

import { unnamedIconControls, templates } from './icon-buttons.mjs';
import { loadIcons, namesModule, parseIcon, sprite } from './icons.mjs';

describe('Symbolsatz', () => {
  const icons = loadIcons();

  it('lädt alle Symbole ohne Verstoß gegen Raster und Farbregel', () => {
    assert.ok(icons.length > 40);
  });

  it('lehnt feste Farben und fremde Elemente ab', () => {
    const svg = (body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">${body}</svg>`;
    assert.throws(() => parseIcon('x', svg('<path d="M0 0" stroke="#22E6FF"/>')), /nicht erlaubt/);
    assert.throws(() => parseIcon('x', svg('<image href="a.png"/>')), /nicht erlaubt/);
    assert.throws(() => parseIcon('x', svg('<path d="M0 0"/>').replace('0 0 24 24', '0 0 28 28')), /Hülle/);
  });

  it('ist mit icon-names.ts abgeglichen (Namen und Version)', () => {
    // Gleicher Vergleich wie `node tools/icons.mjs --check`: findet fehlende, entfernte und geänderte Symbole.
    const names = readFileSync(new URL('../src/app/shared/icon/icon-names.ts', import.meta.url), 'utf8');
    assert.equal(names, namesModule(icons, sprite(icons)), 'icon-names.ts veraltet: `node tools/icons.mjs` ausführen');
  });

  it('enthält jedes Symbol aus den Screens des Klickdummys', () => {
    // Varianten aus dem Entwurf, die auf ein gemeinsames Symbol zusammengeführt sind.
    const MERGED = {
      '<path d="M5 12l5 5 9-10"/>': 'check',
      '<path d="M9 6l6 6-6 6"/>': 'chevron-right',
      '<path d="M4 12h15M13 6l6 6-6 6"/>': 'arrow-right',
      '<path d="M7 4.5l13 7.5-13 7.5z"/>': 'play',
      '<path d="M8 5l11 7-11 7z"/>': 'play',
      '<path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 14v4M8 20h8"/>': 'trophy',
      '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>': 'mic',
    };
    const normalize = (body) =>
      body
        .replace(/><\/(path|circle|rect)>/g, '/>')
        .replace(/\s(fill|stroke|stroke-width|opacity|style|class|stroke-linecap|stroke-linejoin)="[^"]*"/g, '')
        .replace(/\s+/g, ' ')
        .replace(/> </g, '><')
        .trim();
    const known = new Set([...icons.map(({ body }) => normalize(body)), ...Object.keys(MERGED)]);
    const screens = new URL('../../klickdummy/screens/', import.meta.url);
    const missing = new Set();
    for (const file of readdirSync(screens).filter((name) => name.endsWith('.html'))) {
      const html = readFileSync(new URL(file, screens), 'utf8');
      for (const [, body] of html.matchAll(/<svg\b[^>]*viewBox="0 0 24 24"[^>]*>([\s\S]*?)<\/svg>/g)) {
        if (!known.has(normalize(body))) missing.add(`${file}: ${normalize(body).slice(0, 80)}`);
      }
    }
    assert.deepEqual([...missing], []);
  });
});

describe('Keine Symbolschrift und keine externen Symbolquellen', () => {
  const frontend = new URL('../', import.meta.url);

  it('bringt kein Paket für Symbolschriften oder fremde Symbolsätze mit', () => {
    const { dependencies = {}, devDependencies = {} } = JSON.parse(readFileSync(new URL('package.json', frontend), 'utf8'));
    const ICON_PACKAGES = /icon|fontawesome|material-symbols|bootstrap-icons|lucide|heroicons|feather|remixicon/i;
    assert.deepEqual(Object.keys({ ...dependencies, ...devDependencies }).filter((name) => ICON_PACKAGES.test(name)), []);
  });

  it('lädt Symbole und Icons nur aus dem eigenen Build', () => {
    const index = readFileSync(new URL('src/index.html', frontend), 'utf8');
    for (const [link] of index.matchAll(/<link\b[^>]*>/g)) {
      assert.doesNotMatch(link, /href="(https?:)?\/\//, `externe Quelle in index.html: ${link}`);
    }
    for (const { path, template } of templates()) {
      for (const [use] of template.matchAll(/<use\b[^>]*>/g)) {
        assert.doesNotMatch(use, /href="(https?:)?\/\//, `externes Symbol in ${path}: ${use}`);
      }
    }
  });
});

describe('Symbolschaltflächen', () => {
  it('haben in allen Templates einen Namen', () => {
    const findings = templates().flatMap(({ path, template }) =>
      unnamedIconControls(template).map((element) => `${path}: ${element}`),
    );
    assert.deepEqual(findings, []);
  });

  it('erkennt Schaltflächen ohne Namen und lässt benannte durch', () => {
    assert.equal(unnamedIconControls('<button type="button"><gp-icon name="close" /></button>').length, 1);
    assert.equal(unnamedIconControls('<a href="/"> <gp-icon name="home"></gp-icon> </a>').length, 1);
    assert.deepEqual(unnamedIconControls('<button [attr.aria-label]="x"><gp-icon name="close" /></button>'), []);
    assert.deepEqual(unnamedIconControls('<button aria-label="Schließen"><gp-icon name="close" /></button>'), []);
    assert.deepEqual(unnamedIconControls('<button><gp-icon name="close" [label]="x" /></button>'), []);
    assert.deepEqual(unnamedIconControls('<button><gp-icon name="plus" />{{ "add" | translate }}</button>'), []);
  });
});
