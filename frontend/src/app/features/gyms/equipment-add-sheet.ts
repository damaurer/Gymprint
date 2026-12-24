import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  EQUIPMENT_LIMITS,
  type EquipmentModel,
  type EquipmentValues,
  type GymEquipment,
  blankToNull,
} from '../../core/gyms/equipment';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import type { PhotoCandidateView, PhotoChoice } from '../../core/gyms/equipment-photo';
import { EquipmentPhotoService } from '../../core/gyms/equipment-photo.service';
import { typeModel } from '../../core/gyms/gym-stock';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { EquipmentPhoto } from './equipment-photo';
import { EquipmentText } from './equipment-text';
import { WeightRange, rangeInvalid } from './weight-range';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Entprellung der Gerätesuche während der Eingabe. */
export const EQUIPMENT_SEARCH_DEBOUNCE_MS = 250;

export interface EquipmentAddData {
  readonly gymId: string;
  /** Bereich vorbelegen (Abhakliste: „Anderes Gerät hinzufügen“ am Ende eines Bereichs). */
  readonly area?: string | null;
  /** Bereiche, die es im Gym schon gibt (Vorschläge im Feld). */
  readonly areas?: readonly string[];
  /** `adopt` übernimmt gleich ins Gym; `pick` gibt nur die Auswahl zurück (Abhakliste). */
  readonly mode?: 'adopt' | 'pick';
}

export type EquipmentAddResult =
  | { readonly kind: 'adopted'; readonly id: string }
  | { readonly kind: 'adoptedMany'; readonly count: number }
  | {
      readonly kind: 'picked';
      /** Eine Auswahl aus der Suche, mehrere aus „Per Foto erkennen“ (#253). */
      readonly items: readonly {
        readonly model: EquipmentModel;
        readonly values: EquipmentValues;
      }[];
    }
  | { readonly kind: 'new'; readonly name: string };

/**
 * Blatt „Gerät hinzufügen“ (`GymEinrichten`, #84, FA-GYM-08, TNFA-14): Suchfeld mit Vorschlägen während der Eingabe,
 * darunter „BEREITS IN ANDEREN GYMS ERFASST“ (Anbieter des Gyms zuerst) mit Gewichtsbereich und Zahl der Übungen. Nach
 * der Auswahl stehen nur Anzahl und Bereich zur Bestätigung da, alles andere unter „Details“; „Speichern“ fest unten.
 * Suche, Auswahl, Speichern sind genau drei Eingaben. Die letzte Zeile erfasst den Suchtext als neues Gerät.
 */
