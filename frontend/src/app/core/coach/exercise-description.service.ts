import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

/** Angaben für eine Beschreibung; nur Name und normierte Werte, nie Inhalte der Person. */
export interface ExerciseDescriptionRequest {
  readonly name: string;
  readonly muscleGroups: readonly string[];
  readonly equipment: string | null;
  readonly language: 'de' | 'en';
}

/** Ergebnis: Vorschlag oder Grund (Übersetzungsschlüssel im Bereich `exercises`). */
export type ExerciseDescriptionResult =
  | { readonly description: string }
  | { readonly error: 'offline' | 'quota' | 'unavailable' | 'failed' };

/**
 * „Beschreibung generieren“ im Formular eigener Übungen (#102, FA-EXER-15): ein Aufruf
 * `POST /api/ai/exercise-description` über den KI-Trainer, der Text ist nur ein Vorschlag. Zählt zum Tageskontingent.
 */
@Injectable({ providedIn: 'root' })
export class ExerciseDescriptionService {
  private readonly http = inject(HttpClient);

  async describe(request: ExerciseDescriptionRequest): Promise<ExerciseDescriptionResult> {
    try {
      const response = await firstValueFrom(
        this.http.post<{ description: string }>('/api/ai/exercise-description', request),
      );
      return response.description?.trim()
        ? { description: response.description.trim() }
        : { error: 'failed' };
    } catch (error) {
      if (error instanceof HttpErrorResponse) {
        if (error.status === 0) return { error: 'offline' };
        if (error.status === 429) return { error: 'quota' };
        if (error.status === 503 || error.status === 403) return { error: 'unavailable' };
      }
      return { error: 'failed' };
    }
  }
}
