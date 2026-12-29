// App-Icons aus der Bildmarke (#33, Artboard „Logo“). Erzeugt PNG und ICO unter public/ und wird nur
// ausgeführt, wenn sich die Marke ändert; die Dateien sind eingecheckt. Rendert mit Chromium über
// Playwright (ab #39 Teil des Projekts): node tools/app-icons.mjs
// Auch die Icons der Apps unter mobile/ (Android als Vektor, iOS als PNG ohne Alphakanal).
import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
import { deflateSync, inflateSync } from 'node:zlib';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const PUBLIC = new URL('../public/', import.meta.url);
const MOBILE = new URL('../../mobile/', import.meta.url);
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

/** PNG ohne Alphakanal (App Store lehnt Icons mit Alphakanal ab): RGBA von Chromium auf RGB umschreiben. */
function opaquePng(png) {
  let offset = 8;
  let width = 0;
  let height = 0;
  const idat = [];
  while (offset < png.length) {
    const length = png.readUInt32BE(offset);
    const type = png.toString('ascii', offset + 4, offset + 8);
    const chunk = png.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = chunk.readUInt32BE(0);
      height = chunk.readUInt32BE(4);
      // Deckende Bilder liefert Chromium oft schon als RGB
      if (chunk[8] === 8 && chunk[9] === 2) return png;
      if (chunk[8] !== 8 || chunk[9] !== 6 || chunk[12] !== 0) throw new Error('nur RGBA mit 8 Bit ohne Zeilensprung');
    }
    if (type === 'IDAT') idat.push(chunk);
    offset += 12 + length;
  }
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * 4;
  const rgba = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    for (let x = 0; x < stride; x++) {
      const value = raw[y * (stride + 1) + 1 + x];
      const left = x >= 4 ? rgba[y * stride + x - 4] : 0;
      const up = y > 0 ? rgba[(y - 1) * stride + x] : 0;
      const upLeft = y > 0 && x >= 4 ? rgba[(y - 1) * stride + x - 4] : 0;
      const p = left + up - upLeft;
      const [a, b, c] = [Math.abs(p - left), Math.abs(p - up), Math.abs(p - upLeft)];
      const paeth = a <= b && a <= c ? left : b <= c ? up : upLeft;
      rgba[y * stride + x] = (value + [0, left, up, (left + up) >> 1, paeth][filter]) & 255;
    }
  }
  const rgb = Buffer.alloc(height * (width * 3 + 1));
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      rgba.copy(rgb, y * (width * 3 + 1) + 1 + x * 3, y * stride + x * 4, y * stride + x * 4 + 3);
    }
  }
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc = (bytes) => {
    let c = 0xffffffff;
    for (const byte of bytes) c = crcTable[(c ^ byte) & 255] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (type, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32BE(data.length, 0);
    head.write(type, 4, 'ascii');
    const tail = Buffer.alloc(4);
    tail.writeUInt32BE(crc(Buffer.concat([head.subarray(4), data])), 0);
    return Buffer.concat([head, data, tail]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 2;
  return Buffer.concat([
    png.subarray(0, 8),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(rgb)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

/** Bildmarke als Android-Vektor (VectorDrawable) mit Größe, Raster und Lage der Marke. */
function vectorDrawable({ comment, size, viewport, scale, translate, color, stroke }) {
  const paths = ARCS.map(
    (d) =>
      `        <path android:pathData="${d.replaceAll(' ', ',')}" android:strokeColor="${color}" android:strokeWidth="${stroke}" android:strokeLineCap="round" />`,
  ).join('\n');
  return `<?xml version="1.0" encoding="utf-8"?>
<!-- ${comment} Bildmarke wie frontend/tools/app-icons.mjs (Bögen im Raster 28 × 28) -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="${size}dp"
    android:height="${size}dp"
    android:viewportWidth="${viewport}"
    android:viewportHeight="${viewport}">
    <group
        android:scaleX="${scale}"
        android:scaleY="${scale}"
        android:translateX="${translate}"
        android:translateY="${translate}">
${paths}
    </group>
</vector>
`;
}

const ANDROID_RES = 'android/app/src/main/res/drawable/';
const ANDROID_VECTORS = {
  // Vordergrund des adaptiven Icons: Marke 47,5 % der Kante wie icon-maskable, Raster 108 dp
  'ic_launcher_foreground.xml': vectorDrawable({
    comment: 'Vordergrund des adaptiven Icons, Marke 47,5 % der Kante wie icon-maskable (sichere Zone).',
    size: 108,
    viewport: 108,
    scale: 1.8321,
    translate: 28.35,
    color: CYAN,
    stroke: 2,
  }),
  'ic_notification.xml': vectorDrawable({
    comment: 'Benachrichtigungen werten nur die Deckkraft aus: einfarbig weiß wie badge-72.',
    size: 24,
    viewport: 28,
    scale: 0.75,
    translate: 3.5,
    color: '#FFFFFF',
    stroke: 2.4,
  }),
  'splash.xml': vectorDrawable({
    comment: 'Startbild der App.',
    size: 160,
    viewport: 28,
    scale: 1,
    translate: 0,
    color: CYAN,
    stroke: 2,
  }),
};

const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1 });
const rendered = {};
for (const [file, html] of Object.entries(ICONS)) {
  await page.setContent(`<body style="margin:0;background:transparent">${html}</body>`);
  rendered[file] = await page.locator('body > div').screenshot({ omitBackground: true });
}
// iOS-App: randlos und deckend wie apple-touch-icon, iOS rundet selbst
await page.setContent(
  `<body style="margin:0">${tile({ size: 1024, background: BACKDROP, markShare: 0.6 })}</body>`,
);
const iosIcon = opaquePng(await page.locator('body > div').screenshot({ omitBackground: true }));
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
// Native Apps: Android-Vektoren, iOS-Icon und Startbild
for (const [file, xml] of Object.entries(ANDROID_VECTORS)) {
  writeFileSync(new URL(ANDROID_RES + file, MOBILE), xml);
}
const assets = new URL('ios/Gymprint/Assets.xcassets/', MOBILE);
writeFileSync(new URL('AppIcon.appiconset/AppIcon.png', assets), iosIcon);
writeFileSync(new URL('LaunchMark.imageset/LaunchMark.svg', assets), mark({ size: 28 }) + '\n');
console.log(`${Object.keys(rendered).length + 1} Bilder gerendert, ${Object.keys(ANDROID_VECTORS).length} Android-Vektoren`);
