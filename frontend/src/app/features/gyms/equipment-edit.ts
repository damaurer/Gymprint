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
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import {
  DEFAULT_EQUIPMENT_TYPES,
  EQUIPMENT_LIMITS,
  EQUIPMENT_STATUSES,
  type EquipmentModel,
  type EquipmentStatus,
  type EquipmentType,
  type EquipmentValues,
  type GymEquipment,
  WEIGHT_FIELDS,
  type WeightField,
  blankToNull,
} from '../../core/gyms/equipment';
import { sourceAttribution } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { canRemoveAtOnce } from '../../core/gyms/equipment-upkeep';
import { isHomegym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { AccountService } from '../../core/auth/account.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Field, Input } from '../../shared/ui/form/field';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  ExercisesSheet,
  type ExercisesSheetData,
  type ExercisesSheetResult,
} from './exercises-sheet';
import { EquipmentPictogramTile } from './equipment-pictogram';
import { EquipmentText } from './equipment-text';
import { GymBadge } from './gym-badge';
import { rangeInvalid } from './weight-range';

type Weights = Record<WeightField, number | null>;

interface ExerciseRow {
  readonly id: string;
  readonly name: string;
  /** Nur in diesem Gym ergänzt (nicht am Gerätedatensatz). */
  readonly onlyHere: boolean;
  /** An diesem Gerät in diesem Gym ausgeschlossen. */
  readonly excluded: boolean;
}

/**
 * Bildschirm `GeraetBearbeiten` (#84, FA-GYM-04, FR-19/-20, FA-HERST-07): große Zahleneingaben für Gewicht von, bis und
 * Schrittweite, Anzahl und Bereich; abweichende Werte tragen „weicht vom Gerätedatensatz ab“ mit „Wert des Datensatzes
 * wiederherstellen“. Status als drei Chips, die gleich eine Meldung senden; Herkunft und Stand als kleine Zeile.
 * Darunter die Übungen des Geräts; „Übungen ergänzen“ ordnet sie dem Gerät überall zu (gemeinsamer Datensatz,
 * FA-GYM-32) oder „nur in diesem Gym“ (Anpassung, #85); „Ausschließen“ nimmt eine Übung an diesem Gerät in diesem Gym
 * heraus, „Wieder zulassen“ hebt das auf.
 */
