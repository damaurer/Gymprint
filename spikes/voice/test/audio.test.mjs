import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { encodeWav, mixAtSnr, rms } from '../src/audio.js';

const sine = (length, amplitude) => Float32Array.from({ length }, (_, i) => amplitude * Math.sin(i / 5));

describe('mixAtSnr', () => {
  it('stellt den gewünschten Abstand ein', () => {
    const speech = sine(16_000, 0.3);
    const noise = Float32Array.from({ length: 4000 }, (_, i) => ((i * 7919) % 200) / 100 - 1);
    for (const snr of [10, 5, 0]) {
      const mixed = mixAtSnr(speech, noise, snr);
      const added = mixed.map((v, i) => v - speech[i]);
      const measured = 20 * Math.log10(rms(speech) / rms(added));
      assert.ok(Math.abs(measured - snr) < 0.2, `${snr} dB erwartet, ${measured.toFixed(2)} gemessen`);
    }
  });

  it('begrenzt auf -1 bis 1', () => {
    const mixed = mixAtSnr(sine(1000, 0.99), sine(100, 0.99), -10);
    assert.ok(mixed.every((v) => v >= -1 && v <= 1));
  });
});

describe('encodeWav', () => {
  it('schreibt einen gültigen Kopf', () => {
    const wav = encodeWav(new Float32Array([0, 0.5, -0.5]));
    const view = new DataView(wav.buffer);
    assert.equal(new TextDecoder().decode(wav.slice(0, 4)), 'RIFF');
    assert.equal(view.getUint32(24, true), 16_000);
    assert.equal(view.getUint32(40, true), 6);
    assert.equal(view.getInt16(46, true), Math.round(0.5 * 0x7fff));
  });
});
