import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { type PhotoFailure, PhotoRecognitionError } from '../../core/gyms/equipment-photo.service';
import {
  type FoodPhotoRow,
  chosenValues,
  foodPhotoInput,
  foodPhotoInputs,
  foodPhotoRows,
  validGrams,
} from '../../core/nutrition/food-photo';
import { FoodPhotoService } from '../../core/nutrition/food-photo.service';
import { type FoodInput, type Meal, NAME_MAX } from '../../core/nutrition/nutrition';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { parseAmount } from './entry-sheet';

type ViewState = 'start' | 'working' | 'result' | 'error';

export interface FoodPhotoSheetData {
  /** Vorbelegte Mahlzeit (nach Uhrzeit). */
  readonly meal: Meal;
}

/**
 * Bottom Sheet `ErnaehrungFoto` (ADR 0128): Hinweis zum Bild, dann „Foto aufnehmen“ (Kamera erst nach Antippen) oder
 * „Aus Galerie wählen“. Während der Server erkennt und Referenzwerte sucht, läuft das Foto als Vorschau (`gp-scan`).
 * Danach je Lebensmittel Name, Menge und Nährwerte mit Quelle; bei mehreren Treffern lässt sich die Quelle wechseln,
 * reine Schätzungen sind gekennzeichnet. „Eintragen“ schließt mit den fertigen Einträgen, die Seite speichert sie.
 */
