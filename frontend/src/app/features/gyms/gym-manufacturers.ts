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

import type { CatalogManufacturer } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { GymStore } from '../../core/gyms/gym.service';
import { type ManufacturerChoice, matchManufacturers } from '../../core/gyms/gym-stock';
import { GymStockService } from '../../core/gyms/gym-stock.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';

/** Gewählter Hersteller (Name für Chips und Abhakliste). */
interface Chosen {
  readonly id: string;
  readonly name: string;
}

/**
 * Bildschirm `GymHersteller` (#135, docs/04 §5.19, Benutzerhandbuch 9.3, FA-GYM-30): Suchfeld mit Autovervollständigung
 * über Namen und Aliasnamen (Spiegel des Gerätekatalogs, auch offline), darunter häufige Hersteller als große Chips; bei
 * Gyms eines Anbieters zuerst die Hersteller seiner anderen Standorte. Gewählte stehen als Chips oben. „Weiter“ speichert
 * die Zuweisung (nur online) und öffnet die Abhakliste; „Hersteller unbekannt“ führt zur Vorlage. Mit `?edit=1` (von der
 * Gym-Seite) nur ändern und zurück.
 */
@Component({
  selector: 'gp-gym-manufacturers',
  imports: [Button, Chip, Field, Icon, Input, TranslatePipe],
  template: `
    @if (!editing()) {
      <p class="step">{{ 'gyms.new.step' | translate: { step: 2, total: 4 } }}</p>
    }
    <h2 class="title">
      {{ (editing() ? 'gyms.makers.editTitle' : 'gyms.makers.title') | translate }}
    </h2>
    <p class="sub">{{ 'gyms.makers.text' | translate }}</p>

    <section aria-labelledby="makers-chosen" class="chosen">
      <h3 id="makers-chosen" class="label">
        {{ 'gyms.makers.chosen' | translate: { count: chosen().length } }}
      </h3>
      @if (chosen().length > 0) {
        <div class="chips" data-testid="makers-chosen">
          @for (maker of chosen(); track maker.id) {
            <button
              gpChip
              type="button"
              [selected]="true"
              [attr.aria-label]="'gyms.makers.removeOf' | translate: { name: maker.name }"
              (click)="toggle(maker)"
            >
              {{ maker.name }}
            </button>
          }
        </div>
      } @else {
        <p class="hint">{{ 'gyms.makers.none' | translate }}</p>
      }
    </section>

    <gp-field [label]="'gyms.makers.search' | translate">
      <input
        gpInput
        type="search"
        autocomplete="off"
        enterkeyhint="search"
        maxlength="100"
        role="combobox"
        aria-autocomplete="list"
        aria-controls="makers-matches"
        [attr.aria-expanded]="matches().length > 0"
        data-testid="makers-search"
        [value]="query()"
        (input)="query.set($any($event.target).value)"
      />
    </gp-field>
    @if (query().trim()) {
      <ul id="makers-matches" class="matches" data-testid="makers-matches">
        @for (maker of matches(); track maker.id) {
          <li>
            <button type="button" class="match" (click)="pick(maker)">
              <span class="name">{{ maker.name }}</span>
              <span class="hint">{{ modelsText(maker.models) }}</span>
            </button>
          </li>
        } @empty {
          <li class="hint">{{ 'gyms.makers.noMatch' | translate }}</li>
        }
      </ul>
    }

    @if (suggestions().length > 0) {
      <section aria-labelledby="makers-frequent" class="frequent">
        <h3 id="makers-frequent" class="label">{{ 'gyms.makers.frequent' | translate }}</h3>
        <div class="chips big" data-testid="makers-frequent">
          @for (maker of suggestions(); track maker.id) {
            <button gpChip type="button" [selected]="isChosen(maker.id)" (click)="toggle(maker)">
              {{ maker.name }}
              @if (maker.provider) {
                <span class="provider">{{ 'gyms.makers.provider' | translate }}</span>
              }
            </button>
          }
        </div>
      </section>
    }

    @if (offline()) {
      <p class="hint" role="note">{{ 'gyms.makers.offline' | translate }}</p>
    }

    <div class="footer">
      @if (!editing()) {
        <button gpButton="text" type="button" data-testid="makers-unknown" (click)="unknown()">
          {{ 'gyms.makers.unknown' | translate }}
        </button>
      }
      <button
        gpButton="primary"
        type="button"
        data-testid="makers-next"
        [disabled]="busy() || offline() || (!editing() && chosen().length === 0)"
        (click)="next()"
      >
        {{ (editing() ? 'gyms.makers.save' : 'gyms.new.next') | translate }}
        @if (!editing()) {
          <gp-icon name="chevron-right" />
        }
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 48rem;
    }

    .step,
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .sub,
    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .chosen,
    .frequent {
      display: grid;
      gap: var(--gp-space-2);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    /* Große Chips für häufige Hersteller (Touch-Ziel) */
    .chips.big button {
      min-height: var(--gp-touch-min);
      padding-inline: var(--gp-space-4);
    }

    .provider {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }

    .matches {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .match {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .match:hover {
      border-color: var(--gp-color-outline);
    }

    .name {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .footer {
      position: sticky;
      bottom: 0;
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-ground);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymManufacturers {
  private readonly stock = inject(GymStockService);
  private readonly equipment = inject(EquipmentStore);
  private readonly gyms = inject(GymStore);
  private readonly catalogService = inject(EquipmentCatalogService);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  /** Routenparameter. */
  readonly id = input.required<string>();
  /** `?edit=1`: Zuweisung von der Gym-Seite aus ändern. */
  readonly edit = input<string | undefined>(undefined);

  protected readonly editing = computed(() => this.edit() === '1');
  protected readonly query = signal('');
  protected readonly chosen = signal<readonly Chosen[]>([]);
  protected readonly busy = signal(false);
  private readonly server = signal<readonly ManufacturerChoice[]>([]);

  private readonly catalogMakers = computed<readonly CatalogManufacturer[]>(
    () => this.catalogService.catalog()?.manufacturers ?? [],
  );

  protected readonly matches = computed(() =>
    matchManufacturers(this.catalogMakers(), this.query()).filter(
      (maker) => !this.isChosen(maker.id),
    ),
  );

  /** Vorschläge vom Server (Anbieter zuerst); ohne Antwort die Hersteller mit den meisten Modellen aus dem Spiegel. */
  protected readonly suggestions = computed<readonly ManufacturerChoice[]>(() => {
    const server = this.server();
    if (server.length > 0) return server;
    return [...this.catalogMakers()]
      .sort((a, b) => b.models - a.models || a.name.localeCompare(b.name))
      .slice(0, 12)
      .map((maker) => ({ id: maker.id, name: maker.name, models: maker.models, provider: false }));
  });

  constructor() {
    effect(() => {
      const id = this.id();
      untracked(() => void this.load(id));
    });
  }

  protected isChosen(id: string): boolean {
    return this.chosen().some((maker) => maker.id === id);
  }

  protected toggle(maker: Chosen): void {
    this.chosen.update((list) =>
      list.some((item) => item.id === maker.id)
        ? list.filter((item) => item.id !== maker.id)
        : [...list, { id: maker.id, name: maker.name }],
    );
  }

  protected pick(maker: CatalogManufacturer): void {
    if (!this.isChosen(maker.id)) this.toggle(maker);
    this.query.set('');
  }

  protected modelsText(count: number): string {
    return count === 1 ? this.t('gyms.makers.modelsOne') : this.t('gyms.makers.models', { count });
  }

  protected async unknown(): Promise<void> {
    await this.router.navigate(['/gyms', this.id(), 'template']);
  }

  protected async next(): Promise<void> {
    this.busy.set(true);
    try {
      if (!(await this.equipment.onServer(this.id()))) {
        this.toast.show(this.t('gyms.makers.notYet'));
        return;
      }
      await this.stock.assign(
        this.id(),
        this.chosen().map((maker) => maker.id),
      );
      if (this.editing()) {
        this.toast.show(this.t('gyms.makers.saved'));
        await this.router.navigate(['/gyms', this.id()], { replaceUrl: true });
      } else {
        await this.router.navigate(['/gyms', this.id(), 'stock']);
      }
    } catch {
      this.toast.show(this.t('gyms.makers.failed'));
    } finally {
      this.busy.set(false);
    }
  }

  private async load(id: string): Promise<void> {
    void this.gyms.load(id).catch(() => null);
    // Ein eben angelegtes Gym kennt der Server erst nach dem Abgleich
    if (!this.offline()) await this.equipment.onServer(id).catch(() => false);
    const result = await this.stock.manufacturers(id).catch(() => null);
    if (id !== this.id() || !result) return;
    this.server.set(result.suggested);
    if (this.chosen().length === 0)
      this.chosen.set(result.assigned.map((maker) => ({ id: maker.id, name: maker.name })));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
