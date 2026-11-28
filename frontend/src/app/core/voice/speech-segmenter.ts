/**
 * Schneidet aus dem Mikrofonstrom Sprechabschnitte (#73, docs/02 §4.3a Stufe 1): Die Sprachaktivitätserkennung
 * (Silero VAD) liefert je Rahmen von 32 ms eine Wahrscheinlichkeit für Sprache; nur fertige Abschnitte gehen an
 * Whisper. Reine Logik ohne Browser, damit sie im Worker und in Tests gleich läuft.
 */

export const SAMPLE_RATE = 16_000;
/** Rahmengröße von Silero VAD v5 bei 16 kHz. */
export const FRAME_SAMPLES = 512;
const FRAME_MS = (FRAME_SAMPLES / SAMPLE_RATE) * 1000;

export interface SegmenterOptions {
  /** Ab dieser Wahrscheinlichkeit gilt ein Rahmen als Sprache. */
  readonly positive: number;
  /** Darunter gilt ein Rahmen als Stille (dazwischen bleibt der Zustand). */
  readonly negative: number;
  /** So lange Stille beendet einen Abschnitt (Wartezeit nach Sprechende). */
  readonly endSilenceMs: number;
  /** So viel Ton vor dem ersten Sprachrahmen kommt mit, damit der Wortanfang nicht fehlt. */
  readonly preSpeechMs: number;
  /** Kürzere Abschnitte (Husten, Klappern) werden verworfen. */
  readonly minSpeechMs: number;
  /** Längere Abschnitte werden hier abgeschnitten; Befehle sind kurz, Gespräche nicht. */
  readonly maxSpeechMs: number;
}

/** Werte aus dem Spike #40 (Wartezeit 400 ms) und den Vorgaben von Silero. */
export const DEFAULT_SEGMENTER: SegmenterOptions = {
  positive: 0.5,
  negative: 0.35,
  endSilenceMs: 400,
  preSpeechMs: 300,
  minSpeechMs: 250,
  maxSpeechMs: 8000,
};

export class SpeechSegmenter {
  private readonly pre: Float32Array[] = [];
  private frames: Float32Array[] = [];
  private speaking = false;
  private speechFrames = 0;
  private silentFrames = 0;
  private readonly preFrames: number;
  private readonly endFrames: number;
  private readonly minFrames: number;
  private readonly maxFrames: number;

  constructor(private readonly options: SegmenterOptions = DEFAULT_SEGMENTER) {
    this.preFrames = Math.round(options.preSpeechMs / FRAME_MS);
    this.endFrames = Math.round(options.endSilenceMs / FRAME_MS);
    this.minFrames = Math.round(options.minSpeechMs / FRAME_MS);
    this.maxFrames = Math.round(options.maxSpeechMs / FRAME_MS);
  }

  /** Ob gerade ein Abschnitt läuft. */
  get active(): boolean {
    return this.speaking;
  }

  /**
   * Nimmt einen Rahmen mit seiner Sprachwahrscheinlichkeit. Liefert den fertigen Abschnitt (16 kHz mono), sobald
   * genug Stille folgt oder die Höchstlänge erreicht ist, sonst `null`.
   */
  push(frame: Float32Array, probability: number): Float32Array | null {
    if (!this.speaking) {
      if (probability >= this.options.positive) {
        this.speaking = true;
        this.frames = [...this.pre, frame];
        this.pre.length = 0;
        this.speechFrames = 1;
        this.silentFrames = 0;
      } else {
        this.pre.push(frame);
        if (this.pre.length > this.preFrames) this.pre.shift();
      }
      return null;
    }
    this.frames.push(frame);
    if (probability >= this.options.positive) {
      this.speechFrames++;
      this.silentFrames = 0;
    } else if (probability < this.options.negative) {
      this.silentFrames++;
    }
    if (this.silentFrames >= this.endFrames || this.frames.length >= this.maxFrames) {
      const enough = this.speechFrames >= this.minFrames;
      const segment = enough ? concat(this.frames) : null;
      this.reset();
      return segment;
    }
    return null;
  }

  /** Verwirft alles Begonnene, z. B. während eigener Töne oder beim Pausieren. */
  reset(): void {
    this.speaking = false;
    this.frames = [];
    this.pre.length = 0;
    this.speechFrames = 0;
    this.silentFrames = 0;
  }
}

function concat(frames: readonly Float32Array[]): Float32Array {
  const out = new Float32Array(frames.reduce((sum, frame) => sum + frame.length, 0));
  let offset = 0;
  for (const frame of frames) {
    out.set(frame, offset);
    offset += frame.length;
  }
  return out;
}

/**
 * Sammelt beliebig lange Stücke aus dem Mikrofon zu Rahmen fester Größe (das AudioWorklet liefert 128 Werte je
 * Aufruf, nach dem Umrechnen auf 16 kHz noch weniger).
 */
export class FrameBuffer {
  private buffer = new Float32Array(FRAME_SAMPLES);
  private filled = 0;

  push(chunk: Float32Array, onFrame: (frame: Float32Array) => void): void {
    let offset = 0;
    while (offset < chunk.length) {
      const take = Math.min(FRAME_SAMPLES - this.filled, chunk.length - offset);
      this.buffer.set(chunk.subarray(offset, offset + take), this.filled);
      this.filled += take;
      offset += take;
      if (this.filled === FRAME_SAMPLES) {
        onFrame(this.buffer);
        this.buffer = new Float32Array(FRAME_SAMPLES);
        this.filled = 0;
      }
    }
  }

  clear(): void {
    this.filled = 0;
  }
}

/**
 * Aufnahme der Sprechtaste (#73): sammelt Ton bis `take`, höchstens `maxSamples`. Kürzeres als `minSamples` ist kein
 * Befehl (versehentliches Tippen). Ein eigener Ton der App während der Aufnahme (Pausenende, Ansage) setzt nur aus
 * (`muted` in `push`), statt das bis dahin Gesagte zu verwerfen (Prüfung #74).
 */
export class RecordBuffer {
  private parts: Float32Array[] = [];
  private length = 0;

  constructor(
    private maxSamples = SAMPLE_RATE * 15,
    private readonly minSamples = SAMPLE_RATE / 4,
  ) {}

  /** Höchstdauer der nächsten Aufnahme in Sekunden (Sprechtaste 15 s, Spracheingabe 60 s, #114). */
  limit(seconds: number): void {
    this.maxSamples = Math.round(SAMPLE_RATE * seconds);
  }

  /** Ton anhängen; während `muted` wird er ausgelassen, das Gesagte davor bleibt. */
  push(samples: Float32Array, muted = false): void {
    if (muted || this.length + samples.length > this.maxSamples) return;
    this.parts.push(samples);
    this.length += samples.length;
  }

  /** Die ganze Aufnahme, danach leer; `null`, wenn sie zu kurz ist. */
  take(): Float32Array | null {
    const parts = this.parts;
    const length = this.length;
    this.clear();
    return length < this.minSamples ? null : concat(parts);
  }

  clear(): void {
    this.parts = [];
    this.length = 0;
  }
}
