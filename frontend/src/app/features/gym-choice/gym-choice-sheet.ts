import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { GymChoice, GymChoiceData } from '../../core/gyms/current-gym.service';
import { type Gym, gymAddressLine } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { FormatService } from '../../core/format/format.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

interface Row {
  readonly gym: Gym;
  readonly distance: number | null;
}

interface Group {
  readonly key: string;
  readonly title: string;
  readonly rows: readonly Row[];
}

/**
 * Gym-Auswahl `GymAuswahl` (#86, FA-GYM-23/24): oben Gyms in der Nähe (aus einer Bestimmung) bzw. festes Gym,
 * Standorte des Anbieters und Favoriten, eine Suche für alle übrigen, darunter „Ohne Gym trainieren“ und „Gym
 * anlegen“. Geht offline über den Spiegel; Texte im Hauptbereich (`gym.choice`), weil Dashboard und Training sie
 * öffnen.
 */
@Component({
  selector: 'gp-gym-choice-sheet',
  imports: [Button, Field, Icon, Input, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gym.choice.title' | translate }}</h2>
    <gp-field [label]="'gym.choice.search' | translate">
      <input
        gpInput
        type="search"
        autocomplete="off"
        data-testid="gym-choice-search"
        [value]="query()"
        (input)="search($any($event.target).value)"
      />
    </gp-field>
    @for (group of groups(); track group.key) {
      <h3 class="label" [id]="'gym-choice-' + group.key">{{ group.title }}</h3>
      <ul class="options" role="list" [attr.aria-labelledby]="'gym-choice-' + group.key">
        @for (row of group.rows; track row.gym.id) {
          <li>
            <button
              type="button"
              class="option"
              data-testid="gym-choice-option"
              [attr.data-gym]="row.gym.id"
              [attr.aria-pressed]="row.gym.id === data.currentId"
              (click)="pick(row.gym)"
            >
              <span class="text">
                <span class="name">{{ row.gym.name }}</span>
                <span class="sub">{{ sub(row) }}</span>
              </span>
              @if (row.gym.id === data.currentId) {
                <gp-icon name="check" />
              }
            </button>
          </li>
        }
      </ul>
    } @empty {
      <p class="sub" data-testid="gym-choice-empty">{{ 'gym.choice.empty' | translate }}</p>
    }
    <div class="actions">
      <button
        gpButton="secondary"
        type="button"
        data-testid="gym-choice-none"
        [attr.aria-pressed]="data.currentId === null"
        (click)="ref.close({ none: true })"
      >
        {{ 'gym.choice.none' | translate }}
      </button>
      @if (!data.withoutCreate) {
        <button
          gpButton="text"
          type="button"
          data-testid="gym-choice-create"
          (click)="ref.close({ create: true })"
        >
          <gp-icon name="plus" />
          {{ 'gym.choice.create' | translate }}
        </button>
      }
    </div>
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

    .options {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .option {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .option:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .option[aria-pressed='true'] {
      border-color: var(--gp-color-action);
    }

    .text {
      display: grid;
      flex: 1;
    }

    .name {
      font: var(--gp-text-body);
    }

    .sub {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymChoiceSheet {
  protected readonly ref = inject<SheetRef<GymChoice>>(SheetRef);
  protected readonly data = inject<GymChoiceData>(SHEET_DATA);
  private readonly store = inject(GymStore);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  protected readonly query = signal('');
  private readonly found = signal<readonly Gym[] | null>(null);
  private request = 0;

  protected readonly groups = computed<Group[]>(() => {
    const found = this.found();
    const usable = (gym: Gym) => gym.status !== 'merged';
    if (found)
      return found.length > 0
        ? [{ key: 'results', title: this.text('gym.choice.results'), rows: rows(found) }]
        : [];
    const groups: Group[] = [];
    const nearby = this.data.nearby ?? [];
    if (nearby.length > 0)
      groups.push({
        key: 'nearby',
        title: this.text('gym.choice.nearby'),
        rows: nearby.map((hit) => ({ gym: hit.gym, distance: hit.distanceMeters })),
      });
    const shown = new Set(nearby.map((hit) => hit.gym.id));
    const take = (gyms: readonly (Gym | null)[]) => {
      const result: Gym[] = [];
      for (const gym of gyms)
        if (gym && usable(gym) && !shown.has(gym.id)) {
          shown.add(gym.id);
          result.push(gym);
        }
      return result;
    };
    const homeId = this.store.homeGymId();
    const home = take([homeId ? this.store.mirrored(homeId) : null]);
    if (home.length > 0)
      groups.push({ key: 'home', title: this.text('gym.choice.home'), rows: rows(home) });
    const providerId = this.store.providerId();
    const locations = providerId
      ? take(this.store.gyms().filter((gym) => gym.providerId === providerId))
      : [];
    if (locations.length > 0)
      groups.push({
        key: 'provider',
        title: this.text('gym.choice.provider', { provider: locations[0].providerName }),
        rows: rows(locations),
      });
    const favorites = take(this.store.favorites().map((id) => this.store.mirrored(id)));
    if (favorites.length > 0)
      groups.push({
        key: 'favorites',
        title: this.text('gym.choice.favorites'),
        rows: rows(favorites),
      });
    return groups;
  });

  protected pick(gym: Gym): void {
    this.ref.close({ gymId: gym.id, gym });
  }

  protected async search(query: string): Promise<void> {
    this.query.set(query);
    const request = ++this.request;
    if (query.trim().length < 2) {
      this.found.set(null);
      return;
    }
    try {
      const result = await this.store.search(query);
      if (request === this.request)
        this.found.set(result.hits.map((hit) => hit.gym).filter((gym) => gym.status !== 'merged'));
    } catch {
      if (request === this.request) this.found.set(null);
    }
  }

  protected sub(row: Row): string {
    const parts = [gymAddressLine(row.gym) || row.gym.city];
    if (row.distance !== null) parts.unshift(this.format.distance(row.distance));
    return parts.filter(Boolean).join(' · ');
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

function rows(gyms: readonly Gym[]): Row[] {
  return gyms.map((gym) => ({ gym, distance: null }));
}
