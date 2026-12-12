/**
 * Animationen der Übungen (ADR 0118): eigene Renderings mit Blender (`tools/animation`) unter `/exercise-media/`:
 * Musterclips je Bewegungsmuster und Kernübungen kommen mit der App, Clips je Übung vom Volume des Servers, der beide
 * Manifeste zusammenführt. Dateinamen tragen eine Inhaltsprüfsumme und ändern sich mit jedem neuen Rendering. Format in
 * `docs/formate/uebungsmedien.schema.json`, Prüfung in `tools/exercise-media.test.mjs`.
 */

/** Ordner der Medien; der Service Worker speichert alles darunter für offline (`gp-exercise-media`). */
export const EXERCISE_MEDIA_BASE = '/exercise-media/';
export const EXERCISE_MEDIA_MANIFEST = EXERCISE_MEDIA_BASE + 'manifest.json';

/** Clip im Manifest (Übung oder Musterclip). */
export interface ExerciseMediaEntry {
  /** VP9 in WebM, erste Quelle. */
  readonly webm: string;
  /** H.264 in MP4 als Rückfall; beide quadratisch, stumm, als Endlosschleife gedacht. */
  readonly video: string;
  /** Standbild aus der Arbeitsphase (WebP), Platzhalter beim Laden und bei „Bewegung reduzieren“. */
  readonly poster: string;
  readonly bytes: number;
  readonly durationMs: number;
  readonly size: number;
}

/**
 * Manifest (Version 2): `clips` je Übung (Slug) oder Musterclip (`pattern-…`); `patterns` ordnet jedem
 * Bewegungsmuster einen Clip zu (`default`, abweichend je Gerät oder Geräteklasse aus `equipmentClasses`).
 */
export interface ExerciseMediaManifest {
  readonly version: number;
  readonly clips: Readonly<Record<string, ExerciseMediaEntry>>;
  readonly patterns: Readonly<Record<string, Readonly<Record<string, string>>>>;
  readonly equipmentClasses: Readonly<Record<string, string>>;
}

/** Was eine Übung zur Wahl ihres Clips beiträgt; eigene Übungen haben keinen Slug. */
export interface ExerciseMediaSubject {
  readonly slug?: string | null;
  readonly movementPattern?: string | null;
  readonly equipment?: string | null;
}

/** Adressen der Medien einer Übung; `pattern` = Bewegung der Mustervorlage statt eigener Animation. */
export interface ExerciseMedia {
  readonly webm: string;
  readonly video: string;
  readonly poster: string;
  readonly durationMs: number;
  readonly pattern: boolean;
}

/**
 * Medien einer Übung: eigener Clip über den Slug, sonst der Musterclip ihres Bewegungsmusters (passend zum Gerät, zur
 * Geräteklasse oder `default`). Damit hat jede Übung mit Bewegungsmuster eine Vorschau, auch eigene und neue.
 */
export function mediaFor(
  manifest: ExerciseMediaManifest | null,
  subject: ExerciseMediaSubject | null | undefined,
): ExerciseMedia | null {
  if (!manifest || !subject) return null;
  const own = subject.slug ? manifest.clips[subject.slug] : undefined;
  // Clips des Render-Dienstes (`auto-…`) zeigen die Mustervorlage mit den Muskeln der Übung
  if (own) return media(own, own.webm.startsWith('auto-'));
  const variants = subject.movementPattern ? manifest.patterns[subject.movementPattern] : undefined;
  if (!variants) return null;
  const equipment = subject.equipment ?? '';
  const id =
    variants[equipment] ??
    variants[manifest.equipmentClasses[equipment] ?? ''] ??
    variants['default'];
  const entry = id ? manifest.clips[id] : undefined;
  return entry ? media(entry, true) : null;
}

function media(entry: ExerciseMediaEntry, pattern: boolean): ExerciseMedia {
  return {
    webm: EXERCISE_MEDIA_BASE + entry.webm,
    video: EXERCISE_MEDIA_BASE + entry.video,
    poster: EXERCISE_MEDIA_BASE + entry.poster,
    durationMs: entry.durationMs,
    pattern,
  };
}

/** Ob ein Clip von selbst startet: nicht bei „Bewegung reduzieren“ und nicht bei „Datensparmodus“ (`Save-Data`). */
export function autoplayAllowed(options: { reduceMotion: boolean; saveData: boolean }): boolean {
  return !options.reduceMotion && !options.saveData;
}

/** Prüft ein geladenes Manifest grob; ein unbrauchbares gilt wie keines. */
export function parseManifest(value: unknown): ExerciseMediaManifest | null {
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<ExerciseMediaManifest>;
  if (candidate.version !== 2) return null;
  if (!isRecord(candidate.clips)) return null;
  return {
    version: 2,
    clips: candidate.clips,
    patterns: isRecord(candidate.patterns) ? candidate.patterns : {},
    equipmentClasses: isRecord(candidate.equipmentClasses) ? candidate.equipmentClasses : {},
  };
}

function isRecord<T>(value: T | undefined): value is T {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}
