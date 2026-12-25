import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import {
  type PhotoCandidateView,
  type PhotoDeviceView,
  type PhotoGym,
  type PhotoGymOffer,
  type PhotoResult,
  photoDevices,
  photoGymOffer,
  photoTypeIds,
} from '../../core/gyms/equipment-photo';
import {
  EquipmentPhotoService,
  type PhotoFailure,
  PhotoRecognitionError,
} from '../../core/gyms/equipment-photo.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { canMaintainGym } from '../../core/gyms/gym';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { EquipmentPictogramTile } from '../gyms/equipment-pictogram';

/** So viele Übungen nennt die Erklärung, der Rest als Zahl. */
export const CHAT_PHOTO_EXERCISES = 4;

type AnswerState = 'working' | 'result' | 'error';

/** Antwort auf die Frage je Gerät: offen, wird gespeichert, hinzugefügt (mit Zahl danach) oder abgelehnt. */
type Decision =
  | { readonly kind: 'busy' }
  | { readonly kind: 'added'; readonly id: string; readonly count: number; readonly gym: PhotoGym }
  | { readonly kind: 'declined' };

/**
 * Gerätefoto im KI-Chat (ADR 0123): die Person schickt ein Foto, der Chat zeigt es als eigene Nachricht (nur auf dem
 * Gerät) und antwortet als Trainer. Erkannt wird über `EquipmentPhotoService.recognize` (ADR 0109, ohne Agentenlauf,
 * nicht im Chatverlauf, das Bild wird nicht gespeichert). Je erkanntem Gerät: Symbol, Name, Sicherheit, die Erklärung
 * des Modells (was es ist, wie man es benutzt, welche Muskeln), die Übungen des Gerätetyps und die Frage, ob es zum
 * aktiven Gym dazukommen soll; ist es dort schon hinterlegt, mit der Zahl im Gym die Frage nach „eines mehr“. Ohne
 * aktives Gym zuerst „Gym wählen“. Übernommen wird erst nach „Ja“ über `EquipmentPhotoService.addToGym`.
 */
