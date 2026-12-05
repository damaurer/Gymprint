import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { brotliDecompressSync, gunzipSync } from 'node:zlib';

import { precompress } from './precompress.mjs';
import { precacheEntries } from './sw-build.mjs';

test('Code, Stile und Übersetzungen bekommen Brotli- und gzip-Fassungen, die der Service Worker nicht vorab lädt', () => {
  const out = mkdtempSync(join(tmpdir(), 'gp-precompress-'));
  try {
    mkdirSync(join(out, 'i18n/plans'), { recursive: true });
    mkdirSync(join(out, 'fonts'), { recursive: true });
    mkdirSync(join(out, 'voice'), { recursive: true });
    const text = JSON.stringify({ app: { title: 'Gymprint'.repeat(200) } });
    const code = `export const a = ${JSON.stringify('x'.repeat(2000))};`;
    writeFileSync(join(out, 'i18n/de.json'), text);
    writeFileSync(join(out, 'i18n/plans/de.json'), text);
    writeFileSync(join(out, 'main-ABCDEFGH.js'), code);
    writeFileSync(join(out, 'styles-ABCDEFGH.css'), 'a{color:red}'.repeat(100));
    writeFileSync(join(out, 'fonts/inter.woff2'), 'woff2');
    writeFileSync(join(out, 'voice/worker.js'), code);
    writeFileSync(join(out, 'index.html'), '<!doctype html>');
    const files = precompress(out).map((f) => f.file.slice(out.length + 1)).sort();
    assert.deepEqual(files, ['i18n/de.json', 'i18n/plans/de.json', 'main-ABCDEFGH.js', 'styles-ABCDEFGH.css']);
    assert.equal(gunzipSync(readFileSync(join(out, 'i18n/plans/de.json.gz'))).toString(), text);
    assert.equal(brotliDecompressSync(readFileSync(join(out, 'main-ABCDEFGH.js.br'))).toString(), code);
    assert.ok(readFileSync(join(out, 'main-ABCDEFGH.js.br')).length < code.length);
    assert.deepEqual(
      precacheEntries(out).map((e) => e.url),
      ['/fonts/inter.woff2', '/i18n/de.json', '/i18n/plans/de.json', '/index.html', '/main-ABCDEFGH.js', '/styles-ABCDEFGH.css'],
    );
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});
