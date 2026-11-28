/**
 * Sprach-Worker (#73, ADR 0046): Silero VAD und Whisper (transformers.js, ONNX Runtime Web als WASM in einem Thread)
 * außerhalb des Hauptthreads. Ton kommt über einen eigenen Port direkt vom AudioWorklet und wird nur im Speicher
 * gehalten; der Worker speichert und sendet nichts. Ergebnis ist nur der erkannte Text.
 *
 * Gebaut von `tools/voice-build.mjs` (nicht vom Angular-Build), damit der Code erst mit dem Sprachpaket und nach
 * Rückfrage auf das Gerät kommt. Alle Dateien lädt er vom eigenen Server; offline liefert sie der Service Worker
 * aus der Ablage des Sprachpakets.
 */
import { AutoModel, Tensor, env, pipeline } from '@huggingface/transformers';

import {
  FrameBuffer,
  RecordBuffer,
  SAMPLE_RATE,
  SpeechSegmenter,
} from '../app/core/voice/speech-segmenter';
import {
  type VoiceLanguage,
  type VoiceLoadRequest,
  type VoiceWorkerEvent,
  type VoiceWorkerRequest,
  RECORD_MAX_SECONDS,
  maxTextTokens,
  transcribeChunks,
} from '../app/core/voice/voice-protocol';

const scope = self as unknown as DedicatedWorkerGlobalScope;

const LANGUAGES: Record<VoiceLanguage, string> = { de: 'german', en: 'english' };
/** Silero erwartet zusätzlich die letzten 64 Werte des vorigen Rahmens. */
const VAD_CONTEXT = 64;
/** Mehr wartende Rahmen (rund 10 s) werden verworfen, statt eine wachsende Verzögerung aufzubauen. */
const MAX_BACKLOG = 300;

interface Transcriber {
  (
    audio: Float32Array,
    options: Record<string, unknown>,
  ): Promise<{ text: string } | { text: string }[]>;
  readonly tokenizer: {
    convert_tokens_to_ids(token: string): number;
    encode(text: string, options: { add_special_tokens: boolean }): number[];
  };
  readonly model: {
    readonly generation_config: Record<string, unknown>;
    _retrieve_init_tokens(config: Record<string, unknown>): number[];
  };
}

type VadModel = (inputs: Record<string, Tensor>) => Promise<Record<string, Tensor>>;

let asr: Transcriber | null = null;
let vad: VadModel | null = null;
let vadState: Tensor | null = null;
let vadContext = new Float32Array(VAD_CONTEXT);
const sampleRate = new Tensor('int64', BigInt64Array.from([BigInt(SAMPLE_RATE)]), []);

let mode: 'idle' | 'listen' | 'record' = 'idle';
let language: VoiceLanguage = 'de';
let prompt = '';
let mutedUntil = 0;
/** Aufnahme der Sprechtaste (höchstens 15 s) bzw. der Spracheingabe (höchstens 60 s, #114). */
const recording = new RecordBuffer();
const segmenter = new SpeechSegmenter();
const frames = new FrameBuffer();
let backlog = 0;
let chain: Promise<unknown> = Promise.resolve();

function post(event: VoiceWorkerEvent): void {
  scope.postMessage(event);
}

/** Läufe derselben ONNX-Sitzung dürfen sich nicht überlappen: alles nacheinander. */
function enqueue(task: () => Promise<void>): void {
  chain = chain
    .then(task)
    .catch((error: unknown) => post({ type: 'error', message: messageOf(error) }));
}

