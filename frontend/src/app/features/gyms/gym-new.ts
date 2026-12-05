import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  type GeoAddress,
  GeocodingService,
  streetAddress,
} from '../../core/gyms/geocoding.service';
import { type DuplicateCandidate, GYM_COUNTRIES, type Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { CURRENT_LOCATION, LocationError } from '../../core/gyms/location';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Field, Input } from '../../shared/ui/form/field';
import { List } from '../../shared/ui/list/list';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { AddressField } from './address-field';
import { type FinishChoice, FinishSheet } from './finish-sheet';
import { SourceSheet, type SourceSheetData } from './source-sheet';

/** Entprellung der Dublettenprüfung während der Eingabe. */
export const DUPLICATE_DEBOUNCE_MS = 400;
/** Ab so vielen Zeichen im Namen wird geprüft. */
const MIN_NAME_LENGTH = 3;

type Step = 'details' | 'equipment';

/** Photon-Arten ohne genaue Lage (wie `GymGeocoding`, das solche Treffer beim Nachtragen ablehnt). */
const AREA_TYPES: ReadonlySet<string> = new Set([
  'city',
  'locality',
  'district',
  'county',
  'state',
  'country',
  'postcode',
]);

/**
 * Bildschirm `GymNameOrt` (#82, docs/04 §5.19, FA-GYM-01/-02/-07/-25): Name, Adresse mit Vorschlägen (#81), Ort,
 * Postleitzahl und Land; während der Eingabe erscheinen ähnliche Gyms mit „Das ist es“, das statt einer Neuanlage
 * das vorhandene Gym öffnet. Im MVP entfallen „Hersteller“ und „Vorlage“: Nach Name und Ort folgt direkt die
 * Geräteliste des neuen Gyms (Geräte ab #84) mit „Als Kopie eines anderen Gyms starten“, am Ende die Frage „Als
 * festes Gym hinterlegen?“ bzw. „Zu Favoriten?“. Angelegt wird über die Warteschlange, offline wie online.
 */
