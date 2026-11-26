// Audio-Hilfen für den Spike (#40): 16 kHz mono, Mischung mit Studiolärm bei festem Pegel, WAV.

export const SAMPLE_RATE = 16_000;

export function rms(samples) {
  let sum = 0;
  for (const s of samples) sum += s * s;
  return Math.sqrt(sum / Math.max(1, samples.length));
}

/**
 * Mischt Lärm so unter die Sprache, dass der Abstand `snrDb` beträgt (Sprache zu Lärm, RMS).
 * Der Lärm wird bei Bedarf wiederholt; `offset` verschiebt den Startpunkt, damit nicht jede Aufnahme
 * denselben Ausschnitt bekommt. Übersteuerung wird begrenzt.
 */
export function mixAtSnr(speech, noise, snrDb, offset = 0) {
  const speechLevel = rms(speech);
  const noiseLevel = rms(noise);
  if (noiseLevel === 0 || speechLevel === 0) return Float32Array.from(speech);
  const gain = speechLevel / (noiseLevel * 10 ** (snrDb / 20));
  const out = new Float32Array(speech.length);
  for (let i = 0; i < speech.length; i++) {
    const value = speech[i] + noise[(i + offset) % noise.length] * gain;
    out[i] = Math.max(-1, Math.min(1, value));
  }
  return out;
}

/** 16-Bit-PCM-WAV, mono. */
export function encodeWav(samples, sampleRate = SAMPLE_RATE) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const text = (offset, value) => [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
  text(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, 'WAVE');
  text(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => view.setInt16(44 + i * 2, Math.round(Math.max(-1, Math.min(1, s)) * 0x7fff), true));
  return new Uint8Array(buffer);
}

/** Dekodiert eine Audiodatei (WAV, WebM, M4A …) zu 16 kHz mono. Nur im Browser. */
let decoder = null;

export async function decodeTo16k(arrayBuffer) {
  // Ein gemeinsamer Kontext: Safari erlaubt nur wenige AudioContexts gleichzeitig (41 Aufnahmen je Lauf)
  decoder ??= new OfflineAudioContext(1, 1, 44_100);
  const decoded = await decoder.decodeAudioData(arrayBuffer);
  const length = Math.ceil(decoded.duration * SAMPLE_RATE);
  const offline = new OfflineAudioContext(1, length, SAMPLE_RATE);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  const rendered = await offline.startRendering();
  return rendered.getChannelData(0).slice();
}
