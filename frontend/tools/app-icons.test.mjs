// App-Icons (#33): Größen, maskierbare Variante mit Schutzzone, einfarbiges Badge, Favicon.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';
import { inflateSync } from 'node:zlib';

const PUBLIC = new URL('../public/', import.meta.url);

/** Minimaler PNG-Leser für 8 Bit RGB/RGBA ohne Zeilensprung (so erzeugt Chromium die Icons). */
function readPng(file) {
  const data = readFileSync(new URL(file, PUBLIC));
  let offset = 8;
  let width = 0;
  let height = 0;
  let channels = 0;
  const idat = [];
  while (offset < data.length) {
    const length = data.readUInt32BE(offset);
    const type = data.toString('ascii', offset + 4, offset + 8);
    const chunk = data.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = chunk.readUInt32BE(0);
      height = chunk.readUInt32BE(4);
      assert.equal(chunk[8], 8, `${file}: nur 8 Bit je Kanal`);
      channels = { 2: 3, 6: 4 }[chunk[9]];
      assert.ok(channels, `${file}: nur RGB oder RGBA`);
      assert.equal(chunk[12], 0, `${file}: ohne Zeilensprung`);
    }
    if (type === 'IDAT') idat.push(chunk);
    offset += 12 + length;
  }
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * channels;
  const pixels = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    for (let x = 0; x < stride; x++) {
      const value = raw[y * (stride + 1) + 1 + x];
      const left = x >= channels ? pixels[y * stride + x - channels] : 0;
      const up = y > 0 ? pixels[(y - 1) * stride + x] : 0;
      const upLeft = y > 0 && x >= channels ? pixels[(y - 1) * stride + x - channels] : 0;
      const paeth = () => {
        const p = left + up - upLeft;
        const [a, b, c] = [Math.abs(p - left), Math.abs(p - up), Math.abs(p - upLeft)];
        return a <= b && a <= c ? left : b <= c ? up : upLeft;
      };
      const predictor = [0, left, up, (left + up) >> 1, paeth()][filter];
      pixels[y * stride + x] = (value + predictor) & 255;
    }
  }
  const pixel = (x, y) => {
    const i = y * stride + x * channels;
    return { r: pixels[i], g: pixels[i + 1], b: pixels[i + 2], a: channels === 4 ? pixels[i + 3] : 255 };
  };
  return { width, height, pixel };
}

const isMark = ({ r, g, b, a }) => a > 128 && g > 150 && b > 150 && r < 120;

describe('App-Icons', () => {
  for (const [file, size] of [
    ['icons/icon-192.png', 192],
    ['icons/icon-512.png', 512],
    ['icons/icon-maskable-192.png', 192],
    ['icons/icon-maskable-512.png', 512],
    ['icons/apple-touch-icon.png', 180],
    ['icons/badge-72.png', 72],
  ]) {
    it(`${file} ist ${size} × ${size} px`, () => {
      const { width, height } = readPng(file);
      assert.deepEqual([width, height], [size, size]);
    });
  }

  for (const file of ['icons/icon-maskable-192.png', 'icons/icon-maskable-512.png']) {
    it(`${file} hält die Marke in der sicheren Zone und ist randlos deckend`, () => {
      const { width, pixel } = readPng(file);
      const center = width / 2;
      const safeRadius = 0.4 * width; // Kreis mit 80 % Durchmesser (W3C Manifest, maskable)
      let markPixels = 0;
      for (let y = 0; y < width; y++) {
        for (let x = 0; x < width; x++) {
          const color = pixel(x, y);
          assert.equal(color.a, 255, `Pixel ${x},${y} ist nicht deckend`);
          if (isMark(color)) {
            markPixels++;
            const distance = Math.hypot(x + 0.5 - center, y + 0.5 - center);
            assert.ok(distance <= safeRadius, `Marke bei ${x},${y} liegt außerhalb der sicheren Zone`);
          }
        }
      }
      assert.ok(markPixels > width, 'Marke nicht gefunden');
    });
  }

  it('Badge ist einfarbig weiß auf transparent', () => {
    const { width, pixel } = readPng('icons/badge-72.png');
    let opaque = 0;
    for (let y = 0; y < width; y++) {
      for (let x = 0; x < width; x++) {
        const { r, g, b, a } = pixel(x, y);
        if (a > 0) {
          opaque++;
          assert.ok(r > 240 && g > 240 && b > 240, `Pixel ${x},${y} ist nicht weiß`);
        }
      }
    }
    assert.ok(opaque > 0);
  });

  it('favicon.ico enthält 16, 32 und 48 px', () => {
    const ico = readFileSync(new URL('favicon.ico', PUBLIC));
    const count = ico.readUInt16LE(4);
    const sizes = Array.from({ length: count }, (_, i) => ico[6 + 16 * i]);
    assert.deepEqual(sizes, [16, 32, 48]);
  });

  it('Icon der iOS-App ist 1024 px, deckend und ohne Alphakanal (App Store)', () => {
    const file = '../../mobile/ios/Gymprint/Assets.xcassets/AppIcon.appiconset/AppIcon.png';
    const data = readFileSync(new URL(file, PUBLIC));
    assert.equal(data[25], 2, 'Farbtyp RGB ohne Alpha');
    const { width, height, pixel } = readPng(file);
    assert.deepEqual([width, height], [1024, 1024]);
    assert.ok(isMark(pixel(512, 420)) || isMark(pixel(512, 600)) || isMark(pixel(512, 700)), 'Marke nicht gefunden');
  });

  it('Android-Vektoren zeichnen dieselbe Marke wie die Web-Icons', () => {
    for (const file of ['ic_launcher_foreground.xml', 'ic_notification.xml', 'splash.xml']) {
      const xml = readFileSync(
        new URL(`../../mobile/android/app/src/main/res/drawable/${file}`, PUBLIC),
        'utf8',
      );
      assert.equal((xml.match(/<path /g) ?? []).length, 4, file);
      assert.match(xml, /android:pathData="M3,12a12,12,0,0,1,22,0"/, file);
    }
  });
});
