// Tests für die Laufzeit der Spracherkennung (#73, ADR 0046): Build von Worker und Worklet, Liste mit Prüfsummen,
// nicht im Vorab-Cache, und die Liste des Sprachmodells.
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';

import { precacheEntries } from './sw-build.mjs';
import { buildVoiceRuntime, sha256 } from './voice-build.mjs';
import { MODEL_FILES, VOICE_MODEL, writeIndex } from './voice-model.mjs';

describe('Sprachlaufzeit', () => {
  it('baut Worker, Worklet und ONNX Runtime mit Prüfsummen und lässt sie aus dem Vorab-Cache', async () => {
    const out = mkdtempSync(join(tmpdir(), 'gp-voice-'));
    writeFileSync(join(out, 'index.html'), '<html></html>');
    const manifest = await buildVoiceRuntime(out);
    const urls = manifest.files.map((file) => file.url);
    assert.ok(urls.includes(manifest.worker) && urls.includes(manifest.worklet));
    assert.match(manifest.worker, /^\/voice\/runtime\/voice-worker-[0-9a-f]{10}\.js$/);
    assert.match(manifest.ortWasm, /^\/voice\/runtime\/ort-[\w.-]+\/ort-wasm-simd-threaded\.wasm$/);
    for (const file of manifest.files) {
      const content = readFileSync(join(out, file.url));
      assert.equal(content.length, file.size, file.url);
      assert.equal(sha256(content), file.sha256, file.url);
    }
    assert.deepEqual(JSON.parse(readFileSync(join(out, 'voice/runtime.json'), 'utf8')), manifest);
    // Der Worker lädt nichts von fremden Hosts (CDN von ONNX Runtime ist ersetzt)
    assert.doesNotMatch(readFileSync(join(out, manifest.worklet), 'utf8'), /https?:\/\//);
    assert.deepEqual(precacheEntries(out).map((entry) => entry.url), ['/index.html']);
  });
});

describe('Sprachmodell', () => {
  it('schreibt die Liste mit Größen und Prüfsummen und bricht ohne Dateien ab', async () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-voice-model-'));
    await assert.rejects(writeIndex(dir), /Datei fehlt/);
    for (const path of MODEL_FILES) {
      mkdirSync(join(dir, path, '..'), { recursive: true });
      writeFileSync(join(dir, path), path);
    }
    const index = await writeIndex(dir);
    assert.equal(index.whisper, VOICE_MODEL.whisper);
    assert.equal(index.files.length, MODEL_FILES.length);
    assert.equal(index.files[0].size, MODEL_FILES[0].length);
    assert.equal(index.files[0].sha256, sha256(MODEL_FILES[0]));
    assert.deepEqual(JSON.parse(readFileSync(join(dir, 'model.json'), 'utf8')), index);
  });
});
