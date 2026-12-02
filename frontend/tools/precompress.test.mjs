import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { gunzipSync } from 'node:zlib';

import { precompress } from './precompress.mjs';
import { precacheEntries } from './sw-build.mjs';

test('Übersetzungen bekommen eine gzip-Fassung, die der Service Worker nicht vorab lädt', () => {
  const out = mkdtempSync(join(tmpdir(), 'gp-precompress-'));
  try {
    mkdirSync(join(out, 'i18n/plans'), { recursive: true });
    const text = JSON.stringify({ app: { title: 'Gymprint'.repeat(200) } });
    writeFileSync(join(out, 'i18n/de.json'), text);
    writeFileSync(join(out, 'i18n/plans/de.json'), text);
    writeFileSync(join(out, 'index.html'), '<!doctype html>');
    const files = precompress(out);
    assert.equal(files.length, 2);
    assert.equal(gunzipSync(readFileSync(join(out, 'i18n/plans/de.json.gz'))).toString(), text);
    assert.ok(files.every((f) => f.compressed < f.size));
    assert.deepEqual(
      precacheEntries(out).map((e) => e.url),
      ['/i18n/de.json', '/i18n/plans/de.json', '/index.html'],
    );
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});
