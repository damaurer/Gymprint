// Baut die Laufzeit der Spracherkennung (#73, ADR 0046) nach dem Angular-Build: prüft die Typen von src/voice,
// bündelt Worker und AudioWorklet mit esbuild und kopiert ONNX Runtime Web (WASM) aus node_modules.
// Ergebnis unter <Ausgabe>/voice/runtime/ und die Liste voice/runtime.json. Die Dateien sind nicht im Vorab-Cache
// des Service Workers; die App lädt sie erst mit dem Sprachpaket nach Rückfrage.
// Aufruf: node tools/voice-build.mjs [Ausgabeordner]
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import ts from 'typescript';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const TSCONFIG = join(root, 'src/voice/tsconfig.json');
const DEFAULT_OUT = resolve(root, '../target/classes/static');
/** ONNX Runtime ohne WebGPU (14 MB statt 27 MB); die App nutzt nur WASM (ADR 0046). */
const ORT_FILES = ['ort-wasm-simd-threaded.mjs', 'ort-wasm-simd-threaded.wasm'];

/** Paketordner wie bei der Node-Auflösung (pnpm isoliert: von `from` aufwärts). */
export function packageDir(name, from = root) {
  for (let dir = from; dir !== dirname(dir); dir = dirname(dir)) {
    const candidate = join(dir, 'node_modules', name);
    if (existsSync(candidate)) return realpathSync(candidate);
  }
  throw new Error(`${name} nicht gefunden`);
}

/** Prüft die Typen von Worker und Worklet; bricht bei Fehlern ab. */
export function typecheck() {
  const config = ts.getParsedCommandLineOfConfigFile(TSCONFIG, {}, { ...ts.sys, onUnRecoverableConfigFileDiagnostic: fail });
  const program = ts.createProgram({ rootNames: config.fileNames, options: config.options });
  const diagnostics = ts.getPreEmitDiagnostics(program);
  if (diagnostics.length) {
    fail(ts.formatDiagnostics(diagnostics, { getCanonicalFileName: (f) => f, getCurrentDirectory: () => root, getNewLine: () => '\n' }));
  }
}

export function sha256(content) {
  return createHash('sha256').update(content).digest('hex');
}

async function bundle(entry) {
  const ort = packageDir('onnxruntime-web', packageDir('@huggingface/transformers'));
  const result = await build({
    absWorkingDir: root,
    entryPoints: [entry],
    bundle: true,
    write: false,
    format: 'esm',
    target: 'es2022',
    minify: true,
    legalComments: 'none',
    // transformers.js bringt Node-Zweige mit (fs, path, sharp); im Browser werden sie nie erreicht
    platform: 'browser',
    define: { 'process.env.NODE_ENV': '"production"' },
    logLevel: 'warning',
    // transformers.js importiert onnxruntime-common, ohne es anzugeben; mit `hoist: false` (ADR 0002) liegt es nur
    // neben onnxruntime-web, in derselben Version
    nodePaths: [dirname(ort)],
  });
  return result.outputFiles[0].contents;
}

export async function buildVoiceRuntime(outDir = DEFAULT_OUT) {
  typecheck();
  const runtimeDir = join(outDir, 'voice/runtime');
  rmSync(runtimeDir, { recursive: true, force: true });
  mkdirSync(runtimeDir, { recursive: true });
  const files = [];
  const add = (name, content) => {
    writeFileSync(join(runtimeDir, name), content);
    files.push({ url: `/voice/runtime/${name}`, size: content.length, sha256: sha256(content) });
    return `/voice/runtime/${name}`;
  };

  const worker = await bundle('src/voice/voice-worker.ts');
  const worklet = await bundle('src/voice/capture-worklet.ts');
  const workerUrl = add(`voice-worker-${sha256(worker).slice(0, 10)}.js`, worker);
  const workletUrl = add(`capture-worklet-${sha256(worklet).slice(0, 10)}.js`, worklet);

  // Dieselbe ONNX Runtime, die transformers.js mitbringt; der Ordner trägt ihre Version
  const ort = packageDir('onnxruntime-web', packageDir('@huggingface/transformers'));
  const ortVersion = JSON.parse(readFileSync(join(ort, 'package.json'), 'utf8')).version;
  const ortUrls = ORT_FILES.map((name) => {
    const content = readFileSync(join(ort, 'dist', name));
    mkdirSync(join(runtimeDir, `ort-${ortVersion}`), { recursive: true });
    return add(`ort-${ortVersion}/${name}`, content);
  });

  const manifest = {
    version: sha256(JSON.stringify(files)).slice(0, 12),
    worker: workerUrl,
    worklet: workletUrl,
    ortMjs: ortUrls[0],
    ortWasm: ortUrls[1],
    files,
  };
  writeFileSync(join(outDir, 'voice/runtime.json'), JSON.stringify(manifest, null, 2) + '\n');
  return manifest;
}

function fail(message) {
  throw new Error(typeof message === 'string' ? message : ts.flattenDiagnosticMessageText(message.messageText, '\n'));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = resolve(process.argv[2] ?? DEFAULT_OUT);
  if (!existsSync(join(out, 'index.html'))) fail(`Kein Build in ${out}`);
  const manifest = await buildVoiceRuntime(out);
  const bytes = manifest.files.reduce((sum, file) => sum + file.size, 0);
  console.log(`Sprachlaufzeit ${manifest.version}: ${manifest.files.length} Dateien, ${(bytes / 1e6).toFixed(1)} MB`);
}

