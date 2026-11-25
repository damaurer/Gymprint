// Web Worker für transformers.js (ONNX Runtime Web, WebGPU oder WASM), #40.
import { env, pipeline } from '@huggingface/transformers';

const LANGUAGES = { de: 'german', en: 'english' };
let transcriber = null;

// ONNX-Laufzeit vom eigenen Server statt vom CDN (CSP, offline)
env.backends.onnx.wasm.wasmPaths = new URL('/ort/', self.location.href).href;

self.onmessage = async ({ data }) => {
  try {
    if (data.type === 'load') {
      await load(data);
    } else if (data.type === 'transcribe') {
      const start = performance.now();
      const options = { language: LANGUAGES[data.lang], task: 'transcribe', chunk_length_s: 30 };
      if (data.context) options.decoder_input_ids = contextTokens(data.context, data.lang);
      const output = await transcriber(data.audio, options);
      let text = output.text.trim();
      // Mit Anfangskontext gibt die Pipeline den Kontext vor dem erkannten Text mit aus
      if (data.context && text.startsWith(data.context.trim())) text = text.slice(data.context.trim().length).trim();
      self.postMessage({ type: 'result', id: data.id, text, ms: performance.now() - start });
    }
  } catch (error) {
    self.postMessage({ type: 'error', id: data.id, message: String(error?.message ?? error) });
  }
};

/**
 * Anfangskontext (experimentell): transformers.js 4.3 reicht `prompt_ids` nicht an Whisper weiter, nimmt aber
 * `decoder_input_ids`. Aufbau wie bei Whisper: <|startofprev|> Kontext <|startoftranscript|><|de|><|transcribe|><|notimestamps|>.
 */
function contextTokens(context, lang) {
  const tokenizer = transcriber.tokenizer;
  const startOfPrev = tokenizer.model.tokens_to_ids.get('<|startofprev|>');
  const prompt = tokenizer.encode(` ${context.trim()}`, { add_special_tokens: false });
  const init = transcriber.model._retrieve_init_tokens({ ...transcriber.model.generation_config, language: LANGUAGES[lang], task: 'transcribe', return_timestamps: false });
  return [startOfPrev, ...prompt, ...init];
}

async function load({ model, device, dtype, local }) {
  env.allowRemoteModels = !local;
  env.allowLocalModels = local;
  env.localModelPath = new URL('/models/transformers/', self.location.href).href;
  const files = new Map();
  const start = performance.now();
  transcriber = await pipeline('automatic-speech-recognition', `onnx-community/whisper-${model}`, {
    device,
    dtype,
    progress_callback: (event) => {
      if (event.status === 'progress' && event.file) {
        files.set(event.file, event.total ?? event.loaded ?? 0);
        self.postMessage({ type: 'progress', file: event.file, loaded: event.loaded, total: event.total });
      }
    },
  });
  // Erster Lauf kompiliert die Shader bzw. initialisiert WASM; nicht in die Messung der Sätze einrechnen
  await transcriber(new Float32Array(16_000), { language: 'german', task: 'transcribe' });
  const bytes = [...files.values()].reduce((sum, size) => sum + size, 0);
  self.postMessage({ type: 'ready', ms: performance.now() - start, bytes });
}
