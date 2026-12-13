// Animationen der Übungen (ADR 0118): übernimmt fertig gerenderte Clips aus tools/animation und prüft Manifest und
// Dateien.
//   node tools/exercise-media.mjs publish <clips> [--dir <ordner>]   Ordner mit <id>/clip.webm, clip.mp4, poster.webp,
//                                                                     meta.json; ohne --dir in die App (public/exercise-media)
//   node tools/exercise-media.mjs adopt <ordner>                     Ergebnis des Stapellaufs (renderer.py --all, Manifest
//                                                                     mit geteilten auto-Clips) in die App übernehmen
//   node tools/exercise-media.mjs check [--dir <ordner>]              Manifest gegen Dateien und Übungsbibliothek prüfen
// Die App bringt Musterclips je Bewegungsmuster, die Kernübungen und die Clips des Stapellaufs für den Grundbestand mit
// (Manifest mit `patterns` aus tools/animation/muster.json); Clips für später hinzugekommene Übungen legt der
// Render-Dienst auf das Volume (`gymprint.exercise-media.location`, Manifest nur mit `clips`), der Server führt beide
// zusammen. Dateinamen tragen die ersten acht Zeichen der SHA-256-Prüfsumme
// (`ex-squat-1a2b3c4d.mp4`), damit Browser und Service Worker sie unbegrenzt speichern dürfen.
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
export const PATTERNS_FILE = join(root, '../tools/animation/muster.json');
const LIBRARY = join(root, '../docs/daten/uebungen-grundbestand.json');

export const VERSION = 2;
/** Grenzen je Clip (ADR 0118). */
export const LIMITS = {
  videoBytes: 300 * 1024,
  posterBytes: 80 * 1024,
  durationMs: 6000,
  size: 480,
};
/**
 * Clips: Übungen (`ex-…`), Musterclips (`pattern-<muster>[-<gerät>]`) und vom Stapellauf oder Render-Dienst
 * erzeugte Clips (`auto-<schlüssel>`, von mehreren Übungen mit gleicher Vorlage und gleichen Muskeln geteilt).
 */
const FILE = /^((?:ex|pattern|auto)-[a-z0-9_-]+)-([0-9a-f]{8})\.(webm|mp4|webp)$/;
const PATTERN_CLIP = /^pattern-[a-z0-9_-]+$/;
const AUTO_CLIP = /^auto-[0-9a-f]{8}$/;
const SLUG = /^ex-[a-z0-9-]+$/;

function shortHash(content) {
  return createHash('sha256').update(content).digest('hex').slice(0, 8);
}

export function readManifest(file = MANIFEST) {
  return JSON.parse(readFileSync(file, 'utf8'));
}

function library() {
  return JSON.parse(readFileSync(LIBRARY, 'utf8')).exercises;
}

/**
 * Fehler im Manifest und in den Dateien; leere Liste = in Ordnung. `builtIn` (Ordner der App) verlangt für jedes
 * Bewegungsmuster des Grundbestands einen Musterclip, dessen Clips in diesem Manifest stehen.
 */
