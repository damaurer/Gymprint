// Animationen der Übungen (ADR 0118): übernimmt fertig gerenderte Clips aus tools/animation und prüft Manifest und
// Dateien.
//   node tools/exercise-media.mjs adopt <ordner>                     Ergebnis des Stapellaufs (tools/animation/stapel.py:
//                                                                     Clips `clip-<schlüssel>` je Übung) in die App übernehmen
//   node tools/exercise-media.mjs publish <clips> [--dir <ordner>]   Ordner mit <slug>/clip.webm, clip.mp4, poster.webp,
//                                                                     meta.json als eigene Clips einer Übung übernehmen
//   node tools/exercise-media.mjs check [--dir <ordner>]              Manifest gegen Dateien, Zuordnung und Bibliothek prüfen
// Jede Übung zeigt nur ihren eigenen Clip, der genau ihrem Ausführungstext folgt; ohne Clip zeigt die App „Animation
// folgt“, es gibt keine Musterclips. Welche Übung eine geprüfte Bewegung hat, steht in tools/animation/zuordnung.json:
// Übungen mit Bewegung brauchen ihren Clip aus dem Stapellauf, Kernübungen mit `legacy` behalten ihren eigenen Clip bis
// zu ihrer Charge, alle anderen haben keinen. Clips für später hinzugekommene Übungen legt der Render-Dienst auf das
// Volume (`gymprint.exercise-media.location`), der Server führt beide Manifeste zusammen. Dateinamen tragen die ersten
// acht Zeichen der SHA-256-Prüfsumme (`clip-1a2b3c4d-5e6f7a8b.mp4`), damit Browser und Service Worker sie unbegrenzt
// speichern dürfen; Übungen mit gleicher Bewegung, gleichem Gerät und gleichen Muskeln teilen sich die Dateien.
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
export const ASSIGNMENT_FILE = join(root, '../tools/animation/zuordnung.json');
const LIBRARY = join(root, '../docs/daten/uebungen-grundbestand.json');

export const VERSION = 2;
/** Grenzen je Clip (ADR 0118). */
export const LIMITS = {
  videoBytes: 300 * 1024,
  posterBytes: 80 * 1024,
  durationMs: 6000,
  size: 480,
};
/** Dateien: eigener Clip einer Übung (`ex-…`) oder geteilter Clip aus Bewegung, Gerät und Muskeln (`clip-…`). */
const FILE = /^((?:ex|clip)-[a-z0-9_-]+)-([0-9a-f]{8})\.(webm|mp4|webp)$/;
const SHARED_CLIP = /^clip-[0-9a-f]{8}$/;
const SLUG = /^ex-[a-z0-9-]+$/;

function shortHash(content) {
  return createHash('sha256').update(content).digest('hex').slice(0, 8);
}

export function readManifest(file = MANIFEST) {
  return JSON.parse(readFileSync(file, 'utf8'));
}

export function readAssignment(file = ASSIGNMENT_FILE) {
  return JSON.parse(readFileSync(file, 'utf8'));
}

function library() {
  return JSON.parse(readFileSync(LIBRARY, 'utf8')).exercises;
}

function prefix(entry) {
  return FILE.exec(entry?.webm ?? '')?.[1] ?? '';
}

/**
 * Fehler im Manifest und in den Dateien; leere Liste = in Ordnung. `builtIn` (Ordner der App) prüft zusätzlich gegen die
 * Zuordnung: Clips nur für Übungen des Grundbestands mit geprüfter Bewegung (geteilter Clip) oder `legacy` (eigener
 * Clip), und jede dieser Übungen hat ihren Clip.
 */