@Component({
  selector: 'gp-equipment-edit',
  imports: [
    Button,
    Chip,
    EmptyState,
    EquipmentPictogramTile,
    Field,
    GymBadge,
    Icon,
    Input,
    NumberInput,
    Skeleton,
    TranslatePipe,
  ],
  template: `
    @if (item(); as device) {
      <article class="page" data-testid="equipment-edit">
        <header class="head">
          <gp-equipment-pictogram [typeId]="device.typeId" [deviceTypeId]="device.deviceTypeId" />
          <p class="label">{{ 'gyms.edit.label' | translate }}</p>
          <h2 class="name">{{ device.name }}</h2>
          <p class="origin">{{ origin(device) }}</p>
          @if (unchecked(device)) {
            <div class="unverified">
              <gp-gym-badge kind="warning">{{
                'gyms.equipment.unverified' | translate
              }}</gp-gym-badge>
              <button gpButton="secondary" type="button" (click)="confirm(device)">
                <gp-icon name="check" />{{ 'gyms.equipment.confirm' | translate }}
              </button>
            </div>
          }
        </header>

        <section class="section" aria-labelledby="equipment-weights">
          <h3 id="equipment-weights" class="label">{{ 'gyms.edit.weights' | translate }}</h3>
          @if (hasWeights()) {
            @for (field of weightFields; track field) {
              <div class="weight">
                <gp-number-input
                  [label]="'gyms.equipment.' + field | translate"
                  unit="kg"
                  [step]="field === 'weightStep' ? 0.25 : (weights().weightStep ?? 2.5)"
                  [min]="field === 'weightStep' ? 0.25 : 0"
                  [max]="limit"
                  [value]="weights()[field] ?? 0"
                  (valueChange)="setWeight(field, $event)"
                />
                @if (deviates(device, field); as modelValue) {
                  <p class="deviates" role="note">
                    <gp-icon name="warning" />
                    {{ deviatesKey(device) | translate: { value: modelValue } }}
                    <button gpButton="text" type="button" (click)="restore(field)">
                      {{ restoreKey(device) | translate }}
                    </button>
                  </p>
                }
              </div>
            }
            @if (invalid()) {
              <p class="error" role="alert">{{ 'gyms.equipment.rangeInvalid' | translate }}</p>
            }
          } @else {
            <button gpButton="secondary" type="button" (click)="startWeights()">
              <gp-icon name="plus" />{{ 'gyms.equipment.rangeAdd' | translate }}
            </button>
          }
          <gp-number-input
            [label]="'gyms.equipment.quantityLabel' | translate"
            [unit]="'gyms.equipment.quantityUnit' | translate"
            [min]="1"
            [max]="maxQuantity"
            [value]="quantity()"
            (valueChange)="quantity.set($event)"
          />
          <gp-field [label]="'gyms.equipment.area' | translate">
            <input
              gpInput
              type="text"
              maxlength="100"
              [value]="area()"
              (input)="area.set($any($event.target).value)"
            />
          </gp-field>
        </section>

        <section class="section" aria-labelledby="equipment-status">
          <h3 id="equipment-status" class="label">{{ 'gyms.edit.status' | translate }}</h3>
          <div class="chips" role="group" [attr.aria-labelledby]="'equipment-status'">
            @for (status of statuses; track status) {
              <button
                gpChip
                type="button"
                [selected]="device.status === status"
                [attr.aria-pressed]="device.status === status"
                (click)="report(device, status)"
              >
                {{ 'gyms.equipment.status.' + status | translate }}
              </button>
            }
          </div>
          @if (reportText(device); as text) {
            <p class="hint" data-testid="equipment-report-state">{{ text }}</p>
          }
        </section>

        <section class="section" aria-labelledby="equipment-exercises">
          <h3 id="equipment-exercises" class="label">
            {{ 'gyms.edit.exercises' | translate: { count: activeCount() } }}
          </h3>
          @if (exerciseRows().length === 0) {
            <p class="hint">{{ 'gyms.edit.exercisesMissing' | translate }}</p>
          } @else {
            <ul class="exercises" data-testid="equipment-edit-exercises">
              @for (row of exerciseRows(); track row.id) {
                <li [class.off]="row.excluded" data-testid="equipment-edit-exercise">
                  <span class="text">
                    <span>{{ row.name }}</span>
                    @if (row.excluded) {
                      <span class="meta">{{ 'gyms.edit.excludedHere' | translate }}</span>
                    } @else if (row.onlyHere) {
                      <span class="meta">{{ 'gyms.edit.onlyHere' | translate }}</span>
                    }
                  </span>
                  @if (row.excluded) {
                    <button
                      gpButton="text"
                      type="button"
                      data-testid="equipment-exercise-allow"
                      [attr.aria-label]="
                        'gyms.exercises.allowLabel' | translate: { name: row.name }
                      "
                      (click)="setOverride(device, row, null)"
                    >
                      {{ 'gyms.exercises.allow' | translate }}
                    </button>
                  } @else if (row.onlyHere) {
                    <button
                      gpButton="text"
                      type="button"
                      data-testid="equipment-exercise-remove"
                      [attr.aria-label]="'gyms.edit.removeLabel' | translate: { name: row.name }"
                      (click)="setOverride(device, row, null)"
                    >
                      {{ 'gyms.edit.remove' | translate }}
                    </button>
                  } @else {
                    <button
                      gpButton="text"
                      type="button"
                      data-testid="equipment-exercise-exclude"
                      [attr.aria-label]="'gyms.edit.excludeLabel' | translate: { name: row.name }"
                      (click)="setOverride(device, row, 'excluded')"
                    >
                      {{ 'gyms.edit.exclude' | translate }}
                    </button>
                  }
                </li>
              }
            </ul>
          }
          <button
            gpButton="secondary"
            type="button"
            data-testid="equipment-add-exercises"
            (click)="addExercises(device)"
          >
            <gp-icon name="plus" />{{ 'gyms.edit.addExercises' | translate }}
          </button>
        </section>

        <section class="section" aria-labelledby="equipment-removal">
          <h3 id="equipment-removal" class="label">{{ 'gyms.edit.removal' | translate }}</h3>
          <p class="hint" data-testid="equipment-removal-hint">{{ removalHint(device) }}</p>
          <div class="removal-actions">
            @if (removableAtOnce(device)) {
              <button
                gpButton="danger"
                type="button"
                data-testid="equipment-remove"
                (click)="remove(device)"
              >
                {{ 'gyms.equipment.remove' | translate }}
              </button>
            } @else if (device.ownReport !== 'removed') {
              <button
                gpButton="secondary"
                type="button"
                data-testid="equipment-vote-remove"
                (click)="remove(device)"
              >
                {{ 'gyms.equipment.wrongAssignment' | translate }}
              </button>
            }
            @if (admin() && !removableAtOnce(device)) {
              <button
                gpButton="danger"
                type="button"
                data-testid="equipment-admin-remove"
                [disabled]="offline()"
                (click)="removeAsAdmin(device)"
              >
                {{ 'gyms.equipment.adminRemove' | translate }}
              </button>
            }
          </div>
        </section>

        <div class="footer">
          <button
            gpButton="primary"
            type="button"
            data-testid="equipment-edit-save"
            [disabled]="invalid()"
            (click)="save(device)"
          >
            {{ 'gyms.edit.save' | translate }}
          </button>
        </div>
      </article>
    } @else if (missing()) {
      <gp-empty-state
        icon="location"
        [title]="'gyms.edit.notFoundTitle' | translate"
        [text]="'gyms.edit.notFound' | translate"
      />
    } @else {
      <gp-skeleton />
    }
  `,
  styles: `
    :host {
      display: block;
      max-width: 40rem;
    }

    .page,
    .section {
      display: grid;
      gap: var(--gp-space-4);
    }

    .page {
      gap: var(--gp-space-6);
    }

    .head {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      gap: var(--gp-space-1) var(--gp-space-4);
      align-items: center;
    }

    .head > gp-equipment-pictogram {
      grid-row: 1 / span 3;
      align-self: start;
      --gp-pictogram-size: 64px;
    }

    .head > :not(gp-equipment-pictogram) {
      grid-column: 2;
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .name {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .origin,
    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .unverified {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
      margin-top: var(--gp-space-2);
    }

    .weight {
      display: grid;
      gap: var(--gp-space-1);
    }

    .deviates {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      color: var(--gp-color-notice-text);
      font: var(--gp-text-body-s);
      --gp-icon-size: 16px;
    }

    .error {
      color: var(--gp-color-error-text);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .exercises {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .exercises li {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-3);
      min-height: 56px;
      padding: var(--gp-space-2) var(--gp-space-2) var(--gp-space-2) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
    }

    .exercises li button {
      flex-shrink: 0;
      min-width: 44px;
      min-height: 44px;
    }

    .exercises .text {
      display: grid;
      gap: 2px;
      min-width: 0;
      overflow-wrap: anywhere;
    }

    .exercises .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .exercises .off .text > span:first-child {
      color: var(--gp-color-text-secondary);
      text-decoration: line-through;
    }

    .removal-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .footer {
      position: sticky;
      bottom: 0;
      display: flex;
      justify-content: flex-end;
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-ground);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentEdit {
  private readonly store = inject(EquipmentStore);
  private readonly library = inject(ExerciseLibraryService);
  private readonly executability = inject(ExecutabilityService);
  private readonly language = inject(PreferencesService).language;
  private readonly format = inject(FormatService);
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly text = inject(EquipmentText);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly gyms = inject(GymStore);
  private readonly confirmations = inject(ConfirmService);
  private readonly backStack = inject(BackStackService);
  /** Administration: entfernt jedes Gerät sofort (ADR 0119). */
  protected readonly admin = inject(AccountService).isAdmin;
  protected readonly offline = inject(ConnectivityService).offline;

  /** Routenparameter: Gym und Gerät. */
  readonly id = input.required<string>();
  readonly equipmentId = input.required<string>();

  protected readonly weightFields = WEIGHT_FIELDS;
  protected readonly statuses = EQUIPMENT_STATUSES;
  protected readonly limit = EQUIPMENT_LIMITS.weight;
  protected readonly maxQuantity = EQUIPMENT_LIMITS.quantity;

  private readonly loaded = signal(false);
  private readonly model = signal<EquipmentModel | null>(null);
  private readonly types = signal<readonly EquipmentType[]>(DEFAULT_EQUIPMENT_TYPES);
  /** Eingaben; `null` bei einem Gewicht heißt „Wert des Datensatzes“. */
  protected readonly weights = signal<Weights>({
    weightMin: null,
    weightMax: null,
    weightStep: null,
  });
  private readonly restored = signal<ReadonlySet<WeightField>>(new Set());
  protected readonly quantity = signal(1);
  protected readonly area = signal('');
  private initialized: string | null = null;

  protected readonly item = computed(() => this.store.item(this.equipmentId()));
  protected readonly missing = computed(() => this.loaded() && this.item() === null);
  protected readonly hasWeights = computed(() =>
    WEIGHT_FIELDS.some((field) => this.weights()[field] !== null),
  );
  protected readonly invalid = computed(() =>
    rangeInvalid(this.weights().weightMin, this.weights().weightMax),
  );

  /** Übungen des Geräts samt Anpassungen in diesem Gym (#85): ergänzt nur hier, hier ausgeschlossen. */
  protected readonly exerciseRows = computed<ExerciseRow[]>(() => {
    const device = this.item();
    if (!device) return [];
    const byId = new Map((this.library.exercises() ?? []).map((item) => [item.id, item]));
    const de = this.language() === 'de';
    const overrides = this.executability
      .overridesOf(this.id())
      .filter((item) => item.equipmentId === device.id);
    const excluded = new Set(
      overrides.filter((item) => item.kind === 'excluded').map((item) => item.exerciseId),
    );
    const onlyHere = overrides
      .filter((item) => item.kind === 'added' && !device.exerciseIds.includes(item.exerciseId))
      .map((item) => item.exerciseId);
    const rows: ExerciseRow[] = [];
    for (const id of [...device.exerciseIds, ...onlyHere]) {
      const exercise = byId.get(id);
      // Nicht auflösbare Übungen (z. B. eine abgelehnte eigene Übung einer anderen Person) still überspringen
      if (!exercise) continue;
      rows.push({
        id,
        name: de ? exercise.nameDe : exercise.nameEn,
        onlyHere: !device.exerciseIds.includes(id),
        excluded: excluded.has(id),
      });
    }
    return rows;
  });

  protected readonly activeCount = computed(
    () => this.exerciseRows().filter((row) => !row.excluded).length,
  );

  constructor() {
    void this.store.types().then((types) => this.types.set(types));
    effect(() => {
      const gymId = this.id();
      untracked(() => void this.store.refresh(gymId).finally(() => this.loaded.set(true)));
    });
    // Eingaben einmal aus dem Gerät belegen, den Datensatz für „Wert des Datensatzes“ dazuladen
    effect(() => {
      const device = this.item();
      if (!device || this.initialized === device.id) return;
      this.initialized = device.id;
      untracked(() => {
        this.weights.set({
          weightMin: device.weightMin,
          weightMax: device.weightMax,
          weightStep: device.weightStep,
        });
        this.quantity.set(device.quantity);
        this.area.set(device.area ?? '');
        void this.store
          .model(device.modelId)
          .then((model) => this.model.set(model))
          .catch(() => undefined);
      });
    });
  }

  protected unchecked(device: GymEquipment): boolean {
    return this.text.unchecked(device);
  }

  /** Stand der Meldung (#87), unter den Status-Chips. */
  protected reportText(device: GymEquipment): string | null {
    return this.text.report(device);
  }

  /**
   * Herkunft und Stand der Daten (FA-HERST-07): „Herstellerdaten, Stand …“ mit dem Stand der Quelle und, wo eine
   * Vereinbarung es verlangt, ihrer Quellenangabe; sonst „von Mitgliedern erfasst“ mit der letzten Änderung.
   */
  protected origin(device: GymEquipment): string {
    const origin = this.t(`gyms.edit.origin.${device.origin ?? 'member'}`);
    const stand =
      device.origin === 'manufacturer' && device.sourceAsOf
        ? device.sourceAsOf
        : device.modelUpdatedAt;
    const text = stand
      ? this.t('gyms.edit.originStand', { origin, date: this.format.date(stand, 'year') })
      : origin;
    const attribution =
      device.origin === 'manufacturer'
        ? sourceAttribution(device.sourceId, this.catalog.catalog())
        : null;
    return attribution ? this.t('gyms.edit.originSource', { text, source: attribution }) : text;
  }

  /** Bei Herstellermodellen „weicht vom Hersteller ab“ (#135, FR-19), sonst vom Gerätedatensatz. */
  protected deviatesKey(device: GymEquipment): string {
    return device.origin === 'manufacturer'
      ? 'gyms.edit.deviatesManufacturer'
      : 'gyms.edit.deviates';
  }

  protected restoreKey(device: GymEquipment): string {
    return device.origin === 'manufacturer' ? 'gyms.edit.restoreManufacturer' : 'gyms.edit.restore';
  }

  /** Wert des Datensatzes als Text, wenn das Gerät hier abweicht und er bekannt ist; sonst leer. */
  protected deviates(device: GymEquipment, field: WeightField): string | null {
    if (this.restored().has(field) || !device[`${field}Custom`]) return null;
    const value = this.model()?.[field];
    return value === null || value === undefined
      ? this.t('gyms.edit.deviatesUnknown')
      : `${this.text.kg(value)} kg`;
  }

  protected setWeight(field: WeightField, value: number): void {
    this.weights.update((weights) => ({ ...weights, [field]: value }));
    this.restored.update((set) => new Set([...set].filter((item) => item !== field)));
  }

  protected restore(field: WeightField): void {
    const value = this.model()?.[field] ?? null;
    this.weights.update((weights) => ({ ...weights, [field]: value }));
    this.restored.update((set) => new Set([...set, field]));
  }

  protected startWeights(): void {
    this.weights.set({ weightMin: 5, weightMax: 100, weightStep: 5 });
  }

  protected async confirm(device: GymEquipment): Promise<void> {
    await this.store.confirm(device);
    this.toast.show(this.t('gyms.equipment.confirmed', { name: device.name }));
  }

  protected async report(device: GymEquipment, status: EquipmentStatus): Promise<void> {
    if (device.status === status) return;
    if (status === 'removed' && device.unverified) await this.store.remove(device, this.homegym());
    else await this.store.report(device, status);
    this.toast.show(
      status === 'removed' && !this.removableAtOnce(device)
        ? this.voteText(device)
        : this.t(`gyms.equipment.reported.${status}`, { name: device.name }),
    );
  }

  /** Steht das Gerät in einem Homegym (dort entfernt sofort, wer pflegen darf)? */
  private homegym(): boolean {
    const gym = this.gyms.mirrored(this.id());
    return gym ? isHomegym(gym) : false;
  }

  protected removableAtOnce(device: GymEquipment): boolean {
    return canRemoveAtOnce(device, this.homegym());
  }

  /** Erklärung unter „Falsch zugeordnet?“ (ADR 0119): sofort, per Stimme oder schon abgestimmt. */
  protected removalHint(device: GymEquipment): string {
    if (this.removableAtOnce(device)) return this.t('gyms.edit.removalAtOnce');
    const params = { needed: device.removalVotesNeeded ?? 2, votes: device.removalVotes ?? 0 };
    const hint = this.t(
      device.ownReport === 'removed' ? 'gyms.edit.removalVoted' : 'gyms.edit.removalVote',
      params,
    );
    return device.removalVoter ? hint : `${hint} ${this.t('gyms.edit.removalNoTie')}`;
  }

  /** „Aus dem Gym nehmen“ (mit Rückfrage) oder „Falsch zugeordnet“ als Stimme (ADR 0119). */
  protected async remove(device: GymEquipment): Promise<void> {
    if (!this.removableAtOnce(device)) {
      await this.store.remove(device, this.homegym());
      this.toast.show(this.voteText(device));
      return;
    }
    const confirmed = await this.confirmations.confirm({
      title: this.t('gyms.equipment.removeTitle', { name: device.name }),
      message: this.t('gyms.equipment.removeText'),
      confirmLabel: this.t('gyms.equipment.remove'),
      danger: true,
    });
    if (!confirmed) return;
    await this.store.remove(device, this.homegym());
    await this.removed(device);
  }

  /** Als Administration sofort für alle entfernen (ADR 0119), nur online. */
  protected async removeAsAdmin(device: GymEquipment): Promise<void> {
    const confirmed = await this.confirmations.confirm({
      title: this.t('gyms.equipment.removeTitle', { name: device.name }),
      message: this.t('gyms.equipment.adminRemoveText'),
      confirmLabel: this.t('gyms.equipment.adminRemove'),
      danger: true,
    });
    if (!confirmed) return;
    await this.store.removeAsAdmin(device);
    await this.removed(device);
  }

  private async removed(device: GymEquipment): Promise<void> {
    this.toast.show(this.t('gyms.equipment.removed', { name: device.name }));
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', this.id()], { replaceUrl: true });
  }

  private voteText(device: GymEquipment): string {
    const needed = device.removalVotesNeeded ?? 2;
    return this.t(device.removalVoter ? 'gyms.equipment.voted' : 'gyms.equipment.votedWithoutTie', {
      name: device.name,
      needed,
    });
  }

  protected async addExercises(device: GymEquipment): Promise<void> {
    const type = this.types().find((item) => item.id === device.typeId);
    const known = this.exerciseRows().map((row) => row.id);
    const picked = await this.sheets.open<ExercisesSheetResult, ExercisesSheetData>(
      ExercisesSheet,
      {
        label: this.t('gyms.edit.addExercises'),
        data: {
          typeId: device.typeId,
          libraryEquipment: type?.libraryEquipment ?? [],
          exclude: known,
          limit: EQUIPMENT_LIMITS.exercises - known.length,
        },
      },
    ).result;
    if (!picked || picked.ids.length === 0) return;
    if (picked.onlyHere)
      for (const exerciseId of picked.ids)
        await this.executability.setOverride(this.id(), exerciseId, device.id, 'added');
    else await this.store.addExercises(device.modelId, picked.ids);
    this.toast.show(
      this.t(picked.ids.length === 1 ? 'gyms.edit.addedOne' : 'gyms.edit.added', {
        count: picked.ids.length,
      }),
    );
  }

  /** Anpassung an diesem Gerät in diesem Gym setzen oder aufheben (#85). */
  protected async setOverride(
    device: GymEquipment,
    row: ExerciseRow,
    kind: 'excluded' | null,
  ): Promise<void> {
    await this.executability.setOverride(this.id(), row.id, device.id, kind);
    const key =
      kind === 'excluded'
        ? 'gyms.edit.excludedToast'
        : row.onlyHere
          ? 'gyms.edit.removedToast'
          : 'gyms.exercises.allowedToast';
    this.toast.show(this.t(key, { name: row.name }));
  }

  protected async save(device: GymEquipment): Promise<void> {
    const values: { -readonly [K in keyof EquipmentValues]: EquipmentValues[K] } = {};
    if (this.quantity() !== device.quantity) values.quantity = this.quantity();
    const area = blankToNull(this.area());
    if (area !== (device.area ?? null)) values.area = area;
    const restored = this.restored();
    for (const field of WEIGHT_FIELDS) {
      const value = this.weights()[field];
      if (restored.has(field)) {
        if (device[`${field}Custom`]) values[field] = null;
      } else if (value !== device[field] && value !== null) {
        values[field] = value;
      }
    }
    const model = this.model();
    await this.store.update(device, values, {
      weightMin: model?.weightMin ?? null,
      weightMax: model?.weightMax ?? null,
      weightStep: model?.weightStep ?? null,
    });
    this.toast.show(this.t('gyms.edit.saved', { name: device.name }));
    await this.router.navigate(['/gyms', this.id()], { replaceUrl: true });
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
