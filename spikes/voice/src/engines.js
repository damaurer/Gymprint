// Gemeinsame Schnittstelle der Kandidaten (#40): load() und transcribe(Float32Array 16 kHz, Sprache).
import { downloadModel } from './storage.js';

const GGML_REMOTE = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/';

export const DTYPES = {
  // q4f16 fehlt in onnx-community/whisper-tiny und -base (Stand 26.11.2026), daher nicht angeboten
  'tjs-webgpu': ['fp16', 'q4', 'fp32'],
  'tjs-wasm': ['q8', 'q4', 'fp32'],
  whispercpp: ['q5_1', 'q8_0'],
};

/** transformers.js im Web Worker. */
export class TransformersEngine {
  constructor({ model, device, dtype, local }) {
    this.options = { model, device, dtype, local };
    this.worker = new Worker(new URL('./asr-worker.js', import.meta.url), { type: 'module' });
    this.pending = new Map();
    this.nextId = 1;
  }

  load(onProgress) {
    return new Promise((resolve, reject) => {
      this.worker.onmessage = ({ data }) => {
        if (data.type === 'progress') onProgress?.(data);
        else if (data.type === 'ready') resolve({ ms: data.ms, bytes: data.bytes });
        else if (data.type === 'error' && data.id === undefined) reject(new Error(data.message));
        else this.settle(data);
      };
      this.worker.postMessage({ type: 'load', ...this.options });
    });
  }

  settle(data) {
    const pending = this.pending.get(data.id);
    if (!pending) return;
    this.pending.delete(data.id);
    if (data.type === 'error') pending.reject(new Error(data.message));
    else pending.resolve({ text: data.text, ms: data.ms });
  }

  transcribe(audio, lang, context = null) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      const copy = audio.slice();
      this.worker.postMessage({ type: 'transcribe', id, audio: copy, lang, context }, [copy.buffer]);
    });
  }

  dispose() {
    this.worker.terminate();
  }
}

/**
 * whisper.cpp als WASM (@transcribe/shout). Rechnet in eigenen pthread-Workern und braucht dafür
 * SharedArrayBuffer, also COOP/COEP (crossOriginIsolated).
 */
export class WhisperCppEngine {
  constructor({ model, dtype, local }) {
    this.file = `ggml-${model}-${dtype}.bin`;
    this.url = local ? `/models/whispercpp/${this.file}` : GGML_REMOTE + this.file;
  }

  async load(onProgress) {
    if (!globalThis.crossOriginIsolated) throw new Error('whisper.cpp braucht crossOriginIsolated (COOP/COEP)');
    const start = performance.now();
    const simd = WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11]));
    // Nicht gebündelt: Emscripten startet seine Worker aus derselben Datei (import.meta.url)
    const moduleUrl = simd ? '/shout/shout.wasm.js' : '/shout/shout.wasm_no-simd.js';
    const [{ default: createModule }, { FileTranscriber }] = await Promise.all([import(moduleUrl), import('@transcribe/transcriber')]);
    const { file, bytes, resumed } = await downloadModel(this.url, this.file, onProgress);
    this.transcriber = new FileTranscriber({ createModule, model: file, print: () => {}, printErr: () => {} });
    // transcribe.js dekodiert jede Datei über einen neuen AudioContext und schließt ihn nie. Safari erlaubt nur
    // wenige gleichzeitig, und das Dekodieren fiele in die gemessene Zeit. Die Seite liefert schon 16 kHz mono.
    this.transcriber._loadAudio = async (pcm) => pcm;
    await this.transcriber.init();
    await this.transcribe(new Float32Array(16_000), 'de');
    return { ms: performance.now() - start, bytes, resumed, simd };
  }

  // Anfangskontext: transcribe.js 3.0 reicht initial_prompt von whisper.cpp nicht durch, daher ohne Wirkung
  // transcribe.js kennt nur eine laufende Erkennung (ein Resolver); überlappende Aufrufe aus dem Zuhören nacheinander
  transcribe(audio, lang, context = null) {
    const run = (this.queue ?? Promise.resolve()).then(() => this.transcribeNow(audio, lang, context));
    this.queue = run.catch(() => {});
    return run;
  }

  async transcribeNow(audio, lang, _context) {
    const start = performance.now();
    const raw = await this.transcriber.transcribe(audio, { lang, suppress_non_speech: true, token_timestamps: false });
    const result = typeof raw === 'string' ? JSON.parse(raw) : raw;
    const text = (result.transcription ?? []).map((segment) => segment.text).join(' ').trim();
    return { text, ms: performance.now() - start };
  }

  dispose() {
    this.transcriber?.destroy();
  }
}

export function createEngine({ runtime, model, dtype, local }) {
  if (runtime === 'whispercpp') return new WhisperCppEngine({ model, dtype, local });
  return new TransformersEngine({ model, dtype, local, device: runtime === 'tjs-webgpu' ? 'webgpu' : 'wasm' });
}
