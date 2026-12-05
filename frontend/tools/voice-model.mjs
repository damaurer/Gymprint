// Sprachmodell für den Betrieb (#73, ADR 0046, docs/03 B4): lädt Whisper und Silero VAD einmalig in einen Ordner,
// den Gymprint unter /voice/models/ ausliefert (gymprint.voice.model-location), und schreibt die Liste model.json
// mit Größen und Prüfsummen. Die App lädt die Dateien von dort, nie von Hugging Face.
//
//   node tools/voice-model.mjs fetch <ordner>   Dateien laden (fertige werden übersprungen), dann Liste schreiben
//   node tools/voice-model.mjs index <ordner>   nur die Liste aus vorhandenen Dateien schreiben
import { createHash } from 'node:crypto';
import { createReadStream, createWriteStream, existsSync } from 'node:fs';
import { mkdir, rename, stat, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';

const HF = 'https://huggingface.co';

/** Gewählt nach Spike #40 (ADR 0016): whisper-tiny, mehrsprachig, q8; Silero VAD v5. */
export const VOICE_MODEL = {
  whisper: 'onnx-community/whisper-tiny',
  whisperDtype: 'q8',
  vad: 'onnx-community/silero-vad',
};

/** Dateien, die transformers.js 4.3 für die Pipeline und das VAD-Modell abruft (Pfade unter dem Ordner). */
export const MODEL_FILES = [
  ...['config.json', 'generation_config.json', 'preprocessor_config.json', 'tokenizer.json', 'tokenizer_config.json'].map(
    (file) => `${VOICE_MODEL.whisper}/${file}`,
  ),
  `${VOICE_MODEL.whisper}/onnx/encoder_model_quantized.onnx`,
  `${VOICE_MODEL.whisper}/onnx/decoder_model_merged_quantized.onnx`,
  `${VOICE_MODEL.vad}/onnx/model.onnx`,
];

async function sha256(file) {
  const hash = createHash('sha256');
  await pipeline(createReadStream(file), hash);
  return hash.digest('hex');
}

/** Schreibt model.json; bricht ab, wenn eine Datei fehlt. */
export async function writeIndex(dir) {
  const files = [];
  for (const path of MODEL_FILES) {
    const file = join(dir, path);
    if (!existsSync(file)) throw new Error(`Datei fehlt: ${file}`);
    files.push({ path, size: (await stat(file)).size, sha256: await sha256(file) });
  }
  const index = {
    version: createHash('sha256').update(JSON.stringify(files)).digest('hex').slice(0, 12),
    ...VOICE_MODEL,
    files,
  };
  await writeFile(join(dir, 'model.json'), JSON.stringify(index, null, 2) + '\n');
  return index;
}

async function fetchFiles(dir) {
  for (const path of MODEL_FILES) {
    const file = join(dir, path);
    if (existsSync(file)) continue;
    const [owner, name, ...rest] = path.split('/');
    const url = `${HF}/${owner}/${name}/resolve/main/${rest.join('/')}`;
    await mkdir(dirname(file), { recursive: true });
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${response.status} für ${url}`);
    await pipeline(Readable.fromWeb(response.body), createWriteStream(`${file}.part`));
    await rename(`${file}.part`, file);
    console.log(`geladen: ${path}`);
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [command, target] = process.argv.slice(2);
  if (!['fetch', 'index'].includes(command) || !target) {
    console.error('Aufruf: node tools/voice-model.mjs fetch|index <ordner>');
    process.exit(2);
  }
  const dir = resolve(target);
  if (command === 'fetch') await fetchFiles(dir);
  const index = await writeIndex(dir);
  const bytes = index.files.reduce((sum, file) => sum + file.size, 0);
  console.log(`model.json ${index.version}: ${index.files.length} Dateien, ${(bytes / 1e6).toFixed(1)} MB`);
}