export function checkMedia({
  dir = MEDIA_DIR,
  manifest = readManifest(join(dir, 'manifest.json')),
  exercises,
  builtIn = dir === MEDIA_DIR,
} = {}) {
  const errors = [];
  if (manifest.version !== VERSION) errors.push(`version muss ${VERSION} sein`);
  if (!manifest.clips || typeof manifest.clips !== 'object') return [...errors, 'clips fehlt'];
  const all = exercises ?? library();
  const known = new Set(all.map((e) => e.id));
  const referenced = new Set(['manifest.json']);
  for (const [id, entry] of Object.entries(manifest.clips)) {
    // Auf dem Volume stehen auch Übungen, die nach dem Grundbestand dazukamen (Trainer, Administration)
    if (!known.has(id) && !PATTERN_CLIP.test(id) && !(!builtIn && SLUG.test(id)))
      errors.push(`${id}: weder Übung des Grundbestands noch Musterclip`);
    for (const [field, ext] of [
      ['webm', 'webm'],
      ['video', 'mp4'],
      ['poster', 'webp'],
    ]) {
      const name = entry[field];
      const match = typeof name === 'string' ? FILE.exec(name) : null;
      const shared = match && AUTO_CLIP.test(match[1]) && (!builtIn || known.has(id));
      if (!match || (match[1] !== id && !shared) || match[3] !== ext) {
        errors.push(`${id}: ${field} muss ${id}-<prüfsumme>.${ext} heißen`);
        continue;
      }
      referenced.add(name);
      const path = join(dir, name);
      if (!existsSync(path)) {
        errors.push(`${id}: ${name} fehlt`);
        continue;
      }
      const content = readFileSync(path);
      if (shortHash(content) !== match[2]) errors.push(`${id}: Prüfsumme von ${name} passt nicht`);
      if (field === 'video' && content.length !== entry.bytes)
        errors.push(`${id}: bytes passt nicht zu ${name}`);
      const limit = field === 'poster' ? LIMITS.posterBytes : LIMITS.videoBytes;
      if (content.length > limit) errors.push(`${id}: ${name} ist größer als ${limit} Bytes`);
    }
    if (
      !Number.isInteger(entry.durationMs) ||
      entry.durationMs <= 0 ||
      entry.durationMs > LIMITS.durationMs
    ) {
      errors.push(`${id}: durationMs muss zwischen 1 und ${LIMITS.durationMs} liegen`);
    }
    if (entry.size !== LIMITS.size) errors.push(`${id}: size muss ${LIMITS.size} sein`);
  }
  if (builtIn) errors.push(...checkPatterns(manifest, all));
  else if (manifest.patterns || manifest.equipmentClasses)
    errors.push('patterns und equipmentClasses gehören nur ins Manifest der App');
  for (const name of readdirSync(dir)) {
    if (!referenced.has(name)) errors.push(`${name}: Datei ohne Eintrag im Manifest`);
  }
  return errors;
}

/** Jedes Bewegungsmuster des Grundbestands braucht einen Musterclip (`default`), der im Manifest steht. */
function checkPatterns(manifest, exercises) {
  const errors = [];
  const patterns = manifest.patterns ?? {};
  for (const pattern of new Set(exercises.map((e) => e.movementPattern))) {
    if (!patterns[pattern]?.default) errors.push(`${pattern}: kein Musterclip (default)`);
  }
  for (const [pattern, variants] of Object.entries(patterns)) {
    for (const [key, id] of Object.entries(variants)) {
      if (!manifest.clips[id]) errors.push(`${pattern}.${key}: Clip ${id} fehlt in clips`);
    }
  }
  return errors;
}

/** Übernimmt Clips aus `source` (je Clip ein Ordner) und schreibt das Manifest neu. */
export function publish(
  source,
  dir = MEDIA_DIR,
  patternsFile = dir === MEDIA_DIR ? PATTERNS_FILE : null,
) {
  mkdirSync(dir, { recursive: true });
  const manifestFile = join(dir, 'manifest.json');
  const previous = existsSync(manifestFile) ? readManifest(manifestFile) : {};
  const clips = { ...(previous.clips ?? previous.exercises ?? {}) };
  for (const id of readdirSync(source).sort()) {
    const folder = join(source, id);
    if (!statSync(folder).isDirectory() || !existsSync(join(folder, 'clip.mp4'))) continue;
    const meta = JSON.parse(readFileSync(join(folder, 'meta.json'), 'utf8'));
    const webm = readFileSync(join(folder, 'clip.webm'));
    const video = readFileSync(join(folder, 'clip.mp4'));
    const poster = readFileSync(join(folder, 'poster.webp'));
    // Alte Fassungen dieses Clips entfernen
    for (const name of readdirSync(dir)) {
      if (FILE.exec(name)?.[1] === id) rmSync(join(dir, name));
    }
    const entry = {
      webm: `${id}-${shortHash(webm)}.webm`,
      video: `${id}-${shortHash(video)}.mp4`,
      poster: `${id}-${shortHash(poster)}.webp`,
      bytes: video.length,
      durationMs: Math.round((meta.frames / meta.fps) * 1000),
      size: meta.size,
    };
    writeFileSync(join(dir, entry.webm), webm);
    writeFileSync(join(dir, entry.video), video);
    writeFileSync(join(dir, entry.poster), poster);
    clips[id] = entry;
  }
  const manifest = {
    version: VERSION,
    clips: Object.fromEntries(Object.entries(clips).sort(([a], [b]) => a.localeCompare(b))),
  };
  if (patternsFile) {
    const { patterns, equipmentClasses } = JSON.parse(readFileSync(patternsFile, 'utf8'));
    manifest.patterns = patterns;
    manifest.equipmentClasses = equipmentClasses;
  }
  writeFileSync(manifestFile, JSON.stringify(manifest, null, 2) + '\n');
  return manifest;
}

