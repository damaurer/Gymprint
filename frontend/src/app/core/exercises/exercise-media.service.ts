import { HttpClient } from '@angular/common/http';
import { DOCUMENT, Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { PreferencesService } from '../preferences/preferences.service';
import {
  EXERCISE_MEDIA_MANIFEST,
  type ExerciseMedia,
  type ExerciseMediaManifest,
  type ExerciseMediaSubject,
  autoplayAllowed,
  mediaFor,
  parseManifest,
} from './exercise-media';

/** `navigator.connection` mit `saveData` (Network Information API, nicht überall vorhanden). */
interface NavigatorWithConnection {
  readonly connection?: { readonly saveData?: boolean };
}

/**
 * Animationen der Übungen im Client (ADR 0118): lädt das Manifest einmal beim ersten Bedarf (der Service Worker hält
 * es offline bereit) und sagt, ob Clips von selbst starten dürfen. Medien nur über diesen Dienst und `gp-exercise-media`.
 */
@Injectable({ providedIn: 'root' })
export class ExerciseMediaService {
  private readonly http = inject(HttpClient);
  private readonly preferences = inject(PreferencesService);
  private readonly window = inject(DOCUMENT).defaultView;

  private readonly manifestState = signal<ExerciseMediaManifest | null>(null);
  private readonly loadedState = signal(false);
  private loading: Promise<void> | null = null;

  /** Ob das Manifest geladen ist (oder feststeht, dass keines da ist). */
  readonly loaded = this.loadedState.asReadonly();

  /** „Bewegung reduzieren“ aus den Einstellungen oder dem System. */
  readonly reducedMotion = computed(
    () => this.preferences.reduceMotion() || this.matches('(prefers-reduced-motion: reduce)'),
  );

  /** Medien einer Übung (eigener Clip oder Musterclip); lädt beim ersten Aufruf das Manifest. */
  media(subject: ExerciseMediaSubject | null | undefined): ExerciseMedia | null {
    this.ensureLoaded();
    return mediaFor(this.manifestState(), subject);
  }

  /** Ob Clips von selbst starten dürfen. */
  autoplay(): boolean {
    const saveData =
      (this.window?.navigator as NavigatorWithConnection | undefined)?.connection?.saveData ===
      true;
    return autoplayAllowed({ reduceMotion: this.reducedMotion(), saveData });
  }

  private ensureLoaded(): void {
    if (this.loading) return;
    this.loading = firstValueFrom(this.http.get<unknown>(EXERCISE_MEDIA_MANIFEST)).then(
      (value) => {
        this.manifestState.set(parseManifest(value));
        this.loadedState.set(true);
      },
      // Offline ohne gespeichertes Manifest oder Fehler: Platzhalter bis zum nächsten Start der App
      () => this.loadedState.set(true),
    );
  }

  private matches(query: string): boolean {
    return this.window?.matchMedia?.(query).matches ?? false;
  }
}