@Component({
  selector: 'gp-gym-new',
  imports: [AddressField, Button, EmptyState, Field, Icon, Input, List, RouterLink, TranslatePipe],
  template: `
    <p class="step">
      {{ 'gyms.new.step' | translate: { step: step() === 'details' ? 1 : 2, total: 2 } }}
    </p>
    @if (step() === 'details') {
      <form class="form" novalidate (submit)="$event.preventDefault(); next()">
        <h2 class="title">{{ 'gyms.new.title' | translate }}</h2>
        <gp-field [label]="'gyms.new.name' | translate" [required]="true" [error]="nameError()">
          <input
            gpInput
            type="text"
            autocomplete="off"
            maxlength="300"
            data-testid="gym-name"
            [value]="name()"
            (input)="name.set($any($event.target).value)"
          />
        </gp-field>

        <div class="locate">
          <button
            gpButton="text"
            type="button"
            [disabled]="locating() || offline()"
            (click)="useLocation()"
          >
            <gp-icon name="target" />{{ 'gyms.new.useLocation' | translate }}
          </button>
          @if (locationNote(); as note) {
            <p class="hint" role="status">{{ note | translate }}</p>
          }
        </div>

        <gp-address-field
          [label]="'gyms.new.address' | translate"
          [value]="address()"
          (valueChange)="addressTyped($event)"
          (picked)="pick($event)"
        />
        <div class="row">
          <gp-field class="postal" [label]="'gyms.new.postalCode' | translate">
            <input
              gpInput
              type="text"
              inputmode="numeric"
              autocomplete="postal-code"
              maxlength="40"
              [value]="postalCode()"
              (input)="postalCode.set($any($event.target).value)"
            />
          </gp-field>
          <gp-field
            class="city"
            [label]="'gyms.new.city' | translate"
            [required]="true"
            [error]="cityError()"
          >
            <input
              gpInput
              type="text"
              autocomplete="address-level2"
              maxlength="200"
              data-testid="gym-city"
              [value]="city()"
              (input)="city.set($any($event.target).value)"
            />
          </gp-field>
        </div>
        <gp-field [label]="'gyms.new.country' | translate">
          <select gpInput [value]="country()" (change)="country.set($any($event.target).value)">
            @for (code of countries; track code) {
              <option [value]="code">{{ 'gyms.country.' + code | translate }}</option>
            }
          </select>
        </gp-field>

        @if (offline()) {
          <p class="hint" role="note">{{ 'gyms.new.offline' | translate }}</p>
        }

        @if (candidates().length > 0) {
          <section class="similar" aria-labelledby="gym-similar" data-testid="gym-similar">
            <h3 id="gym-similar" class="label">{{ 'gyms.new.similar' | translate }}</h3>
            <ul gpList>
              @for (candidate of candidates(); track candidate.gym.id) {
                <li>
                  <span class="text">
                    <span class="name">{{ candidate.gym.name }}</span>
                    <span class="sub">{{ reasons(candidate) }}</span>
                  </span>
                  <a
                    gpButton="secondary"
                    [routerLink]="['/gyms', candidate.gym.id]"
                    [queryParams]="{ offer: 1 }"
                  >
                    {{ 'gyms.new.thisIsIt' | translate }}
                  </a>
                </li>
              }
            </ul>
          </section>
        }

        <div class="actions">
          <button gpButton="primary" type="submit" data-testid="gym-next" [disabled]="busy()">
            {{ (candidates().length > 0 ? 'gyms.new.createAnyway' : 'gyms.new.next') | translate }}
          </button>
        </div>
      </form>
    } @else {
      <section class="form" aria-labelledby="gym-new-equipment">
        <h2 id="gym-new-equipment" class="title">{{ 'gyms.new.equipmentTitle' | translate }}</h2>
        <p class="hint">{{ 'gyms.new.created' | translate: { name: name().trim() } }}</p>
        <gp-empty-state
          icon="location"
          [title]="'gyms.page.equipmentEmptyTitle' | translate"
          [text]="'gyms.new.equipmentEmpty' | translate"
        />
        <button gpButton="secondary" type="button" data-testid="gym-copy" (click)="chooseSource()">
          <gp-icon name="copy" />{{ 'gyms.new.copy' | translate }}
        </button>
        @if (source(); as chosen) {
          <p class="hint" role="status">
            {{ 'gyms.new.copyChosen' | translate: { name: chosen.name } }}
          </p>
        }
        <div class="actions">
          <button gpButton="primary" type="button" data-testid="gym-done" (click)="finish()">
            {{ 'gyms.new.done' | translate }}
          </button>
        </div>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      max-width: 40rem;
    }

    .step,
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .row {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }

    .postal {
      flex: 1 1 8rem;
    }

    .city {
      flex: 3 1 14rem;
    }

    .locate {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .hint {
      color: var(--gp-color-text-secondary);
    }

    .similar {
      display: grid;
      gap: var(--gp-space-2);
    }

    .text {
      display: grid;
      flex: 1;
    }

    .name {
      font: var(--gp-text-title-m);
    }

    .sub {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: flex;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymNew {
  private readonly store = inject(GymStore);
  private readonly geocoding = inject(GeocodingService);
  private readonly locate = inject(CURRENT_LOCATION);
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly countries = GYM_COUNTRIES;
  protected readonly step = signal<Step>('details');
  protected readonly name = signal('');
  protected readonly address = signal('');
  protected readonly postalCode = signal('');
  protected readonly city = signal('');
  protected readonly country = signal<string>('DE');
  private readonly coordinates = signal<{ latitude: number; longitude: number } | null>(null);
  /** Adresse aus einem Vorschlag; tippt die Person danach anders, gelten dessen Koordinaten nicht mehr. */
  private picked: string | null = null;
  protected readonly candidates = signal<readonly DuplicateCandidate[]>([]);
  protected readonly submitted = signal(false);
  protected readonly busy = signal(false);
  protected readonly locating = signal(false);
  protected readonly locationNote = signal<string | null>(null);
  private readonly createdId = signal<string | null>(null);
  protected readonly source = signal<Gym | null>(null);
  private timer?: ReturnType<typeof setTimeout>;
  private request = 0;

  protected readonly nameError = computed(() =>
    this.submitted() && this.name().trim() === '' ? this.text('gyms.new.nameRequired') : null,
  );
  protected readonly cityError = computed(() =>
    this.submitted() && this.city().trim() === '' ? this.text('gyms.new.cityRequired') : null,
  );

  constructor() {
    // `?name=`: aus der Suche vorbelegt
    const name = inject(ActivatedRoute).snapshot.queryParamMap.get('name');
    if (name) this.name.set(name);
    // Ähnliche Gyms während der Eingabe (FA-GYM-02)
    effect(() => {
      const input = {
        name: this.name().trim(),
        city: this.city().trim(),
        postalCode: this.postalCode().trim() || null,
        country: this.country(),
        latitude: this.coordinates()?.latitude ?? null,
        longitude: this.coordinates()?.longitude ?? null,
      };
      this.offline();
      untracked(() => this.scheduleCheck(input));
    });
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
  }

  protected addressTyped(value: string): void {
    this.address.set(value);
    if (this.picked !== null && value !== this.picked) {
      this.picked = null;
      this.coordinates.set(null);
    }
  }

  /** Vorschlag übernommen: Straße, Postleitzahl, Ort, Land und Koordinaten; der Name nur, wenn noch leer. */
  protected pick(suggestion: GeoAddress): void {
    this.fill(suggestion);
  }

  /** Adresse aus dem Standort (Rückwärtssuche, #81); der Standort geht gerundet an Gymprint und bleibt nicht. */
  protected async useLocation(): Promise<void> {
    this.locating.set(true);
    this.locationNote.set(null);
    try {
      const location = await this.locate();
      const address = await this.geocoding.reverse(location);
      if (address) this.fill(address);
      else this.locationNote.set('gyms.new.locationNoAddress');
    } catch (error) {
      this.locationNote.set(
        error instanceof LocationError && error.reason === 'denied'
          ? 'gyms.search.locationDenied'
          : 'gyms.new.locationFailed',
      );
    } finally {
      this.locating.set(false);
    }
  }

  protected reasons(candidate: DuplicateCandidate): string {
    const parts = [candidate.gym.providerName ?? this.text('gyms.independent')];
    for (const reason of candidate.reasons) {
      if (reason === 'nearby' && candidate.distanceMeters !== null)
        parts.push(
          this.text('gyms.new.reason.nearby', {
            distance: this.format.distance(candidate.distanceMeters),
          }),
        );
      else if (reason !== 'nearby') parts.push(this.text(`gyms.new.reason.${reason}`));
    }
    return parts.join(' · ');
  }

  protected async next(): Promise<void> {
    this.submitted.set(true);
    if (this.nameError() || this.cityError() || this.busy()) return;
    this.busy.set(true);
    try {
      const id = await this.store.create({
        name: this.name(),
        address: this.address(),
        postalCode: this.postalCode(),
        city: this.city(),
        country: this.country(),
        latitude: this.coordinates()?.latitude ?? null,
        longitude: this.coordinates()?.longitude ?? null,
        // Gesehen und trotzdem weiter: der Server soll nicht erneut als Dublette ablehnen
        createDespiteDuplicates: this.candidates().length > 0,
      });
      this.createdId.set(id);
      this.step.set('equipment');
    } finally {
      this.busy.set(false);
    }
  }

  protected async chooseSource(): Promise<void> {
    const id = this.createdId();
    if (!id) return;
    const chosen = await this.sheets.open<Gym, SourceSheetData>(SourceSheet, {
      label: this.text('gyms.copy.title'),
      data: { excludeId: id },
    }).result;
    if (chosen) this.source.set(chosen);
  }

  protected async finish(): Promise<void> {
    const id = this.createdId();
    if (!id) return;
    const choice = await this.sheets.open<FinishChoice>(FinishSheet, {
      label: this.text('gyms.new.finishTitle'),
    }).result;
    if (choice === 'home') await this.store.setHomeGym(id);
    if (choice === 'favorite') await this.store.toggleFavorite(id);
    if (choice) await this.router.navigate(['/gyms', id], { replaceUrl: true });
  }

  /**
   * Übernimmt einen Treffer. Ohne Straße (Ort, Ortsteil, Region) bleibt die getippte Adresse stehen und es gibt keine
   * Koordinaten: die Ortsmitte ist kein Standort des Gyms, der Server ergänzt sie später aus der Adresse (#81).
   */
  private fill(address: GeoAddress): void {
    const street = streetAddress(address);
    if (address.postalCode) this.postalCode.set(address.postalCode);
    if (address.city) this.city.set(address.city);
    if (address.country && (GYM_COUNTRIES as readonly string[]).includes(address.country))
      this.country.set(address.country);
    if (!street || AREA_TYPES.has(address.type ?? '')) {
      this.picked = null;
      this.coordinates.set(null);
      return;
    }
    this.picked = street;
    this.address.set(street);
    if (address.name && this.name().trim() === '') this.name.set(address.name);
    this.coordinates.set({ latitude: address.latitude, longitude: address.longitude });
  }

  private scheduleCheck(input: {
    name: string;
    city: string;
    postalCode: string | null;
    country: string;
    latitude: number | null;
    longitude: number | null;
  }): void {
    clearTimeout(this.timer);
    const request = ++this.request;
    if (
      input.name.length < MIN_NAME_LENGTH ||
      (input.city === '' && input.latitude === null && input.postalCode === null)
    ) {
      this.candidates.set([]);
      return;
    }
    this.timer = setTimeout(async () => {
      try {
        const candidates = await this.store.duplicates({
          ...input,
          city: input.city || (input.postalCode ?? ''),
        });
        if (request === this.request && candidates !== null) this.candidates.set(candidates);
      } catch {
        // Prüfung nicht möglich (z. B. Eingaben noch unvollständig): keine Hinweise, der Server prüft beim Anlegen
        if (request === this.request) this.candidates.set([]);
      }
    }, DUPLICATE_DEBOUNCE_MS);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
