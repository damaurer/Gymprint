// Liste der Bausteine je Route für das Vorabladen im HTML (#278, ADR 0114). Liest die Routen aus dem Quelltext
// (`app.routes.ts` und die per `loadChildren` geladenen Routendateien), ordnet jede `loadComponent`/`loadChildren`
// über die Statistik des Builds (`ng build --stats-json`) ihrer Ausgabedatei zu und sammelt alle Chunks, die diese
// statisch nachziehen (ohne das, was index.html ohnehin lädt). Der Server setzt die Liste für angemeldete Personen als
// `<link rel="modulepreload">` in index.html (`RoutePreloads`), damit die Seite parallel zu `main.js` lädt statt danach
// in mehreren Wellen. Die Statistik wird danach gelöscht, sie gehört nicht in die Auslieferung.
// Aufruf nach `ng build --stats-json`: node tools/route-preload.mjs [Ausgabeordner]
import { existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DEFAULT_OUT = resolve(root, '../target/classes/static');
const APP_ROUTES = join(root, 'src/app/app.routes.ts');
/** Neben `static/`, damit die Datei nicht öffentlich ausgeliefert und nicht vom Service Worker gespeichert wird. */
export const MANIFEST_NAME = 'route-preload.json';

/**
 * Routen als flache Liste: voller Pfad, Quelldateien der Ladefunktionen auf dem Weg und Bereiche aus
 * `withAreaTranslations`. `guarded` heißt: hinter `signedInGuard`.
 */
export function collectRoutes(file = APP_ROUTES) {
  const result = [];
  walk(routesOf(file), file, { segments: [], sources: [], areas: [], guarded: false }, result);
  return result;
}

function walk(elements, file, parent, result) {
  for (const element of elements) {
    if (!ts.isObjectLiteralExpression(element)) continue;
    const props = Object.fromEntries(
      element.properties
        .filter((p) => ts.isPropertyAssignment(p) && (ts.isIdentifier(p.name) || ts.isStringLiteral(p.name)))
        .map((p) => [p.name.text, p.initializer]),
    );
    if (props.redirectTo || props.matcher) continue;
    const path = props.path && ts.isStringLiteralLike(props.path) ? props.path.text : '';
    if (path === '**') continue;
    const guards = props.canMatch && ts.isArrayLiteralExpression(props.canMatch) ? props.canMatch.elements : [];
    const node = {
      segments: [...parent.segments, ...path.split('/').filter(Boolean)],
      sources: [...parent.sources],
      areas: [...parent.areas, ...guards.flatMap(areaOf)],
      guarded: parent.guarded || guards.some((g) => ts.isIdentifier(g) && g.text === 'signedInGuard'),
    };
    const component = props.loadComponent && importOf(props.loadComponent, file);
    if (component) node.sources.push(component);
    const childFile = props.loadChildren && importOf(props.loadChildren, file);
    if (childFile) node.sources.push(childFile);
    const children = props.children && ts.isArrayLiteralExpression(props.children)
      ? { elements: props.children.elements, file }
      : childFile
        ? { elements: routesOf(childFile), file: childFile }
        : null;
    if (children) walk(children.elements, children.file, node, result);
    // Eine Route mit eigener Komponente passt auch ohne Kind (Liste `/history` mit Detail `:id` als Kind)
    if (!children || component || props.component) result.push(entry(node));
  }
}

const entry = (node) => ({
  path: node.segments.join('/'),
  sources: node.sources,
  areas: [...new Set(node.areas)],
  guarded: node.guarded,
});

/** Elemente des exportierten Routen-Arrays einer Datei (`export const routes: Routes = [...]`). */
function routesOf(file) {
  const source = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true);
  for (const statement of source.statements) {
    if (!ts.isVariableStatement(statement)) continue;
    for (const declaration of statement.declarationList.declarations) {
      const type = declaration.type?.getText(source);
      if (type === 'Routes' && declaration.initializer && ts.isArrayLiteralExpression(declaration.initializer)) {
        return declaration.initializer.elements;
      }
    }
  }
  throw new Error(`Keine Routen (const …: Routes = [...]) in ${file}`);
}

/** Quelldatei aus `() => import('./x').then(...)`, relativ zum Wurzelordner des Frontends. */
function importOf(expression, file) {
  let found = null;
  const visit = (node) => {
    if (found) return;
    if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
      const [arg] = node.arguments;
      if (arg && ts.isStringLiteralLike(arg)) found = resolveSource(arg.text, file);
      return;
    }
    ts.forEachChild(node, visit);
  };
  visit(expression);
  return found;
}

function resolveSource(specifier, file) {
  const base = resolve(dirname(file), specifier);
  const candidate = [`${base}.ts`, join(base, 'index.ts')].find(existsSync);
  if (!candidate) throw new Error(`Import ${specifier} aus ${file} nicht gefunden`);
  return relative(root, candidate).split(sep).join('/');
}

function areaOf(guard) {
  if (!ts.isCallExpression(guard) || !ts.isIdentifier(guard.expression)) return [];
  if (guard.expression.text !== 'withAreaTranslations') return [];
  const [arg] = guard.arguments;
  return arg && ts.isStringLiteralLike(arg) ? [arg.text] : [];
}

/**
 * Chunks je Route aus der Statistik von esbuild/rolldown: die Ausgabedatei jeder Quelldatei und alles, was sie
 * statisch importiert, ohne die initialen Dateien von `main`.
 */
export function routeModules(routes, stats) {
  const outputs = stats.outputs;
  const files = Object.keys(outputs).filter((file) => file.endsWith('.js'));
  const bySource = new Map(files.filter((f) => outputs[f].entryPoint).map((f) => [outputs[f].entryPoint, f]));
  const statics = (file) =>
    (outputs[file]?.imports ?? []).filter((i) => i.kind === 'import-statement' && i.path.endsWith('.js')).map((i) => i.path);
  const main = files.find((file) => /(?:^|\/)main\.ts$/.test(outputs[file].entryPoint ?? ''));
  if (!main) throw new Error('main.ts fehlt in der Statistik');
  const initial = new Set();
  const collect = (file, into, skip) => {
    if (into.has(file) || skip.has(file)) return;
    into.add(file);
    statics(file).forEach((next) => collect(next, into, skip));
  };
  collect(main, initial, new Set());
  return routes.map((route) => {
    const modules = new Set();
    for (const source of route.sources) {
      const file = bySource.get(source);
      if (!file) throw new Error(`Keine Ausgabedatei für ${source} (Route /${route.path})`);
      collect(file, modules, initial);
    }
    return { path: route.path, guarded: route.guarded, areas: route.areas, modules: [...modules].map(basename) };
  });
}

const basename = (file) => file.split('/').pop();

export function build(outDir = DEFAULT_OUT) {
  const statsFile = join(outDir, 'browser-stats.json');
  const stats = JSON.parse(readFileSync(statsFile, 'utf8'));
  const routes = routeModules(collectRoutes(), stats);
  const target = join(dirname(outDir), MANIFEST_NAME);
  writeFileSync(target, JSON.stringify({ routes }, null, 1));
  rmSync(statsFile);
  return { target, routes };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { target, routes } = build(process.argv[2] ? resolve(process.argv[2]) : undefined);
  const counts = routes.map((r) => r.modules.length);
  console.log(`Vorabladen je Route: ${routes.length} Routen, bis zu ${Math.max(...counts)} Chunks → ${relative(process.cwd(), target)}`);
}