@Component({
  selector: 'gp-equipment-add-sheet',
  imports: [
    Button,
    EquipmentPhoto,
    Field,
    Icon,
    Input,
    NumberInput,
    OnlineOnly,
    TranslatePipe,
    WeightRange,
  ],
  template: `
    <h2 class="title">{{ 'gyms.add.title' | translate }}</h2>
    @if (chosen(); as model) {
      <section class="chosen" aria-labelledby="equipment-chosen" data-testid="equipment-chosen">
        <h3 id="equipment-chosen" class="name">{{ model.name }}</h3>
        <p class="sub">{{ text.model(model) }}</p>
        <gp-number-input
          [label]="'gyms.equipment.quantityLabel' | translate"
          [unit]="'gyms.equipment.quantityUnit' | translate"
          [min]="1"
          [max]="maxQuantity"
          [value]="quantity()"
          (valueChange)="quantity.set($event)"
        />
        @if (text.range(model); as range) {
          <p class="range">{{ 'gyms.add.range' | translate: { range } }}</p>
        }
        <details class="details">
          <summary>{{ 'gyms.add.details' | translate }}</summary>
          <div class="detail-fields">
            <gp-field
              [label]="'gyms.equipment.area' | translate"
              [hint]="'gyms.equipment.areaHint' | translate"
            >
              <input
                gpInput
                type="text"
                maxlength="100"
                list="equipment-areas"
                [value]="area()"
                (input)="area.set($any($event.target).value)"
              />
            </gp-field>
            <datalist id="equipment-areas">
              @for (name of areas; track name) {
                <option [value]="name"></option>
              }
            </datalist>
            <p class="hint">{{ 'gyms.add.customHint' | translate }}</p>
            <gp-weight-range
              [(min)]="weightMin"
              [(max)]="weightMax"
              [(step)]="weightStep"
              [stepHint]="model.weightStep"
            />
          </div>
        </details>
        <div class="footer">
          <button gpButton="text" type="button" (click)="chosen.set(null)">
            {{ 'gyms.add.back' | translate }}
          </button>
          <button
            gpButton="primary"
            type="button"
            data-testid="equipment-save"
            [disabled]="busy() || invalid()"
            (click)="save(model)"
          >
            {{ 'gyms.add.save' | translate }}
          </button>
        </div>
      </section>
    } @else if (photo()) {
      <gp-equipment-photo
        [inventory]="inventory()"
        (devicesChosen)="fromPhoto($event)"
        (cancelled)="photo.set(false)"
      />
    } @else {
      @if (photoEnabled()) {
        <button
          gpButton="secondary"
          type="button"
          gpOnlineOnly="equipmentPhoto.offline"
          data-testid="equipment-photo-start"
          (click)="photo.set(true)"
        >
          <gp-icon name="camera" />
          {{ 'equipmentPhoto.start' | translate }}
        </button>
      }
      <gp-field [label]="'gyms.add.search' | translate">
        <input
          gpInput
          type="search"
          autocomplete="off"
          enterkeyhint="search"
          maxlength="100"
          data-testid="equipment-search"
          [value]="query()"
          (input)="typed($any($event.target).value)"
        />
      </gp-field>
      @if (offline()) {
        <p class="hint" role="note">{{ 'gyms.add.offline' | translate }}</p>
      }
      @if (failed()) {
        <p class="hint" role="alert">{{ 'gyms.add.failed' | translate }}</p>
      }
      <h3 class="label" id="equipment-known">{{ 'gyms.add.known' | translate }}</h3>
      <ul class="results" aria-labelledby="equipment-known" data-testid="equipment-results">
        @for (model of results(); track model.id) {
          <li>
            <button type="button" class="result" (click)="choose(model)">
              <span class="name">{{ model.name }}</span>
              <span class="sub">{{ text.model(model) }}</span>
            </button>
          </li>
        } @empty {
          @if (!loading()) {
            <li class="empty">{{ 'gyms.add.empty' | translate }}</li>
          }
        }
        <li>
          <button
            type="button"
            class="result new"
            data-testid="equipment-new"
            (click)="createNew()"
          >
            <gp-icon name="plus" />
            <span class="name">
              @if (query().trim()) {
                {{ 'gyms.add.createNamed' | translate: { name: query().trim() } }}
              } @else {
                {{ 'gyms.add.create' | translate }}
              }
            </span>
          </button>
        </li>
      </ul>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .results {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .result {
      display: grid;
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .result:hover {
      border-color: var(--gp-color-outline);
    }

    .result.new {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      color: var(--gp-color-action-text);
    }

    .name {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .sub,
    .hint,
    .empty,
    .range {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .chosen {
      display: grid;
      gap: var(--gp-space-3);
    }

    .details summary {
      min-height: var(--gp-touch-min);
      display: flex;
      align-items: center;
      cursor: pointer;
      color: var(--gp-color-action-text);
    }

    .detail-fields {
      display: grid;
      gap: var(--gp-space-3);
      padding-top: var(--gp-space-2);
    }

    /* „Speichern“ fest unten, auch wenn die Details aufgeklappt sind */
    .footer {
      position: sticky;
      bottom: 0;
      display: flex;
      justify-content: flex-end;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentAddSheet {
  private readonly ref = inject<SheetRef<EquipmentAddResult>>(SheetRef);
  private readonly data = inject<EquipmentAddData>(SHEET_DATA);
  private readonly store = inject(EquipmentStore);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly text = inject(EquipmentText);

  protected readonly maxQuantity = EQUIPMENT_LIMITS.quantity;
  protected readonly areas = this.data.areas ?? [];
  protected readonly query = signal('');
  protected readonly results = signal<readonly EquipmentModel[]>([]);
  protected readonly offline = signal(false);
  protected readonly failed = signal(false);
  protected readonly loading = signal(true);
  protected readonly chosen = signal<EquipmentModel | null>(null);
  protected readonly quantity = signal(1);
  protected readonly area = signal(this.data.area ?? '');
  protected readonly weightMin = signal<number | null>(null);
  protected readonly weightMax = signal<number | null>(null);
  protected readonly weightStep = signal<number | null>(null);
  protected readonly busy = signal(false);
  protected readonly invalid = computed(() => rangeInvalid(this.weightMin(), this.weightMax()));
  /** „Per Foto erkennen“ (#253): nur mit eingeschalteter KI sichtbar, offline deaktiviert. */
  protected readonly photoEnabled = inject(EquipmentPhotoService).enabled;
  protected readonly photo = signal(false);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly language = inject(PreferencesService).language;
  /**
   * Geräte des Gyms für „schon im Gym“ beim Foto; in der Abhakliste (`pick`) nicht, dort entscheidet die Liste.
   */
  protected readonly inventory = computed(() =>
    this.data.mode === 'pick' ? [] : this.store.inGym(this.data.gymId),
  );

  private timer?: ReturnType<typeof setTimeout>;
  private request = 0;

  constructor() {
    void this.search('');
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
  }

  protected typed(value: string): void {
    this.query.set(value);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.search(value), EQUIPMENT_SEARCH_DEBOUNCE_MS);
  }

  protected choose(model: EquipmentModel): void {
    this.chosen.set(model);
    this.quantity.set(1);
    this.weightMin.set(model.weightMin);
    this.weightMax.set(model.weightMax);
    this.weightStep.set(model.weightStep);
  }

  /**
   * Geräte aus dem Foto: je Gerät das Herstellermodell aus dem Katalog, wenn es eindeutig passt, sonst das Typmodell
   * des Gerätetyps. Ein Gerät geht wie bei der Suche in den Schritt Anzahl und Bereich, erst „Speichern“ legt es an.
   * Mehrere Geräte übernimmt das Blatt in einem Schritt mit Anzahl 1 und dem vorbelegten Bereich (`adoptAll`, offline
   * über die Warteschlange) bzw. gibt sie in der Abhakliste zurück; Anzahl und Bereich lassen sich danach am Gerät
   * ändern. Geräte, die es im Gym schon gibt, bekommen auf Wunsch eines mehr (Anzahl + 1 am vorhandenen Gerät, gilt als
   * Bestätigung) statt eines zweiten Eintrags.
   */
  protected async fromPhoto(choices: readonly PhotoChoice[]): Promise<void> {
    const more = new Map<string, { item: GymEquipment; add: number }>();
    const models: EquipmentModel[] = [];
    for (const { view, existing } of choices) {
      if (existing) {
        const entry = more.get(existing.item.id) ?? { item: existing.item, add: 0 };
        more.set(existing.item.id, { ...entry, add: entry.add + 1 });
        continue;
      }
      const model = await this.photoModel(view);
      if (model) models.push(model);
    }
    if (more.size > 0) {
      await this.addMore([...more.values()], models);
      return;
    }
    if (models.length === 0) return;
    if (models.length === 1) {
      this.photo.set(false);
      this.choose(models[0]);
      return;
    }
    const items = models.map((model) => ({
      model,
      values: {
        quantity: 1,
        area: blankToNull(this.area()),
        weightMin: model.weightMin,
        weightMax: model.weightMax,
        weightStep: model.weightStep,
      },
    }));
    if (this.data.mode === 'pick') {
      this.ref.close({ kind: 'picked', items });
      return;
    }
    this.busy.set(true);
    try {
      const result = await this.store.adoptAll(this.data.gymId, items);
      this.toast.show(
        this.t(
          result.kind === 'queued' ? 'equipmentPhoto.queuedMany' : 'equipmentPhoto.savedMany',
          {
            count: result.adopted,
          },
        ),
      );
      this.ref.close({ kind: 'adoptedMany', count: result.adopted });
    } finally {
      this.busy.set(false);
    }
  }

  /** „Eines mehr“ an vorhandenen Geräten, neue Geräte aus demselben Durchgang direkt dazu. */
  private async addMore(
    more: readonly { item: GymEquipment; add: number }[],
    models: readonly EquipmentModel[],
  ): Promise<void> {
    this.busy.set(true);
    try {
      let count = 0;
      for (const { item, add } of more) {
        const quantity = Math.min(item.quantity + add, EQUIPMENT_LIMITS.quantity);
        if (quantity > item.quantity) await this.store.update(item, { quantity });
        count += quantity - item.quantity;
      }
      let queued = false;
      if (models.length > 0) {
        const result = await this.store.adoptAll(
          this.data.gymId,
          models.map((model) => ({
            model,
            values: {
              quantity: 1,
              area: blankToNull(this.area()),
              weightMin: model.weightMin,
              weightMax: model.weightMax,
              weightStep: model.weightStep,
            },
          })),
        );
        queued = result.kind === 'queued';
        count += result.adopted;
      }
      if (more.length === 1 && models.length === 0) {
        const { item, add } = more[0];
        const quantity = Math.min(item.quantity + add, EQUIPMENT_LIMITS.quantity);
        this.toast.show(this.t('equipmentPhoto.addedMore', { name: item.name, count: quantity }));
        this.ref.close({ kind: 'adopted', id: item.id });
        return;
      }
      this.toast.show(
        this.t(queued ? 'equipmentPhoto.queuedMany' : 'equipmentPhoto.savedMany', { count }),
      );
      this.ref.close({ kind: 'adoptedMany', count });
    } finally {
      this.busy.set(false);
    }
  }

  private async photoModel(view: PhotoCandidateView): Promise<EquipmentModel | null> {
    const match = view.candidate.catalogModel;
    const model = match ? await this.store.model(match.id).catch(() => null) : null;
    if (model) return model;
    const catalog = this.catalog.catalog();
    return catalog
      ? typeModel(view.type, view.candidate.typeModelId, catalog, this.language())
      : null;
  }

  protected createNew(): void {
    this.ref.close({ kind: 'new', name: this.query().trim() });
  }

  protected async save(model: EquipmentModel): Promise<void> {
    const values: EquipmentValues = {
      quantity: this.quantity(),
      area: blankToNull(this.area()),
      weightMin: this.weightMin(),
      weightMax: this.weightMax(),
      weightStep: this.weightStep(),
    };
    if (this.data.mode === 'pick') {
      this.ref.close({ kind: 'picked', items: [{ model, values }] });
      return;
    }
    this.busy.set(true);
    try {
      const id = await this.store.adopt(this.data.gymId, model, values);
      this.toast.show(this.t('gyms.add.saved', { name: model.name }));
      this.ref.close({ kind: 'adopted', id });
    } finally {
      this.busy.set(false);
    }
  }

  private async search(query: string): Promise<void> {
    const request = ++this.request;
    this.loading.set(true);
    try {
      const result = await this.store.search(query, this.data.gymId);
      if (request !== this.request) return;
      this.results.set(result.models);
      this.offline.set(result.offline);
      this.failed.set(false);
    } catch {
      if (request === this.request) {
        this.results.set([]);
        this.failed.set(true);
      }
    } finally {
      if (request === this.request) this.loading.set(false);
    }
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
