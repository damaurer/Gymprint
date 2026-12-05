// Legt neben die statischen Textdateien eine mit Brotli und eine mit gzip komprimierte Fassung (#126, #278, ADR 0099,
// ADR 0114). Spring liefert sie über `spring.web.resources.chain.compressed` aus, je nachdem, was der Browser annimmt
// (Brotli zuerst). Brotli auf höchster Stufe spart gegenüber der gzip-Kompression des Servers rund 14 % beim
// JavaScript, beim ersten Besuch über ein langsames Netz der größte Posten (`main.js` rund 30 KB weniger). Komprimiert
// werden Code, Stile, Übersetzungen, Symbole und Manifest; API-Antworten bleiben unkomprimiert (BREACH, ADR 0014),
// die Dateien hier sind statisch und ohne Geheimnisse. `index.html` trägt eine Nonce je Anfrage und bleibt beim
// Server, Schriften und das Sprachpaket sind schon komprimiert.
// Aufruf nach dem Build: node tools/precompress.mjs [Ausgabeordner]
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliCompressSync, constants, gzipSync } from 'node:zlib';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DEFAULT_OUT = resolve(root, '../target/classes/static');
/** Pfade relativ zum Ausgabeordner, die eine komprimierte Fassung bekommen. */
export const COMPRESSIBLE = /^(?:[^/]+\.(?:js|css|svg|webmanifest)|i18n\/.+\.json|icons\/.+\.svg|brand\/.+\.svg)$/;

/** Schreibt `<datei>.br` und `<datei>.gz` und liefert die Größen (`compressed` = Brotli). */
export function precompress(outDir) {
  return listFiles(outDir)
    .filter((file) => COMPRESSIBLE.test(relative(outDir, file).split(sep).join('/')))
    .map((file) => {
      const source = readFileSync(file);
      const brotli = brotliCompressSync(source, {
        params: {
          [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
          [constants.BROTLI_PARAM_SIZE_HINT]: source.length,
        },
      });
      const gzip = gzipSync(source, { level: constants.Z_BEST_COMPRESSION });
      writeFileSync(`${file}.br`, brotli);
      writeFileSync(`${file}.gz`, gzip);
      return { file, size: source.length, compressed: brotli.length, gzip: gzip.length };
    });
}

function listFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? listFiles(join(dir, entry.name)) : [join(dir, entry.name)],
  );
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const files = precompress(resolve(process.argv[2] ?? DEFAULT_OUT));
  const kb = (key) => Math.round(files.reduce((sum, f) => sum + f[key], 0) / 1024);
  console.log(`Vorab komprimiert: ${files.length} Dateien, ${kb('size')} KB → Brotli ${kb('compressed')} KB, gzip ${kb('gzip')} KB`);
}