scope.onmessage = ({ data }: MessageEvent<VoiceWorkerRequest>) => {
  switch (data.type) {
    case 'load':
      enqueue(() => load(data));
      break;
    case 'port':
      data.port.onmessage = ({ data: audio }: MessageEvent<Float32Array>) => onAudio(audio);
      break;
    case 'listen':
    case 'record':
      language = data.language;
      prompt = data.prompt;
      resetAudio();
      recording.limit(
        data.type === 'record' ? (data.maxSeconds ?? RECORD_MAX_SECONDS) : RECORD_MAX_SECONDS,
      );
      mode = data.type;
      break;
    case 'stop':
      if (mode === 'record') finishRecording();
      mode = 'idle';
      resetAudio();
      break;
    case 'mute':
      // 0: eigener Ton vorzeitig beendet (Vorlesen gestoppt, #114)
      mutedUntil = data.ms <= 0 ? 0 : Math.max(mutedUntil, performance.now() + data.ms);
      // Die Sprechtaste behält, was schon gesagt ist; Zuhören beginnt nach dem eigenen Ton neu
      if (mode === 'record') resetVad();
      else resetAudio();
      break;
    case 'transcribe':
      enqueue(async () => {
        const start = performance.now();
        const text = await transcribe(data.samples, data.language, data.prompt);
        post({ type: 'text', id: data.id, text, ms: performance.now() - start });
      });
      break;
  }
};

async function load(request: VoiceLoadRequest): Promise<void> {
  const start = performance.now();
  const onnx = env.backends.onnx as {
    wasm: { wasmPaths: unknown; numThreads: number; proxy: boolean };
  };
  // Eigener Server statt CDN; ein Thread, weil die App kein COOP/COEP setzt (ADR 0016)
  onnx.wasm.wasmPaths = { mjs: request.ortMjs, wasm: request.ortWasm };
  onnx.wasm.numThreads = 1;
  // Kein eigener Cache von transformers.js (sonst eine zweite Kopie im Gerät), kein Blob-Import (CSP)
  env.useBrowserCache = false;
  env.useWasmCache = false;
  env.allowRemoteModels = false;
  env.allowLocalModels = true;
  // Pfad statt URL: transformers.js prüft lokale Modelle nur über Pfade (Spike #40)
  env.localModelPath = request.modelPath;

  asr = (await pipeline('automatic-speech-recognition', request.whisper, {
    device: 'wasm',
    dtype: request.whisperDtype as 'q8',
  })) as unknown as Transcriber;
  vad = (await AutoModel.from_pretrained(request.vad, {
    config: { model_type: 'custom' } as never,
    device: 'wasm',
    dtype: 'fp32',
  })) as unknown as VadModel;
  resetVad();
  const loadMs = performance.now() - start;

  // Erster Lauf initialisiert WASM; danach 2 s Ton als Maß für die Geschwindigkeit des Geräts
  await transcribe(new Float32Array(SAMPLE_RATE / 2), 'de', '');
  const benchmark = performance.now();
  await transcribe(noise(SAMPLE_RATE * 2), 'de', '');
  post({ type: 'ready', loadMs, benchmarkMs: performance.now() - benchmark });
}

function onAudio(samples: Float32Array): void {
  if (mode === 'idle' || !asr) return;
  const muted = performance.now() < mutedUntil;
  if (mode === 'record') {
    recording.push(samples, muted);
    return;
  }
  if (muted) {
    resetAudio();
    return;
  }
  frames.push(samples, (frame) => {
    if (backlog >= MAX_BACKLOG) return;
    backlog++;
    enqueue(async () => {
      backlog--;
      await processFrame(frame);
    });
  });
}

async function processFrame(frame: Float32Array): Promise<void> {
  if (mode !== 'listen' || performance.now() < mutedUntil) return;
  const probability = await speechProbability(frame);
  const wasActive = segmenter.active;
  const segment = segmenter.push(frame, probability);
  if (segmenter.active !== wasActive) post({ type: 'speech', active: segmenter.active });
  if (!segment) return;
  const start = performance.now();
  const text = await transcribe(segment, language, prompt);
  // Während der Erkennung pausiert oder eigener Ton: Ergebnis verwerfen
  if (mode !== 'listen' || performance.now() < mutedUntil) return;
  if (text) post({ type: 'text', text, ms: performance.now() - start });
}

