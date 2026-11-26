// Lädt die Kandidatenmodelle nach models/ (#40), damit die Seite sie vom eigenen Server lädt (Quelle „Eigener Server“)
// und die CSP ohne fremde Hosts auskommt. Aufruf: pnpm fetch-models [tiny|base ...]
import { createWriteStream, existsSync } from 'node:fs';
import { mkdir, rename } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const sizes = process.argv.slice(2).length ? process.argv.slice(2) : ['tiny', 'base'];
const HF = 'https://huggingface.co';

// Dateiendungen von transformers.js je Quantisierung
// q4f16 gibt es für whisper-tiny und -base nicht
const SUFFIX = { fp32: '', fp16: '_fp16', q8: '_quantized', q4: '_q4' };
const CONFIG = ['config.json', 'generation_config.json', 'preprocessor_config.json', 'tokenizer.json', 'tokenizer_config.json'];

const jobs = [];
for (const size of sizes) {
  const repo = `onnx-community/whisper-${size}`;
  for (const file of CONFIG) jobs.push([`${HF}/${repo}/resolve/main/${file}`, `models/transformers/${repo}/${file}`]);
  for (const suffix of Object.values(SUFFIX)) {
    for (const part of ['encoder_model', 'decoder_model_merged']) {
      jobs.push([`${HF}/${repo}/resolve/main/onnx/${part}${suffix}.onnx`, `models/transformers/${repo}/onnx/${part}${suffix}.onnx`]);
    }
  }
  for (const quant of ['q5_1', 'q8_0']) {
    jobs.push([`${HF}/ggerganov/whisper.cpp/resolve/main/ggml-${size}-${quant}.bin`, `models/whispercpp/ggml-${size}-${quant}.bin`]);
  }
}

for (const [url, target] of jobs) {
  const file = join(root, target);
  if (existsSync(file)) continue;
  await mkdir(dirname(file), { recursive: true });
  const response = await fetch(url);
  if (!response.ok) {
    console.warn(`übersprungen (${response.status}): ${url}`);
    continue;
  }
  await pipeline(Readable.fromWeb(response.body), createWriteStream(`${file}.part`));
  await rename(`${file}.part`, file);
  console.log(`geladen: ${target}`);
}
