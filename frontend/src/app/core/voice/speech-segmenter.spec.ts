import { FRAME_SAMPLES, FrameBuffer, RecordBuffer, SpeechSegmenter } from './speech-segmenter';

const frame = (value = 0) => new Float32Array(FRAME_SAMPLES).fill(value);

/** Spielt Wahrscheinlichkeiten ab und sammelt die fertigen Abschnitte. */
function run(segmenter: SpeechSegmenter, probabilities: number[]): Float32Array[] {
  const segments: Float32Array[] = [];
  probabilities.forEach((p, i) => {
    const segment = segmenter.push(frame(i), p);
    if (segment) segments.push(segment);
  });
  return segments;
}

describe('SpeechSegmenter', () => {
  it('cuts a segment after 400 ms of silence and keeps 300 ms before the speech', () => {
    const segmenter = new SpeechSegmenter();
    // 20 Rahmen Stille, 20 Rahmen Sprache (640 ms), 13 Rahmen Stille (416 ms)
    const segments = run(segmenter, [
      ...Array(20).fill(0),
      ...Array(20).fill(0.9),
      ...Array(13).fill(0.1),
    ]);
    expect(segments).toHaveLength(1);
    // 9 Rahmen vorab (300 ms), 20 Sprache, 13 Stille
    expect(segments[0].length).toBe((9 + 20 + 13) * FRAME_SAMPLES);
    // Der Abschnitt beginnt mit dem Ton vor der Sprache (Rahmen 11 trägt den Wert 11)
    expect(segments[0][0]).toBe(11);
    expect(segmenter.active).toBe(false);
  });

  it('drops short noises like a cough', () => {
    const segmenter = new SpeechSegmenter();
    expect(run(segmenter, [0.9, 0.9, 0.9, ...Array(13).fill(0)])).toEqual([]);
  });

  it('keeps the segment open between the thresholds and cuts very long speech', () => {
    const segmenter = new SpeechSegmenter();
    expect(run(segmenter, [0.9, ...Array(30).fill(0.4)])).toEqual([]);
    expect(segmenter.active).toBe(true);
    const long = run(new SpeechSegmenter(), Array(300).fill(0.9));
    expect(long).toHaveLength(1);
    expect(long[0].length).toBe(250 * FRAME_SAMPLES);
  });

  it('forgets everything on reset (own sounds, pause)', () => {
    const segmenter = new SpeechSegmenter();
    run(segmenter, Array(20).fill(0.9));
    segmenter.reset();
    expect(run(segmenter, Array(13).fill(0))).toEqual([]);
  });
});

describe('FrameBuffer', () => {
  it('collects chunks of any size into frames of 512 values', () => {
    const buffer = new FrameBuffer();
    const frames: Float32Array[] = [];
    for (let i = 0; i < 10; i++)
      buffer.push(new Float32Array(128).fill(i), (f) => frames.push(f.slice()));
    expect(frames).toHaveLength(2);
    expect(frames[0][0]).toBe(0);
    expect(frames[1][0]).toBe(4);
    buffer.clear();
    buffer.push(new Float32Array(511), (f) => frames.push(f));
    expect(frames).toHaveLength(2);
  });
});

describe('RecordBuffer (Prüfung #74)', () => {
  it('behält das Gesagte, wenn ein eigener Ton der App dazwischenkommt', () => {
    const buffer = new RecordBuffer(16_000, 1_000);
    buffer.push(new Float32Array(800).fill(0.1));
    buffer.push(new Float32Array(400).fill(0.9), true);
    buffer.push(new Float32Array(400).fill(0.2));
    const samples = buffer.take()!;
    expect(samples.length).toBe(1200);
    expect(samples[0]).toBeCloseTo(0.1);
    expect(samples[1199]).toBeCloseTo(0.2);
    expect(buffer.take()).toBeNull();
  });

  it('verwirft zu kurze Aufnahmen und hört an der Höchstlänge auf', () => {
    const buffer = new RecordBuffer(2_000, 1_000);
    buffer.push(new Float32Array(500));
    expect(buffer.take()).toBeNull();
    buffer.push(new Float32Array(1_500));
    buffer.push(new Float32Array(1_000));
    expect(buffer.take()!.length).toBe(1_500);
  });
});

describe('RecordBuffer – Spracheingabe (#114)', () => {
  it('nimmt bis zur gesetzten Höchstdauer auf und ist nach der Übergabe leer', () => {
    const buffer = new RecordBuffer();
    buffer.limit(60);
    for (let second = 0; second < 61; second++) buffer.push(new Float32Array(16_000).fill(0.1));
    const samples = buffer.take();
    // Die 61. Sekunde passt nicht mehr hinein
    expect(samples?.length).toBe(60 * 16_000);
    // Kein Ton bleibt im Speicher zurück
    expect(buffer.take()).toBeNull();

    buffer.limit(15);
    for (let second = 0; second < 20; second++) buffer.push(new Float32Array(16_000));
    expect(buffer.take()?.length).toBe(15 * 16_000);
  });
});
