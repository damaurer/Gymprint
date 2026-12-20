// Baut den Service Worker nach dem Angular-Build (#38, ADR 0013): prüft und übersetzt
// src/sw/sw.ts mit TypeScript und setzt die Liste der vorab zu speichernden Dateien ein.
// Aufruf: node tools/sw-build.mjs [Ausgabeordner]
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SOURCE = join(root, 'src/sw/sw.ts');
const TSCONFIG = join(root, 'src/sw/tsconfig.json');
const DEFAULT_OUT = resolve(root, '../target/classes/static');

/** Dateien mit Hash im Namen (Angular `outputHashing: all`); sie ändern nie ihren Inhalt. */
const HASHED = /^(?:media\/)?[\w.-]+-[A-Za-z0-9_-]{8}\.(?:js|css|woff2?|png|svg|jpg|webp)$/;
/** Was offline gebraucht wird: Shell, Code, Stile, Schriften, Übersetzungen, Symbole, Manifest, Körperkarte (ADR 0121). */
const INCLUDE =
  /^(?:index\.html|manifest\.webmanifest|favicon\.svg|[^/]+\.(?:js|css)|media\/.+|fonts\/.+\.woff2|i18n\/.+\.json|icons\/sprite\.svg|icons\/icon-192\.png|brand\/.+\.svg|body-map\/.+\.(?:webp|png))$/;

/** Liste der vorab zu speichernden Dateien, sortiert und mit Prüfsumme bei Dateien ohne Hash. */
export function precacheEntries(outDir) {
  return listFiles(outDir)
    .map((file) => relative(outDir, file).split(sep).join('/'))
    .filter((path) => INCLUDE.test(path) && path !== 'sw.js')
    .sort()
    .map((path) => ({
      url: '/' + path,
      revision: HASHED.test(path) ? null : hash(readFileSync(join(outDir, path))),
    }));
}

/** Prüft die Typen von sw.ts und gibt JavaScript zurück; bricht bei Fehlern ab. */
export function compileServiceWorker() {
  const config = ts.getParsedCommandLineOfConfigFile(
    TSCONFIG,
    {},
    { ...ts.sys, onUnRecoverableConfigFileDiagnostic: fail },
  );
  const program = ts.createProgram({ rootNames: config.fileNames, options: config.options });
  const diagnostics = ts.getPreEmitDiagnostics(program);
  if (diagnostics.length) {
    fail(
      ts.formatDiagnostics(diagnostics, {
        getCanonicalFileName: (f) => f,
        getCurrentDirectory: () => root,
        getNewLine: () => '\n',
      }),
    );
  }
  return ts.transpileModule(readFileSync(SOURCE, 'utf8'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022, removeComments: true },
  }).outputText;
}

/** Setzt Liste und Version ein; die Version ändert sich mit jeder geänderten Datei. */
export function injectManifest(code, entries) {
  const version = hash(JSON.stringify(entries));
  const placeholders = ["'__GP_PRECACHE__'", "'__GP_VERSION__'"];
  for (const placeholder of placeholders) {
    if (code.split(placeholder).length !== 2)
      fail(`Platzhalter ${placeholder} fehlt oder ist mehrdeutig`);
  }
  return {
    version,
    code: code
      .replace(placeholders[0], JSON.stringify(entries))
      .replace(placeholders[1], `'${version}'`),
  };
}

export function buildServiceWorker(outDir = DEFAULT_OUT) {
  const entries = precacheEntries(outDir);
  if (!entries.some((entry) => entry.url === '/index.html')) fail(`Kein Build in ${outDir}`);
  const { code, version } = injectManifest(compileServiceWorker(), entries);
  writeFileSync(join(outDir, 'sw.js'), code);
  return { version, entries };
}

function listFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? listFiles(join(dir, entry.name)) : [join(dir, entry.name)],
  );
}

function hash(content) {
  return createHash('sha256').update(content).digest('hex').slice(0, 12);
}

function fail(message) {
  throw new Error(
    typeof message === 'string'
      ? message
      : ts.flattenDiagnosticMessageText(message.messageText, '\n'),
  );
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const outDir = process.argv[2] ? resolve(process.argv[2]) : DEFAULT_OUT;
  const { version, entries } = buildServiceWorker(outDir);
  const size = entries.reduce((sum, { url }) => sum + readFileSync(join(outDir, url)).length, 0);
  console.log(`sw.js ${version}: ${entries.length} Dateien vorab, ${Math.round(size / 1024)} kB`);
}