export function checkMedia({
  dir = MEDIA_DIR,
  manifest = readManifest(join(dir, 'manifest.json')),
  exercises,
  builtIn = dir === MEDIA_DIR,
  assignment = builtIn ? readAssignment() : null,
} = {}) {
  const errors = [];
  if (manifest.version !== VERSION) errors.push(`version muss ${VERSION} sein`);
  if (!manifest.clips || typeof manifest.clips !== 'object') return [...errors, 'clips fehlt'];
  if (manifest.patterns || manifest.equipmentClasses)
    errors.push('patterns und equipmentClasses gibt es nicht mehr (keine Musterclips)');
  const all = exercises ?? library();
  const known = new Set(all.map((e) => e.id));
  const referenced = new Set(['manifest.json']);
  for (const [id, entry] of Object.entries(manifest.clips)) {
    // Auf dem Volume stehen auch Übungen, die nach dem Grundbestand dazukamen (Trainer, Administration)
    if (builtIn ? !known.has(id) : !SLUG.test(id)) {
      errors.push(`${id}: ${builtIn ? 'keine Übung des Grundbestands' : 'kein Slug einer Übung'}`);
    }
    const shared = SHARED_CLIP.test(prefix(entry));
    if (assignment) {
      const a = assignment[id];
      if (shared && !a?.motion) errors.push(`${id}: Clip ohne geprüfte Bewegung in zuordnung.json`);
      if (!shared && !a?.legacy) errors.push(`${id}: eigener Clip nur für Kernübungen mit legacy`);
    }
    for (const [field, ext] of [
      ['webm', 'webm'],
      ['video', 'mp4'],
      ['poster', 'webp'],
    ]) {
      const name = entry[field];
      const match = typeof name === 'string' ? FILE.exec(name) : null;
      if (!match || (match[1] !== id && !SHARED_CLIP.test(match[1])) || match[3] !== ext) {
        errors.push(
          `${id}: ${field} muss ${id}-<prüfsumme>.${ext} oder clip-<schlüssel>-<prüfsumme>.${ext} heißen`,
        );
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
  if (assignment) {
    for (const id of known) {
      const a = assignment[id];
      if ((a?.motion || a?.legacy) && !manifest.clips[id])
        errors.push(`${id}: Clip fehlt (${a.motion ?? 'eigener Clip'})`);
    }
  }
  for (const name of readdirSync(dir)) {
    if (!referenced.has(name)) errors.push(`${name}: Datei ohne Eintrag im Manifest`);
  }
  return errors;
}

function writeManifest(dir, clips) {
  const manifest = {
    version: VERSION,
    clips: Object.fromEntries(Object.entries(clips).sort(([a], [b]) => a.localeCompare(b))),
  };
  writeFileSync(join(dir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
  return manifest;
}

/** Entfernt Dateien, auf die kein Clip mehr zeigt (alte Fassungen, ersetzte Clips). */
function removeUnused(dir, clips) {
  const used = new Set(Object.values(clips).flatMap((e) => [e.webm, e.video, e.poster]));
  for (const name of readdirSync(dir)) {
    if (name !== 'manifest.json' && !used.has(name)) rmSync(join(dir, name));
  }
}

/** Übernimmt eigene Clips aus `source` (je Übung ein Ordner) und schreibt das Manifest neu. */
export function publish(source, dir = MEDIA_DIR) {
  mkdirSync(dir, { recursive: true });
  const manifestFile = join(dir, 'manifest.json');
  const previous = existsSync(manifestFile) ? readManifest(manifestFile) : {};
  const clips = { ...(previous.clips ?? {}) };
  for (const id of readdirSync(source).sort()) {
    const folder = join(source, id);
    if (!statSync(folder).isDirectory() || !existsSync(join(folder, 'clip.mp4'))) continue;
    const meta = JSON.parse(readFileSync(join(folder, 'meta.json'), 'utf8'));
    const webm = readFileSync(join(folder, 'clip.webm'));
    const video = readFileSync(join(folder, 'clip.mp4'));
    const poster = readFileSync(join(folder, 'poster.webp'));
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
  removeUnused(dir, clips);
  return writeManifest(dir, clips);
}

/**
 * Übernimmt das Ergebnis des Stapellaufs (`stapel.py`: Manifest mit `clips` je Übung, Dateien `clip-…`) in `dir`. Die
 * Clips des Stapellaufs ersetzen alle bisherigen geteilten Clips; eigene Clips bleiben nur für Übungen, die der Stapellauf
 * nicht bringt, und mit Zuordnung nur für Kernübungen mit `legacy`. Alles andere (alte Muster- und Vorlagenclips) fällt
 * weg.
 */
export function adopt(
  source,
  dir = MEDIA_DIR,
  assignment = dir === MEDIA_DIR ? readAssignment() : null,
) {
  const batch = readManifest(join(source, 'manifest.json'));
  if (batch.version !== VERSION) throw new Error(`version muss ${VERSION} sein`);
  mkdirSync(dir, { recursive: true });
  const manifestFile = join(dir, 'manifest.json');
  const previous = existsSync(manifestFile) ? readManifest(manifestFile) : {};
  const clips = Object.fromEntries(
    Object.entries(previous.clips ?? {}).filter(
      ([id, entry]) =>
        prefix(entry) === id && !batch.clips[id] && (!assignment || assignment[id]?.legacy),
    ),
  );
  for (const [id, entry] of Object.entries(batch.clips)) {
    if (!SHARED_CLIP.test(prefix(entry))) continue;
    if (assignment && !assignment[id]?.motion) continue;
    for (const field of ['webm', 'video', 'poster']) {
      if (!existsSync(join(dir, entry[field])))
        writeFileSync(join(dir, entry[field]), readFileSync(join(source, entry[field])));
    }
    clips[id] = entry;
  }
  removeUnused(dir, clips);
  return writeManifest(dir, clips);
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
