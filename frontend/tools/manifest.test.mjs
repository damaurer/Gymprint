// Prüft das Web-App-Manifest (#38): Pflichtfelder für die Installation, Farben aus den Tokens,
// vorhandene Symbole in der angegebenen Größe.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { it } from 'node:test';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const manifest = JSON.parse(readFileSync(join(root, 'public/manifest.webmanifest'), 'utf8'));
const tokens = readFileSync(join(root, 'src/styles/tokens.scss'), 'utf8');

/** Breite und Höhe aus dem PNG-Kopf (IHDR). */
function pngSize(file) {
  const data = readFileSync(file);
  return `${data.readUInt32BE(16)}x${data.readUInt32BE(20)}`;
}

it('erfüllt die Voraussetzungen für die Installation', () => {
  assert.equal(manifest.name, 'Gymprint');
  assert.equal(manifest.id, '/');
  assert.equal(manifest.scope, '/');
  assert.equal(manifest.start_url, '/');
  assert.equal(manifest.display, 'standalone');
  assert.equal(manifest.orientation, 'any');
  for (const purpose of ['any', 'maskable']) {
    const sizes = manifest.icons
      .filter((icon) => icon.purpose === purpose)
      .map((icon) => icon.sizes);
    assert.deepEqual(sizes, ['192x192', '512x512'], purpose);
  }
});

it('nutzt den Grund des dunklen Designs (Standard) als Farbe', () => {
  const ground = tokens.match(/--gp-color-ground:\s*(#[0-9a-f]{6})/i)[1];
  assert.equal(manifest.theme_color, ground);
  assert.equal(manifest.background_color, ground);
});

it('verweist nur auf vorhandene Symbole in der angegebenen Größe', () => {
  for (const icon of manifest.icons) {
    assert.equal(pngSize(join(root, 'public', icon.src)), icon.sizes, icon.src);
  }
});

it('nimmt Plandateien über das Teilen-Menü an (Share Target, #63)', () => {
  const target = manifest.share_target;
  assert.equal(target.action, '/share-target');
  assert.equal(target.method, 'POST');
  assert.equal(target.enctype, 'multipart/form-data');
  assert.deepEqual(target.params.files, [
    { name: 'file', accept: ['application/json', '.gymprint', '.localift', '.json'] },
  ]);
});
