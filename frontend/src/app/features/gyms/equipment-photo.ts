import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import type { GymEquipment } from '../../core/gyms/equipment';
import { FormatService } from '../../core/format/format.service';
import {
  PHOTO_MAX_FILES,
  PHOTO_SURVEY_MAX_FILES,
  type PhotoCandidateView,
  type PhotoChoice,
  type PhotoDeviceView,
  type PhotoExisting,
  type PhotoResult,
  photoDevices,
  photoExisting,
  photoTypeIds,
  preselect,
} from '../../core/gyms/equipment-photo';
import {
  EquipmentPhotoService,
  type PhotoFailure,
  PhotoRecognitionError,
} from '../../core/gyms/equipment-photo.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { EquipmentPictogramTile } from './equipment-pictogram';

/** So viele Übungen je Kandidat sichtbar, der Rest hinter „Alle zeigen“. */
export const PHOTO_EXERCISES_SHOWN = 6;

type PhotoState = 'start' | 'collect' | 'working' | 'result' | 'error';

/**
 * Fortschritt der Erkennung: Index des Fotos, das gerade ausgewertet wird, und Zahl der Fotos; `all`, wenn alle Fotos
 * in einer Anfrage ausgewertet werden (Studio erfassen).
 */
interface PhotoProgress {
  readonly current: number;
  readonly total: number;
  readonly all?: boolean;
}

/**
 * „Per Foto erkennen“ (#253, ADR 0109): Hinweis zum Bild, dann „Foto aufnehmen“ (Kamera erst nach Antippen, über das
 * Dateifeld des Systems) oder „Aus Galerie wählen“ (bis zu {@link PHOTO_MAX_FILES} Fotos auf einmal). Während der
 * Erkennung laufen die Fotos als Vorschau mit Lichtstreifen (`gp-scan`, ohne Bewegung nur der Rahmen) und dem
 * Fortschritt durch; jedes Foto ist eine eigene Anfrage, die Vorschau bleibt auf dem Gerät. Danach je erkanntem Gerät
 * (mehrere je Foto) die Kandidaten mit Sicherheit, sichtbaren Merkmalen und den Übungen ihres Gerätetyps; weitere
 * Fotos lassen sich anhängen. Gibt es den gewählten Kandidaten im Gym schon (`inventory`), steht die Zahl der Geräte
 * dabei und die Frage, ob eines dazukommen soll (ohne Antwort nicht). Gespeichert wird hier nichts: `devicesChosen`
 * meldet je übernommenem Gerät den gewählten Kandidaten, bei vorhandenen mit dem Gerät, das eines mehr bekommt (der
 * Aufrufer übernimmt über die bestehenden Wege), `exerciseChosen` eine Übung daraus (Übung ersetzen im Training).
 * „Von Hand suchen“ führt jederzeit zurück.
 *
 * Geräte übernehmen (`equipment`, ADR 0124): Fotos werden erst gesammelt (Kamera nacheinander oder Galerie, bis zu
 * {@link PHOTO_SURVEY_MAX_FILES}, einzeln wieder entfernbar), „Fotos auswerten“ schickt alle in einer Anfrage
 * (`EquipmentPhotoService.survey`, ein Foto allein über die Einzelerkennung). Jedes Gerät erscheint einmal mit den
 * Fotos, auf denen es zu sehen ist, der erkannten Anzahl und den abgelesenen Gewichten; beides geht mit `device` an den
 * Aufrufer.
 */
