// Tests für das Leistungsbudget (#39).
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { it } from 'node:test';

import { INITIAL_JS_BUDGET, initialFiles, markdown, report } from './bundle-budget.mjs';

const INDEX = `<!doctype html><html><head>
<link rel="stylesheet" href="styles-2RTSSSBF.css">
<link rel="modulepreload" href="chunk-AAAAAAAA.js">
<link rel="preload" href="fonts/inter.woff2" as="font">
<link rel="icon" href="favicon.svg">
<link rel="manifest" href="manifest.webmanifest">
</head><body><script src="main-XI23RQDE.js" type="module"></script></body></html>`;

function build(mainBytes) {
  const dir = mkdtempSync(join(tmpdir(), 'gp-budget-'));
  writeFileSync(join(dir, 'index.html'), INDEX);
  writeFileSync(join(dir, 'main-XI23RQDE.js'), mainBytes);
  writeFileSync(join(dir, 'chunk-AAAAAAAA.js'), 'export const a = 1;'.repeat(100));
  writeFileSync(join(dir, 'chunk-BBBBBBBB.js'), 'export const lazy = 2;');
  writeFileSync(join(dir, 'styles-2RTSSSBF.css'), 'body{color:red}');
  writeFileSync(join(dir, 'sw.js'), 'self;');
  return dir;
}

it('zählt Skripte und modulepreload als initial, nicht Schriften, Icons oder Manifest', () => {
  assert.deepEqual(initialFiles(INDEX).sort(), ['chunk-AAAAAAAA.js', 'main-XI23RQDE.js', 'styles-2RTSSSBF.css']);
});

it('meldet nachgeladene Chunks einzeln und hält das Budget mit kleinem Bundle ein', () => {
  const result = report(build('console.log(1);'.repeat(1000)));
  assert.equal(result.ok, true);
  assert.deepEqual(result.lazy.map((row) => row.file), ['chunk-BBBBBBBB.js']);
  assert.match(markdown(result), /✅ Initiales JavaScript/);
});

it('schlägt fehl, wenn das initiale JavaScript gzip über 250 KB liegt', () => {
  // Zufallsdaten lassen sich kaum komprimieren
  const result = report(build(randomBytes(INITIAL_JS_BUDGET + 10_000).toString('base64')));
  assert.equal(result.ok, false);
  assert.match(markdown(result), /❌/);
});

it('meldet die Chunks mit Diagrammbausteinen und akzeptiert sie nachgeladen', () => {
  const dir = build('console.log(1);');
  writeFileSync(join(dir, 'chunk-CCCCCCCC.js'), 'const s=[["gp-chart-bars"]];');
  const result = report(dir);
  assert.equal(result.ok, true);
  assert.deepEqual(result.charts, [{ file: 'chunk-CCCCCCCC.js', initial: false }]);
  assert.match(markdown(result), /✅ Diagrammbausteine nur nachgeladen: `chunk-CCCCCCCC.js`/);
});

it('schlägt fehl, wenn Diagrammbausteine initial geladen werden', () => {
  const result = report(build('const s=[["gp-chart-line"]];'));
  assert.equal(result.ok, false);
  assert.equal(result.chartsLazy, false);
  assert.match(markdown(result), /❌ Diagrammbausteine nur nachgeladen: `main-XI23RQDE.js` \(initial!\)/);
});
