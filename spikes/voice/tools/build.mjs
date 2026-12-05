// Baut die Spike-Seite nach dist/ (#40). Laufzeitdateien (WASM, Worklet, VAD-Modelle) kommen aus node_modules,
// damit die Seite ohne CDN läuft; nur die Whisper-Modelle kommen von Hugging Face oder aus models/.
import { build } from 'esbuild';
import { cp, mkdir, readdir, rm } from 'node:fs/promises';
import { existsSync, realpathSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist');

/** Paketordner wie bei der Node-Auflösung: von `from` aufwärts in node_modules suchen (pnpm isoliert). */
function packageDir(name, from = root) {
  for (let dir = from; dir !== dirname(dir); dir = dirname(dir)) {
    const candidate = join(dir, 'node_modules', name);
    if (existsSync(candidate)) return realpathSync(candidate);
  }
  throw new Error(`${name} nicht gefunden`);
}

await rm(dist, { recursive: true, force: true });
await mkdir(dist, { recursive: true });

await build({
  absWorkingDir: root,
  entryPoints: ['src/main.js', 'src/asr-worker.js'],
  outdir: dist,
  bundle: true,
  splitting: true,
  format: 'esm',
  target: 'es2022',
  minify: true,
  sourcemap: true,
  external: ['/shout/*'],
  logLevel: 'warning',
  // transformers.js bringt Node-Zweige mit (fs, path, sharp); im Browser werden sie nie erreicht
  platform: 'browser',
  define: { 'process.env.NODE_ENV': '"production"' },
});

const copy = async (from, to, filter = () => true) => {
  await mkdir(to, { recursive: true });
  for (const name of await readdir(from)) if (filter(name)) await cp(join(from, name), join(to, name));
};

await cp(join(root, 'src/index.html'), join(dist, 'index.html'));
await cp(join(root, 'src/style.css'), join(dist, 'style.css'));
await copy(join(root, 'catalog'), join(dist, 'catalog'));
await copy(join(packageDir('@transcribe/shout'), 'src/shout'), join(dist, 'shout'));

// ONNX Runtime in der Version, die transformers.js mitbringt
const transformers = packageDir('@huggingface/transformers');
await copy(join(packageDir('onnxruntime-web', transformers), 'dist'), join(dist, 'ort'), (n) => /^ort-wasm-simd-threaded(\.jsep|\.asyncify)?\.(mjs|wasm)$/.test(n));

// Silero VAD: Worklet, Modelle und die ONNX Runtime von vad-web
const vad = packageDir('@ricky0123/vad-web');
await copy(join(vad, 'dist'), join(dist, 'vad'), (n) => n === 'vad.worklet.bundle.min.js' || n.endsWith('.onnx'));
await copy(join(packageDir('onnxruntime-web', vad), 'dist'), join(dist, 'vad-ort'), (n) => /^ort-wasm-simd-threaded(\.jsep)?\.(mjs|wasm)$/.test(n));

console.log('dist/ gebaut');