function finishRecording(): void {
  const samples = recording.take();
  // Zu kurz: leerer Text, damit die Spracheingabe (#114) nicht auf ein Ergebnis wartet
  if (!samples) {
    post({ type: 'text', text: '', ms: 0, record: true });
    return;
  }
  const lang = language;
  const context = prompt;
  enqueue(async () => {
    const start = performance.now();
    // Whisper sieht höchstens 30 s: lange Spracheingaben (#114) in Stücken, der Kontext gilt für jedes
    const parts: string[] = [];
    for (const chunk of transcribeChunks(samples)) {
      const part = await transcribe(chunk, lang, context);
      if (part) parts.push(part);
    }
    post({ type: 'text', text: parts.join(' '), ms: performance.now() - start, record: true });
  });
}

async function speechProbability(frame: Float32Array): Promise<number> {
  if (!vad || !vadState) return 0;
  const input = new Float32Array(VAD_CONTEXT + frame.length);
  input.set(vadContext, 0);
  input.set(frame, VAD_CONTEXT);
  vadContext = frame.slice(-VAD_CONTEXT);
  const output = await vad({
    input: new Tensor('float32', input, [1, input.length]),
    sr: sampleRate,
    state: vadState,
  });
  vadState = output['stateN'];
  return Number((output['output'].data as Float32Array)[0]);
}

async function transcribe(
  samples: Float32Array,
  lang: VoiceLanguage,
  context: string,
): Promise<string> {
  if (!asr) throw new Error('voice model not loaded');
  const options: Record<string, unknown> = {
    language: LANGUAGES[lang],
    task: 'transcribe',
    max_new_tokens: maxTextTokens(samples.length),
  };
  const trimmed = context.trim();
  if (trimmed) options['decoder_input_ids'] = contextTokens(asr, trimmed, lang);
  const output = await asr(samples, options);
  let text = (
    Array.isArray(output) ? output.map((part) => part.text).join(' ') : output.text
  ).trim();
  // Mit Anfangskontext gibt die Pipeline den Kontext vor dem erkannten Text mit aus
  if (trimmed && text.startsWith(trimmed)) text = text.slice(trimmed.length).trim();
  return cleanText(text);
}

/**
 * Anfangskontext (Spike #40): transformers.js 4.3 reicht `prompt_ids` nicht an Whisper weiter, nimmt aber
 * `decoder_input_ids`: <|startofprev|> Kontext <|startoftranscript|><|de|><|transcribe|><|notimestamps|>.
 */
function contextTokens(transcriber: Transcriber, context: string, lang: VoiceLanguage): number[] {
  const tokenizer = transcriber.tokenizer;
  const startOfPrev = tokenizer.convert_tokens_to_ids('<|startofprev|>');
  const tokens = tokenizer.encode(` ${context}`, { add_special_tokens: false });
  const init = transcriber.model._retrieve_init_tokens({
    ...transcriber.model.generation_config,
    language: LANGUAGES[lang],
    task: 'transcribe',
    return_timestamps: false,
  });
  return [startOfPrev, ...tokens, ...init];
}

/** Whisper schreibt bei Geräuschen Klammertexte wie „[Musik]“ oder „(Applaus)“; die sind kein Befehl. */
export function cleanText(text: string): string {
  return text
    .replace(/\[[^\]]*\]|\([^)]*\)|\*[^*]*\*/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function resetAudio(): void {
  segmenter.reset();
  frames.clear();
  recording.clear();
  resetVad();
}

function resetVad(): void {
  vadState = new Tensor('float32', new Float32Array(2 * 128), [2, 1, 128]);
  vadContext = new Float32Array(VAD_CONTEXT);
}

/** Leises Rauschen: Stille verkürzt die Erkennung und taugt nicht als Maß. */
function noise(length: number): Float32Array {
  const out = new Float32Array(length);
  let seed = 1;
  for (let i = 0; i < length; i++) {
    seed = (seed * 16807) % 2147483647;
    out[i] = ((seed / 2147483647) * 2 - 1) * 0.01;
  }
  return out;
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
