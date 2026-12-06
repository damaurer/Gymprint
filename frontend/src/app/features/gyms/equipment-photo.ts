import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import {
  type PhotoCandidateView,
  type PhotoResult,
  photoCandidates,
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

/** So viele Übungen je Kandidat sichtbar, der Rest hinter „Alle zeigen“. */
export const PHOTO_EXERCISES_SHOWN = 6;

type PhotoState = 'start' | 'working' | 'result' | 'error';

/**
 * „Per Foto erkennen“ (#253, ADR 0109): Hinweis zum Bild, dann „Foto aufnehmen“ (Kamera erst nach Antippen, über das
 * Dateifeld des Systems) oder „Aus Galerie wählen“. Danach die Kandidaten als Auswahlkarten mit Sicherheit, sichtbaren
 * Merkmalen und den Übungen ihres Gerätetyps. Gespeichert wird hier nichts: `equipment` meldet den gewählten
 * Kandidaten (der Aufrufer übernimmt ihn über die bestehenden Wege), `exercise` eine Übung daraus (Übung ersetzen im
 * Training). „Von Hand suchen“ führt jederzeit zurück.
 */
@Component({
  selector: 'gp-equipment-photo',
  imports: [Button, Icon, OnlineOnly, TranslatePipe],
  template: `
    <section class="photo" aria-labelledby="equipment-photo-title" data-testid="equipment-photo">
      <h3 id="equipment-photo-title" class="label">{{ 'equipmentPhoto.title' | translate }}</h3>
      @switch (state()) {
        @case ('start') {
          <p class="hint">{{ 'equipmentPhoto.privacy' | translate }}</p>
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
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            tabindex="-1"
            aria-hidden="true"
            data-testid="photo-file"
            (change)="picked($event)"
          />
        }
        @case ('working') {
          <p class="hint" role="status" data-testid="photo-working">
            {{ 'equipmentPhoto.working' | translate }}
          </p>
        }
        @case ('error') {
          <p class="hint" role="alert" data-testid="photo-error">
            {{ 'equipmentPhoto.failure.' + failure() | translate }}
          </p>
          @if (failure() !== 'limit') {
            <button gpButton="secondary" type="button" (click)="state.set('start')">
              {{ 'equipmentPhoto.retry' | translate }}
            </button>
          }
        }
        @case ('result') {
          @if (views().length === 0) {
            <p class="hint" role="status" data-testid="photo-none">
              {{ 'equipmentPhoto.none' | translate }}
            </p>
            <button gpButton="secondary" type="button" (click)="state.set('start')">
              {{ 'equipmentPhoto.retry' | translate }}
            </button>
          } @else {
            <p class="hint" role="status">
              {{ 'equipmentPhoto.found' | translate: { count: views().length } }}
            </p>
            <ul class="candidates" [attr.aria-label]="'equipmentPhoto.candidates' | translate">
              @for (view of views(); track view.type.id) {
                <li class="candidate" data-testid="photo-candidate" [attr.data-type]="view.type.id">
                  <div class="head">
                    <span class="name">{{ view.name }}</span>
                    <span class="level" [attr.data-level]="view.level">
                      {{ 'equipmentPhoto.level.' + view.level | translate }}
                    </span>
                  </div>
                  @if (view.candidate.catalogModel; as model) {
                    <p class="sub">
                      {{
                        'equipmentPhoto.model'
                          | translate: { manufacturer: model.manufacturer, model: model.name }
                      }}
                    </p>
                  } @else if (view.candidate.manufacturer) {
                    <p class="sub">
                      {{
                        'equipmentPhoto.readBrand'
                          | translate
                            : {
                                manufacturer: view.candidate.manufacturer,
                                model: view.candidate.model ?? '',
                              }
                      }}
                    </p>
                  }
                  @if (view.candidate.features.length > 0) {
                    <p class="sub">
                      {{ 'equipmentPhoto.features' | translate }}
                      {{ view.candidate.features.join(' · ') }}
                    </p>
                  }
                  @if (mode() === 'exercise') {
                    @if (view.exerciseIds.length === 0) {
                      <p class="sub">{{ 'equipmentPhoto.noExercises' | translate }}</p>
                    } @else {
                      <p class="sub" [id]="'photo-ex-' + view.type.id">
                        {{ 'equipmentPhoto.pickExercise' | translate }}
                      </p>
                      <ul class="exercises" [attr.aria-labelledby]="'photo-ex-' + view.type.id">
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
                            'equipmentPhoto.showAll' | translate: { count: view.exerciseIds.length }
                          }}
                        </button>
                      }
                    }
                  } @else {
                    <details class="details">
                      <summary>
                        {{
                          'equipmentPhoto.exercises' | translate: { count: view.exerciseIds.length }
                        }}
                      </summary>
                      <ul class="names">
                        @for (id of view.exerciseIds; track id) {
                          <li>{{ exerciseName(id) }}</li>
                        }
                      </ul>
                    </details>
                    <button
                      gpButton="primary"
                      type="button"
                      data-testid="photo-choose"
                      [attr.aria-label]="
                        'equipmentPhoto.chooseNamed' | translate: { name: view.name }
                      "
                      (click)="typeChosen.emit(view)"
                    >
                      {{ 'equipmentPhoto.choose' | translate }}
                    </button>
                  }
                </li>
              }
            </ul>
          }
        }
      }
      <button gpButton="text" type="button" data-testid="photo-manual" (click)="cancelled.emit()">
        {{ 'equipmentPhoto.manual' | translate }}
      </button>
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

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .file {
      display: none;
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
  /** `equipment`: Gerätetyp wählen (Gerät hinzufügen); `exercise`: Übung daraus wählen (Übung ersetzen). */
  readonly mode = input<'equipment' | 'exercise'>('equipment');
  /** Übungen, die nicht zur Wahl stehen (schon im Training). */
  readonly exclude = input<readonly string[]>([]);

  readonly typeChosen = output<PhotoCandidateView>();
  readonly exerciseChosen = output<string>();
  readonly cancelled = output<void>();

  private readonly photos = inject(EquipmentPhotoService);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;

  protected readonly state = signal<PhotoState>('start');
  protected readonly failure = signal<PhotoFailure>('unavailable');
  private readonly result = signal<PhotoResult>({ candidates: [] });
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

  protected readonly views = computed(() => {
    const names = this.names();
    const exclude = new Set(this.exclude());
    const views = photoCandidates(
      this.result(),
      this.catalog.catalog(),
      this.language(),
      (id) => names.has(id) && !exclude.has(id),
    );
    return views.map((view) => ({
      ...view,
      exerciseIds: [...view.exerciseIds].sort((a, b) =>
        (names.get(a) ?? '').localeCompare(names.get(b) ?? '', this.language()),
      ),
    }));
  });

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

  protected async picked(event: Event): Promise<void> {
    const field = event.target as HTMLInputElement;
    const file = field.files?.[0];
    // Datei sofort aus dem Feld lösen: das Bild bleibt nur bis zur Antwort im Speicher
    field.value = '';
    if (!file) return;
    this.state.set('working');
    try {
      const result = await this.photos.recognize(file);
      // Typen, die der Spiegel (noch) nicht kennt, fielen sonst still weg („Kein bekanntes Gerät erkannt“):
      // einmal nachladen, bevor das Ergebnis erscheint
      const known = new Set(this.catalog.catalog()?.deviceTypes.map((type) => type.id) ?? []);
      if (result.candidates.some((candidate) => !known.has(candidate.deviceTypeId)))
        await this.catalog.refresh();
      this.result.set(result);
      this.expanded.set(new Set());
      this.state.set('result');
    } catch (error) {
      this.failure.set(error instanceof PhotoRecognitionError ? error.reason : 'unavailable');
      this.state.set('error');
    }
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
