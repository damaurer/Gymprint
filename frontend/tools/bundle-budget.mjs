// Leistungsbudget (#39, ADR 0014): Das initiale JavaScript (alles, was index.html lädt oder
// vorab lädt) darf gzip-komprimiert höchstens 250 KB groß sein (docs/04 §9). Der Bericht listet
// zusätzlich jeden nachgeladenen Chunk; in der CI landet er in der Zusammenfassung des Laufs.
// Aufruf: node tools/bundle-budget.mjs [Ausgabeordner]
import { appendFileSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

export const INITIAL_JS_BUDGET = 250 * 1024;
const DEFAULT_OUT = resolve(dirname(fileURLToPath(import.meta.url)), '../../target/classes/static');

/** Skripte und Stile, die index.html direkt lädt oder per modulepreload vorab holt. */
export function initialFiles(indexHtml) {
  const files = new Set();
  for (const match of indexHtml.matchAll(/<(?:script|link)\b[^>]*>/g)) {
    const tag = match[0];
    const url = /\b(?:src|href)="([^"]+)"/.exec(tag)?.[1];
    if (!url || /^(?:https?:)?\/\//.test(url)) continue;
    const isScript = tag.startsWith('<script') || /rel="modulepreload"/.test(tag);
    const isStyle = /rel="stylesheet"/.test(tag);
    if (isScript || isStyle) files.add(url.replace(/^\//, ''));
  }
  return [...files];
}

export function report(outDir) {
  const gzip = (file) => gzipSync(readFileSync(join(outDir, file)), { level: 9 }).length;
  const raw = (file) => readFileSync(join(outDir, file)).length;
  const initial = initialFiles(readFileSync(join(outDir, 'index.html'), 'utf8'));
  const lazy = readdirSync(outDir).filter((file) => file.endsWith('.js') && !initial.includes(file) && file !== 'sw.js');
  const rows = (files) => files.map((file) => ({ file, raw: raw(file), gzip: gzip(file) })).sort((a, b) => b.gzip - a.gzip);
  const initialRows = rows(initial);
  const initialJs = initialRows.filter((row) => row.file.endsWith('.js')).reduce((sum, row) => sum + row.gzip, 0);
  return { initial: initialRows, lazy: rows(lazy), initialJs, ok: initialJs <= INITIAL_JS_BUDGET };
}

export function markdown({ initial, lazy, initialJs, ok }) {
  const kb = (bytes) => `${(bytes / 1024).toFixed(1)} KB`;
  const table = (rows) => ['| Datei | Größe | gzip |', '|---|---:|---:|', ...rows.map((r) => `| \`${r.file}\` | ${kb(r.raw)} | ${kb(r.gzip)} |`)];
  return [
    '## Leistungsbudget Frontend',
    '',
    `${ok ? '✅' : '❌'} Initiales JavaScript: **${kb(initialJs)}** gzip von höchstens ${kb(INITIAL_JS_BUDGET)}`,
    '',
    '### Initial geladen',
    ...table(initial),
    '',
    `### Nachgeladen (${lazy.length} Chunks)`,
    ...table(lazy),
    '',
  ].join('\n');
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const result = report(process.argv[2] ? resolve(process.argv[2]) : DEFAULT_OUT);
  const text = markdown(result);
  console.log(text);
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, text + '\n');
  if (!result.ok) {
    console.error('Initiales JavaScript über dem Budget von 250 KB (gzip), siehe docs/04 §9.');
    process.exit(1);
  }
}
