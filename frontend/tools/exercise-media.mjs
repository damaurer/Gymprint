// Animationen der Übungen (ADR 0118): übernimmt fertig gerenderte Clips aus tools/animation in die App und prüft
// Manifest und Dateien.
//   node tools/exercise-media.mjs publish <ordner>   Ordner mit <slug>/clip.webm, clip.mp4, poster.webp, meta.json
//   node tools/exercise-media.mjs check              Manifest gegen Dateien und Übungsbibliothek prüfen
// Dateinamen tragen die ersten acht Zeichen der SHA-256-Prüfsumme (`ex-squat-1a2b3c4d.mp4`), damit Browser und
// Service Worker sie unbegrenzt speichern dürfen.
import { createHash } from 'node:crypto';
import {
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export const MEDIA_DIR = join(root, 'public/exercise-media');
export const MANIFEST = join(MEDIA_DIR, 'manifest.json');
const LIBRARY = join(root, '../docs/daten/uebungen-grundbestand.json');

/** Grenzen je Übung (ADR 0118). */
export const LIMITS = {
  videoBytes: 300 * 1024,
  posterBytes: 80 * 1024,
  durationMs: 6000,
  size: 480,
};
const FILE = /^(ex-[a-z0-9-]+)-([0-9a-f]{8})\.(webm|mp4|webp)$/;

function shortHash(content) {
  return createHash('sha256').update(content).digest('hex').slice(0, 8);
}

export function readManifest(file = MANIFEST) {
  return JSON.parse(readFileSync(file, 'utf8'));
}

/** Fehler im Manifest und in den Dateien; leere Liste = in Ordnung. */
export function checkMedia({
  dir = MEDIA_DIR,
  manifest = readManifest(join(dir, 'manifest.json')),
  slugs,
} = {}) {
  const errors = [];
  if (manifest.version !== 1) errors.push('version muss 1 sein');
  if (!manifest.exercises || typeof manifest.exercises !== 'object')
    return [...errors, 'exercises fehlt'];
  const known =
    slugs ?? new Set(JSON.parse(readFileSync(LIBRARY, 'utf8')).exercises.map((e) => e.id));
  const referenced = new Set(['manifest.json']);
  for (const [slug, entry] of Object.entries(manifest.exercises)) {
    if (!known.has(slug)) errors.push(`${slug}: keine Übung des Grundbestands`);
    for (const [field, ext] of [
      ['webm', 'webm'],
      ['video', 'mp4'],
      ['poster', 'webp'],
    ]) {
      const name = entry[field];
      const match = typeof name === 'string' ? FILE.exec(name) : null;
      if (!match || match[1] !== slug || match[3] !== ext) {
        errors.push(`${slug}: ${field} muss ${slug}-<prüfsumme>.${ext} heißen`);
        continue;
      }
      referenced.add(name);
      const path = join(dir, name);
      if (!existsSync(path)) {
        errors.push(`${slug}: ${name} fehlt`);
        continue;
      }
      const content = readFileSync(path);
      if (shortHash(content) !== match[2])
        errors.push(`${slug}: Prüfsumme von ${name} passt nicht`);
      if (field === 'video' && content.length !== entry.bytes)
        errors.push(`${slug}: bytes passt nicht zu ${name}`);
      const limit = field === 'poster' ? LIMITS.posterBytes : LIMITS.videoBytes;
      if (content.length > limit) errors.push(`${slug}: ${name} ist größer als ${limit} Bytes`);
    }
    if (
      !Number.isInteger(entry.durationMs) ||
      entry.durationMs <= 0 ||
      entry.durationMs > LIMITS.durationMs
    ) {
      errors.push(`${slug}: durationMs muss zwischen 1 und ${LIMITS.durationMs} liegen`);
    }
    if (entry.size !== LIMITS.size) errors.push(`${slug}: size muss ${LIMITS.size} sein`);
  }
  for (const name of readdirSync(dir)) {
    if (!referenced.has(name)) errors.push(`${name}: Datei ohne Eintrag im Manifest`);
  }
  return errors;
}

/** Übernimmt Clips aus `source` (je Übung ein Ordner) und schreibt das Manifest neu. */
export function publish(source, dir = MEDIA_DIR) {
  mkdirSync(dir, { recursive: true });
  const manifestFile = join(dir, 'manifest.json');
  const manifest = existsSync(manifestFile)
    ? readManifest(manifestFile)
    : { version: 1, exercises: {} };
  for (const slug of readdirSync(source).sort()) {
    const folder = join(source, slug);
    if (!statSync(folder).isDirectory() || !existsSync(join(folder, 'clip.mp4'))) continue;
    const meta = JSON.parse(readFileSync(join(folder, 'meta.json'), 'utf8'));
    const webm = readFileSync(join(folder, 'clip.webm'));
    const video = readFileSync(join(folder, 'clip.mp4'));
    const poster = readFileSync(join(folder, 'poster.webp'));
    // Alte Fassungen dieser Übung entfernen
    for (const name of readdirSync(dir)) {
      if (FILE.exec(name)?.[1] === slug) rmSync(join(dir, name));
    }
    const entry = {
      webm: `${slug}-${shortHash(webm)}.webm`,
      video: `${slug}-${shortHash(video)}.mp4`,
      poster: `${slug}-${shortHash(poster)}.webp`,
      bytes: video.length,
      durationMs: Math.round((meta.frames / meta.fps) * 1000),
      size: meta.size,
    };
    writeFileSync(join(dir, entry.webm), webm);
    writeFileSync(join(dir, entry.video), video);
    writeFileSync(join(dir, entry.poster), poster);
    manifest.exercises[slug] = entry;
  }
  manifest.exercises = Object.fromEntries(
    Object.entries(manifest.exercises).sort(([a], [b]) => a.localeCompare(b)),
  );
  writeFileSync(manifestFile, JSON.stringify(manifest, null, 2) + '\n');
  return manifest;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [command, source] = process.argv.slice(2);
  if (command === 'publish' && source) {
    const manifest = publish(resolve(source));
    console.log(`${Object.keys(manifest.exercises).length} Übungen mit Animation`);
  }
  const errors = checkMedia();
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
  if (command !== 'publish' && command !== 'check') {
    console.error('Aufruf: node tools/exercise-media.mjs publish <ordner> | check');
    process.exit(2);
  }
}
