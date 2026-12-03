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
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { isHomegym } from '../../core/gyms/gym';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { type GymHit, GymStore } from '../../core/gyms/gym.service';
import { CURRENT_LOCATION, LocationError, type OneTimeLocation } from '../../core/gyms/location';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { List } from '../../shared/ui/list/list';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { EndedHomegymNotice } from './ended-homegym-notice';
import { GymSummary } from './gym-summary';
import { HomegymNewSheet } from './homegym-new-sheet';

/** Entprellung der Suche. */
export const GYM_SEARCH_DEBOUNCE_MS = 250;

type NearbyState = 'off' | 'locating' | 'on' | 'denied' | 'unavailable';

/**
 * Bildschirm `GymSuche` (#82, docs/04 §5.18, FA-GYM-17): Suchfeld über Name, Anbieter und Ort mit „In der Nähe“, das
 * den Standort nur für diese eine Abfrage nutzt und nicht speichert. Ohne Suchtext stehen die eigenen Gyms (festes
 * Gym, Standorte des Anbieters, Favoriten, eigene und mitgenutzte Homegyms) da. Ohne Verbindung durchsucht die Seite
 * nur den Spiegel und sagt das. Am Listenende „Gym hinzufügen“ und „Homegym anlegen“ (#89, nur ein Name, danach die
 * Geräteliste). Endete eine Mitnutzung, steht oben der Hinweis mit „Eigenes Homegym als Kopie anlegen“.
 */