/**
 * Übernimmt das Ergebnis des Stapellaufs (`renderer.py --all`: Manifest mit `clips`, Dateien `auto-…`) in `dir`.
 * Bisherige `auto`-Clips werden ersetzt, eigene Clips und Musterclips bleiben.
 */
export function adopt(
  source,
  dir = MEDIA_DIR,
  patternsFile = dir === MEDIA_DIR ? PATTERNS_FILE : null,
) {
  const batch = readManifest(join(source, 'manifest.json'));
  if (batch.version !== VERSION) throw new Error(`version muss ${VERSION} sein`);
  const manifestFile = join(dir, 'manifest.json');
  const previous = existsSync(manifestFile) ? readManifest(manifestFile) : {};
  const isAuto = (entry) => AUTO_CLIP.test(FILE.exec(entry.webm)?.[1] ?? '');
  const clips = Object.fromEntries(
    Object.entries(previous.clips ?? {}).filter(([, entry]) => !isAuto(entry)),
  );
  for (const [id, entry] of Object.entries(batch.clips)) {
    if (!isAuto(entry) || clips[id]) continue;
    for (const field of ['webm', 'video', 'poster']) {
      if (!existsSync(join(dir, entry[field])))
        writeFileSync(join(dir, entry[field]), readFileSync(join(source, entry[field])));
    }
    clips[id] = entry;
  }
  const used = new Set(Object.values(clips).flatMap((e) => [e.webm, e.video, e.poster]));
  for (const name of readdirSync(dir)) {
    if (name.startsWith('auto-') && !used.has(name)) rmSync(join(dir, name));
  }
  const manifest = {
    ...previous,
    version: VERSION,
    clips: Object.fromEntries(Object.entries(clips).sort(([a], [b]) => a.localeCompare(b))),
  };
  if (patternsFile) {
    const { patterns, equipmentClasses } = JSON.parse(readFileSync(patternsFile, 'utf8'));
    manifest.patterns = patterns;
    manifest.equipmentClasses = equipmentClasses;
  }
  writeFileSync(manifestFile, JSON.stringify(manifest, null, 2) + '\n');
  return manifest;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const dirIndex = args.indexOf('--dir');
  const dir = dirIndex >= 0 ? resolve(args.splice(dirIndex, 2)[1]) : MEDIA_DIR;
  const [command, source] = args;
  if (command === 'publish' && source) {
    const manifest = publish(resolve(source), dir);
    console.log(`${Object.keys(manifest.clips).length} Clips`);
  } else if (command === 'adopt' && source) {
    const manifest = adopt(resolve(source), dir);
    console.log(`${Object.keys(manifest.clips).length} Clips`);
  } else if (command !== 'check') {
    console.error(
      'Aufruf: node tools/exercise-media.mjs publish <clips> [--dir <ordner>] | adopt <ordner> | check [--dir <ordner>]',
    );
    process.exit(2);
  }
  const errors = checkMedia({ dir });
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
}
