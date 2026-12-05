// Legt neben die Übersetzungen eine mit gzip komprimierte Fassung (#126, ADR 0099). Spring liefert sie über
// `spring.web.resources.chain.compressed` aus, wenn der Browser gzip annimmt. API-Antworten bleiben unkomprimiert
// (BREACH, ADR 0014); die Übersetzungen sind statisch und ohne Geheimnisse. Die Grunddatei der Rückfallsprache liegt
// auf dem Weg zum ersten Bild (rund 74 KB, komprimiert etwa ein Viertel).
// Aufruf nach dem Build: node tools/precompress.mjs [Ausgabeordner]
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { constants, gzipSync } from 'node:zlib';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DEFAULT_OUT = resolve(root, '../target/classes/static');

/** Alle JSON-Dateien unter `i18n/`; schreibt `<datei>.gz` und liefert die Größen. */
export function precompress(outDir) {
  return listJson(join(outDir, 'i18n')).map((file) => {
    const source = readFileSync(file);
    const compressed = gzipSync(source, { level: constants.Z_BEST_COMPRESSION });
    writeFileSync(`${file}.gz`, compressed);
    return { file, size: source.length, compressed: compressed.length };
  });
}

function listJson(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? listJson(join(dir, entry.name)) : entry.name.endsWith('.json') ? [join(dir, entry.name)] : [],
  );
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const files = precompress(resolve(process.argv[2] ?? DEFAULT_OUT));
  const before = files.reduce((sum, f) => sum + f.size, 0);
  const after = files.reduce((sum, f) => sum + f.compressed, 0);
  console.log(`Übersetzungen komprimiert: ${files.length} Dateien, ${Math.round(before / 1024)} KB → ${Math.round(after / 1024)} KB`);
}