@Component({
  selector: 'gp-equipment-photo',
  imports: [Button, EquipmentPictogramTile, Icon, NgTemplateOutlet, OnlineOnly, TranslatePipe],
  template: `
    <section class="photo" aria-labelledby="equipment-photo-title" data-testid="equipment-photo">
      <h3 id="equipment-photo-title" class="label">{{ 'equipmentPhoto.title' | translate }}</h3>
      @switch (state()) {
        @case ('start') {
          <p class="hint">{{ 'equipmentPhoto.privacy' | translate }}</p>
          @if (mode() === 'equipment') {
            <p class="hint">{{ 'equipmentPhoto.surveyHint' | translate: { count: surveyMax } }}</p>
          }
          <ng-container *ngTemplateOutlet="pickers" />
        }
        @case ('collect') {
          <div class="collect" data-testid="photo-collect">
            @for (note of notes(); track note.key) {
              <p class="hint" role="alert" data-testid="photo-collect-note">
                {{ note.key | translate: note.params }}
              </p>
            }
            <p class="hint" role="status">
              {{
                'equipmentPhoto.collected' | translate: { count: pending().length, max: surveyMax }
              }}
            </p>
            <ul class="thumbs" [attr.aria-label]="'equipmentPhoto.collectedList' | translate">
              @for (url of pendingPreviews(); track $index; let number = $index) {
                <li class="thumb pending" data-testid="photo-pending">
                  @if (url) {
                    <img [src]="url" alt="" />
                  }
                  <span class="number" aria-hidden="true">{{ number + 1 }}</span>
                  <button
                    gpButton="icon"
                    type="button"
                    class="remove"
                    data-testid="photo-remove"
                    [attr.aria-label]="'equipmentPhoto.remove' | translate: { number: number + 1 }"
                    (click)="remove(number)"
                  >
                    <gp-icon name="close" />
                  </button>
                </li>
              }
            </ul>
            <p class="hint">{{ 'equipmentPhoto.collectHint' | translate }}</p>
            @if (pending().length < surveyMax) {
              <ng-container *ngTemplateOutlet="pickers" />
            }
            <div class="actions">
              <button
                gpButton="primary"
                type="button"
                gpOnlineOnly="equipmentPhoto.offline"
                data-testid="photo-evaluate"
                (click)="evaluate()"
              >
                {{
                  (pending().length === 1
                    ? 'equipmentPhoto.evaluateOne'
                    : 'equipmentPhoto.evaluate'
                  ) | translate: { count: pending().length }
                }}
              </button>
              <button gpButton="text" type="button" (click)="discard()">
                {{ 'equipmentPhoto.discard' | translate }}
              </button>
            </div>
          </div>
        }
        @case ('working') {
          <div class="working" role="status" data-testid="photo-working">
            <div class="thumbs" aria-hidden="true">
              @for (url of previews(); track $index) {
                <div
                  class="thumb"
                  [class.gp-scan]="progress().all || $index === progress().current"
                  [class.done]="$index < progress().current"
                >
                  @if (url) {
                    <img [src]="url" alt="" />
                  }
                </div>
              }
            </div>
            <p class="hint">
              @if (progress().all) {
                {{ 'equipmentPhoto.workingSurvey' | translate: { count: progress().total } }}
              } @else if (progress().total > 1) {
                {{
                  'equipmentPhoto.workingMany'
                    | translate: { current: progress().current + 1, total: progress().total }
                }}
              } @else {
                {{ 'equipmentPhoto.working' | translate }}
              }
            </p>
          </div>
        }
        @case ('error') {
          <p class="hint" role="alert" data-testid="photo-error">
            {{ 'equipmentPhoto.failure.' + failure() | translate }}
          </p>
          @if (failure() !== 'limit') {
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'equipmentPhoto.retry' | translate }}
            </button>
          }
        }
        @case ('result') {
          @if (notes().length > 0) {
            <ul class="notes" data-testid="photo-notes">
              @for (note of notes(); track note.key) {
                <li>{{ note.key | translate: note.params }}</li>
              }
            </ul>
          }
          @if (devices().length === 0) {
            <p class="hint" role="status" data-testid="photo-none">
              {{ 'equipmentPhoto.none' | translate }}
            </p>
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'equipmentPhoto.retry' | translate }}
            </button>
          } @else {
            <p class="hint" role="status">
              {{
                (devices().length === 1
                  ? 'equipmentPhoto.foundDevicesOne'
                  : 'equipmentPhoto.foundDevices'
                ) | translate: { count: devices().length }
              }}
            </p>
            @for (device of devices(); track device.key; let number = $index) {
              @if (mode() === 'exercise') {
                <section
                  class="device"
                  data-testid="photo-device"
                  [attr.aria-labelledby]="'photo-device-' + device.key"
                >
                  <h4 class="device-title" [id]="'photo-device-' + device.key">
                    {{ deviceTitle(device, number) }}
                  </h4>
                  <ul class="candidates">
                    @for (view of device.candidates; track view.type.id) {
                      <li
                        class="candidate"
                        data-testid="photo-candidate"
                        [attr.data-type]="view.type.id"
                      >
                        <ng-container *ngTemplateOutlet="summary; context: { $implicit: view }" />
                        @if (view.exerciseIds.length === 0) {
                          <p class="sub">{{ 'equipmentPhoto.noExercises' | translate }}</p>
                        } @else {
                          <p class="sub" [id]="'photo-ex-' + device.key + view.type.id">
                            {{ 'equipmentPhoto.pickExercise' | translate }}
                          </p>
                          <ul
                            class="exercises"
                            [attr.aria-labelledby]="'photo-ex-' + device.key + view.type.id"
                          >
                            @for (id of shown(view); track id) {
                              <li>
                                <button
                                  type="button"
                                  class="exercise"
                                  data-testid="photo-exercise"
                                  [attr.data-exercise]="id"
                                  (click)="exerciseChosen.emit(id)"
                                >
                                  {{ exerciseName(id) }}
                                </button>
                              </li>
                            }
                          </ul>
                          @if (view.exerciseIds.length > shown(view).length) {
                            <button gpButton="text" type="button" (click)="expand(view.type.id)">
                              {{
                                'equipmentPhoto.showAll'
                                  | translate: { count: view.exerciseIds.length }
                              }}
                            </button>
                          }
                        }
                      </li>
                    }
                  </ul>
                </section>
              } @else {
                <fieldset class="device" data-testid="photo-device">
                  <legend class="device-title">{{ deviceTitle(device, number) }}</legend>
                  @if (foundText(device); as found) {
                    <p class="sub found" data-testid="photo-found">{{ found }}</p>
                  }
                  <ul class="candidates">
                    @for (view of device.candidates; track view.type.id) {
                      <li
                        class="candidate"
                        data-testid="photo-candidate"
                        [attr.data-type]="view.type.id"
                        [class.selected]="selection()[device.key] === view.type.id"
                      >
                        <label class="pick">
                          <input
                            type="radio"
                            [name]="'photo-' + device.key"
                            [checked]="selection()[device.key] === view.type.id"
                            (change)="select(device.key, view.type.id)"
                          />
                          <ng-container *ngTemplateOutlet="summary; context: { $implicit: view }" />
                        </label>
                        @if (existing(view); as known) {
                          <p class="sub in-gym" data-testid="photo-in-gym">
                            {{
                              (known.count === 1
                                ? 'equipmentPhoto.inGymOne'
                                : 'equipmentPhoto.inGym'
                              ) | translate: { count: known.count }
                            }}
                          </p>
                        }
                        <details class="details">
                          <summary>
                            {{
                              'equipmentPhoto.exercises'
                                | translate: { count: view.exerciseIds.length }
                            }}
                          </summary>
                          <ul class="names">
                            @for (id of view.exerciseIds; track id) {
                              <li>{{ exerciseName(id) }}</li>
                            }
                          </ul>
                        </details>
                      </li>
                    }
                    <li class="candidate skip" [class.selected]="selection()[device.key] === null">
                      <label class="pick">
                        <input
                          type="radio"
                          [name]="'photo-' + device.key"
                          [checked]="selection()[device.key] === null"
                          (change)="select(device.key, null)"
                        />
                        <span class="name">{{ 'equipmentPhoto.skip' | translate }}</span>
                      </label>
                    </li>
                  </ul>
                  @if (chosenExisting(device); as known) {
                    <div
                      class="again"
                      role="group"
                      data-testid="photo-again"
                      [attr.aria-labelledby]="'photo-again-' + device.key"
                    >
                      <p class="question" [id]="'photo-again-' + device.key">
                        {{
                          (known.count === 1
                            ? 'equipmentPhoto.againQuestionOne'
                            : 'equipmentPhoto.againQuestion'
                          ) | translate: { count: known.count }
                        }}
                      </p>
                      <label class="pick">
                        <input
                          type="radio"
                          [name]="'photo-again-' + device.key"
                          [checked]="again()[device.key] === true"
                          (change)="answer(device.key, true)"
                        />
                        <span>
                          {{ 'equipmentPhoto.againAdd' | translate: { count: known.count + 1 } }}
                        </span>
                      </label>
                      <label class="pick">
                        <input
                          type="radio"
                          [name]="'photo-again-' + device.key"
                          [checked]="again()[device.key] !== true"
                          (change)="answer(device.key, false)"
                        />
                        <span>{{ 'equipmentPhoto.againKeep' | translate }}</span>
                      </label>
                    </div>
                  }
                </fieldset>
              }
            }
            @if (mode() === 'equipment') {
              <button
                gpButton="primary"
                type="button"
                data-testid="photo-adopt"
                [disabled]="chosen().length === 0"
                (click)="devicesChosen.emit(chosen())"
              >
                {{
                  (chosen().length === 1 ? 'equipmentPhoto.adoptOne' : 'equipmentPhoto.adopt')
                    | translate: { count: chosen().length }
                }}
              </button>
            }
          }
          @if (devices().length > 0) {
            <p class="hint">{{ 'equipmentPhoto.more' | translate }}</p>
            <ng-container *ngTemplateOutlet="pickers" />
          }
        }
      }
      <button gpButton="text" type="button" data-testid="photo-manual" (click)="cancelled.emit()">
        {{ 'equipmentPhoto.manual' | translate }}
      </button>
      <input
        #camera
        class="file"
        type="file"
        accept="image/*"
        capture="environment"
        tabindex="-1"
        aria-hidden="true"
        data-testid="photo-camera-input"
        (change)="picked($event)"
      />
      <input
        #gallery
        class="file"
        type="file"
        multiple
        accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
        tabindex="-1"
        aria-hidden="true"
        data-testid="photo-file"
        (change)="picked($event)"
      />
      <ng-template #pickers>
        <div class="actions">
          <button
            gpButton="primary"
            type="button"
            gpOnlineOnly="equipmentPhoto.offline"
            data-testid="photo-camera"
            (click)="camera.click()"
          >
            <gp-icon name="camera" />
            {{ 'equipmentPhoto.camera' | translate }}
          </button>
          <button
            gpButton="secondary"
            type="button"
            gpOnlineOnly="equipmentPhoto.offline"
            data-testid="photo-gallery"
            (click)="gallery.click()"
          >
            <gp-icon name="upload" />
            {{ 'equipmentPhoto.gallery' | translate }}
          </button>
        </div>
      </ng-template>
      <ng-template #summary let-view>
        <span class="summary-row">
          <gp-equipment-pictogram [typeId]="view.type.kindId" [deviceTypeId]="view.type.id" />
          <span class="summary">
            <span class="head">
              <span class="name">{{ view.name }}</span>
              <span class="level" [attr.data-level]="view.level">
                {{ 'equipmentPhoto.level.' + view.level | translate }}
              </span>
            </span>
            @if (view.candidate.catalogModel; as model) {
              <span class="sub">
                {{
                  'equipmentPhoto.model'
                    | translate: { manufacturer: model.manufacturer, model: model.name }
                }}
              </span>
            } @else if (view.candidate.manufacturer) {
              <span class="sub">
                {{
                  'equipmentPhoto.readBrand'
                    | translate
                      : {
                          manufacturer: view.candidate.manufacturer,
                          model: view.candidate.model ?? '',
                        }
                }}
              </span>
            }
            @if (view.candidate.features.length > 0) {
              <span class="sub">
                {{ 'equipmentPhoto.features' | translate }}
                {{ view.candidate.features.join(' · ') }}
              </span>
            }
          </span>
        </span>
      </ng-template>
    </section>
  `,
  styles: `
    .photo {
      display: grid;
      gap: var(--gp-space-3);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .hint,
    .sub {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .sub {
      display: block;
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

    .thumbs {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: var(--gp-space-2);
    }

    .thumb {
      width: 128px;
      aspect-ratio: 3 / 4;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      overflow: hidden;
      opacity: 0.55;
      transition: opacity var(--gp-motion-transition);
    }

    .thumb:only-child {
      width: min(240px, 70%);
    }

    .thumb.gp-scan,
    .thumb.done {
      opacity: 1;
    }

    .collect {
      display: grid;
      gap: var(--gp-space-3);
    }

    ul.thumbs {
      margin: 0;
      padding: 0;
      list-style: none;
      justify-content: flex-start;
    }

    .thumb.pending {
      position: relative;
      width: 96px;
      opacity: 1;
    }

    .thumb .number {
      position: absolute;
      inset-block-start: var(--gp-space-1);
      inset-inline-start: var(--gp-space-1);
      min-width: 24px;
      padding: 0 var(--gp-space-1);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-label);
      text-align: center;
    }

    .thumb .remove {
      position: absolute;
      inset-block-start: 0;
      inset-inline-end: 0;
    }

    .found {
      font: var(--gp-text-label);
    }

    .thumb img {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .notes {
      margin: 0;
      padding-inline-start: var(--gp-space-4);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .device {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      border: 0;
      min-width: 0;
    }

    .device-title {
      padding: 0;
      margin: 0 0 var(--gp-space-2);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-secondary);
    }

    .candidates,
    .exercises,
    .names {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .candidate {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .candidate.selected {
      border-color: var(--gp-color-action);
    }

    .pick {
      display: flex;
      align-items: flex-start;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      cursor: pointer;
    }

    .pick input {
      flex: none;
      width: 22px;
      height: 22px;
      margin: 2px 0 0;
      accent-color: var(--gp-color-action);
    }

    .again {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .question {
      margin: 0;
      font: var(--gp-text-body-m);
    }

    .in-gym {
      font: var(--gp-text-label);
    }

    .skip .pick {
      align-items: center;
    }

    .summary-row {
      display: flex;
      flex: 1;
      align-items: flex-start;
      gap: var(--gp-space-3);
      min-width: 0;
      --gp-pictogram-size: 40px;
    }

    .summary {
      display: grid;
      gap: var(--gp-space-1);
      flex: 1;
      min-width: 0;
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .name {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .skip .name {
      font: var(--gp-text-body-m);
      color: var(--gp-color-text-secondary);
    }

    .level {
      font: var(--gp-text-label);
      color: var(--gp-color-text-secondary);
    }

    .level[data-level='high'] {
      color: var(--gp-color-action-text);
    }

    .names {
      padding-top: var(--gp-space-2);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .details summary {
      min-height: var(--gp-touch-min);
      display: flex;
      align-items: center;
      cursor: pointer;
      color: var(--gp-color-action-text);
    }

    .exercise {
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .exercise:hover {
      border-color: var(--gp-color-outline);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentPhoto {
  /** `equipment`: Geräte übernehmen (Gerät hinzufügen); `exercise`: Übung daraus wählen (Übung ersetzen). */
  readonly mode = input<'equipment' | 'exercise'>('equipment');
  /** Übungen, die nicht zur Wahl stehen (schon im Training). */
  readonly exclude = input<readonly string[]>([]);
  /** Geräte, die es im Gym schon gibt (leer = nicht prüfen, z. B. in der Abhakliste). */
  readonly inventory = input<readonly GymEquipment[]>([]);

  /** Je übernommenem Gerät der gewählte Kandidat, in der Reihenfolge der Geräte. */
  readonly devicesChosen = output<readonly PhotoChoice[]>();
  readonly exerciseChosen = output<string>();
  readonly cancelled = output<void>();

  private readonly photos = inject(EquipmentPhotoService);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  protected readonly surveyMax = PHOTO_SURVEY_MAX_FILES;
  /** Gesammelte, noch nicht ausgewertete Fotos (Geräte übernehmen); nur im Speicher des Geräts. */
  protected readonly pending = signal<readonly File[]>([]);
  protected readonly pendingPreviews = signal<readonly (string | null)[]>([]);

  protected readonly state = signal<PhotoState>('start');
  protected readonly failure = signal<PhotoFailure>('unavailable');
  protected readonly progress = signal<PhotoProgress>({ current: 0, total: 0 });
  /** Vorschau der Fotos nur auf dem Gerät (Objekt-URLs, nach der Erkennung freigegeben). */
  protected readonly previews = signal<readonly (string | null)[]>([]);
  /** Hinweise zum letzten Durchgang (zu viele Fotos, nicht ausgewertete Fotos, Tagesgrenze). */
  protected readonly notes = signal<readonly { key: string; params?: Record<string, unknown> }[]>(
    [],
  );
  /** Gewählter Gerätetyp je Gerät (`null` = nicht übernehmen). */
  protected readonly selection = signal<Readonly<Record<string, string | null>>>({});
  /** Antwort auf „Soll eines dazukommen?“ je Gerät, dessen Kandidat es im Gym schon gibt (fehlt = nein). */
  protected readonly again = signal<Readonly<Record<string, boolean>>>({});
  private readonly results = signal<readonly PhotoResult[]>([]);
  private readonly expanded = signal<ReadonlySet<string>>(new Set());

  private readonly names = computed(() => {
    const language = this.language();
    return new Map(
      (this.library.exercises() ?? []).map((exercise) => [
        exercise.id,
        (language === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe,
      ]),
    );
  });

  protected readonly devices = computed(() => {
    const names = this.names();
    const exclude = new Set(this.exclude());
    const language = this.language();
    return photoDevices(
      this.results(),
      this.catalog.catalog(),
      language,
      (id) => names.has(id) && !exclude.has(id),
    ).map((device) => ({
      ...device,
      candidates: device.candidates.map((view) => ({
        ...view,
        exerciseIds: [...view.exerciseIds].sort((a, b) =>
          (names.get(a) ?? '').localeCompare(names.get(b) ?? '', language),
        ),
      })),
    }));
  });

  /** Gewählte Kandidaten aller Geräte, die übernommen werden; vorhandene nur, wenn eines dazukommen soll. */
  protected readonly chosen = computed((): PhotoChoice[] => {
    const selection = this.selection();
    const again = this.again();
    return this.devices().flatMap((device) => {
      const view = device.candidates.find((c) => c.type.id === selection[device.key]);
      if (!view) return [];
      const existing = this.existing(view);
      if (existing && again[device.key] !== true) return [];
      return [{ view, existing, device: { count: device.count, weights: device.weights } }];
    });
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.releasePreviews();
      this.releasePending();
    });
  }

  protected deviceTitle(device: PhotoDeviceView, index: number): string {
    const parts: string[] = [];
    const photos = this.results().reduce((sum, result) => sum + (result.photoCount ?? 1), 0);
    if (photos > 1)
      parts.push(
        device.photos.length > 1
          ? this.t('equipmentPhoto.photoNumbers', { numbers: device.photos.join(', ') })
          : this.t('equipmentPhoto.photoNumber', { number: device.photo }),
      );
    parts.push(this.t('equipmentPhoto.deviceNumber', { number: index + 1 }));
    if (device.position) parts.push(device.position);
    return parts.join(' · ');
  }

  /** „3 Stück · abgelesen 5–100 kg · Schritt 5 kg“; `null` ohne Anzahl über 1 und ohne Gewichte. */
  protected foundText(device: PhotoDeviceView): string | null {
    const parts: string[] = [];
    if (device.count > 1) parts.push(this.t('equipmentPhoto.count', { count: device.count }));
    const weights = device.weights;
    if (weights) {
      const kg = (value: number) => this.format.number(value, 2);
      const range =
        weights.min !== null && weights.max !== null
          ? this.t('equipmentPhoto.weightRange', { min: kg(weights.min), max: kg(weights.max) })
          : weights.min !== null
            ? this.t('equipmentPhoto.weightFrom', { min: kg(weights.min) })
            : weights.max !== null
              ? this.t('equipmentPhoto.weightTo', { max: kg(weights.max) })
              : null;
      const read = [
        range,
        weights.step !== null
          ? this.t('equipmentPhoto.weightStep', { step: kg(weights.step) })
          : null,
      ]
        .filter((part) => part !== null)
        .join(' · ');
      parts.push(this.t('equipmentPhoto.weightsRead', { weights: read }));
    }
    return parts.length > 0 ? parts.join(' · ') : null;
  }

  protected select(key: string, typeId: string | null): void {
    this.selection.update((selection) => ({ ...selection, [key]: typeId }));
  }

  protected answer(key: string, add: boolean): void {
    this.again.update((again) => ({ ...again, [key]: add }));
  }

  /** Geräte dieses Kandidaten, die es im Gym schon gibt. */
  protected existing(view: PhotoCandidateView): PhotoExisting | null {
    return photoExisting(view.candidate, this.inventory());
  }

  /** Vorhandene Geräte zum gewählten Kandidaten eines Geräts (dann steht die Frage „Soll eines dazukommen?“). */
  protected chosenExisting(device: PhotoDeviceView): PhotoExisting | null {
    const view = device.candidates.find((c) => c.type.id === this.selection()[device.key]);
    return view ? this.existing(view) : null;
  }

  protected shown(view: PhotoCandidateView): readonly string[] {
    return this.expanded().has(view.type.id)
      ? view.exerciseIds
      : view.exerciseIds.slice(0, PHOTO_EXERCISES_SHOWN);
  }

  protected expand(typeId: string): void {
    this.expanded.update((set) => new Set([...set, typeId]));
  }

  protected exerciseName(id: string): string {
    return this.names().get(id) ?? '';
  }

  protected restart(): void {
    this.releasePending();
    this.results.set([]);
    this.selection.set({});
    this.again.set({});
    this.notes.set([]);
    this.state.set('start');
  }

  /**
   * Wertet die gewählten Fotos nacheinander aus und hängt die Geräte an die bisherigen an. Fällt ein Foto aus, gehen
   * die übrigen weiter; Tagesgrenze und fehlende Verbindung beenden den Durchgang. Ohne ein einziges Ergebnis zeigt
   * der Baustein den Fehler, sonst das Ergebnis mit einem Hinweis.
   */
  protected async picked(event: Event): Promise<void> {
    const field = event.target as HTMLInputElement;
    const all = [...(field.files ?? [])];
    // Dateien sofort aus dem Feld lösen: die Bilder bleiben nur bis zur Antwort im Speicher
    field.value = '';
    if (all.length === 0) return;
    if (this.mode() === 'equipment') {
      this.collect(all);
      return;
    }
    await this.oneByOne(all);
  }

  /** Fotos zum Sammeln hinzufügen (höchstens {@link PHOTO_SURVEY_MAX_FILES}, der Rest mit Hinweis nicht). */
  private collect(files: readonly File[]): void {
    const free = PHOTO_SURVEY_MAX_FILES - this.pending().length;
    const added = files.slice(0, Math.max(0, free));
    this.notes.set(
      files.length > added.length
        ? [{ key: 'equipmentPhoto.tooMany', params: { count: PHOTO_SURVEY_MAX_FILES } }]
        : [],
    );
    this.pending.update((pending) => [...pending, ...added]);
    this.pendingPreviews.update((previews) => [...previews, ...added.map(preview)]);
    this.state.set('collect');
  }

  protected remove(index: number): void {
    this.notes.set([]);
    const url = this.pendingPreviews()[index];
    if (url) URL.revokeObjectURL(url);
    this.pending.update((pending) => pending.filter((_, i) => i !== index));
    this.pendingPreviews.update((previews) => previews.filter((_, i) => i !== index));
    if (this.pending().length === 0) this.state.set(this.results().length > 0 ? 'result' : 'start');
  }

  protected discard(): void {
    this.releasePending();
    this.notes.set([]);
    this.state.set(this.results().length > 0 ? 'result' : 'start');
  }

  /**
   * Wertet alle gesammelten Fotos in einer Anfrage aus (ein Foto allein über die Einzelerkennung) und hängt die Geräte
   * an die bisherigen an. Fällt die Auswertung aus, bleiben die Fotos gesammelt und der Grund steht darüber.
   */
  protected async evaluate(): Promise<void> {
    const files = this.pending();
    if (files.length === 0) return;
    this.notes.set([]);
    this.previews.set(this.pendingPreviews());
    this.progress.set({ current: 0, total: files.length, all: files.length > 1 });
    this.state.set('working');
    let result: PhotoResult;
    try {
      result =
        files.length === 1
          ? await this.photos.recognize(files[0])
          : await this.photos.survey(files);
    } catch (error) {
      // Die Fotos bleiben gesammelt (Vorschau inklusive), damit niemand das Studio noch einmal fotografieren muss
      this.previews.set([]);
      const failed = error instanceof PhotoRecognitionError ? error : null;
      this.notes.set([
        failed?.photo
          ? { key: 'equipmentPhoto.unreadable', params: { number: failed.photo } }
          : { key: 'equipmentPhoto.failure.' + (failed?.reason ?? 'unavailable') },
      ]);
      this.state.set('collect');
      return;
    }
    this.previews.set([]);
    this.releasePending();
    await this.show([result], result.incomplete ? [{ key: 'equipmentPhoto.incomplete' }] : []);
  }

  /** Übung ersetzen: Fotos einzeln nacheinander, je Foto eine Anfrage. */
  private async oneByOne(all: readonly File[]): Promise<void> {
    const files = all.slice(0, PHOTO_MAX_FILES);
    const notes: { key: string; params?: Record<string, unknown> }[] = [];
    if (all.length > files.length)
      notes.push({ key: 'equipmentPhoto.tooMany', params: { count: PHOTO_MAX_FILES } });
    this.releasePreviews();
    this.previews.set(files.map(preview));
    this.progress.set({ current: 0, total: files.length });
    this.state.set('working');
    const results: PhotoResult[] = [];
    let failed = 0;
    let stop: PhotoFailure | null = null;
    for (const [index, file] of files.entries()) {
      this.progress.set({ current: index, total: files.length });
      try {
        results.push(await this.photos.recognize(file));
      } catch (error) {
        const reason = error instanceof PhotoRecognitionError ? error.reason : 'unavailable';
        failed++;
        if (reason === 'limit' || reason === 'offline') {
          stop = reason;
          failed += files.length - index - 1;
          break;
        }
        this.failure.set(reason);
      }
    }
    this.releasePreviews();
    if (results.length === 0 && this.results().length === 0) {
      this.failure.set(stop ?? this.failure());
      this.state.set('error');
      return;
    }
    if (failed > 0)
      notes.push({
        key: failed === 1 ? 'equipmentPhoto.partialOne' : 'equipmentPhoto.partial',
        params: { count: failed },
      });
    if (stop) notes.push({ key: 'equipmentPhoto.failure.' + stop });
    await this.show(results, notes);
  }

  /** Neue Ergebnisse anzeigen: unbekannte Typen nachladen, anhängen, neue Geräte vorauswählen. */
  private async show(
    results: readonly PhotoResult[],
    notes: readonly { key: string; params?: Record<string, unknown> }[],
  ): Promise<void> {
    // Typen, die der Spiegel (noch) nicht kennt, fielen sonst still weg („Kein bekanntes Gerät erkannt“):
    // einmal nachladen, bevor das Ergebnis erscheint
    const known = new Set(this.catalog.catalog()?.deviceTypes.map((type) => type.id) ?? []);
    if ([...photoTypeIds(results)].some((id) => !known.has(id))) await this.catalog.refresh();
    const before = new Set(this.devices().map((device) => device.key));
    this.results.update((previous) => [...previous, ...results]);
    this.selection.update((selection) => {
      const next = { ...selection };
      for (const device of this.devices())
        if (!before.has(device.key)) next[device.key] = preselect(device);
      return next;
    });
    this.notes.set(notes);
    this.state.set('result');
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  private releasePreviews(): void {
    for (const url of this.previews()) if (url) URL.revokeObjectURL(url);
    this.previews.set([]);
  }

  private releasePending(): void {
    for (const url of this.pendingPreviews()) if (url) URL.revokeObjectURL(url);
    this.pendingPreviews.set([]);
    this.pending.set([]);
  }
}

/** Objekt-URL für die Vorschau; ohne Unterstützung (Tests, alte Browser) ein leerer Rahmen. */
function preview(file: Blob): string | null {
  try {
    return URL.createObjectURL(file);
  } catch {
    return null;
  }
}

export interface EquipmentPhotoSheetData {
  /** Übungen, die schon im Training sind. */
  readonly exclude: readonly string[];
}

/**
 * „Was kann ich an diesem Gerät machen?“ im Training (#253, Übung ersetzen #72): Foto, Kandidaten mit ihren Übungen,
 * Ergebnis ist die gewählte Übung (oder nichts).
 */
@Component({
  selector: 'gp-equipment-photo-sheet',
  imports: [EquipmentPhoto, TranslatePipe],
  template: `
    <h2 class="title">{{ 'equipmentPhoto.sheetTitle' | translate }}</h2>
    <gp-equipment-photo
      mode="exercise"
      [exclude]="data.exclude"
      (exerciseChosen)="ref.close($event)"
      (cancelled)="ref.close()"
    />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentPhotoSheet {
  protected readonly data = inject<EquipmentPhotoSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
}
