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
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { type LibraryExercise, resolveMergedId } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { ExerciseUse } from '../../core/exercises/own-exercise';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ExerciseProgress } from '../statistics/exercise-progress';
import { ExerciseMediaView } from './exercise-media';
import { MySettings } from './my-settings';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { OriginBadge } from './origin-badge';
import { ProposeSheet, type ProposeSheetData, type ProposeSheetResult } from './propose-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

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
/** Quelle und Lizenz eigener Übungen und Vorschläge von Mitgliedern (#56). */
const MEMBER_LICENSE = 'member';
/** Lizenz einer Übung, die der Trainer aus Webquellen zusammengefasst hat (#102, `Exercise.AGENT_SOURCE`). */
const AGENT_LICENSE = 'agent';

/**
 * Bildschirm `UebungDetail` (#55, docs/04 §5.9): Name, Kennzeichen, Ausführung in der App-Sprache mit Rückfall auf
 * die andere Sprache, Muskelgruppen (Hauptmuskel hervorgehoben), Angaben, Herkunft, Prüfstatus, Quelle und Lizenz.
 * Auf dem Smartphone als Sheet über der Liste, ab Tablet rechts neben der Liste (eigene Route `/exercises/:id`).
 * Liest aus dem Spiegel; fehlt die Übung dort, fragt es den Server.
 */
