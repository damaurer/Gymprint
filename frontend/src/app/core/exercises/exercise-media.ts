/**
 * Animationen der Übungen (ADR 0118): eigene Renderings mit Blender (`tools/animation`) unter `/exercise-media/`, je
 * Übung ein Clip, der genau ihrem Ausführungstext folgt. Die Clips des Grundbestands kommen mit der App, Clips später
 * hinzugekommener Übungen vom Volume des Servers, der beide Manifeste zusammenführt. Ohne Clip keine Ersatzanimation:
 * die Ansicht sagt, dass die Animation folgt. Dateinamen tragen eine Inhaltsprüfsumme und ändern sich mit jedem neuen Rendering. Format in
 * `docs/formate/uebungsmedien.schema.json`, Prüfung in `tools/exercise-media.test.mjs`.
 */

/** Ordner der Medien; der Service Worker speichert alles darunter für offline (`gp-exercise-media`). */
export const EXERCISE_MEDIA_BASE = '/exercise-media/';
export const EXERCISE_MEDIA_MANIFEST = EXERCISE_MEDIA_BASE + 'manifest.json';

/** Clip im Manifest; Übungen mit gleicher Bewegung, gleichem Gerät und gleichen Muskeln teilen sich die Dateien. */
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

/** Manifest (Version 2): `clips` je Übung (Slug). Ältere Felder (`patterns`, `equipmentClasses`) gelten nicht mehr. */
export interface ExerciseMediaManifest {
  readonly version: number;
  readonly clips: Readonly<Record<string, ExerciseMediaEntry>>;
}

/** Was eine Übung zur Wahl ihres Clips beiträgt; eigene Übungen haben keinen Slug und damit keinen Clip. */
export interface ExerciseMediaSubject {
  readonly slug?: string | null;
}

/** Adressen der Medien einer Übung. */
export interface ExerciseMedia {
  readonly webm: string;
  readonly video: string;
  readonly poster: string;
  readonly durationMs: number;
}

/**
 * Medien einer Übung: nur ihr eigener Clip über den Slug. Ohne Clip `null`, nie eine Animation einer anderen Übung oder
 * eines Bewegungsmusters, denn jede Animation muss dem Ausführungstext der Übung gleichen.
 */
export function mediaFor(
  manifest: ExerciseMediaManifest | null,
  subject: ExerciseMediaSubject | null | undefined,
): ExerciseMedia | null {
  const clips = manifest?.clips;
  const entry =
    clips && subject?.slug && Object.hasOwn(clips, subject.slug) ? clips[subject.slug] : undefined;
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
  if (candidate.version !== 2) return null;
  if (!isRecord(candidate.clips)) return null;
  return { version: 2, clips: candidate.clips };
}

function isRecord<T>(value: T | undefined): value is T {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}
