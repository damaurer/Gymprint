import { DIALOG_DATA } from '@angular/cdk/dialog';
import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Card } from '../../shared/ui/card/card';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { OriginBadge } from './origin-badge';

/** Daten, wenn das Detail als Sheet geöffnet ist (Smartphone). */
export interface ExerciseDetailData {
  readonly id: string;
}

/** Bis zu zwei Muskelgruppen einer Übung als Text, Hauptmuskel zuerst (Zeilen der Liste, Untertitel im Detail). */
export function muscleText(translate: TranslateService, exercise: LibraryExercise): string {
  return exercise.muscleGroups
    .slice(0, 2)
    .map((muscle) => translate.instant(`exercises.value.muscleGroup.${muscle}`) as string)
    .join(', ');
}

/** Lizenzwert für eigenen Bestand in Datei und Datenbank. */
const OWN_LICENSE = 'eigen';

/**
 * Bildschirm `UebungDetail` (#55, docs/04 §5.9): Name, Kennzeichen, Ausführung in der App-Sprache mit Rückfall auf
 * die andere Sprache, Muskelgruppen (Hauptmuskel hervorgehoben), Angaben, Herkunft, Prüfstatus, Quelle und Lizenz.
 * Auf dem Smartphone als Sheet über der Liste, ab Tablet rechts neben der Liste (eigene Route `/exercises/:id`).
 * Liest aus dem Spiegel; fehlt die Übung dort, fragt es den Server.
 */