@Component({
  selector: 'gp-food-photo-sheet',
  imports: [Button, Field, Icon, Input, OnlineOnly, Segmented, TranslatePipe],
  template: `
    <h2 class="title">{{ 'nutrition.photo.title' | translate }}</h2>
    @switch (state()) {
      @case ('start') {
        <p class="hint">{{ 'nutrition.photo.intro' | translate }}</p>
        <p class="hint">{{ 'nutrition.photo.privacy' | translate }}</p>
        <div class="actions">
          <button
            gpButton="primary"
            type="button"
            gpOnlineOnly="nutrition.photo.offline"
            data-testid="food-photo-camera"
            (click)="camera.click()"
          >
            <gp-icon name="camera" />{{ 'nutrition.photo.camera' | translate }}
          </button>
          <button
            gpButton="secondary"
            type="button"
            gpOnlineOnly="nutrition.photo.offline"
            data-testid="food-photo-gallery"
            (click)="gallery.click()"
          >
            <gp-icon name="upload" />{{ 'nutrition.photo.gallery' | translate }}
          </button>
        </div>
      }
      @case ('working') {
        <div class="working" role="status" data-testid="food-photo-working">
          <div class="thumb gp-scan" aria-hidden="true">
            @if (preview(); as url) {
              <img [src]="url" alt="" />
            }
          </div>
          <p class="hint">{{ 'nutrition.photo.working' | translate }}</p>
        </div>
      }
      @case ('error') {
        <p class="error" role="alert" data-testid="food-photo-error">
          {{ 'nutrition.photo.failure.' + failure() | translate }}
        </p>
        <div class="actions">
          @if (failure() !== 'limit') {
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'nutrition.photo.retry' | translate }}
            </button>
          }
          <button gpButton="text" type="button" (click)="ref.close()">
            {{ 'nutrition.photo.close' | translate }}
          </button>
        </div>
      }
      @case ('result') {
        @if (rows().length === 0) {
          <p class="hint" role="status" data-testid="food-photo-none">
            {{ 'nutrition.photo.none' | translate }}
          </p>
          <div class="actions">
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'nutrition.photo.retry' | translate }}
            </button>
          </div>
        } @else {
          <p class="hint" role="status">{{ 'nutrition.photo.check' | translate }}</p>
          <gp-segmented
            [label]="'nutrition.entry.meal' | translate"
            [options]="[
              { value: 'breakfast', label: 'nutrition.meal.breakfast' | translate },
              { value: 'lunch', label: 'nutrition.meal.lunch' | translate },
              { value: 'dinner', label: 'nutrition.meal.dinner' | translate },
              { value: 'snack', label: 'nutrition.meal.snack' | translate },
            ]"
            [value]="meal()"
            (valueChange)="meal.set($any($event))"
          />
          <ul class="rows" role="list">
            @for (row of rows(); track row.key) {
              <li class="row" data-testid="food-photo-row" [class.off]="!row.include">
                <label class="include">
                  <input
                    type="checkbox"
                    data-testid="food-photo-include"
                    [checked]="row.include"
                    (change)="patch(row, { include: !row.include })"
                  />
                  {{ 'nutrition.photo.include' | translate: { name: row.name } }}
                </label>
                <div class="fields">
                  <gp-field
                    [label]="'nutrition.entry.name' | translate"
                    [error]="
                      row.include && !row.name.trim()
                        ? ('nutrition.entry.nameError' | translate)
                        : null
                    "
                  >
                    <input
                      gpInput
                      type="text"
                      autocomplete="off"
                      data-testid="food-photo-name"
                      [attr.maxlength]="nameMax"
                      [disabled]="!row.include"
                      [value]="row.name"
                      (input)="patch(row, { name: $any($event.target).value })"
                    />
                  </gp-field>
                  <gp-field
                    [label]="'nutrition.photo.grams' | translate"
                    [error]="
                      row.include && !gramsOk(row)
                        ? ('nutrition.photo.gramsError' | translate)
                        : null
                    "
                  >
                    <input
                      gpInput
                      type="text"
                      inputmode="decimal"
                      autocomplete="off"
                      data-testid="food-photo-grams"
                      [disabled]="!row.include"
                      [value]="row.gramsText"
                      (input)="setGrams(row, $any($event.target).value)"
                    />
                  </gp-field>
                </div>
                @if (row.choices.length > 1) {
                  <gp-field [label]="'nutrition.photo.values' | translate">
                    <select
                      gpInput
                      data-testid="food-photo-source"
                      [disabled]="!row.include"
                      (change)="patch(row, { chosen: +$any($event.target).value })"
                    >
                      @for (choice of row.choices; track $index) {
                        <option [value]="$index" [selected]="$index === row.chosen">
                          {{
                            'nutrition.photo.choice'
                              | translate
                                : {
                                    name:
                                      choice.name ??
                                      ('nutrition.photo.source.' + choice.source | translate),
                                    kcal: format.kcal(choice.kcal),
                                  }
                          }}
                        </option>
                      }
                    </select>
                  </gp-field>
                }
                @if (gramsOk(row)) {
                  <p class="values gp-num" data-testid="food-photo-values">{{ valuesText(row) }}</p>
                }
                @let values = valuesOf(row);
                <p class="source" [class.estimate]="values.source === 'estimate'">
                  @if (values.source === 'estimate') {
                    <gp-icon name="warning" />
                  }
                  @if (values.url; as url) {
                    <a [href]="url" target="_blank" rel="noopener noreferrer">{{
                      'nutrition.photo.source.' + values.source | translate
                    }}</a>
                  } @else {
                    {{ 'nutrition.photo.source.' + values.source | translate }}
                  }
                </p>
              </li>
            }
          </ul>
          <p class="sum gp-num" role="status" data-testid="food-photo-sum">
            {{ 'nutrition.photo.sum' | translate: { kcal: format.kcal(sum()) } }}
          </p>
          <p class="hint">{{ 'nutrition.photo.accuracy' | translate }}</p>
          <div class="actions">
            <button
              gpButton
              type="button"
              size="training"
              data-testid="food-photo-confirm"
              [disabled]="inputs().length === 0"
              (click)="ref.close(inputs())"
            >
              <gp-icon name="check" />{{ 'nutrition.photo.confirm' | translate }}
            </button>
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'nutrition.photo.retry' | translate }}
            </button>
          </div>
        }
      }
    }
    <input
      #camera
      class="file"
      type="file"
      accept="image/*"
      capture="environment"
      tabindex="-1"
      aria-hidden="true"
      (change)="picked($event)"
    />
    <input
      #gallery
      class="file"
      type="file"
      accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
      tabindex="-1"
      aria-hidden="true"
      data-testid="food-photo-file"
      (change)="picked($event)"
    />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }

    .hint,
    .source {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .error {
      margin: 0;
      color: var(--gp-color-error-text);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .file {
      display: none;
    }

    .working {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: center;
    }

    .thumb {
      width: min(240px, 70%);
      aspect-ratio: 3 / 4;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      overflow: hidden;
    }

    .thumb img {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .rows {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .row {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .include {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      min-height: var(--gp-touch-min);
      font: var(--gp-text-body);
      overflow-wrap: anywhere;
    }

    .include input {
      flex: none;
      width: 22px;
      height: 22px;
      margin: 0;
      accent-color: var(--gp-color-action);
    }

    .fields {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 8rem);
      gap: var(--gp-space-3);
    }

    .values,
    .sum {
      margin: 0;
      font: var(--gp-text-body);
      color: var(--gp-color-text-strong);
    }

    .source.estimate {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      color: var(--gp-color-notice-text);
    }

    .source a {
      color: inherit;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FoodPhotoSheet {
  private readonly data = inject<FoodPhotoSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<FoodInput[]>>(SheetRef);
  private readonly service = inject(FoodPhotoService);
  private readonly translate = inject(TranslateService);
  protected readonly format = inject(FormatService);

  protected readonly nameMax = NAME_MAX;
  protected readonly state = signal<ViewState>('start');
  protected readonly failure = signal<PhotoFailure>('unavailable');
  protected readonly preview = signal<string | null>(null);
  protected readonly meal = signal<Meal>(this.data.meal);
  protected readonly rows = signal<readonly FoodPhotoRow[]>([]);

  protected readonly inputs = computed(() => foodPhotoInputs(this.rows(), this.meal()));
  protected readonly sum = computed(() =>
    this.rows()
      .filter((row) => row.include && this.gramsOk(row))
      .reduce((sum, row) => sum + foodPhotoInput(row, this.meal()).kcal, 0),
  );
  protected readonly valuesOf = chosenValues;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.clearPreview());
  }

  protected async picked(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.clearPreview();
    this.preview.set(URL.createObjectURL(file));
    this.state.set('working');
    try {
      this.rows.set(foodPhotoRows(await this.service.recognize(file)));
      this.state.set('result');
    } catch (error) {
      this.failure.set(error instanceof PhotoRecognitionError ? error.reason : 'unavailable');
      this.state.set('error');
    } finally {
      this.clearPreview();
    }
  }

  protected restart(): void {
    this.rows.set([]);
    this.state.set('start');
  }

  /** „234 kcal · Protein 4,9 g · Kohlenhydrate 50 g · Fett 0,5 g“ für die eingegebene Menge. */
  protected valuesText(row: FoodPhotoRow): string {
    const input = foodPhotoInput(row, this.meal());
    const macros = (['proteinG', 'carbsG', 'fatG'] as const).flatMap((key) => {
      const value = input[key];
      return value === null
        ? []
        : [`${this.translate.instant(`nutrition.macros.${key}`)} ${this.format.grams(value)}`];
    });
    return [this.format.kcal(input.kcal), ...macros].join(' · ');
  }

  protected gramsOk(row: FoodPhotoRow): boolean {
    return validGrams(row.grams);
  }

  protected setGrams(row: FoodPhotoRow, text: string): void {
    this.patch(row, { gramsText: text, grams: parseAmount(text) ?? Number.NaN });
  }

  protected patch(row: FoodPhotoRow, change: Partial<FoodPhotoRow>): void {
    this.rows.update((rows) =>
      rows.map((item) => (item.key === row.key ? { ...item, ...change } : item)),
    );
  }

  private clearPreview(): void {
    const url = this.preview();
    if (url) URL.revokeObjectURL(url);
    this.preview.set(null);
  }
}