@Component({
  selector: 'gp-exercise-detail',
  imports: [
    Button,
    Card,
    ExerciseMediaView,
    ExerciseProgress,
    MySettings,
    OnlineOnly,
    OriginBadge,
    RouterLink,
    Skeleton,
    TranslatePipe,
  ],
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
            @if (mergedTarget(); as target) {
              <a [routerLink]="['/exercises', target]">{{
                'exercises.detail.mergedLink' | translate
              }}</a>
            }
          </p>
        }

        @if (own() && e.visibility === 'public') {
          <p class="notice" role="note" data-testid="exercise-proposed">
            {{
              (e.origin === 'agent'
                ? 'exercises.detail.proposedByCoach'
                : 'exercises.detail.proposedByYou'
              ) | translate
            }}
          </p>
        }
        @if (uses(); as list) {
          <p class="notice" role="alert" data-testid="exercise-in-use">
            {{ 'exercises.detail.inUse' | translate: { uses: usesText(list) } }}
          </p>
        }
        <div class="actions" data-testid="exercise-actions">
          @if (own() && e.visibility === 'private') {
            <button gpButton="secondary" type="button" (click)="edit(e)">
              {{ 'exercises.detail.edit' | translate }}
            </button>
            <button gpButton="secondary" gpOnlineOnly type="button" (click)="propose(e)">
              {{ 'exercises.detail.propose' | translate }}
            </button>
            <button gpButton="danger" type="button" [disabled]="busy()" (click)="remove(e)">
              {{ 'exercises.detail.delete' | translate }}
            </button>
          } @else {
            <button gpButton="secondary" type="button" (click)="copy(e)">
              {{ 'exercises.detail.copy' | translate }}
            </button>
          }
        </div>

        <section class="section" aria-labelledby="exercise-description">
          <h3 id="exercise-description" class="label">
            {{ 'exercises.detail.description' | translate }}
          </h3>
          <!-- Animation aus der Blender-Pipeline (ADR 0118), sonst ein kurzer Hinweis -->
          <gp-exercise-media [slug]="e.slug" [name]="name(e)" />
          @if (description(e); as text) {
            @if (text.fallback) {
              <p class="hint">{{ 'exercises.detail.descriptionOther' | translate }}</p>
            }
            <p class="text" [attr.lang]="text.fallback ? text.lang : null">{{ text.value }}</p>
            @if (text.note) {
              <!-- Ungeprüfter Text des Trainers (#104), bis die Administration ihn freigibt -->
              <p class="hint" data-testid="description-note">
                {{ 'exercises.detail.descriptionNote.' + text.note | translate }}
              </p>
            }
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

        <!-- Übungseinstellungen (#71); darunter der Verlauf (#79, kompakt mit „Zuletzt“ und „Bestwert“). -->
        @if (!e.mergedIntoId) {
          <gp-my-settings
            [exercise]="{
              id: e.id,
              name: name(e),
              defaultTrackingType: e.defaultTrackingType,
              trackingTypes: e.trackingTypes,
            }"
          />
        }

        @if (!e.mergedIntoId) {
          <section class="section" aria-labelledby="exercise-progress">
            <h3 id="exercise-progress" class="label">
              {{ 'statistics.progress.title' | translate }}
            </h3>
            <gp-card>
              <gp-exercise-progress mode="compact" [exerciseId]="e.id" />
            </gp-card>
          </section>
        }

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
                    @if (e.license === ownLicense) {
                      {{ 'exercises.detail.licenseOwn' | translate }}
                    } @else if (e.license === memberLicense) {
                      {{ 'exercises.detail.licenseMember' | translate }}
                    } @else if (e.license === agentLicense) {
                      {{ 'exercises.detail.licenseAgent' | translate }}
                    } @else {
                      {{ e.license }}
                    }
                    @if (e.licenseAuthor) {
                      <br />
                      {{
                        'exercises.detail.licenseAuthor' | translate: { author: e.licenseAuthor }
                      }}
                    }
                  </dd>
                </div>
              }
              @if (e.sourceLinks?.length) {
                <div>
                  <dt>{{ 'exercises.detail.sourceLinks' | translate }}</dt>
                  <dd>
                    <ul class="links" role="list" data-testid="exercise-source-links">
                      @for (link of e.sourceLinks; track link) {
                        <li>
                          <a [href]="link" target="_blank" rel="noopener noreferrer nofollow">{{
                            host(link)
                          }}</a>
                        </li>
                      }
                    </ul>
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

    .actions {
      display: flex;
      flex-wrap: wrap;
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

    .links {
      display: flex;
      flex-direction: column;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
      overflow-wrap: anywhere;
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
  private readonly data = inject<ExerciseDetailData | null>(SHEET_DATA, { optional: true });
  private readonly sheetRef = inject(SheetRef, { optional: true });
  private readonly own$ = inject(OwnExerciseService);
  private readonly router = inject(Router);
  private readonly confirm = inject(ConfirmService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);

  /** ID aus der Route (`/exercises/:id`); im Sheet kommt sie über die Daten. */
  readonly id = input<string>();
  protected readonly ownLicense = OWN_LICENSE;
  protected readonly memberLicense = MEMBER_LICENSE;
  protected readonly agentLicense = AGENT_LICENSE;
  protected readonly busy = signal(false);
  /** Verwendungen nach einem abgewiesenen Löschen (FA-EXER-06). */
  protected readonly uses = signal<readonly ExerciseUse[] | null>(null);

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

  /** Ziel einer zusammengeführten Übung, auch über ältere Zusammenführungen hinweg (#57). */
  protected readonly mergedTarget = computed(() => {
    const exercise = this.exercise();
    if (!exercise?.mergedIntoId) return null;
    const byId = new Map((this.library.exercises() ?? []).map((e) => [e.id, e]));
    return resolveMergedId(exercise.id, byId.set(exercise.id, exercise));
  });

  /** Eigene Übung der Person (auch vorgeschlagen): Sie steht in ihrer Tabelle `exercise`. */
  protected readonly own = computed(() => this.library.ownIds().has(this.exerciseId()));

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

  /**
   * Text in der Sprache der Oberfläche, sonst der der anderen (`fallback`). `note` nennt einen automatischen,
   * ungeprüften Text des Trainers (#104): „Automatisch übersetzt“ bzw. „Vom Trainer verfasst“.
   */
  protected description(exercise: LibraryExercise): {
    value: string;
    fallback: boolean;
    lang: string;
    note: 'translated' | 'generated' | null;
  } | null {
    const de = exercise.descriptionDe?.trim() || null;
    const en = exercise.descriptionEn?.trim() || null;
    const shown = (lang: 'de' | 'en', value: string, fallback: boolean) => ({
      value,
      fallback,
      lang,
      note: descriptionNote(exercise, lang),
    });
    if (this.lang() === 'de') {
      if (de) return shown('de', de, false);
      return en ? shown('en', en, true) : null;
    }
    if (en) return shown('en', en, false);
    return de ? shown('de', de, true) : null;
  }

  protected usesText(uses: readonly ExerciseUse[]): string {
    return uses
      .map((use) => {
        const area = this.translate.instant(`exercises.usage.${use.area}`) as string;
        return use.names.length > 0 ? `${area}: ${use.names.join(', ')}` : area;
      })
      .join('; ');
  }

  protected edit(exercise: LibraryExercise): void {
    this.go(['/exercises', exercise.id, 'edit']);
  }

  /** Als eigene Variante kopieren (FA-EXER-07): Formular mit allen Angaben vorbelegt. */
  protected copy(exercise: LibraryExercise): void {
    this.go(['/exercises', 'new'], { copy: exercise.id });
  }

  protected async remove(exercise: LibraryExercise): Promise<void> {
    const confirmed = await this.confirm.confirm({
      title: this.translate.instant('exercises.detail.deleteTitle'),
      message: this.translate.instant('exercises.detail.deleteText', { name: this.name(exercise) }),
      confirmLabel: this.translate.instant('exercises.detail.delete'),
      danger: true,
    });
    if (!confirmed) return;
    this.busy.set(true);
    try {
      const result = await this.own$.remove(exercise.id);
      if (!result.removed) {
        this.uses.set(result.uses);
        return;
      }
      this.toasts.show(this.translate.instant('exercises.detail.deleted'));
      this.go(['/exercises']);
    } finally {
      this.busy.set(false);
    }
  }

  protected async propose(exercise: LibraryExercise): Promise<void> {
    const handle = this.sheets.open<ProposeSheetResult, ProposeSheetData>(ProposeSheet, {
      label: this.translate.instant('exercises.propose.title'),
      data: { id: exercise.id, name: this.name(exercise) },
    });
    const result = await handle.result;
    if (result?.kind === 'proposed') {
      this.toasts.show(this.translate.instant('exercises.propose.done'));
    } else if (result?.kind === 'use') {
      this.go(['/exercises', result.id]);
    }
  }

  /** Im Sheet (Smartphone) erst schließen, dann navigieren. */
  private go(commands: unknown[], queryParams?: Record<string, string>): void {
    this.sheetRef?.close();
    void this.router.navigate(commands, { queryParams });
  }

  /** Quelle als Name des Hosts, die volle Adresse steht im Link (#102). */
  protected host(link: string): string {
    try {
      return new URL(link).hostname.replace(/^www\./, '');
    } catch {
      return link;
    }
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

/** Hinweis zu einem automatischen Text, solange die Administration ihn nicht geprüft hat (#104). */
export function descriptionNote(
  exercise: LibraryExercise,
  lang: 'de' | 'en',
): 'translated' | 'generated' | null {
  const origin = lang === 'de' ? exercise.descriptionDeOrigin : exercise.descriptionEnOrigin;
  const reviewed = lang === 'de' ? exercise.descriptionDeReviewed : exercise.descriptionEnReviewed;
  if (reviewed) return null;
  return origin === 'translated' || origin === 'generated' ? origin : null;
}
