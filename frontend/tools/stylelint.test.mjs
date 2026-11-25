// Stylelint-Regeln für Farben (#32, ADR 0007): läuft mit `pnpm test:tokens`.
// Prüft, dass die Regeln feste Farbwerte erkennen, und wendet sie auch auf Inline-Stile der Komponenten an,
// die `stylelint "src/**/*.scss"` nicht sieht.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { describe, it } from 'node:test';
import stylelint from 'stylelint';

import config from '../stylelint.config.mjs';

const lint = async (code) => {
  const { results } = await stylelint.lint({ code, config, codeFilename: 'probe.scss' });
  return results[0].warnings.map((w) => w.rule);
};

/** Liefert den Inhalt aller `styles: \`…\`` in Komponenten unter src/. */
function inlineStyles(dir) {
  const found = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) found.push(...inlineStyles(path));
    else if (entry.name.endsWith('.ts')) {
      for (const match of readFileSync(path, 'utf8').matchAll(/styles:\s*`([^`]*)`/g)) {
        found.push([path, match[1]]);
      }
    }
  }
  return found;
}

describe('Stylelint-Regeln für Farben', () => {
  for (const [code, rule] of [
    ['a { color: #fff; }', 'color-no-hex'],
    ['a { color: white; }', 'color-named'],
    ['a { color: rgb(0 0 0); }', 'function-disallowed-list'],
    ['a { background: oklch(70% 0.1 200); }', 'function-disallowed-list'],
    ['a { color: hsl(0 0% 0%); }', 'function-disallowed-list'],
  ]) {
    it(`meldet ${code}`, async () => {
      assert.ok((await lint(code)).includes(rule), `${rule} erwartet`);
    });
  }

  it('lässt Tokens und color-mix mit Tokens zu', async () => {
    const code =
      'a { color: var(--gp-color-text); background: color-mix(in oklab, var(--gp-color-ai) 20%, transparent); }';
    assert.deepEqual(await lint(code), []);
  });

  it('findet keine festen Farben in Inline-Stilen der Komponenten', async () => {
    for (const [path, code] of inlineStyles('src/app')) {
      assert.deepEqual(await lint(code), [], path);
    }
  });
});
