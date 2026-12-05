// Symbolsatz (#33): liest src/icons/*.svg, prüft das gemeinsame Raster und baut daraus
//   public/icons/sprite.svg            (ein <symbol> je Symbol, im Build erzeugt, nicht eingecheckt)
//   src/app/shared/icon/icon-names.ts  (Namen und Version für gp-icon, eingecheckt)
// Aufruf: node tools/icons.mjs (bauen) · node tools/icons.mjs --check (nur prüfen, ob icon-names.ts passt)
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = new URL('../', import.meta.url);
const SOURCE = new URL('src/icons/', root);
const SPRITE = new URL('public/icons/sprite.svg', root);
const NAMES = new URL('src/app/shared/icon/icon-names.ts', root);

const ELEMENTS = new Set(['path', 'circle', 'rect']);
const ATTRIBUTES = new Set(['d', 'cx', 'cy', 'r', 'x', 'y', 'width', 'height', 'rx']);

/** Prüft ein Symbol und gibt seinen Inhalt ohne <svg>-Hülle zurück. */
export function parseIcon(name, source) {
  const match = source
    .trim()
    .match(/^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 24 24">(.*)<\/svg>$/s);
  if (!match) throw new Error(`${name}: erwartet <svg xmlns=… viewBox="0 0 24 24"> als Hülle`);
  const body = match[1].trim();
  const rest = body.replace(/<(\w+)((?:\s+[\w-]+="[^"]*")*)\s*\/>/g, (_, element, attributes) => {
    if (!ELEMENTS.has(element)) throw new Error(`${name}: Element <${element}> ist nicht erlaubt`);
    for (const [, attribute, value] of attributes.matchAll(/([\w-]+)="([^"]*)"/g)) {
      const filled = attribute === 'fill' && value === 'currentColor';
      const unstroked = attribute === 'stroke' && value === 'none';
      if (!ATTRIBUTES.has(attribute) && !filled && !unstroked) {
        throw new Error(`${name}: ${attribute}="${value}" ist nicht erlaubt (Farbe nur über currentColor)`);
      }
    }
    return '';
  });
  if (rest.trim()) throw new Error(`${name}: unerwarteter Inhalt ${rest.trim().slice(0, 40)}`);
  return body;
}

export function loadIcons() {
  return readdirSync(SOURCE)
    .filter((file) => file.endsWith('.svg'))
    .sort()
    .map((file) => {
      const name = basename(file, '.svg');
      if (!/^[a-z]+(-[a-z]+)*$/.test(name)) throw new Error(`${file}: Name nur aus Kleinbuchstaben und Bindestrichen`);
      return { name, body: parseIcon(name, readFileSync(new URL(file, SOURCE), 'utf8')) };
    });
}

export function sprite(icons) {
  const symbols = icons.map(({ name, body }) => `<symbol id="${name}" viewBox="0 0 24 24">${body}</symbol>`);
  return `<svg xmlns="http://www.w3.org/2000/svg">${symbols.join('')}</svg>\n`;
}

export function namesModule(icons, spriteContent) {
  const version = createHash('sha256').update(spriteContent).digest('hex').slice(0, 12);
  return `// Erzeugt von tools/icons.mjs aus src/icons/*.svg. Nicht von Hand ändern.
export const ICON_NAMES = [
${icons.map(({ name }) => `  '${name}',`).join('\n')}
] as const;

export type IconName = (typeof ICON_NAMES)[number];

/** Inhaltsprüfsumme des Sprites, macht geänderte Symbole am Cache vorbei sichtbar. */
export const ICON_SPRITE_VERSION = '${version}';
`;
}

// Vergleich über Dateipfade: import.meta.url ist URL-kodiert (Leerzeichen, Windows-Laufwerke).
if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const icons = loadIcons();
  const spriteContent = sprite(icons);
  const names = namesModule(icons, spriteContent);
  if (process.argv.includes('--check')) {
    if (readFileSync(NAMES, 'utf8') !== names) {
      console.error('icon-names.ts passt nicht zu src/icons. Bitte `node tools/icons.mjs` ausführen.');
      process.exit(1);
    }
  } else {
    mkdirSync(new URL('.', SPRITE), { recursive: true });
    writeFileSync(SPRITE, spriteContent);
    writeFileSync(NAMES, names);
    console.log(`${icons.length} Symbole nach public/icons/sprite.svg`);
  }
}
