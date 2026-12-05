import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { type LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { RelativeTimePipe } from '../../core/format/format.pipes';
import { FormatService } from '../../core/format/format.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { OriginBadge } from '../exercises/origin-badge';
import { AdminApi, type EquipmentReviewItem, ReviewItem } from './admin-api';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import { AdminCatalogReview } from './catalog-review';
import { AdminDescriptionReview } from './description-review';
import {
  EquipmentModelSheet,
  type EquipmentModelSheetData,
  type EquipmentModelSheetResult,
  type EquipmentPick,
  type EquipmentPickData,
  EquipmentPickSheet,
  rangeText,
} from './equipment-sheets';
import { ExerciseEditData, ExerciseEditResult, ExerciseEditSheet } from './exercise-edit-sheet';
import { MergeSheet, MergeSheetData } from './merge-sheet';

type KindFilter = 'all' | 'exercise' | 'equipment' | 'catalog' | 'descriptions';
type AgeFilter = 'all' | 'day' | 'week' | 'month';

const AGE_DAYS: Record<AgeFilter, number> = { all: 0, day: 1, week: 7, month: 30 };
const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * Prüfliste der Administration (#57, FA-ADM-01, Benutzerhandbuch 12.1, Artboard `Admin`): Vorschläge von Mitgliedern
 * und vom Trainer, häufig verwendete zuerst. Je Eintrag Freigeben, Verwerfen, Korrigieren und Zusammenführen mit einer
 * vorhandenen Übung. Neue Gerätedatensätze (#90) mit Vorschlag und Grund (ähnliche Datensätze): Freigeben, Korrigieren,
 * Zusammenführen, Verwerfen. Prüfpunkte der Herstellerabfrage (#134) als eigene Art mit Filtern nach Quelle und
 * Abfrage (`?source=…&run=…` wählt sie vor). Filter nach Art und Alter. Alles nur online.
 */
@Component({
  selector: 'gp-admin-review',
  imports: [
    AdminCatalogReview,
    AdminDescriptionReview,
    AdminPage,
    Button,
    Card,
    Field,
    Input,
    OriginBadge,
    RelativeTimePipe,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.review.title' | translate"
      [description]="'admin.review.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <div class="filters">
        <gp-field [label]="'admin.review.kind' | translate">
          <select gpInput (change)="kind.set($any($event.target).value)">
            <option value="all" [selected]="kind() === 'all'">
              {{ 'admin.review.kinds.all' | translate }}
            </option>
            <option value="exercise" [selected]="kind() === 'exercise'">
              {{ 'admin.review.kinds.exercise' | translate }}
            </option>
            <option value="equipment" [selected]="kind() === 'equipment'">
              {{ 'admin.review.kinds.equipment' | translate }}
            </option>
            <option value="catalog" [selected]="kind() === 'catalog'">
              {{ 'admin.review.kinds.catalog' | translate }}
            </option>
            <option value="descriptions" [selected]="kind() === 'descriptions'">
              {{ 'admin.review.kinds.descriptions' | translate }}
            </option>
          </select>
        </gp-field>
        <gp-field [label]="'admin.review.age' | translate">
          <select gpInput (change)="age.set($any($event.target).value)">
            @for (option of ages; track option) {
              <option [value]="option" [selected]="age() === option">
                {{ 'admin.review.ages.' + option | translate }}
              </option>
            }
          </select>
        </gp-field>
      </div>

      <ul class="list" role="list" [attr.aria-label]="'admin.review.list' | translate">
        @for (entry of visible(); track entry.item.exercise.id) {
          <li>
            <gp-card class="entry" data-testid="review-item">
              <div class="head">
                <h3 class="name">{{ name(entry.item.exercise) }}</h3>
                <gp-origin-badge [exercise]="entry.item.exercise" />
              </div>
              <p class="meta">
                {{ 'admin.review.kindOf.' + entry.item.exercise.origin | translate }}
                @if (entry.item.proposedAt) {
                  · {{ entry.item.proposedAt | gpRelative }}
                }
              </p>
              <p class="proposal">
                {{ muscles(entry.item.exercise) }} ·
                {{ 'exercises.value.equipment.' + entry.item.exercise.equipment | translate }} ·
                {{ 'exercises.value.category.' + entry.item.exercise.category | translate }}
              </p>
              @if (entry.item.exercise.sourceLinks?.length) {
                <!-- Vom Trainer aus der Websuche (#102): Quellen zum Prüfen -->
                <div class="sources" data-testid="review-sources">
                  <p class="reason">{{ 'admin.review.webSources' | translate }}</p>
                  <ul role="list">
                    @for (link of entry.item.exercise.sourceLinks; track link) {
                      <li>
                        <a [href]="link" target="_blank" rel="noopener noreferrer nofollow">{{
                          link
                        }}</a>
                      </li>
                    }
                  </ul>
                </div>
              }
              <p class="reason">
                @if (entry.item.uses > 0) {
                  {{ 'admin.review.uses' | translate: { count: entry.item.uses } }}
                } @else {
                  {{ 'admin.review.unused' | translate }}
                }
                @if (entry.similar.length > 0) {
                  · {{ 'admin.review.similar' | translate: { names: similarNames(entry) } }}
                }
              </p>
              <div class="buttons">
                <button gpButton type="button" [disabled]="busy()" (click)="approve(entry)">
                  {{ 'admin.review.approve' | translate }}
                </button>
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="correct(entry)"
                >
                  {{ 'admin.review.correct' | translate }}
                </button>
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="merge(entry)"
                >
                  {{ 'admin.review.merge' | translate }}
                </button>
                <button gpButton="danger" type="button" [disabled]="busy()" (click)="reject(entry)">
                  {{ 'admin.review.reject' | translate }}
                </button>
              </div>
            </gp-card>
          </li>
        }
        @for (entry of visibleEquipment(); track entry.item.model.id) {
          <li>
            <gp-card class="entry" data-testid="review-equipment">
              <div class="head">
                <h3 class="name">{{ entry.item.model.name }}</h3>
              </div>
              <p class="meta">
                {{ 'admin.review.kindOf.equipment' | translate }}
                @if (entry.gym; as gym) {
                  · {{ gym.city ? gym.name + ' · ' + gym.city : gym.name }}
                }
                · {{ entry.item.createdAt | gpRelative }}
              </p>
              <p class="proposal">
                {{ 'gyms.type.' + entry.item.model.typeId | translate }}
                @if (entry.item.model.manufacturerText) {
                  · {{ entry.item.model.manufacturerText }}
                }
                · {{ weights(entry.item.model) }}
              </p>
              <p class="reason">
                {{
                  'admin.equipment.usage'
                    | translate
                      : {
                          gyms: entry.item.model.gymCount,
                          exercises: entry.item.model.exercises.length,
                        }
                }}
                @if (entry.similar.length > 0) {
                  · {{ 'admin.review.similar' | translate: { names: similarEquipment(entry) } }}
                }
              </p>
              <div class="buttons">
                <button
                  gpButton
                  type="button"
                  [disabled]="busy()"
                  (click)="approveEquipment(entry)"
                >
                  {{ 'admin.review.approve' | translate }}
                </button>
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="correctEquipment(entry)"
                >
                  {{ 'admin.review.correct' | translate }}
                </button>
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="mergeEquipment(entry)"
                >
                  {{ 'admin.review.merge' | translate }}
                </button>
                @if (entry.item.equipmentCount === 0) {
                  <button
                    gpButton="danger"
                    type="button"
                    [disabled]="busy()"
                    (click)="discardEquipment(entry)"
                  >
                    {{ 'admin.equipment.discard' | translate }}
                  </button>
                }
              </div>
            </gp-card>
          </li>
        }
      </ul>
      @if (
        kind() !== 'descriptions' &&
        kind() !== 'catalog' &&
        loaded() &&
        visible().length === 0 &&
        visibleEquipment().length === 0
      ) {
        <p class="hint" role="status">{{ 'admin.review.empty' | translate }}</p>
      }
      @if (kind() === 'all' || kind() === 'catalog') {
        <!-- Prüfpunkte der Herstellerabfrage (#134), eigene Filter nach Quelle, Abfrage und Art -->
        <gp-admin-catalog-review [initialSource]="sourceParam()" [initialRun]="runParam()" />
      }
      @if (kind() === 'all' || kind() === 'descriptions') {
        <!-- Automatische Beschreibungen des Grundbestands (#104), ohne Altersfilter -->
        <gp-admin-description-review />
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }

    .list {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      display: grid;
      gap: var(--gp-space-2);
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .name {
      font: var(--gp-text-title-s);
    }

    .sources ul {
      display: grid;
      gap: var(--gp-space-1);
      margin: var(--gp-space-1) 0 0;
      padding: 0;
      list-style: none;
      overflow-wrap: anywhere;
      font: var(--gp-text-body-s);
    }

    .meta,
    .reason {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin-top: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminReview {
  private readonly api = inject(AdminApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly lang = inject(PreferencesService).language;
  private readonly format = inject(FormatService);

  protected readonly ages: readonly AgeFilter[] = ['all', 'day', 'week', 'month'];
  protected readonly items = signal<ReviewItem[]>([]);
  protected readonly equipment = signal<EquipmentReviewItem[]>([]);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private readonly query = toSignal(inject(ActivatedRoute).queryParamMap);
  protected readonly sourceParam = computed(() => this.query()?.get('source') ?? null);
  protected readonly runParam = computed(() => this.query()?.get('run') ?? null);
  protected readonly kind = signal<KindFilter>(
    this.sourceParam() || this.runParam() || this.query()?.get('kind') === 'catalog'
      ? 'catalog'
      : 'all',
  );
  protected readonly age = signal<AgeFilter>('all');

  /** Filter nach Art und Alter; „älter als“ zeigt liegengebliebene Einträge. */
  protected readonly visible = computed(() => {
    const days = AGE_DAYS[this.age()];
    const before = Date.now() - days * DAY_MS;
    return this.items().filter(
      (entry) =>
        (this.kind() === 'all' || entry.kind === this.kind()) &&
        (days === 0 ||
          (entry.item.proposedAt !== null && Date.parse(entry.item.proposedAt) <= before)),
    );
  });

  /** Neue Gerätedatensätze (#90) mit denselben Filtern; Alter ab dem Anlegen. */
  protected readonly visibleEquipment = computed(() => {
    const days = AGE_DAYS[this.age()];
    const before = Date.now() - days * DAY_MS;
    return this.equipment().filter(
      (entry) =>
        (this.kind() === 'all' || this.kind() === 'equipment') &&
        (days === 0 || Date.parse(entry.item.createdAt) <= before),
    );
  });

  constructor() {
    void this.load();
  }

  protected weights(item: {
    weightMin: number | null;
    weightMax: number | null;
    weightStep: number | null;
  }): string {
    return rangeText(item, (kg) => this.format.weight(kg));
  }

  protected similarEquipment(entry: EquipmentReviewItem): string {
    return entry.similar.map((item) => `„${item.name}“`).join(', ');
  }

  protected async approveEquipment(entry: EquipmentReviewItem): Promise<void> {
    await this.run(async () => {
      await this.api.approveEquipment(entry.item);
      this.toast('admin.review.approved');
    });
  }

  protected async correctEquipment(entry: EquipmentReviewItem): Promise<void> {
    const result = await this.sheets.open<EquipmentModelSheetResult, EquipmentModelSheetData>(
      EquipmentModelSheet,
      {
        label: this.translate.instant('admin.equipment.edit.title') as string,
        data: { model: entry.item, approve: true },
      },
    ).result;
    if (!result) return;
    await this.run(async () => {
      await this.api.changeEquipment(entry.item, result.fields, result.removeExerciseIds, true);
      this.toast('admin.review.corrected');
    });
  }

  protected async mergeEquipment(entry: EquipmentReviewItem): Promise<void> {
    const target = await this.sheets.open<EquipmentPick, EquipmentPickData>(EquipmentPickSheet, {
      label: this.translate.instant('admin.equipment.merge.title') as string,
      data: { source: entry.item, similar: entry.similar },
    }).result;
    if (!target) return;
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.review.mergeConfirmTitle') as string,
      message: this.translate.instant('admin.equipment.merge.confirm', {
        source: entry.item.model.name,
        target: target.name,
      }) as string,
      confirmLabel: this.translate.instant('admin.review.merge') as string,
    });
    if (!ok) return;
    await this.run(async () => {
      const result = await this.api.mergeEquipment(entry.item, target.id);
      this.toasts.show(
        this.translate.instant('admin.equipment.merge.done', {
          count: result.reassigned,
        }) as string,
      );
    });
  }

  protected async discardEquipment(entry: EquipmentReviewItem): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.equipment.discardTitle') as string,
      message: this.translate.instant('admin.equipment.discardMessage', {
        name: entry.item.model.name,
      }) as string,
      confirmLabel: this.translate.instant('admin.equipment.discard') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.discardEquipment(entry.item);
      this.toast('admin.equipment.discarded');
    });
  }

  protected name(exercise: Pick<LibraryExercise, 'nameDe' | 'nameEn'>): string {
    return this.lang() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  protected muscles(exercise: LibraryExercise): string {
    return exercise.muscleGroups
      .map((group) => this.translate.instant(`exercises.value.muscleGroup.${group}`) as string)
      .join(', ');
  }

  protected similarNames(entry: ReviewItem): string {
    return entry.similar.map((exercise) => `„${this.name(exercise)}“`).join(', ');
  }

  protected async approve(entry: ReviewItem): Promise<void> {
    await this.run(async () => {
      await this.api.approveExercise(entry.item);
      this.toast('admin.review.approved');
    });
  }

  protected async correct(entry: ReviewItem): Promise<void> {
    const result = await this.sheets.open<ExerciseEditResult, ExerciseEditData>(ExerciseEditSheet, {
      label: this.translate.instant('admin.exercises.edit.correct') as string,
      data: { mode: 'correct', exercise: entry.item.exercise },
    }).result;
    if (!result) return;
    await this.run(async () => {
      if (Object.keys(result.fields).length > 0) {
        await this.api.changeExercise(entry.item, result.fields, true);
      } else {
        await this.api.approveExercise(entry.item);
      }
      this.toast('admin.review.corrected');
    });
  }

  protected async merge(entry: ReviewItem): Promise<void> {
    const similar = entry.similar[0];
    const target = await this.sheets.open<LibraryExercise, MergeSheetData>(MergeSheet, {
      label: this.translate.instant('admin.review.mergeTitle') as string,
      data: { source: entry.item.exercise, query: similar ? this.name(similar) : '' },
    }).result;
    if (!target) return;
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.review.mergeConfirmTitle') as string,
      message: this.translate.instant('admin.review.mergeConfirm', {
        source: this.name(entry.item.exercise),
        target: this.name(target),
      }) as string,
      confirmLabel: this.translate.instant('admin.review.merge') as string,
    });
    if (!ok) return;
    await this.run(async () => {
      const result = await this.api.mergeExercise(entry.item, target.id);
      this.toasts.show(
        this.translate.instant('admin.review.merged', { count: result.reassigned }) as string,
      );
    });
  }

  protected async reject(entry: ReviewItem): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.review.rejectTitle') as string,
      message: this.translate.instant(
        entry.item.memberOwned ? 'admin.review.rejectMessage' : 'admin.review.rejectOrphan',
        { name: this.name(entry.item.exercise) },
      ) as string,
      confirmLabel: this.translate.instant('admin.review.reject') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.rejectExercise(entry.item);
      this.toast('admin.review.rejected');
    });
  }

  protected async load(): Promise<void> {
    try {
      const [items, equipment] = await Promise.all([
        this.api.reviewList(),
        this.api.equipmentReview(),
      ]);
      this.items.set(items);
      this.equipment.set(equipment);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  /** Nach jeder Aktion: Liste und Zähler neu, Spiegel der Bibliothek abgleichen. */
  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.review.failed'));
    } finally {
      await this.load();
      void this.overview.load();
      void this.library.refresh({ force: true });
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}