@Component({
  selector: 'gp-gym-search',
  imports: [
    Button,
    Chip,
    EndedHomegymNotice,
    Field,
    GymSummary,
    Icon,
    Input,
    List,
    RouterLink,
    TranslatePipe,
  ],
  template: `
    <h2 class="gp-sr-only">{{ 'gyms.search.title' | translate }}</h2>
    @for (ended of homegyms.ended(); track ended.gymId) {
      <gp-ended-homegym-notice [ended]="ended" />
    }
    <div class="controls" role="search">
      <gp-field class="query" [label]="'gyms.search.label' | translate">
        <input
          gpInput
          type="search"
          autocomplete="off"
          data-testid="gym-search"
          [value]="query()"
          (input)="typed($any($event.target).value)"
        />
      </gp-field>
      <button
        gpChip
        type="button"
        data-testid="gym-nearby"
        [selected]="nearbyState() === 'on'"
        [disabled]="nearbyState() === 'locating'"
        (click)="toggleNearby()"
      >
        <gp-icon name="target" />{{ 'gyms.search.nearby' | translate }}
      </button>
    </div>

    @switch (nearbyState()) {
      @case ('denied') {
        <p class="notice" role="status">{{ 'gyms.search.locationDenied' | translate }}</p>
      }
      @case ('unavailable') {
        <p class="notice" role="status">{{ 'gyms.search.locationUnavailable' | translate }}</p>
      }
    }
    @if (offlineResult()) {
      <p class="notice" role="status" data-testid="gym-search-offline">
        {{ 'gyms.search.offline' | translate }}
      </p>
    }
    @if (failed()) {
      <p class="notice" role="alert">{{ 'gyms.search.failed' | translate }}</p>
    }

    <h3 class="label" id="gym-results">
      {{ (showsMine() ? 'gyms.search.mine' : 'gyms.search.results') | translate }}
    </h3>
    <p class="gp-sr-only" aria-live="polite">
      {{ 'gyms.search.count' | translate: { count: hits().length } }}
    </p>
    @if (hits().length > 0) {
      <ul gpList class="results" aria-labelledby="gym-results" data-testid="gym-results">
        @for (hit of hits(); track hit.gym.id) {
          <li><gp-gym-summary [gym]="hit.gym" [distanceMeters]="hit.distanceMeters" /></li>
        }
      </ul>
    } @else if (!searching()) {
      <p class="empty">
        {{ (showsMine() ? 'gyms.search.mineEmpty' : 'gyms.search.empty') | translate }}
      </p>
    }

    <div class="actions">
      <a
        gpButton="secondary"
        routerLink="/gyms/new"
        [queryParams]="newParams()"
        data-testid="gym-add"
      >
        <gp-icon name="plus" />{{ 'gyms.search.add' | translate }}
      </a>
      <button gpButton="secondary" type="button" data-testid="homegym-add" (click)="addHome()">
        <gp-icon name="home" />{{ 'gyms.home.add' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 48rem;
    }

    .controls {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
    }

    .query {
      flex: 1;
      min-width: 14rem;
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .notice {
      color: var(--gp-color-notice-text);
    }

    .empty {
      color: var(--gp-color-text-secondary);
    }

    .results > li {
      position: relative;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymSearch {
  private readonly store = inject(GymStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly locate = inject(CURRENT_LOCATION);
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  private readonly translate = inject(TranslateService);
  protected readonly homegyms = inject(HomegymShareService);

  protected readonly query = signal('');
  protected readonly nearbyState = signal<NearbyState>('off');
  private readonly location = signal<OneTimeLocation | null>(null);
  private readonly result = signal<{ hits: readonly GymHit[]; offline: boolean } | null>(null);
  protected readonly searching = signal(false);
  protected readonly failed = signal(false);
  private timer?: ReturnType<typeof setTimeout>;
  private request = 0;

  /** Ohne Suchtext und ohne „In der Nähe“: die eigenen Gyms aus dem Spiegel. */
  protected readonly showsMine = computed(
    () => this.query().trim() === '' && this.nearbyState() !== 'on',
  );

  private readonly mine = computed<readonly GymHit[]>(() => {
    const ids = new Set(this.store.favorites());
    const home = this.store.homeGymId();
    const provider = this.store.providerId();
    return this.store
      .gyms()
      .filter(
        (gym) =>
          gym.status !== 'merged' &&
          (gym.id === home ||
            ids.has(gym.id) ||
            (provider !== null && gym.providerId === provider) ||
            isHomegym(gym) ||
            this.store.localStates().has(gym.id)),
      )
      .map((gym) => ({ gym, distanceMeters: null }));
  });

  protected readonly hits = computed(() =>
    this.showsMine() ? this.mine() : (this.result()?.hits ?? []),
  );
  protected readonly offlineResult = computed(
    () => this.connectivity.offline() || (!this.showsMine() && (this.result()?.offline ?? false)),
  );

  /** Gesuchter Name als Vorbelegung für „Gym hinzufügen“. */
  protected readonly newParams = computed(() => {
    const name = this.query().trim();
    return name ? { name } : {};
  });

  constructor() {
    // Neue Suche bei Text, Standort oder wiederkehrender Verbindung
    effect(() => {
      const query = this.query();
      const location = this.location();
      const nearby = this.nearbyState() === 'on';
      this.connectivity.online();
      if (query.trim() === '' && !nearby) return;
      untracked(() => this.schedule(query, nearby ? location : null));
    });
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
  }

  /** „Homegym anlegen“: Name im Sheet, dann die Vorlage (#135; Hersteller sind beim Homegym selten). */
  protected async addHome(): Promise<void> {
    const name = await this.sheets.open<string>(HomegymNewSheet, {
      label: this.translate.instant('gyms.home.newTitle') as string,
    }).result;
    if (!name) return;
    const id = await this.store.createHome(name);
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', id, 'template']);
  }

  protected typed(value: string): void {
    this.query.set(value);
  }

  protected async toggleNearby(): Promise<void> {
    if (this.nearbyState() === 'on') {
      this.nearbyState.set('off');
      this.location.set(null);
      return;
    }
    this.nearbyState.set('locating');
    try {
      this.location.set(await this.locate());
      this.nearbyState.set('on');
    } catch (error) {
      this.location.set(null);
      this.nearbyState.set(
        error instanceof LocationError && error.reason === 'denied' ? 'denied' : 'unavailable',
      );
    }
  }

  private schedule(query: string, location: OneTimeLocation | null): void {
    clearTimeout(this.timer);
    this.searching.set(true);
    this.timer = setTimeout(() => void this.run(query, location), GYM_SEARCH_DEBOUNCE_MS);
  }

  private async run(query: string, location: OneTimeLocation | null): Promise<void> {
    const request = ++this.request;
    try {
      const result =
        query.trim() === '' && location
          ? await this.store.nearby(location)
          : await this.store.search(query, location);
      if (request !== this.request) return;
      this.failed.set(false);
      this.result.set(result);
    } catch {
      if (request === this.request) this.failed.set(true);
    } finally {
      if (request === this.request) this.searching.set(false);
    }
  }
}
