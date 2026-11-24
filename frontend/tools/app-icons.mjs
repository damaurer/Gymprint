// App-Icons aus der Bildmarke (#33, Artboard „Logo“). Erzeugt PNG und ICO unter public/ und wird nur
// ausgeführt, wenn sich die Marke ändert; die Dateien sind eingecheckt. Rendert mit Chromium über
// Playwright (ab #39 Teil des Projekts): node tools/app-icons.mjs
import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const PUBLIC = new URL('../public/', import.meta.url);
const ARCS = [
  'M3 12a12 12 0 0 1 22 0',
  'M6 17a8 8 0 0 1 16 0v2',
  'M10 20v-2a4 4 0 0 1 8 0v4',
  'M14 18v6',
];
const ARCS_COMPACT = ['M3 12a12 12 0 0 1 22 0', 'M7 18a7 7 0 0 1 14 0v2', 'M14 18v6'];

// Farben aus dem Artboard „Logo“ (Marke ohne Schein: das Leuchten gehört zur App, nicht zur Marke)
const CYAN = '#22E6FF';
const GROUND = '#06070C';
const SURFACE = '#0E1119';
const BACKDROP = `radial-gradient(circle at 30% 20%, #10323C, ${GROUND} 70%)`;

function mark({ size, color = CYAN, stroke = 2, arcs = ARCS }) {
  const paths = arcs.map((d) => `<path d="${d}"/>`).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 28 28" fill="none" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round">${paths}</svg>`;
}

/** Ein Icon als HTML-Kachel: Hintergrund, Rundung (Anteil der Kante) und Marke (Anteil der Kante). */
function tile({ size, background = 'transparent', radius = 0, markShare, ...markOptions }) {
  return `<div style="width:${size}px;height:${size}px;border-radius:${radius * size}px;background:${background};display:flex;align-items:center;justify-content:center">${mark({ size: Math.round(markShare * size), ...markOptions })}</div>`;
}

const ICONS = {
  // Standard: abgerundet wie im Artboard (36 von 160 px), Marke 60 %
  'icons/icon-192.png': tile({ size: 192, background: BACKDROP, radius: 0.225, markShare: 0.6 }),
  'icons/icon-512.png': tile({ size: 512, background: BACKDROP, radius: 0.225, markShare: 0.6 }),
  // Maskierbar: randlos, Marke 47,5 % und damit im Kreis der sicheren Zone (80 % Durchmesser)
  'icons/icon-maskable-192.png': tile({ size: 192, background: BACKDROP, markShare: 0.475 }),
  'icons/icon-maskable-512.png': tile({ size: 512, background: BACKDROP, markShare: 0.475 }),
  // iOS rundet selbst und verlangt eine deckende Fläche
  'icons/apple-touch-icon.png': tile({ size: 180, background: BACKDROP, markShare: 0.6 }),
  // Android-Benachrichtigungen werten nur die Deckkraft aus: einfarbig weiß auf transparent
  'icons/badge-72.png': tile({ size: 72, markShare: 0.75, color: '#FFFFFF', stroke: 2.4 }),
  // Favicon-Größen für favicon.ico (16 px mit drei Bögen, wie im Artboard)
  'favicon-48.png': tile({ size: 48, background: SURFACE, radius: 0.22, markShare: 0.66 }),
  'favicon-32.png': tile({ size: 32, background: SURFACE, radius: 0.22, markShare: 0.7, stroke: 2.4 }),
  'favicon-16.png': tile({ size: 16, background: SURFACE, radius: 0.2, markShare: 0.9, stroke: 3, arcs: ARCS_COMPACT }),
};

/** ICO mit eingebetteten PNGs (seit Windows Vista von allen Browsern unterstützt). */
function ico(images) {
  const header = Buffer.alloc(6 + 16 * images.length);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(images.length, 4);
  let offset = header.length;
  images.forEach(({ size, png }, index) => {
    const entry = 6 + 16 * index;
    header.writeUInt8(size % 256, entry);
    header.writeUInt8(size % 256, entry + 1);
    header.writeUInt16LE(1, entry + 4);
    header.writeUInt16LE(32, entry + 6);
    header.writeUInt32LE(png.length, entry + 8);
    header.writeUInt32LE(offset, entry + 12);
    offset += png.length;
  });
  return Buffer.concat([header, ...images.map(({ png }) => png)]);
}

const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1 });
const rendered = {};
for (const [file, html] of Object.entries(ICONS)) {
  await page.setContent(`<body style="margin:0;background:transparent">${html}</body>`);
  rendered[file] = await page.locator('body > div').screenshot({ omitBackground: true });
}
await browser.close();

mkdirSync(new URL('icons/', PUBLIC), { recursive: true });
for (const [file, png] of Object.entries(rendered)) {
  if (!file.startsWith('favicon-')) writeFileSync(new URL(file, PUBLIC), png);
}
writeFileSync(
  new URL('favicon.ico', PUBLIC),
  ico([16, 32, 48].map((size) => ({ size, png: rendered[`favicon-${size}.png`] }))),
);
// Vektor-Favicon für moderne Browser: Kachel wie im Klickdummy, Marke auf 80 %
writeFileSync(
  new URL('favicon.svg', PUBLIC),
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28"><rect width="28" height="28" rx="6" fill="${GROUND}"/><g fill="none" stroke="${CYAN}" stroke-width="2" stroke-linecap="round" transform="translate(2.8 2.8) scale(.8)">${ARCS.map((d) => `<path d="${d}"/>`).join('')}</g></svg>\n`,
);
// Logo als Datei in dunkel und hell (z. B. für Keycloak-Theme, Dokumentation, Druck)
mkdirSync(new URL('brand/', PUBLIC), { recursive: true });
writeFileSync(new URL('brand/logo-dark.svg', PUBLIC), mark({ size: 28 }).replace(/ width="28" height="28"/, '') + '\n');
writeFileSync(
  new URL('brand/logo-light.svg', PUBLIC),
  mark({ size: 28, color: '#007A8F' }).replace(/ width="28" height="28"/, '') + '\n',
);
console.log(`${Object.keys(rendered).length} Bilder gerendert`);
