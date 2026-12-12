/**
 * Animationen der Übungen (ADR 0118): eigene Renderings mit Blender (`tools/animation`), ausgeliefert mit der App
 * unter `/exercise-media/`. Das Manifest ordnet Übungen über ihren Slug (`ex-squat`) Clip und Standbild zu; Dateinamen
 * tragen eine Inhaltsprüfsumme und ändern sich mit jedem neuen Rendering. Format in
 * `docs/formate/uebungsmedien.schema.json`, Prüfung in `tools/exercise-media.test.mjs`.
 */

/** Ordner der Medien; der Service Worker speichert alles darunter für offline (`gp-exercise-media`). */
export const EXERCISE_MEDIA_BASE = '/exercise-media/';
export const EXERCISE_MEDIA_MANIFEST = EXERCISE_MEDIA_BASE + 'manifest.json';

/** Eintrag einer Übung im Manifest. */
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

export interface ExerciseMediaManifest {
  readonly version: number;
  readonly exercises: Readonly<Record<string, ExerciseMediaEntry>>;
}

/** Adressen der Medien einer Übung. */
export interface ExerciseMedia {
  readonly webm: string;
  readonly video: string;
  readonly poster: string;
  readonly durationMs: number;
}

/** Medien einer Übung über ihren Slug; eigene Übungen und Kopien haben keine. */
export function mediaFor(
  manifest: ExerciseMediaManifest | null,
  slug: string | null | undefined,
): ExerciseMedia | null {
  const entry = slug ? manifest?.exercises[slug] : undefined;
  if (!entry) return null;
  return {
    webm: EXERCISE_MEDIA_BASE + entry.webm,
    video: EXERCISE_MEDIA_BASE + entry.video,
    poster: EXERCISE_MEDIA_BASE + entry.poster,
    durationMs: entry.durationMs,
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
  if (typeof candidate.version !== 'number' || !candidate.exercises) return null;
  if (typeof candidate.exercises !== 'object') return null;
  return candidate as ExerciseMediaManifest;
}
