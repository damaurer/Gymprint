/**
 * AudioWorklet für das Mikrofon (#73, ADR 0046): rechnet auf 16 kHz mono um und schickt die Werte über einen
 * eigenen Port direkt an den Sprach-Worker. Nichts wird gespeichert; der Ton existiert nur im Speicher.
 * Gebaut von `tools/voice-build.mjs`.
 */

// Typen des AudioWorkletGlobalScope fehlen in den Bibliotheken von TypeScript
declare const sampleRate: number;
declare function registerProcessor(name: string, processor: unknown): void;
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}

const TARGET_RATE = 16_000;

class CaptureProcessor extends AudioWorkletProcessor {
  private target: MessagePort | null = null;
  private readonly ratio = sampleRate / TARGET_RATE;
  /** Position des nächsten Ausgabewerts im Eingang, über Aufrufe hinweg. */
  private position = 0;
  private carry = new Float32Array(0);

  constructor() {
    super();
    this.port.onmessage = ({ data }: MessageEvent<{ port?: MessagePort }>) => {
      if (data.port) this.target = data.port;
    };
  }

  process(inputs: Float32Array[][]): boolean {
    const channels = inputs[0];
    if (!this.target || !channels?.length || !channels[0]?.length) return true;
    const mono = mix(channels);
    const input = new Float32Array(this.carry.length + mono.length);
    input.set(this.carry, 0);
    input.set(mono, this.carry.length);
    const out: number[] = [];
    // Mittelwert über das Fenster eines Ausgabewerts (einfacher Tiefpass gegen Aliasing)
    while (this.position + this.ratio <= input.length) {
      const from = Math.floor(this.position);
      const to = Math.max(from + 1, Math.floor(this.position + this.ratio));
      let sum = 0;
      for (let i = from; i < to; i++) sum += input[i];
      out.push(sum / (to - from));
      this.position += this.ratio;
    }
    const consumed = Math.floor(this.position);
    this.carry = input.slice(consumed);
    this.position -= consumed;
    if (out.length) {
      const samples = Float32Array.from(out);
      this.target.postMessage(samples, [samples.buffer]);
    }
    return true;
  }
}

function mix(channels: Float32Array[]): Float32Array {
  if (channels.length === 1) return channels[0];
  const out = new Float32Array(channels[0].length);
  for (const channel of channels)
    for (let i = 0; i < out.length; i++) out[i] += channel[i] / channels.length;
  return out;
}

registerProcessor('gp-voice-capture', CaptureProcessor);