@Component({
  selector: 'gp-equipment-photo-answer',
  imports: [Button, EquipmentPictogramTile, RouterLink, TranslatePipe],
  template: `
    <div class="mine">
      <div class="photo" [class.gp-scan]="state() === 'working'">
        @if (preview(); as url) {
          <img [src]="url" [alt]="'equipmentChat.photoAlt' | translate" />
        }
      </div>
    </div>
    <div class="answer" data-testid="equipment-chat-answer">
      <span class="gp-sr-only">{{ 'coach.from.coach' | translate }}</span>
      @switch (state()) {
        @case ('working') {
          <p class="text" role="status">{{ 'equipmentChat.working' | translate }}</p>
          <span class="typing" aria-hidden="true"><span></span><span></span><span></span></span>
        }
        @case ('error') {
          <p class="text" role="alert" data-testid="equipment-chat-error">
            {{ 'equipmentPhoto.failure.' + failure() | translate }}
          </p>
          @if (failure() !== 'limit') {
            <button gpButton="secondary" type="button" (click)="recognize()">
              {{ 'equipmentPhoto.retry' | translate }}
            </button>
          }
        }
        @case ('result') {
          @if (devices().length === 0) {
            <p class="text" role="status" data-testid="equipment-chat-none">
              {{ 'equipmentChat.none' | translate }}
            </p>
          } @else {
            @if (devices().length > 1) {
              <p class="text">
                {{ 'equipmentChat.found' | translate: { count: devices().length } }}
              </p>
            }
            @for (device of devices(); track device.key) {
              @let view = chosen(device);
              @let offer = offerFor(view);
              @let decision = decisions()[device.key];
              <section
                class="device"
                data-testid="equipment-chat-device"
                [attr.data-type]="view.type.id"
                [attr.aria-labelledby]="'chat-device-' + device.key"
              >
                <div class="device-head">
                  <gp-equipment-pictogram
                    [typeId]="view.type.kindId"
                    [deviceTypeId]="view.type.id"
                  />
                  <div class="device-name">
                    <h3 class="name" [id]="'chat-device-' + device.key">{{ view.name }}</h3>
                    <span class="level" [attr.data-level]="view.level">
                      {{ 'equipmentPhoto.level.' + view.level | translate }}
                      @if (device.position && devices().length > 1) {
                        · {{ device.position }}
                      }
                    </span>
                  </div>
                </div>
                @if (view.candidate.catalogModel; as model) {
                  <p class="text sub">
                    {{
                      'equipmentPhoto.model'
                        | translate: { manufacturer: model.manufacturer, model: model.name }
                    }}
                  </p>
                }
                @if (device.explanation) {
                  <p class="text" data-testid="equipment-chat-explanation">
                    {{ device.explanation }}
                  </p>
                }
                @if (exercisesText(view); as text) {
                  <p class="text sub">{{ text }}</p>
                }
                @if (device.candidates.length > 1 && !decision) {
                  <div class="others">
                    <span class="sub">{{ 'equipmentChat.others' | translate }}</span>
                    @for (other of device.candidates; track other.type.id) {
                      <button
                        type="button"
                        class="chip"
                        [attr.aria-pressed]="other.type.id === view.type.id"
                        (click)="pick(device.key, other.type.id)"
                      >
                        {{ other.name }}
                      </button>
                    }
                  </div>
                }
                @if (decision?.kind === 'added' && decision; as added) {
                  @if (added.kind === 'added') {
                    <p class="text" role="status" data-testid="equipment-chat-added">
                      {{
                        'equipmentChat.added'
                          | translate: { gym: added.gym.name, count: added.count }
                      }}
                      <a [routerLink]="['/gyms', added.gym.id, 'equipment', added.id]">
                        {{ 'equipmentChat.open' | translate }}
                      </a>
                    </p>
                  }
                } @else if (decision?.kind === 'declined') {
                  <p class="text sub" role="status">{{ 'equipmentChat.declined' | translate }}</p>
                } @else {
                  @switch (offer.kind) {
                    @case ('noGym') {
                      <p class="text question">{{ 'equipmentChat.noGym' | translate }}</p>
                      <div class="buttons">
                        <button gpButton="secondary" type="button" (click)="chooseGym()">
                          {{ 'equipmentChat.chooseGym' | translate }}
                        </button>
                      </div>
                    }
                    @case ('readOnly') {
                      @if (offer.kind === 'readOnly') {
                        <p class="text sub">
                          {{ 'equipmentChat.readOnly' | translate: { gym: offer.gym.name } }}
                        </p>
                      }
                    }
                    @case ('add') {
                      @if (offer.kind === 'add') {
                        <p class="text question" data-testid="equipment-chat-question">
                          {{ 'equipmentChat.question' | translate: { gym: offer.gym.name } }}
                        </p>
                      }
                    }
                    @case ('more') {
                      @if (offer.kind === 'more') {
                        <p class="text question" data-testid="equipment-chat-question">
                          {{
                            (offer.existing.count === 1
                              ? 'equipmentChat.againQuestionOne'
                              : 'equipmentChat.againQuestion'
                            ) | translate: { gym: offer.gym.name, count: offer.existing.count }
                          }}
                        </p>
                      }
                    }
                  }
                  @if (offer.kind === 'add' || offer.kind === 'more') {
                    <div class="buttons">
                      <button
                        gpButton="primary"
                        type="button"
                        data-testid="equipment-chat-yes"
                        [disabled]="decision?.kind === 'busy'"
                        (click)="add(device, view, offer)"
                      >
                        {{
                          offer.kind === 'more'
                            ? ('equipmentChat.yesMore'
                              | translate: { count: offer.existing.count + 1 })
                            : ('equipmentChat.yes' | translate)
                        }}
                      </button>
                      <button
                        gpButton="secondary"
                        type="button"
                        data-testid="equipment-chat-no"
                        [disabled]="decision?.kind === 'busy'"
                        (click)="decline(device)"
                      >
                        {{ 'equipmentChat.no' | translate }}
                      </button>
                    </div>
                  }
                }
              </section>
            }
          }
        }
      }
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
      min-width: 0;
    }

    .mine {
      display: grid;
      justify-items: end;
    }

    .photo {
      width: min(200px, 60%);
      aspect-ratio: 3 / 4;
      border-radius: var(--gp-radius-l) var(--gp-radius-l) var(--gp-radius-s) var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      overflow: hidden;
    }

    .photo img {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .answer {
      display: grid;
      gap: var(--gp-space-3);
      min-width: 0;
    }

    .text {
      margin: 0;
      overflow-wrap: anywhere;
    }

    .sub {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .question {
      font-weight: 600;
    }

    .device {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .device-head {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      --gp-pictogram-size: 40px;
    }

    .device-name {
      display: grid;
      min-width: 0;
    }

    .name {
      margin: 0;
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

    .others {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .chip {
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      cursor: pointer;
    }

    .chip[aria-pressed='true'] {
      border-color: var(--gp-color-action);
      color: var(--gp-color-action-text);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .typing {
      display: inline-flex;
      gap: 4px;
    }

    .typing span {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentPhotoAnswer {
  /** Das gewählte Foto; bleibt auf dem Gerät, an den Server gehen nur die neu kodierten Pixel. */
  readonly photo = input.required<Blob>();

  private readonly photos = inject(EquipmentPhotoService);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly equipment = inject(EquipmentStore);
  private readonly currentGym = inject(CurrentGymService);
  private readonly language = inject(PreferencesService).language;
  private readonly translate = inject(TranslateService);

  protected readonly state = signal<AnswerState>('working');
  protected readonly failure = signal<PhotoFailure>('unavailable');
  protected readonly preview = signal<string | null>(null);
  private readonly result = signal<PhotoResult | null>(null);
  /** Gewählter Gerätetyp je Gerät, wenn die Person einen anderen Kandidaten antippt. */
  private readonly picked = signal<Readonly<Record<string, string>>>({});
  protected readonly decisions = signal<Readonly<Record<string, Decision>>>({});

  private readonly names = computed(() => {
    const language = this.language();
    return new Map(
      (this.library.exercises() ?? []).map((exercise) => [
        exercise.id,
        (language === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe,
      ]),
    );
  });

  protected readonly devices = computed<readonly PhotoDeviceView[]>(() => {
    const result = this.result();
    if (!result) return [];
    const names = this.names();
    return photoDevices([result], this.catalog.catalog(), this.language(), (id) => names.has(id));
  });

  /** Aktives Gym für die Frage; nicht gespiegelt gilt es als pflegbar (der Server prüft beim Speichern). */
  private readonly gym = computed<PhotoGym | null>(() => {
    const id = this.currentGym.current().gymId;
    if (!id) return null;
    const gym = this.currentGym.gym();
    return {
      id,
      name: this.currentGym.name() ?? gym?.name ?? '',
      maintain: gym ? canMaintainGym(gym) : true,
    };
  });
  private readonly inventory = computed(() => {
    const gym = this.gym();
    return gym ? this.equipment.inGym(gym.id) : [];
  });

  constructor() {
    const destroyRef = inject(DestroyRef);
    destroyRef.onDestroy(() => {
      const url = this.preview();
      if (url) URL.revokeObjectURL(url);
    });
    effect(() => {
      const photo = this.photo();
      untracked(() => {
        if (typeof URL.createObjectURL === 'function') this.preview.set(URL.createObjectURL(photo));
        void this.recognize();
      });
    });
    // Bestand des aktiven Gyms frisch holen, damit „schon im Gym“ stimmt (offline bleibt der lokale Stand)
    effect(() => {
      const id = this.gym()?.id;
      if (id) untracked(() => void this.equipment.refresh(id).catch(() => false));
    });
  }

  protected async recognize(): Promise<void> {
    this.state.set('working');
    try {
      const result = await this.photos.recognize(this.photo());
      // Typen, die der Spiegel nicht kennt, erst nachladen (wie die Erkennung im Gym)
      const known = new Set(this.catalog.catalog()?.deviceTypes.map((type) => type.id) ?? []);
      if ([...photoTypeIds([result])].some((id) => !known.has(id))) await this.catalog.refresh();
      this.result.set(result);
      this.state.set('result');
    } catch (error) {
      this.failure.set(error instanceof PhotoRecognitionError ? error.reason : 'unavailable');
      this.state.set('error');
    }
  }

  protected chosen(device: PhotoDeviceView): PhotoCandidateView {
    const id = this.picked()[device.key];
    return device.candidates.find((view) => view.type.id === id) ?? device.candidates[0];
  }

  protected offerFor(view: PhotoCandidateView): PhotoGymOffer {
    return photoGymOffer(view.candidate, this.gym(), this.inventory());
  }

  protected pick(key: string, typeId: string): void {
    this.picked.update((picked) => ({ ...picked, [key]: typeId }));
  }

  protected exercisesText(view: PhotoCandidateView): string | null {
    const names = this.names();
    const list = view.exerciseIds.map((id) => names.get(id)).filter((name) => !!name);
    if (list.length === 0) return null;
    const shown = list.slice(0, CHAT_PHOTO_EXERCISES).join(', ');
    const rest = list.length - CHAT_PHOTO_EXERCISES;
    return rest > 0
      ? this.translate.instant('equipmentChat.exercisesMore', { names: shown, count: rest })
      : this.translate.instant('equipmentChat.exercises', { names: shown });
  }

  protected async add(
    device: PhotoDeviceView,
    view: PhotoCandidateView,
    offer: PhotoGymOffer,
  ): Promise<void> {
    if (offer.kind !== 'add' && offer.kind !== 'more') return;
    this.decide(device.key, { kind: 'busy' });
    try {
      const added = await this.photos.addToGym(
        offer.gym.id,
        view,
        offer.kind === 'more' ? offer.existing : null,
        device,
      );
      if (added) this.decide(device.key, { kind: 'added', ...added, gym: offer.gym });
      else this.undecide(device.key);
    } catch {
      this.undecide(device.key);
    }
  }

  protected decline(device: PhotoDeviceView): void {
    this.decide(device.key, { kind: 'declined' });
  }

  protected async chooseGym(): Promise<void> {
    await this.currentGym.openChoice();
  }

  private decide(key: string, decision: Decision): void {
    this.decisions.update((decisions) => ({ ...decisions, [key]: decision }));
  }

  private undecide(key: string): void {
    this.decisions.update((decisions) => {
      const next = { ...decisions };
      delete next[key];
      return next;
    });
  }
}