@Component({
  selector: 'gp-exercise-detail',
  imports: [Card, OriginBadge, RouterLink, Skeleton, TranslatePipe],
  template: `
    @if (exercise(); as e) {
      <article class="detail" data-testid="exercise-detail">
        <header class="head">
          <h2 class="name">{{ name(e) }}</h2>
          <gp-origin-badge [exercise]="e" />
        </header>
        <p class="sub">
          {{ muscles(e) }} · {{ 'exercises.value.equipment.' + e.equipment | translate }}
        </p>
        @if (lang() === 'de' && e.nameDeTranslated) {
          <p class="hint">{{ 'exercises.detail.nameTranslated' | translate }}</p>
        }
        @if (otherNames(e).length > 0) {
          <p class="hint">
            {{ 'exercises.detail.otherNames' | translate }}:
            <span [attr.lang]="lang() === 'de' ? 'en' : null">{{ otherNames(e).join(', ') }}</span>
          </p>
        }
        @if (!e.active || e.reviewStatus === 'merged' || e.reviewStatus === 'rejected') {
          <p class="notice" role="note">
            {{ 'exercises.detail.inactive' | translate }}
            @if (e.mergedIntoId; as target) {
              <a [routerLink]="['/exercises', target]">{{
                'exercises.detail.mergedLink' | translate
              }}</a>
            }
          </p>
        }

        <section class="section" aria-labelledby="exercise-description">
          <h3 id="exercise-description" class="label">
            {{ 'exercises.detail.description' | translate }}
          </h3>
          @if (description(e); as text) {
            @if (text.fallback) {
              <p class="hint">{{ 'exercises.detail.descriptionOther' | translate }}</p>
            }
            <p class="text" [attr.lang]="text.fallback ? text.lang : null">{{ text.value }}</p>
          } @else {
            <p class="hint">{{ 'exercises.detail.descriptionMissing' | translate }}</p>
          }
        </section>

        <section class="section" aria-labelledby="exercise-muscles">
          <h3 id="exercise-muscles" class="label">
            {{ 'exercises.detail.muscles' | translate }}
          </h3>
          <ul class="muscles" role="list">
            @for (muscle of e.muscleGroups; track muscle; let first = $first) {
              <li class="muscle" [class.primary]="first">
                {{ 'exercises.value.muscleGroup.' + muscle | translate }}
                @if (first) {
                  <span class="tag">{{ 'exercises.detail.primary' | translate }}</span>
                }
              </li>
            }
          </ul>
        </section>

        <!-- Übungseinstellungen (#71) und Verlauf mit „Zuletzt“ und „Bestes Set“ (#79) kommen hier hinzu. -->

        <section class="section" aria-labelledby="exercise-facts">
          <h3 id="exercise-facts" class="label">{{ 'exercises.detail.facts' | translate }}</h3>
          <gp-card>
            <dl class="facts">
              <div>
                <dt>{{ 'exercises.detail.equipment' | translate }}</dt>
                <dd>{{ 'exercises.value.equipment.' + e.equipment | translate }}</dd>
              </div>
              <div>
                <dt>{{ 'exercises.detail.movementPattern' | translate }}</dt>
                <dd>{{ 'exercises.value.movementPattern.' + e.movementPattern | translate }}</dd>
              </div>
              <div>
                <dt>{{ 'exercises.detail.category' | translate }}</dt>
                <dd>{{ 'exercises.value.category.' + e.category | translate }}</dd>
              </div>
              <div>
                <dt>{{ 'exercises.detail.difficulty' | translate }}</dt>
                <dd>
                  {{
                    (e.difficulty
                      ? 'exercises.value.difficulty.' + e.difficulty
                      : 'exercises.detail.difficultyUnknown'
                    ) | translate
                  }}
                </dd>
              </div>
              <div>
                <dt>{{ 'exercises.detail.tracking' | translate }}</dt>
                <dd>
                  @for (type of e.trackingTypes; track type; let last = $last) {
                    @if (type === e.defaultTrackingType) {
                      {{
                        'exercises.detail.trackingDefault'
                          | translate: { name: 'exercises.value.trackingType.' + type | translate }
                      }}
                    } @else {
                      {{ 'exercises.value.trackingType.' + type | translate }}
                    }
                    @if (!last) {
                      <br />
                    }
                  }
                </dd>
              </div>
              @if (e.unilateral) {
                <div>
                  <dt>{{ 'exercises.detail.unilateral' | translate }}</dt>
                  <dd>{{ 'exercises.detail.unilateralYes' | translate }}</dd>
                </div>
              }
            </dl>
          </gp-card>
        </section>

        <section class="section" aria-labelledby="exercise-origin">
          <h3 id="exercise-origin" class="label">{{ 'exercises.detail.origin' | translate }}</h3>
          <gp-card>
            <dl class="facts">
              <div>
                <dt>{{ 'exercises.detail.originLabel' | translate }}</dt>
                <dd>
                  {{ 'exercises.detail.originValue.' + e.origin | translate }} ·
                  {{ 'exercises.detail.review.' + e.reviewStatus | translate }}
                </dd>
              </div>
              @if (e.source) {
                <div>
                  <dt>{{ 'exercises.detail.source' | translate }}</dt>
                  <dd>{{ sourceName(e.source) | translate }}</dd>
                </div>
              }
              @if (e.license) {
                <div>
                  <dt>{{ 'exercises.detail.license' | translate }}</dt>
                  <dd>
                    {{
                      e.license === ownLicense
                        ? ('exercises.detail.licenseOwn' | translate)
                        : e.license
                    }}
                    @if (e.licenseAuthor) {
                      <br />
                      {{
                        'exercises.detail.licenseAuthor' | translate: { author: e.licenseAuthor }
                      }}
                    }
                  </dd>
                </div>
              }
            </dl>
          </gp-card>
        </section>
      </article>
    } @else if (state() === 'loading') {
      <div class="loading" aria-busy="true">
        <span class="gp-sr-only">{{ 'exercises.library.loading' | translate }}</span>
        <gp-skeleton class="title" />
        <gp-skeleton class="card" />
      </div>
    } @else {
      <p class="missing" role="status" data-testid="exercise-missing">
        {{
          (state() === 'notMirrored' ? 'exercises.detail.notMirrored' : 'exercises.detail.notFound')
            | translate
        }}
      </p>
    }
  `,
  styles: `
    :host {
      display: block;
    }

    .detail,
    .loading {
      display: grid;
      gap: var(--gp-space-4);
    }

    .head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: var(--gp-space-3);
    }

    .name {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .sub {
      margin-top: calc(-1 * var(--gp-space-2));
      color: var(--gp-color-text-secondary);
    }

    .hint,
    .missing {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .notice {
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background:
        linear-gradient(var(--gp-color-notice-tint), var(--gp-color-notice-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-notice-text);
    }

    .notice a {
      color: inherit;
    }

    .section {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .text {
      white-space: pre-line;
    }

    .muscles {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .muscle {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      padding: var(--gp-space-1) var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-full);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .muscle.primary {
      border-color: var(--gp-color-action);
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-action-text);
      font-weight: 700;
    }

    .tag {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .facts {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
    }

    .facts div {
      display: grid;
      gap: 2px;
    }

    dt {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    dd {
      margin: 0;
    }

    .loading .title {
      height: 32px;
    }

    .loading .card {
      height: 160px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseDetail {
  private readonly library = inject(ExerciseLibraryService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly translate = inject(TranslateService);
  protected readonly lang = inject(PreferencesService).language;
  private readonly data = inject<ExerciseDetailData | null>(DIALOG_DATA, { optional: true });

  /** ID aus der Route (`/exercises/:id`); im Sheet kommt sie über die Daten. */
  readonly id = input<string>();
  protected readonly ownLicense = OWN_LICENSE;

  private readonly exerciseId = computed(() => this.id() ?? this.data?.id ?? '');
  private readonly fetched = signal<LibraryExercise | null>(null);
  private readonly fetchState = signal<'idle' | 'loading' | 'failed' | 'missing'>('idle');

  private readonly mirrored = computed(() => {
    const all = this.library.exercises();
    return all === null ? undefined : (all.find((e) => e.id === this.exerciseId()) ?? null);
  });

  protected readonly exercise = computed(() => {
    const fetched = this.fetched();
    return this.mirrored() ?? (fetched?.id === this.exerciseId() ? fetched : null);
  });

  protected readonly state = computed(() => {
    if (this.mirrored() === undefined || this.fetchState() === 'loading') return 'loading';
    if (this.fetchState() === 'failed') return 'notMirrored';
    return 'notFound';
  });

  constructor() {
    // Nicht im Spiegel (z. B. Link auf eine neue Übung vor dem nächsten Abgleich): einmal den Server fragen
    effect(() => {
      const id = this.exerciseId();
      if (this.mirrored() !== null) return;
      untracked(() => void this.load(id));
    });
  }

  protected name(exercise: LibraryExercise): string {
    return this.lang() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  protected muscles(exercise: LibraryExercise): string {
    return muscleText(this.translate, exercise);
  }

  protected otherNames(exercise: LibraryExercise): string[] {
    const other = this.lang() === 'de' ? exercise.nameEn : exercise.nameDe;
    const own = this.name(exercise);
    return [other, ...exercise.aliases].filter(
      (name, index, all) => name && name !== own && all.indexOf(name) === index,
    );
  }

  protected description(
    exercise: LibraryExercise,
  ): { value: string; fallback: boolean; lang: string } | null {
    const de = exercise.descriptionDe?.trim() || null;
    const en = exercise.descriptionEn?.trim() || null;
    if (this.lang() === 'de') {
      if (de) return { value: de, fallback: false, lang: 'de' };
      return en ? { value: en, fallback: true, lang: 'en' } : null;
    }
    if (en) return { value: en, fallback: false, lang: 'en' };
    return de ? { value: de, fallback: true, lang: 'de' } : null;
  }

  protected sourceName(source: string): string {
    return `exercises.source.${source}`;
  }

  private async load(id: string): Promise<void> {
    if (!id || this.connectivity.offline()) {
      this.fetchState.set(id ? 'failed' : 'missing');
      return;
    }
    this.fetchState.set('loading');
    try {
      const exercise = await this.library.fetch(id);
      if (id !== untracked(this.exerciseId)) return;
      this.fetched.set(exercise);
      this.fetchState.set('idle');
    } catch (error) {
      if (id !== untracked(this.exerciseId)) return;
      // Nur 404 heißt „gibt es nicht“; Netz- oder Serverfehler wie offline behandeln
      this.fetchState.set(
        error instanceof HttpErrorResponse && error.status === 404 ? 'missing' : 'failed',
      );
    }
  }
}
