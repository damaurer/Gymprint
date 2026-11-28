import { encode } from 'uqr';

import { decodeImage, loadJsQr, qrPath } from './qr';
import { pairingLink } from './rival-pairing';

const LINK = pairingLink('https://gymprint.example', 'q7Vf3kL0xYw2bN8sRt5uZA');

/** Ein statisches Bild des Codes, wie es die Kamera sähe: je Modul `scale` Pixel, wahlweise hell auf dunkel. */
function image(text: string, scale: number, options: { invert?: boolean; margin?: number } = {}) {
  const qr = encode(text, { ecc: 'M', border: 0 });
  const margin = options.margin ?? 4 * scale;
  const width = qr.size * scale + 2 * margin;
  const data = new Uint8ClampedArray(width * width * 4);
  for (let y = 0; y < width; y++) {
    for (let x = 0; x < width; x++) {
      const mx = Math.floor((x - margin) / scale);
      const my = Math.floor((y - margin) / scale);
      const dark = mx >= 0 && my >= 0 && mx < qr.size && my < qr.size && qr.data[my][mx];
      const value = dark !== Boolean(options.invert) ? 20 : 240;
      data.set([value, value, value, 255], (y * width + x) * 4);
    }
  }
  return { data, width, height: width, colorSpace: 'srgb' } as ImageData;
}

describe('QR code', () => {
  it('draws the link as one path inside a quiet zone', async () => {
    const qr = await qrPath(LINK);
    const plain = encode(LINK, { ecc: 'M', border: 0 });
    expect(qr.size).toBe(plain.size + 4);
    const modules = plain.data.flat().filter(Boolean).length;
    expect(qr.path.match(/M/g)?.length).toBe(modules);
  });

  it('reads static images of the code back, also light on dark', async () => {
    const jsQR = await loadJsQr();
    expect(decodeImage(jsQR, image(LINK, 4))).toBe(LINK);
    expect(decodeImage(jsQR, image(LINK, 3, { invert: true }))).toBe(LINK);
  });

  it('finds nothing in an image without a code', async () => {
    const jsQR = await loadJsQr();
    const blank = new Uint8ClampedArray(120 * 120 * 4).fill(240);
    expect(
      decodeImage(jsQR, { data: blank, width: 120, height: 120, colorSpace: 'srgb' } as ImageData),
    ).toBeNull();
  });
});
